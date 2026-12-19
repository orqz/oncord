ifeq ($(origin CC),default)
CC = clang
endif
WINE_INC ?= /usr/include/wine/windows
WINE_LIB ?= /usr/lib/wine/x86_64-windows

ifeq ($(findstring mingw,$(CC)),mingw)
CFLAGS = -O2 -Wall -Wextra -nostdlib -fno-stack-protector -fno-builtin -fno-tree-loop-distribute-patterns
DLLFLAGS = -shared -Wl,--entry,DllMain -nostdlib
EXEFLAGS = -Wl,--subsystem,windows -Wl,--entry,start -nostdlib
LIBS_DLL = -lws2_32 -lcrypt32 -lkernel32 -luser32
LIBS_EXE = -lshell32 -lkernel32 -luser32
else
CFLAGS = --target=x86_64-w64-windows-gnu -O2 -Wall -Wextra -nostdlib -fno-stack-protector \
         -fno-builtin -isystem $(WINE_INC) -isystem /usr/include/wine/msvcrt -fuse-ld=lld
DLLFLAGS = -shared -Wl,--entry,DllMain
EXEFLAGS = -Wl,--subsystem,windows -Wl,--entry,start
LIBS_DLL = -L$(WINE_LIB) -lws2_32 -lcrypt32 -lkernel32 -luser32
LIBS_EXE = -L$(WINE_LIB) -lshell32 -lkernel32 -luser32
endif

all: oncord.dll oncord-inject.exe

NATIVE = ../preload/oncord_native.c native_libc.c
oncord.dll: oncord_win.c $(NATIVE) native_libc.h native_builds.h native_win.h
	$(CC) $(CFLAGS) $(DLLFLAGS) -o $@ oncord_win.c $(NATIVE) $(LIBS_DLL)

oncord-inject.exe: inject.c
	$(CC) $(CFLAGS) $(EXEFLAGS) -o $@ $< $(LIBS_EXE)

clean:
	rm -f oncord.dll oncord-inject.exe *.lib *.a
