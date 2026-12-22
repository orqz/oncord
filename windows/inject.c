// SPDX-License-Identifier: GPL-3.0-or-later

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>

static void fail(const wchar_t *what) {
    wchar_t msg[512];
    wsprintfW(msg, L"oncord: %s (error %lu)", what, GetLastError());
    MessageBoxW(NULL, msg, L"oncord", MB_ICONERROR);
    ExitProcess(1);
}

// Quotes one argument the way CommandLineToArgvW reads it back.
static void append_arg(wchar_t *cmd, const wchar_t *arg) {
    wchar_t *p = cmd + lstrlenW(cmd);
    if (p != cmd) *p++ = L' ';
    *p++ = L'"';
    for (const wchar_t *a = arg;; a++) {
        int slashes = 0;
        while (*a == L'\\') {
            a++;
            slashes++;
        }
        if (!*a) {
            for (int i = 0; i < slashes * 2; i++) *p++ = L'\\';
            break;
        }
        if (*a == L'"') {
            for (int i = 0; i < slashes * 2 + 1; i++) *p++ = L'\\';
        } else
            for (int i = 0; i < slashes; i++) *p++ = L'\\';
        *p++ = *a;
    }
    *p++ = L'"';
    *p = 0;
}

void start(void) {
    int argc;
    wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc < 3) {
        MessageBoxW(NULL, L"usage: oncord-inject.exe oncord.dll Discord.exe [arguments]", L"oncord", MB_ICONERROR);
        ExitProcess(2);
    }
    static wchar_t cmd[32768], dir[MAX_PATH];
    for (int i = 2; i < argc; i++) append_arg(cmd, argv[i]);
    lstrcpynW(dir, argv[2], MAX_PATH);   // Phoenix runs in its own folder
    for (wchar_t *s = dir + lstrlenW(dir); s > dir; s--)
        if (*s == L'\\' || *s == L'/') {
            *s = 0;
            break;
        }

    STARTUPINFOW si = {0};
    si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(argv[2], cmd, NULL, NULL, FALSE, CREATE_SUSPENDED, NULL, dir, &si, &pi))
        fail(L"couldn't start Discord Phoenix");

    SIZE_T size = (lstrlenW(argv[1]) + 1) * sizeof(wchar_t);
    void *remote = VirtualAllocEx(pi.hProcess, NULL, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote || !WriteProcessMemory(pi.hProcess, remote, argv[1], size, NULL)) {
        TerminateProcess(pi.hProcess, 1);
        fail(L"couldn't reach into Phoenix");
    }
    LPTHREAD_START_ROUTINE load =
        (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE t = CreateRemoteThread(pi.hProcess, NULL, 0, load, remote, 0, NULL);
    if (!t) {
        TerminateProcess(pi.hProcess, 1);
        fail(L"couldn't load oncord.dll into Phoenix");
    }
    WaitForSingleObject(t, 30000);
    DWORD loaded = 0;
    GetExitCodeThread(t, &loaded);   // the low half of oncord.dll's address, 0 if it failed
    CloseHandle(t);
    VirtualFreeEx(pi.hProcess, remote, 0, MEM_RELEASE);
    if (!loaded) {
        TerminateProcess(pi.hProcess, 1);
        SetLastError(0);
        fail(L"Phoenix couldn't load oncord.dll");
    }
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    ExitProcess(0);
}
