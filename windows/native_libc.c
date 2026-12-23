// SPDX-License-Identifier: GPL-3.0-or-later
// The C library functions of native_libc.h, on top of kernel32. Its functions are declared here, so
// no Windows header can disagree with the C declarations there.
#include "native_libc.h"

#define WINAPI __attribute__((ms_abi))
#define IMPORT __declspec(dllimport)
typedef void *HANDLE;
typedef int BOOL;
typedef unsigned long DWORD;
typedef unsigned short WCHAR;
#define INVALID_HANDLE ((HANDLE)(intptr_t)-1)

IMPORT HANDLE WINAPI GetProcessHeap(void);
IMPORT unsigned long long WINAPI GetTickCount64(void);
IMPORT void *WINAPI HeapAlloc(HANDLE, DWORD, size_t);
IMPORT DWORD WINAPI FlsAlloc(void(WINAPI *)(void *));
IMPORT BOOL WINAPI FlsFree(DWORD);
IMPORT void *WINAPI FlsGetValue(DWORD);
IMPORT BOOL WINAPI FlsSetValue(DWORD, void *);
IMPORT void *WINAPI HeapReAlloc(HANDLE, DWORD, void *, size_t);
IMPORT BOOL WINAPI HeapFree(HANDLE, DWORD, void *);
IMPORT DWORD WINAPI GetEnvironmentVariableW(const WCHAR *, WCHAR *, DWORD);
IMPORT int WINAPI MultiByteToWideChar(unsigned, DWORD, const char *, int, WCHAR *, int);
IMPORT int WINAPI WideCharToMultiByte(unsigned, DWORD, const WCHAR *, int, char *, int, const char *, BOOL *);
IMPORT HANDLE WINAPI CreateFileW(const WCHAR *, DWORD, DWORD, void *, DWORD, DWORD, HANDLE);
IMPORT BOOL WINAPI ReadFile(HANDLE, void *, DWORD, DWORD *, void *);
IMPORT BOOL WINAPI WriteFile(HANDLE, const void *, DWORD, DWORD *, void *);
IMPORT BOOL WINAPI CloseHandle(HANDLE);
IMPORT BOOL WINAPI GetFileSizeEx(HANDLE, long long *);
IMPORT BOOL WINAPI GetFileAttributesExW(const WCHAR *, int, void *);
IMPORT BOOL WINAPI MoveFileExW(const WCHAR *, const WCHAR *, DWORD);
IMPORT BOOL WINAPI DeleteFileW(const WCHAR *);
IMPORT void WINAPI Sleep(DWORD);
IMPORT void WINAPI OutputDebugStringA(const char *);
IMPORT DWORD WINAPI GetCurrentProcessId(void);
IMPORT void *WINAPI VirtualAlloc(void *, size_t, DWORD, DWORD);
IMPORT BOOL WINAPI VirtualProtect(void *, size_t, DWORD, DWORD *);

#define CP_UTF8 65001
#define GENERIC_READ 0x80000000ul
#define GENERIC_WRITE 0x40000000ul
#define FILE_APPEND_DATA 4
#define SHARE_ALL 7   // read, write, delete: the proxy renames these files while we have them open
#define CREATE_ALWAYS 2
#define OPEN_EXISTING 3
#define OPEN_ALWAYS 4
#define MOVEFILE_REPLACE_EXISTING 1

// Memory and strings

void *memcpy(void *d, const void *s, size_t n) {
    unsigned char *a = d;
    const unsigned char *b = s;
    while (n--) *a++ = *b++;
    return d;
}

void *memmove(void *d, const void *s, size_t n) {
    unsigned char *a = d;
    const unsigned char *b = s;
    if (a < b)
        while (n--) *a++ = *b++;
    else
        while (n--) a[n] = b[n];
    return d;
}

void *memset(void *d, int c, size_t n) {
    unsigned char *a = d;
    while (n--) *a++ = (unsigned char)c;
    return d;
}

int memcmp(const void *a, const void *b, size_t n) {
    const unsigned char *x = a, *y = b;
    for (; n; n--, x++, y++)
        if (*x != *y) return *x - *y;
    return 0;
}

size_t strlen(const char *s) {
    const char *p = s;
    while (*p) p++;
    return (size_t)(p - s);
}

int strcmp(const char *a, const char *b) {
    while (*a && *a == *b) a++, b++;
    return (unsigned char)*a - (unsigned char)*b;
}

int strncmp(const char *a, const char *b, size_t n) {
    for (; n; n--, a++, b++)
        if (*a != *b || !*a) return (unsigned char)*a - (unsigned char)*b;
    return 0;
}

char *strchr(const char *s, int c) {
    for (;; s++) {
        if (*s == (char)c) return (char *)s;
        if (!*s) return NULL;
    }
}

char *strrchr(const char *s, int c) {
    const char *r = NULL;
    for (;; s++) {
        if (*s == (char)c) r = s;
        if (!*s) return (char *)r;
    }
}

size_t strcspn(const char *s, const char *reject) {
    size_t n = 0;
    while (s[n] && !strchr(reject, s[n])) n++;
    return n;
}

char *strdup(const char *s) {
    size_t n = strlen(s) + 1;
    char *d = malloc(n);
    return d ? memcpy(d, s, n) : NULL;
}

unsigned long long strtoull(const char *s, char **end, int base) {
    while (*s == ' ' || *s == '\t') s++;
    if ((base == 0 || base == 16) && s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) {
        s += 2;
        base = 16;
    }
    if (!base) base = 10;
    unsigned long long v = 0;
    for (;; s++) {
        int d = *s >= '0' && *s <= '9' ? *s - '0' : *s >= 'a' && *s <= 'z' ? *s - 'a' + 10
            : *s >= 'A' && *s <= 'Z'                                       ? *s - 'A' + 10
                                                                           : 99;
        if (d >= base) break;
        v = v * (unsigned)base + (unsigned)d;
    }
    if (end) *end = (char *)s;
    return v;
}

int atoi(const char *s) {
    while (*s == ' ') s++;
    int neg = *s == '-';
    if (*s == '-' || *s == '+') s++;
    return neg ? -(int)strtoull(s, NULL, 10) : (int)strtoull(s, NULL, 10);
}

void *malloc(size_t n) { return HeapAlloc(GetProcessHeap(), 0, n ? n : 1); }
void *calloc(size_t n, size_t size) { return HeapAlloc(GetProcessHeap(), 8 /* zeroed */, n * size ? n * size : 1); }
void free(void *p) {
    if (p) HeapFree(GetProcessHeap(), 0, p);
}
void *realloc(void *p, size_t n) {
    if (!p) return malloc(n);
    return HeapReAlloc(GetProcessHeap(), 0, p, n ? n : 1);
}

static void WINAPI thread_var_free(void *p) { free(p); }

void *oncord_thread_var(unsigned long *slot, size_t n, void *shared) {
    DWORD have = __atomic_load_n(slot, __ATOMIC_ACQUIRE);   // the slot + 1
    if (!have) {
        DWORD got = FlsAlloc(thread_var_free) + 1;          // none left is -1, so 0 here
        if (!got) return shared;
        if (__atomic_compare_exchange_n(slot, &have, got, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) have = got;
        else FlsFree(got - 1);                              // another thread was first
    }
    void *p = FlsGetValue(have - 1);
    if (!p && (p = calloc(1, n)) && !FlsSetValue(have - 1, p)) {
        free(p);
        p = NULL;
    }
    return p ? p : shared;
}

static WCHAR *wide(const char *s) {   // UTF-8 -> UTF-16, malloc'd
    int n = MultiByteToWideChar(CP_UTF8, 0, s, -1, NULL, 0);
    WCHAR *w = n > 0 ? malloc((size_t)n * sizeof *w) : NULL;
    if (w) MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n);
    return w;
}

char *getenv(const char *name) {   // a new copy each call: oncord asks rarely
    WCHAR *w = wide(name), buf[2048];
    DWORD n = w ? GetEnvironmentVariableW(w, buf, sizeof buf / sizeof *buf) : 0;
    free(w);
    if (!n || n >= sizeof buf / sizeof *buf) return NULL;
    int len = WideCharToMultiByte(CP_UTF8, 0, buf, -1, NULL, 0, NULL, NULL);
    char *s = len > 0 ? malloc((size_t)len) : NULL;
    if (s) WideCharToMultiByte(CP_UTF8, 0, buf, -1, s, len, NULL, NULL);
    return s;
}

int getpid(void) { return (int)GetCurrentProcessId(); }

// printf

struct sink {
    char *out;
    size_t n, len;
};

static void put(struct sink *k, char c) {
    if (k->len + 1 < k->n) k->out[k->len] = c;
    k->len++;
}

static void put_num(struct sink *k, unsigned long long v, int neg, int base, int alt, int width, char pad, int left) {
    char tmp[32];
    int n = 0;
    do {
        tmp[n++] = "0123456789abcdef"[v % (unsigned)base];
        v /= (unsigned)base;
    } while (v);
    int len = n + neg + (alt && base == 16 ? 2 : 0);
    if (!left && pad == ' ')
        for (; width > len; width--) put(k, ' ');
    if (neg) put(k, '-');
    if (alt && base == 16) {
        put(k, '0');
        put(k, 'x');
    }
    if (!left && pad == '0')
        for (; width > len; width--) put(k, '0');
    while (n) put(k, tmp[--n]);
    if (left)
        for (; width > len; width--) put(k, ' ');
}

int vsnprintf(char *out, size_t n, const char *fmt, va_list ap) {
    struct sink k = {out, n, 0};
    for (; *fmt; fmt++) {
        if (*fmt != '%') {
            put(&k, *fmt);
            continue;
        }
        fmt++;
        int alt = 0, left = 0, width = 0, prec = -1, lng = 0;
        char pad = ' ';
        for (;; fmt++) {
            if (*fmt == '#') alt = 1;
            else if (*fmt == '-') left = 1;
            else if (*fmt == '0') pad = '0';
            else break;
        }
        if (*fmt == '*') {
            width = va_arg(ap, int);
            fmt++;
        } else
            while (*fmt >= '0' && *fmt <= '9') width = width * 10 + *fmt++ - '0';
        if (*fmt == '.') {
            fmt++;
            prec = 0;
            if (*fmt == '*') {
                prec = va_arg(ap, int);
                fmt++;
            } else
                while (*fmt >= '0' && *fmt <= '9') prec = prec * 10 + *fmt++ - '0';
        }
        for (;; fmt++) {
            if (*fmt == 'l' || *fmt == 'z' || *fmt == 'j' || *fmt == 't') lng = 1;
            else if (*fmt != 'h') break;
        }
        switch (*fmt) {
            case 'd':
            case 'i': {
                long long v = lng ? va_arg(ap, long long) : va_arg(ap, int);
                put_num(&k, v < 0 ? 0ull - (unsigned long long)v : (unsigned long long)v, v < 0, 10, 0, width, pad, left);
                break;
            }
            case 'u':
            case 'x':
            case 'X': {
                unsigned long long v = lng ? va_arg(ap, unsigned long long) : va_arg(ap, unsigned);
                put_num(&k, v, 0, *fmt == 'u' ? 10 : 16, alt && v, width, pad, left);
                break;
            }
            case 'p': put_num(&k, (uintptr_t)va_arg(ap, void *), 0, 16, 1, width, pad, left); break;
            case 'c': put(&k, (char)va_arg(ap, int)); break;
            case 's': {
                const char *s = va_arg(ap, const char *);
                if (!s) s = "(null)";
                size_t len = 0;
                while (s[len] && (prec < 0 || len < (size_t)prec)) len++;
                if (!left)
                    for (int w = width; w > (int)len; w--) put(&k, ' ');
                for (size_t i = 0; i < len; i++) put(&k, s[i]);
                if (left)
                    for (int w = width; w > (int)len; w--) put(&k, ' ');
                break;
            }
            case '%': put(&k, '%'); break;
            default:
                if (!*fmt) fmt--;
                break;
        }
    }
    if (n) out[k.len < n ? k.len : n - 1] = 0;
    return (int)k.len;
}

int snprintf(char *out, size_t n, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(out, n, fmt, ap);
    va_end(ap);
    return r;
}

int asprintf(char **out, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(NULL, 0, fmt, ap);
    va_end(ap);
    *out = n >= 0 ? malloc((size_t)n + 1) : NULL;
    if (!*out) return -1;
    va_start(ap, fmt);
    vsnprintf(*out, (size_t)n + 1, fmt, ap);
    va_end(ap);
    return n;
}

// Files

// A file read whole when opened ("r"), or a handle we write to ("w", "a"). stderr is the log
// (ONCORD_LOG), opened for each line.
struct oncord_file {
    HANDLE h;
    char *data;
    size_t len, pos;
    int log;
    int bad;   // a write failed
};
static struct oncord_file log_file = {.log = 1};
FILE *stderr = &log_file;

static HANDLE open_w(const char *path, DWORD access, DWORD how) {
    WCHAR *w = wide(path);
    HANDLE h = w ? CreateFileW(w, access, SHARE_ALL, NULL, how, 0x80 /* normal */, NULL) : INVALID_HANDLE;
    free(w);
    return h;
}

FILE *fopen(const char *path, const char *mode) {
    FILE *f = calloc(1, sizeof *f);
    if (!f) return NULL;
    if (mode[0] == 'r') {
        HANDLE h = open_w(path, GENERIC_READ, OPEN_EXISTING);
        long long size = 0;
        if (h == INVALID_HANDLE || !GetFileSizeEx(h, &size) || size < 0 || size > (1 << 30) || !(f->data = malloc((size_t)size + 1))) {
            if (h != INVALID_HANDLE) CloseHandle(h);
            free(f);
            return NULL;
        }
        DWORD got = 0;
        while (f->len < (size_t)size && ReadFile(h, f->data + f->len, (DWORD)((size_t)size - f->len), &got, NULL) && got)
            f->len += got;
        CloseHandle(h);
        f->h = INVALID_HANDLE;
        return f;
    }
    f->h = open_w(path, mode[0] == 'a' ? FILE_APPEND_DATA : GENERIC_WRITE, mode[0] == 'a' ? OPEN_ALWAYS : CREATE_ALWAYS);
    if (f->h == INVALID_HANDLE) {
        free(f);
        return NULL;
    }
    return f;
}

int fclose(FILE *f) {
    if (!f || f->log) return 0;
    if (f->h != INVALID_HANDLE) CloseHandle(f->h);
    free(f->data);
    free(f);
    return 0;
}

int fgetc(FILE *f) { return f->data && f->pos < f->len ? (unsigned char)f->data[f->pos++] : EOF; }
void rewind(FILE *f) { f->pos = 0; }

char *fgets(char *s, int n, FILE *f) {
    int i = 0, c = 0;
    if (n <= 0 || !f->data || f->pos >= f->len) return NULL;
    while (i < n - 1 && (c = fgetc(f)) != EOF) {
        s[i++] = (char)c;
        if (c == '\n') break;
    }
    s[i] = 0;
    return s;
}

ssize_t getline(char **line, size_t *cap, FILE *f) {
    if (!f->data || f->pos >= f->len) return -1;
    size_t n = 0;
    while (f->pos + n < f->len && f->data[f->pos + n] != '\n') n++;
    if (f->pos + n < f->len) n++;   // the newline
    if (!*line || *cap < n + 1) {
        char *p = realloc(*line, n + 1);
        if (!p) return -1;
        *line = p;
        *cap = n + 1;
    }
    memcpy(*line, f->data + f->pos, n);
    (*line)[n] = 0;
    f->pos += n;
    return (ssize_t)n;
}

// 0 if not all of it could be written.
static int write_all(HANDLE h, const char *s, size_t n) {
    DWORD w;
    while (n && WriteFile(h, s, (DWORD)n, &w, NULL) && w) s += w, n -= w;
    return !n;
}

// To a file, not to stderr.
int fputs(const char *s, FILE *f) {
    if (!write_all(f->h, s, strlen(s))) f->bad = 1;
    return f->bad ? EOF : 0;
}

size_t fwrite(const void *p, size_t size, size_t n, FILE *f) {
    if (!write_all(f->h, p, size * n)) f->bad = 1;
    return f->bad ? 0 : n;
}

int ferror(FILE *f) { return f->bad; }

// Windows refuses while another program has `to` open. The proxy is done with it in an instant, so
// try again.
int rename(const char *from, const char *to) {
    WCHAR *a = wide(from), *b = wide(to);
    BOOL ok = 0;
    for (int i = 0; a && b && !ok && i < 20; i++) {
        if (i) Sleep(1);
        ok = MoveFileExW(a, b, MOVEFILE_REPLACE_EXISTING);
    }
    free(a);
    free(b);
    return ok ? 0 : -1;
}

int remove(const char *path) {
    WCHAR *w = wide(path);
    BOOL ok = w && DeleteFileW(w);
    free(w);
    return ok ? 0 : -1;
}

int fprintf(FILE *f, const char *fmt, ...) {
    char buf[2048];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    size_t len = n < 0 ? 0 : (size_t)n < sizeof buf ? (size_t)n
                                                    : sizeof buf - 1;
    if (!f->log) {
        if (!write_all(f->h, buf, len)) f->bad = 1;
        return n;
    }
    OutputDebugStringA(buf);
    static char *path;
    static int checked;
    if (!checked++) path = getenv("ONCORD_LOG");
    if (path) {
        HANDLE h = open_w(path, FILE_APPEND_DATA, OPEN_ALWAYS);
        if (h != INVALID_HANDLE) {
            write_all(h, buf, len);
            CloseHandle(h);
        }
    }
    return n;
}

int stat(const char *path, struct stat *st) {
    struct {
        DWORD attrs;
        DWORD times[6];
        DWORD size_high, size_low;
    } a;
    WCHAR *w = wide(path);
    BOOL ok = w && GetFileAttributesExW(w, 0, &a);
    free(w);
    if (!ok) return -1;
    // last write time (100 ns units): seconds and nanoseconds are enough to see a change
    unsigned long long t = ((unsigned long long)a.times[5] << 32) | a.times[4];
    st->st_mtim.tv_sec = (long long)(t / 10000000ull);
    st->st_mtim.tv_nsec = (long)(t % 10000000ull) * 100;
    st->st_size = (long long)(((unsigned long long)a.size_high << 32) | a.size_low);
    return 0;
}

// Code memory

static DWORD page_protection(int prot) {
    if (prot & PROT_EXEC) return prot & PROT_WRITE ? 0x40 : 0x20;   // execute read(write)
    return prot & PROT_WRITE ? 0x04 : 0x02;                        // read(write)
}

void *mmap(void *addr, size_t n, int prot, int flags, int fd, long long off) {
    (void)addr;
    (void)flags;
    (void)fd;
    (void)off;
    void *p = VirtualAlloc(NULL, n, 0x3000 /* commit, reserve */, page_protection(prot));
    return p ? p : MAP_FAILED;
}

int mprotect(void *addr, size_t n, int prot) {
    DWORD old;
    return VirtualProtect(addr, n, page_protection(prot), &old) ? 0 : -1;
}

long sysconf(int name) { return name == _SC_PAGESIZE ? 4096 : -1; }

// x86-64's stack probe, called before a frame of 4 KiB or more: touches each new page in order, so
// Windows grows the stack
#if defined(__x86_64__)
__asm__(
    ".text\n"
    ".globl ___chkstk_ms\n"
    "___chkstk_ms:\n"
    "    push %rcx\n"
    "    push %rax\n"
    "    cmp $0x1000, %rax\n"
    "    lea 24(%rsp), %rcx\n"
    "    jb 2f\n"
    "1:  sub $0x1000, %rcx\n"
    "    orq $0, (%rcx)\n"
    "    sub $0x1000, %rax\n"
    "    cmp $0x1000, %rax\n"
    "    ja 1b\n"
    "2:  sub %rax, %rcx\n"
    "    orq $0, (%rcx)\n"
    "    pop %rax\n"
    "    pop %rcx\n"
    "    ret\n");
#elif defined(__aarch64__)
// ARM64's stack probe: x15 holds the frame size in 16-byte units. Touches each 4 KiB page below sp
// in order, for the guard page. Only x16, x17 and the flags may change. Used by getenv's buffer.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".globl __chkstk\n"
    "__chkstk:\n"
    "    lsl  x16, x15, #4\n"        // bytes still to probe
    "    mov  x17, sp\n"
    "1:  sub  x17, x17, #0x1000\n"
    "    subs x16, x16, #0x1000\n"
    "    ldr  xzr, [x17]\n"
    "    b.gt 1b\n"
    "    ret\n");
#endif

long long oncord_now_ms(void) { return (long long)GetTickCount64(); }
