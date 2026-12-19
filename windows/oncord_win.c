#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <wincrypt.h>

#define FAKE_IP 0x01004d7fu   // 127.77.0.1, network byte order

typedef int (WINAPI *getaddrinfo_fn)(const char *, const char *, const struct addrinfo *, struct addrinfo **);
typedef int (WINAPI *connect_fn)(SOCKET, const struct sockaddr *, int);
typedef BOOL (WINAPI *chain_fn)(HCERTCHAINENGINE, PCCERT_CONTEXT, LPFILETIME, HCERTSTORE,
                                PCERT_CHAIN_PARA, DWORD, LPVOID, PCCERT_CHAIN_CONTEXT *);
typedef BOOL (WINAPI *policy_fn)(LPCSTR, PCCERT_CHAIN_CONTEXT, PCERT_CHAIN_POLICY_PARA,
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
        if (f != INVALID_HANDLE_VALUE) { WriteFile(f, line, lstrlenA(line), &w, NULL); CloseHandle(f); }
        return;
    }
    HANDLE err = GetStdHandle(STD_ERROR_HANDLE);
    if (err && err != INVALID_HANDLE_VALUE) WriteFile(err, line, lstrlenA(line), &w, NULL);
}

static int ieq(const char *a, const char *b) { return lstrcmpiA(a, b) == 0; }

static int same(const BYTE *a, const BYTE *b, DWORD n) {
    while (n--) if (*a++ != *b++) return 0;
    return 1;
}

static int is_hooked_host(const char *h) {
    if (!h) return 0;
    static const char *const exact[] = {"discord.com", "ptb.discord.com", "canary.discord.com",
                                        "gateway.discord.gg", "cdn.discordapp.com", NULL};
    for (int i = 0; exact[i]; i++)
        if (ieq(h, exact[i])) return 1;
    int n = lstrlenA(h), sl = 11;
    return n > sl && CompareStringA(LOCALE_INVARIANT, NORM_IGNORECASE, h, 7, "gateway", 7) == CSTR_EQUAL
           && ieq(h + n - sl, ".discord.gg");
}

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
    if (addr && addr->sa_family == AF_INET && len >= (int)sizeof(struct sockaddr_in)
        && ((const struct sockaddr_in *)addr)->sin_addr.s_addr == FAKE_IP) {
        struct sockaddr_in to = *(const struct sockaddr_in *)addr;
        to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        to.sin_port = htons(proxy_port);
        say("[oncord] connect -> proxy :%s%d\n", "", proxy_port);
        return real_connect(s, (const struct sockaddr *)&to, sizeof to);
    }
    return real_connect(s, addr, len);
}


static int ours(PCCERT_CONTEXT c) {
    if (!ca || !c) return 0;
    if (c->cbCertEncoded == ca->cbCertEncoded
        && same(c->pbCertEncoded, ca->pbCertEncoded, c->cbCertEncoded)) return 1;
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

#define OURS_OK (CERT_TRUST_IS_UNTRUSTED_ROOT | CERT_TRUST_IS_PARTIAL_CHAIN \
                 | CERT_TRUST_REVOCATION_STATUS_UNKNOWN | CERT_TRUST_IS_OFFLINE_REVOCATION)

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
    if (ok && status && status->dwError && chain_is_ours(chain)
        && (status->dwError == (DWORD)CERT_E_UNTRUSTEDROOT || status->dwError == (DWORD)CERT_E_CHAINING
            || status->dwError == (DWORD)CRYPT_E_NO_REVOCATION_CHECK
            || status->dwError == (DWORD)CRYPT_E_REVOCATION_OFFLINE)) {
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
    if (f == INVALID_HANDLE_VALUE) { say("[oncord] can't open CA %s\n", path, 0); return; }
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

void oncord_native_init(void);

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
    say("[oncord] hooks: %s%d of 4\n", "", !!real_getaddrinfo + !!real_connect + !!real_chain + !!real_policy);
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
        install();
        oncord_native_init();
    }
    return TRUE;
}
