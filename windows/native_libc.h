// SPDX-License-Identifier: GPL-3.0-or-later
// Just enough of the C library for preload/oncord_native.c in oncord.dll, which has no C runtime
// (-nostdlib). stderr is the file named by ONCORD_LOG, else the debugger output.
#ifndef ONCORD_NATIVE_LIBC_H
#define ONCORD_NATIVE_LIBC_H

#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>

typedef long long ssize_t;
typedef struct oncord_file FILE;
extern FILE *stderr;
#define EOF (-1)

struct timespec {
    long long tv_sec;
    long tv_nsec;
};
struct stat {
    struct timespec st_mtim;
    long long st_size;
};
int stat(const char *path, struct stat *st);

void *memcpy(void *d, const void *s, size_t n);
void *memmove(void *d, const void *s, size_t n);
void *memset(void *d, int c, size_t n);
int memcmp(const void *a, const void *b, size_t n);
size_t strlen(const char *s);
int strcmp(const char *a, const char *b);
int strncmp(const char *a, const char *b, size_t n);
char *strchr(const char *s, int c);
char *strrchr(const char *s, int c);
size_t strcspn(const char *s, const char *reject);
char *strdup(const char *s);
unsigned long long strtoull(const char *s, char **end, int base);
int atoi(const char *s);
long long oncord_now_ms(void);   // a clock for timeouts (GetTickCount64)

void *malloc(size_t n);
void *calloc(size_t n, size_t size);
void *realloc(void *p, size_t n);
void free(void *p);
char *getenv(const char *name);   // UTF-8, or NULL

int vsnprintf(char *out, size_t n, const char *fmt, va_list ap);
int snprintf(char *out, size_t n, const char *fmt, ...);
int asprintf(char **out, const char *fmt, ...);
int fprintf(FILE *f, const char *fmt, ...);
FILE *fopen(const char *path, const char *mode);   // "r", "w" or "a"
int fputs(const char *s, FILE *f);
size_t fwrite(const void *p, size_t size, size_t n, FILE *f);
int ferror(FILE *f);
int fclose(FILE *f);
int fgetc(FILE *f);
char *fgets(char *s, int n, FILE *f);
ssize_t getline(char **line, size_t *cap, FILE *f);
void rewind(FILE *f);
int rename(const char *from, const char *to);      // replaces `to`, as on Linux
int remove(const char *path);

int getpid(void);

// This thread's own zeroed block of n bytes, freed when the thread ends (there is no __thread
// without a C runtime). *slot: 0 before the first call. shared: returned if Windows has no slot or
// memory left.
void *oncord_thread_var(unsigned long *slot, size_t n, void *shared);

// what oncord_native.c's inline hooks use
#define PROT_READ 1
#define PROT_WRITE 2
#define PROT_EXEC 4
#define MAP_PRIVATE 2
#define MAP_ANONYMOUS 0x20
#define MAP_FAILED ((void *)-1)
#define _SC_PAGESIZE 30
void *mmap(void *addr, size_t n, int prot, int flags, int fd, long long off);
int mprotect(void *addr, size_t n, int prot);
long sysconf(int name);

#endif
