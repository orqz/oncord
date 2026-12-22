// SPDX-License-Identifier: GPL-3.0-or-later

#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <wincrypt.h>
#include <wincred.h>

#define FAKE_IP 0x01004d7fu   // 127.77.0.1, network byte order

typedef int(WINAPI *getaddrinfo_fn)(const char *, const char *, const struct addrinfo *, struct addrinfo **);
typedef int(WINAPI *connect_fn)(SOCKET, const struct sockaddr *, int);
typedef BOOL(WINAPI *chain_fn)(HCERTCHAINENGINE, PCCERT_CONTEXT, LPFILETIME, HCERTSTORE,
    PCERT_CHAIN_PARA, DWORD, LPVOID, PCCERT_CHAIN_CONTEXT *);
typedef BOOL(WINAPI *policy_fn)(LPCSTR, PCCERT_CHAIN_CONTEXT, PCERT_CHAIN_POLICY_PARA,
    PCERT_CHAIN_POLICY_STATUS);

static getaddrinfo_fn real_getaddrinfo;
static connect_fn real_connect;
static chain_fn real_chain;
static policy_fn real_policy;
static unsigned short proxy_port = 47443;
static PCCERT_CONTEXT ca;      // oncord's CA, or NULL
static int debug;

static char log_path[MAX_PATH];   // ONCORD_LOG: Phoenix is a GUI app, its stderr goes nowhere

static void say(const char *fmt, const char *a, int n) {
    if (!debug) return;
    char line[512];
    wsprintfA(line, fmt, a ? a : "", n);
    OutputDebugStringA(line);
    DWORD w;
    if (log_path[0]) {
        HANDLE f = CreateFileA(log_path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
            OPEN_ALWAYS, 0, NULL);
        if (f != INVALID_HANDLE_VALUE) {
            WriteFile(f, line, lstrlenA(line), &w, NULL);
            CloseHandle(f);
        }
        return;
    }
    HANDLE err = GetStdHandle(STD_ERROR_HANDLE);
    if (err && err != INVALID_HANDLE_VALUE) WriteFile(err, line, lstrlenA(line), &w, NULL);
}

static int ieq(const char *a, const char *b) { return lstrcmpiA(a, b) == 0; }

static int same(const BYTE *a, const BYTE *b, DWORD n) {   // memcmp; there is no C runtime here
    while (n--)
        if (*a++ != *b++) return 0;
    return 1;
}

#define HOST_EQ(a, b) ieq(a, b)
#define HOST_PREFIX(a, b, n) (CompareStringA(LOCALE_INVARIANT, NORM_IGNORECASE, a, n, b, n) == CSTR_EQUAL)
#define HOST_CDN_ON 1   // always (the oncord logo)
#include "../preload/core/hosts.h"

static int WINAPI my_getaddrinfo(const char *node, const char *service, const struct addrinfo *hints,
    struct addrinfo **res) {
    if (is_hooked_host(node)) {
        struct addrinfo h = {0};
        if (hints) h = *hints;
        h.ai_family = AF_INET;
        h.ai_flags = (h.ai_flags | AI_NUMERICHOST) & ~(AI_CANONNAME | AI_V4MAPPED | AI_ADDRCONFIG);
        say("[oncord] resolve %s -> 127.77.0.1\n", node, 0);
        return real_getaddrinfo("127.77.0.1", service, &h, res);
    }
    return real_getaddrinfo(node, service, hints, res);
}

static int WINAPI my_connect(SOCKET s, const struct sockaddr *addr, int len) {
    if (addr && addr->sa_family == AF_INET && len >= (int)sizeof(struct sockaddr_in) && ((const struct sockaddr_in *)addr)->sin_addr.s_addr == FAKE_IP) {
        struct sockaddr_in to = *(const struct sockaddr_in *)addr;
        to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        to.sin_port = htons(proxy_port);
        say("[oncord] connect -> proxy :%s%d\n", "", proxy_port);
        return real_connect(s, (const struct sockaddr *)&to, sizeof to);
    }
    return real_connect(s, addr, len);
}

// Certificates

static int ours(PCCERT_CONTEXT c) {
    if (!ca || !c) return 0;
    if (c->cbCertEncoded == ca->cbCertEncoded && same(c->pbCertEncoded, ca->pbCertEncoded, c->cbCertEncoded)) return 1;
    if (!CertCompareCertificateName(X509_ASN_ENCODING, &c->pCertInfo->Issuer, &ca->pCertInfo->Subject))
        return 0;
    return CryptVerifyCertificateSignatureEx(0, X509_ASN_ENCODING, CRYPT_VERIFY_CERT_SIGN_SUBJECT_CERT,
        (void *)c, CRYPT_VERIFY_CERT_SIGN_ISSUER_CERT, (void *)ca, 0, NULL);
}

static int chain_is_ours(PCCERT_CHAIN_CONTEXT chain) {
    if (!chain || chain->cChain < 1) return 0;
    PCERT_SIMPLE_CHAIN simple = chain->rgpChain[0];
    if (!simple || simple->cElement < 1) return 0;
    return ours(simple->rgpElement[simple->cElement - 1]->pCertContext);
}

#define OURS_OK (CERT_TRUST_IS_UNTRUSTED_ROOT | CERT_TRUST_IS_PARTIAL_CHAIN | CERT_TRUST_REVOCATION_STATUS_UNKNOWN | CERT_TRUST_IS_OFFLINE_REVOCATION)

static BOOL WINAPI my_chain(HCERTCHAINENGINE engine, PCCERT_CONTEXT cert, LPFILETIME time, HCERTSTORE extra,
    PCERT_CHAIN_PARA para, DWORD flags, LPVOID reserved, PCCERT_CHAIN_CONTEXT *out) {
    BOOL ok = real_chain(engine, cert, time, extra, para, flags, reserved, out);
    if (ok && out && chain_is_ours(*out)) {
        say("[oncord] trusting the proxy's certificate\n", NULL, 0);
        CERT_CHAIN_CONTEXT *c = (CERT_CHAIN_CONTEXT *)*out;
        c->TrustStatus.dwErrorStatus &= ~OURS_OK;
        for (DWORD i = 0; i < c->cChain; i++) {
            c->rgpChain[i]->TrustStatus.dwErrorStatus &= ~OURS_OK;
            for (DWORD j = 0; j < c->rgpChain[i]->cElement; j++)
                c->rgpChain[i]->rgpElement[j]->TrustStatus.dwErrorStatus &= ~OURS_OK;
        }
    }
    return ok;
}

static BOOL WINAPI my_policy(LPCSTR oid, PCCERT_CHAIN_CONTEXT chain, PCERT_CHAIN_POLICY_PARA para,
    PCERT_CHAIN_POLICY_STATUS status) {
    BOOL ok = real_policy(oid, chain, para, status);
    if (ok && status && status->dwError && chain_is_ours(chain) && (status->dwError == (DWORD)CERT_E_UNTRUSTEDROOT || status->dwError == (DWORD)CERT_E_CHAINING || status->dwError == (DWORD)CRYPT_E_NO_REVOCATION_CHECK || status->dwError == (DWORD)CRYPT_E_REVOCATION_OFFLINE)) {
        status->dwError = 0;
        status->lChainIndex = -1;
        status->lElementIndex = -1;
    }
    return ok;
}

static void load_ca(void) {
    char path[MAX_PATH];
    if (!GetEnvironmentVariableA("ONCORD_CA", path, sizeof path)) return;
    HANDLE f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) {
        say("[oncord] can't open CA %s\n", path, 0);
        return;
    }
    static char pem[16384];
    DWORD n = 0;
    ReadFile(f, pem, sizeof pem - 1, &n, NULL);
    CloseHandle(f);
    pem[n] = 0;
    static BYTE der[8192];
    DWORD dn = sizeof der;
    if (CryptStringToBinaryA(pem, n, CRYPT_STRING_BASE64HEADER, der, &dn, NULL, NULL))
        ca = CertCreateCertificateContext(X509_ASN_ENCODING, der, dn);
    say(ca ? "[oncord] trusting oncord's CA from %s\n" : "[oncord] bad CA file %s\n", path, 0);
}

// Import table

// Points Phoenix's import of dll!name at ours; returns what it pointed at.
static void *patch(HMODULE mod, const char *dll, const char *name, void *mine) {
    BYTE *base = (BYTE *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    IMAGE_DATA_DIRECTORY dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!dir.VirtualAddress) return NULL;
    for (IMAGE_IMPORT_DESCRIPTOR *d = (IMAGE_IMPORT_DESCRIPTOR *)(base + dir.VirtualAddress); d->Name; d++) {
        if (!ieq((const char *)(base + d->Name), dll) || !d->OriginalFirstThunk) continue;
        IMAGE_THUNK_DATA *names = (IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        IMAGE_THUNK_DATA *slots = (IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData; names++, slots++) {
            if (IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal)) continue;
            IMAGE_IMPORT_BY_NAME *ibn = (IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData);
            if (lstrcmpA((const char *)ibn->Name, name)) continue;
            DWORD old;
            void *was = (void *)slots->u1.Function;
            VirtualProtect(&slots->u1.Function, sizeof(void *), PAGE_READWRITE, &old);
            slots->u1.Function = (ULONG_PTR)mine;
            VirtualProtect(&slots->u1.Function, sizeof(void *), old, &old);
            return was;
        }
    }
    return NULL;
}

// Restarts

typedef BOOL(WINAPI *create_fn)(LPCWSTR, LPWSTR, LPSECURITY_ATTRIBUTES, LPSECURITY_ATTRIBUTES, BOOL, DWORD,
    LPVOID, LPCWSTR, LPSTARTUPINFOW, LPPROCESS_INFORMATION);
static create_fn real_create;
static wchar_t self_path[MAX_PATH];

static int is_discord(LPCWSTR app, LPCWSTR cmd) {
    wchar_t exe[MAX_PATH];
    int n = 0;
    if (app && *app) lstrcpynW(exe, app, MAX_PATH), n = lstrlenW(exe);
    else if (cmd) {   // the first word of the command line, quoted or not
        const wchar_t *c = cmd;
        wchar_t end = L' ';
        if (*c == L'"') {
            end = L'"';
            c++;
        }
        while (*c && *c != end && n < MAX_PATH - 1) exe[n++] = *c++;
        exe[n] = 0;
    }
    if (n < 11) return 0;
    const wchar_t *base = exe + n - 11;   // "Discord.exe"
    return (base == exe || base[-1] == L'\\' || base[-1] == L'/') && lstrcmpiW(base, L"Discord.exe") == 0;
}

static int load_into(HANDLE proc) {
    SIZE_T size = (lstrlenW(self_path) + 1) * sizeof(wchar_t);
    void *remote = VirtualAllocEx(proc, NULL, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote || !WriteProcessMemory(proc, remote, self_path, size, NULL)) return 0;
    LPTHREAD_START_ROUTINE load =
        (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE t = CreateRemoteThread(proc, NULL, 0, load, remote, 0, NULL);
    if (!t) return 0;
    WaitForSingleObject(t, 30000);
    DWORD loaded = 0;
    GetExitCodeThread(t, &loaded);
    CloseHandle(t);
    VirtualFreeEx(proc, remote, 0, MEM_RELEASE);
    return loaded != 0;
}

static BOOL WINAPI my_create(LPCWSTR app, LPWSTR cmd, LPSECURITY_ATTRIBUTES pa, LPSECURITY_ATTRIBUTES ta,
    BOOL inherit, DWORD flags, LPVOID env, LPCWSTR dir, LPSTARTUPINFOW si,
    LPPROCESS_INFORMATION pi) {
    if (!self_path[0] || !is_discord(app, cmd))
        return real_create(app, cmd, pa, ta, inherit, flags, env, dir, si, pi);
    BOOL ok = real_create(app, cmd, pa, ta, inherit, flags | CREATE_SUSPENDED, env, dir, si, pi);
    if (!ok) return ok;
    int loaded = load_into(pi->hProcess);
    say("[oncord] restart: %s into the new Discord.exe\n", loaded ? "loaded oncord" : "couldn't load oncord", 0);
    if (!(flags & CREATE_SUSPENDED)) ResumeThread(pi->hThread);
    return ok;
}

void oncord_native_init(void);

typedef HANDLE(WINAPI *createfile_fn)(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
static createfile_fn real_createfile;
static wchar_t test_lockfile[MAX_PATH];
static wchar_t test_profile[32];

static int has_words(LPCWSTR s, LPCWSTR part) {
    int n = lstrlenW(s), m = lstrlenW(part);
    for (int i = 0; i + m <= n; i++)
        if (CompareStringOrdinal(s + i, m, part, m, TRUE) == CSTR_EQUAL) return 1;
    return 0;
}

static HANDLE WINAPI my_createfile(LPCWSTR name, DWORD access, DWORD share, LPSECURITY_ATTRIBUTES sa,
    DWORD disp, DWORD flags, HANDLE tmpl) {
    int n = name ? lstrlenW(name) : 0;
    if (n >= 17 && lstrcmpiW(name + n - 17, L"\\discord\\lockfile") == 0) name = test_lockfile;
    else if (n && test_profile[0] && has_words(name, L"\\AppData\\Roaming\\discord\\")) {
        SetLastError(ERROR_PATH_NOT_FOUND);
        return INVALID_HANDLE_VALUE;
    }
    return real_createfile(name, access, share, sa, disp, flags, tmpl);
}

typedef BOOL(WINAPI *credread_fn)(LPCWSTR, DWORD, DWORD, PCREDENTIALW *);
typedef BOOL(WINAPI *credwrite_fn)(PCREDENTIALW, DWORD);
typedef BOOL(WINAPI *creddelete_fn)(LPCWSTR, DWORD, DWORD);
static credread_fn real_credread;
static credwrite_fn real_credwrite;
static creddelete_fn real_creddelete;

static int test_target(wchar_t out[512], LPCWSTR target) {
    if (!target || lstrlenW(target) + lstrlenW(test_profile) + 14 > 512) {
        SetLastError(ERROR_INVALID_PARAMETER);
        return 0;
    }
    lstrcpyW(out, L"oncord-test:");
    lstrcatW(out, test_profile);
    lstrcatW(out, L":");
    lstrcatW(out, target);
    return 1;
}

static BOOL WINAPI my_credread(LPCWSTR target, DWORD type, DWORD flags, PCREDENTIALW *out) {
    wchar_t t[512];
    return test_target(t, target) && real_credread(t, type, flags, out);
}

static BOOL WINAPI my_credwrite(PCREDENTIALW cred, DWORD flags) {
    wchar_t t[512];
    if (!cred || !test_target(t, cred->TargetName)) return FALSE;
    CREDENTIALW c = *cred;
    c.TargetName = t;
    return real_credwrite(&c, flags);
}

static BOOL WINAPI my_creddelete(LPCWSTR target, DWORD type, DWORD flags) {
    wchar_t t[512];
    return test_target(t, target) && real_creddelete(t, type, flags);
}

typedef HRESULT(WINAPI *knownfolder_fn)(const GUID *, DWORD, HANDLE, PWSTR *);
typedef void *(WINAPI *taskalloc_fn)(SIZE_T);
static knownfolder_fn real_knownfolder;
static taskalloc_fn task_alloc;
static wchar_t test_roaming[MAX_PATH];

static HRESULT WINAPI my_knownfolder(const GUID *id, DWORD flags, HANDLE token, PWSTR *out) {
    static const GUID ROAMING = {0x3eb685db, 0x65f9, 0x4cf6, {0xa0, 0x3a, 0xe3, 0xef, 0x65, 0x72, 0x9f, 0x3d}};
    const BYTE *a = (const BYTE *)id, *b = (const BYTE *)&ROAMING;
    for (size_t i = 0; i < sizeof ROAMING; i++)
        if (a[i] != b[i]) return real_knownfolder(id, flags, token, out);
    *out = task_alloc((lstrlenW(test_roaming) + 1) * sizeof(wchar_t));
    if (!*out) return E_OUTOFMEMORY;
    lstrcpyW(*out, test_roaming);
    return S_OK;
}

static void own_logins(HMODULE exe) {
    HMODULE ole = LoadLibraryA("ole32.dll");
    task_alloc = ole ? (taskalloc_fn)(void *)GetProcAddress(ole, "CoTaskMemAlloc") : NULL;
    DWORD n = GetEnvironmentVariableW(L"ONCORD_TEST_ROAMING", test_roaming, MAX_PATH);
    if (task_alloc && n && n < MAX_PATH)
        real_knownfolder = patch(exe, "shell32.dll", "SHGetKnownFolderPath", (void *)my_knownfolder);
    real_credread = patch(exe, "advapi32.dll", "CredReadW", (void *)my_credread);
    real_credwrite = patch(exe, "advapi32.dll", "CredWriteW", (void *)my_credwrite);
    real_creddelete = patch(exe, "advapi32.dll", "CredDeleteW", (void *)my_creddelete);
    if (real_credread && real_credwrite && real_creddelete && real_createfile && real_knownfolder) {
        say("[oncord] test: its own logins and folder\n", NULL, 0);
        return;
    }
    say("[oncord] test: couldn't keep the logins apart, closing\n", NULL, 0);
    TerminateProcess(GetCurrentProcess(), 1);   // never with someone's real login
}

#define HIDDEN_X (-4000)
#define HIDDEN_Y 100
typedef HWND(WINAPI *createwindow_fn)(DWORD, LPCWSTR, LPCWSTR, DWORD, int, int, int, int, HWND, HMENU, HINSTANCE, LPVOID);
typedef BOOL(WINAPI *setwindowpos_fn)(HWND, HWND, int, int, int, int, UINT);
typedef BOOL(WINAPI *showwindow_fn)(HWND, int);
typedef BOOL(WINAPI *placement_fn)(HWND, const WINDOWPLACEMENT *);
static createwindow_fn real_createwindow;
static setwindowpos_fn real_setwindowpos;
static showwindow_fn real_showwindow, real_showwindowasync;
static placement_fn real_setplacement;

static int top_level(HWND h) {
    return h && !(GetWindowLongW(h, GWL_STYLE) & WS_CHILD);
}

static int quiet_show(int cmd) {
    switch (cmd) {
        case SW_SHOWMINIMIZED:
        case SW_MINIMIZE:
        case SW_SHOWMINNOACTIVE:
        case SW_FORCEMINIMIZE: return SW_SHOWMINNOACTIVE;
        case SW_HIDE: return SW_HIDE;
        default: return SW_SHOWNOACTIVATE;   // never maximized: that would put it on screen
    }
}

static HWND WINAPI my_createwindow(DWORD ex, LPCWSTR cls, LPCWSTR name, DWORD style, int x, int y, int w, int h,
    HWND parent, HMENU menu, HINSTANCE inst, LPVOID param) {
    if (!(style & WS_CHILD)) {
        x = HIDDEN_X;
        y = HIDDEN_Y;
        style &= ~WS_MAXIMIZE;
        ex = (ex | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW;
    }
    return real_createwindow(ex, cls, name, style, x, y, w, h, parent, menu, inst, param);
}

static BOOL WINAPI my_setwindowpos(HWND h, HWND after, int x, int y, int w, int ht, UINT flags) {
    if (top_level(h)) {
        if (!(flags & SWP_NOMOVE)) {
            x = HIDDEN_X;
            y = HIDDEN_Y;
        }
        flags |= SWP_NOACTIVATE;
        if (!(flags & SWP_NOZORDER) && (after == HWND_TOP || after == HWND_TOPMOST)) flags |= SWP_NOZORDER;
    }
    return real_setwindowpos(h, after, x, y, w, ht, flags);
}

static BOOL WINAPI my_showwindow(HWND h, int cmd) {
    return real_showwindow(h, top_level(h) ? quiet_show(cmd) : cmd);
}

static BOOL WINAPI my_showwindowasync(HWND h, int cmd) {
    return real_showwindowasync(h, top_level(h) ? quiet_show(cmd) : cmd);
}

static BOOL WINAPI my_setplacement(HWND h, const WINDOWPLACEMENT *wp) {
    if (!wp || !top_level(h)) return real_setplacement(h, wp);
    WINDOWPLACEMENT p = *wp;
    LONG w = p.rcNormalPosition.right - p.rcNormalPosition.left, ht = p.rcNormalPosition.bottom - p.rcNormalPosition.top;
    p.rcNormalPosition.left = HIDDEN_X;
    p.rcNormalPosition.top = HIDDEN_Y;
    p.rcNormalPosition.right = HIDDEN_X + w;
    p.rcNormalPosition.bottom = HIDDEN_Y + ht;
    p.showCmd = quiet_show(p.showCmd);
    return real_setplacement(h, &p);
}

static BOOL WINAPI my_nofront(HWND h) {
    (void)h;
    return TRUE;
}
static HWND WINAPI my_noactive(HWND h) {
    (void)h;
    return GetActiveWindow();
}
static BOOL WINAPI my_noflash(PFLASHWINFO f) {
    (void)f;
    return FALSE;
}

static void hide_test_windows(HMODULE exe) {
    real_createwindow = patch(exe, "user32.dll", "CreateWindowExW", (void *)my_createwindow);
    real_setwindowpos = patch(exe, "user32.dll", "SetWindowPos", (void *)my_setwindowpos);
    real_showwindow = patch(exe, "user32.dll", "ShowWindow", (void *)my_showwindow);
    real_showwindowasync = patch(exe, "user32.dll", "ShowWindowAsync", (void *)my_showwindowasync);
    real_setplacement = patch(exe, "user32.dll", "SetWindowPlacement", (void *)my_setplacement);
    patch(exe, "user32.dll", "SetForegroundWindow", (void *)my_nofront);
    patch(exe, "user32.dll", "SetActiveWindow", (void *)my_noactive);
    patch(exe, "user32.dll", "FlashWindowEx", (void *)my_noflash);
    say("[oncord] test: windows hidden (%s%d of 3)\n", "", !!real_createwindow + !!real_setwindowpos + !!real_showwindow);
}

static void install(void) {
    char v[32];
    debug = GetEnvironmentVariableA("ONCORD_DEBUG", v, sizeof v) > 0;
    if (!GetEnvironmentVariableA("ONCORD_LOG", log_path, sizeof log_path)) log_path[0] = 0;
    if (GetEnvironmentVariableA("ONCORD_PORT", v, sizeof v)) {
        int p = 0;
        for (char *c = v; *c >= '0' && *c <= '9'; c++) p = p * 10 + (*c - '0');
        if (p > 0 && p < 65536) proxy_port = (unsigned short)p;
    }
    load_ca();
    HMODULE exe = GetModuleHandleA(NULL);
    real_getaddrinfo = patch(exe, "ws2_32.dll", "getaddrinfo", (void *)my_getaddrinfo);
    real_connect = patch(exe, "ws2_32.dll", "connect", (void *)my_connect);
    real_chain = patch(exe, "crypt32.dll", "CertGetCertificateChain", (void *)my_chain);
    real_policy = patch(exe, "crypt32.dll", "CertVerifyCertificateChainPolicy", (void *)my_policy);
    real_create = patch(exe, "kernel32.dll", "CreateProcessW", (void *)my_create);
    if (GetEnvironmentVariableW(L"ONCORD_TEST_LOCKFILE", test_lockfile, MAX_PATH))
        real_createfile = patch(exe, "kernel32.dll", "CreateFileW", (void *)my_createfile);
    if (GetEnvironmentVariableW(L"ONCORD_TEST_PROFILE", test_profile, 32)) own_logins(exe);
    if (GetEnvironmentVariableW(L"ONCORD_TEST_HIDDEN", NULL, 0))
        hide_test_windows(exe);
    say("[oncord] hooks: %s%d of 4\n", "", !!real_getaddrinfo + !!real_connect + !!real_chain + !!real_policy);
#if !defined(__x86_64__)
    say("[oncord] native: not an x86-64 Phoenix, Settings page and native plugins off\n", NULL, 0);
#endif
    if (!real_create) real_create = (create_fn)(void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "CreateProcessW");
    HMODULE ws = GetModuleHandleA("ws2_32.dll"), cr = GetModuleHandleA("crypt32.dll");
    if (!ws) ws = LoadLibraryA("ws2_32.dll");
    if (!cr) cr = LoadLibraryA("crypt32.dll");
    if (!real_getaddrinfo) real_getaddrinfo = (getaddrinfo_fn)(void *)GetProcAddress(ws, "getaddrinfo");
    if (!real_connect) real_connect = (connect_fn)(void *)GetProcAddress(ws, "connect");
    if (!real_chain) real_chain = (chain_fn)(void *)GetProcAddress(cr, "CertGetCertificateChain");
    if (!real_policy) real_policy = (policy_fn)(void *)GetProcAddress(cr, "CertVerifyCertificateChainPolicy");
}

BOOL WINAPI DllMain(HINSTANCE self, DWORD why, LPVOID reserved) {
    (void)reserved;
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(self);
        GetModuleFileNameW(self, self_path, MAX_PATH);
        install();
        oncord_native_init();
    }
    return TRUE;
}
