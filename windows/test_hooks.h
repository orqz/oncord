// SPDX-License-Identifier: GPL-3.0-or-later
// A second Phoenix for tests, beside the one you use. Only in oncord-test.dll (make TEST_HOOKS=1),
// never in a release.

#include <wincred.h>

// ONCORD_TEST_LOCKFILE=path: Phoenix takes the Electron client's single-instance lockfile
// (%APPDATA%\\discord\\lockfile), and a copy that can't quits. This points it elsewhere.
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

// ONCORD_TEST_PROFILE=name: Phoenix's logins are in Windows' Credential Manager, shared by every
// copy. This puts the name in front, and keeps it from the Electron client's files, whose login it
// would take over.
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

// ONCORD_TEST_ROAMING=folder: its %APPDATA%, where Phoenix trades settings and logins with the
// Electron client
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

// ONCORD_TEST_HIDDEN=1: its windows stay off-screen, out of the taskbar and without focus. Tools
// still capture and click them by handle.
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

static void install_test_hooks(HMODULE exe) {
    DWORD n = GetEnvironmentVariableW(L"ONCORD_TEST_LOCKFILE", test_lockfile, MAX_PATH);
    if (n && n < MAX_PATH) real_createfile = patch(exe, "kernel32.dll", "CreateFileW", (void *)my_createfile);
    n = GetEnvironmentVariableW(L"ONCORD_TEST_PROFILE", test_profile, 32);
    if (n >= 32) lstrcpyW(test_profile, L"too-long");   // never the real logins
    if (n) own_logins(exe);
    if (GetEnvironmentVariableW(L"ONCORD_TEST_HIDDEN", NULL, 0)) hide_test_windows(exe);
}
