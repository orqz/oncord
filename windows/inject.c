// SPDX-License-Identifier: GPL-3.0-or-later
// oncord-inject.exe <path\to\oncord.dll> <path\to\Discord.exe> [Phoenix's arguments...]
// Starts Phoenix suspended, loads oncord.dll into it with a LoadLibraryW thread, then lets it run,
// so the hooks are in before its first connection.

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>

static void fail(const wchar_t *what) {
    wchar_t msg[512];
    wsprintfW(msg, L"oncord: %s (error %lu)\n\nDiscord opens without oncord for now.", what, GetLastError());
    MessageBoxW(NULL, msg, L"oncord", MB_ICONERROR);
    ExitProcess(1);   // oncord.exe waits for this
}

#define CMD_MAX 32768   // the longest command line Windows takes, with its NUL

// Puts c at the end of the command line. Phoenix never starts with half a one.
static void put(wchar_t *cmd, int *len, wchar_t c) {
    if (*len >= CMD_MAX - 1) {
        SetLastError(ERROR_FILENAME_EXCED_RANGE);
        fail(L"the command line is too long");
    }
    cmd[(*len)++] = c;
    cmd[*len] = 0;
}

// Quotes one argument the way CommandLineToArgvW reads it back.
static void append_arg(wchar_t *cmd, int *len, const wchar_t *arg) {
    if (*len) put(cmd, len, L' ');
    put(cmd, len, L'"');
    for (const wchar_t *a = arg;; a++) {
        int slashes = 0;
        while (*a == L'\\') {
            a++;
            slashes++;
        }
        // doubled before a quote (ours at the end, or its own, which gets one more)
        for (int i = *a && *a != L'"' ? slashes : slashes * 2; i > 0; i--) put(cmd, len, L'\\');
        if (!*a) break;
        if (*a == L'"') put(cmd, len, L'\\');
        put(cmd, len, *a);
    }
    put(cmd, len, L'"');
}

void start(void) {
    int argc;
    wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc < 3) {
        MessageBoxW(NULL, L"usage: oncord-inject.exe oncord.dll Discord.exe [arguments]", L"oncord", MB_ICONERROR);
        ExitProcess(2);
    }
    static wchar_t cmd[CMD_MAX], dir[MAX_PATH];
    int len = 0;
    for (int i = 2; i < argc; i++) append_arg(cmd, &len, argv[i]);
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
    // valid in the child too: Windows maps kernel32 at one base per boot, shared by all processes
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
