# SPDX-License-Identifier: GPL-3.0-or-later
# Windows parts of oncord: oncord.dll (the hooks) and oncord-inject.exe. Builds with MinGW (`make
# CC=x86_64-w64-mingw32-gcc`), or on Linux with clang + Wine's headers and import libraries
# (`make`).
#
# ARCH=aarch64 builds oncord-arm64.dll and oncord-inject-arm64.exe for the ARM64 Phoenix: both must match its CPU, as the
# injector hands Phoenix its own LoadLibraryW address. With llvm-mingw: `make ARCH=aarch64 CC=aarch64-w64-mingw32-clang`.
# On ARM64 oncord_native.c builds to a stub: only the network and certificate hooks are in.
ifeq ($(origin CC),default)
CC = clang
endif
ARCH ?= x86_64
WINE_INC ?= /usr/include/wine/windows
WINE_LIB ?= /usr/lib/wine/x86_64-windows

ifeq ($(ARCH),aarch64)
SUFFIX = -arm64
else ifeq ($(ARCH),x86_64)
SUFFIX =
else
$(error ARCH must be x86_64 or aarch64)
endif
DLL = oncord$(SUFFIX).dll
# TEST_HOOKS=1 builds oncord-test.dll, which can run a second Phoenix beside yours (test_hooks.h).
# Never in releases.
ifdef TEST_HOOKS
DLL = oncord-test$(SUFFIX).dll
TEST_DEF = -DONCORD_TEST_HOOKS
endif
INJECT = oncord-inject$(SUFFIX).exe

ifeq ($(findstring mingw,$(CC)),mingw)
CFLAGS = -O2 -Wall -Wextra -nostdlib -fno-stack-protector -fno-builtin
ifeq ($(findstring clang,$(CC)),)
CFLAGS += -fno-tree-loop-distribute-patterns
endif
DLLFLAGS = -shared -Wl,--entry,DllMain -nostdlib
EXEFLAGS = -Wl,--subsystem,windows -Wl,--entry,start -nostdlib
LIBS_DLL = -lws2_32 -lcrypt32 -lkernel32 -luser32
LIBS_EXE = -lshell32 -lkernel32 -luser32
IMPLIBS =
else
CFLAGS = --target=$(ARCH)-w64-windows-gnu -O2 -Wall -Wextra -nostdlib -fno-stack-protector \
         -fno-builtin -isystem $(WINE_INC) -isystem /usr/include/wine/msvcrt -fuse-ld=lld
DLLFLAGS = -shared -Wl,--entry,DllMain
EXEFLAGS = -Wl,--subsystem,windows -Wl,--entry,start
ifeq ($(ARCH),aarch64)
LIBDIR = lib-arm64
IMPLIBS = $(addprefix $(LIBDIR)/lib,$(addsuffix .a,ws2_32 crypt32 kernel32 user32 shell32))
else
LIBDIR = $(WINE_LIB)
IMPLIBS =
endif
LIBS_DLL = -L$(LIBDIR) -lws2_32 -lcrypt32 -lkernel32 -luser32
LIBS_EXE = -L$(LIBDIR) -lshell32 -lkernel32 -luser32
endif

all: $(DLL) $(INJECT)

# oncord_win.c: networking and certificates; oncord_native.c: the Settings page, shared with Linux
NATIVE = ../preload/oncord_native.c native_libc.c
# ../plugins/*/native.*: native plugins, built into oncord_native.c (docs/native-plugins.md)
$(DLL): oncord_win.c $(if $(TEST_HOOKS),test_hooks.h) $(NATIVE) native_libc.h native_builds.h native_prints.h native_win.h $(wildcard ../preload/core/* ../preload/ui/* ../preload/native/* ../plugins/*/native.*) $(IMPLIBS)
	$(CC) $(CFLAGS) $(TEST_DEF) $(DLLFLAGS) -o $@ oncord_win.c $(NATIVE) $(LIBS_DLL)

$(INJECT): inject.c $(IMPLIBS)
	$(CC) $(CFLAGS) $(EXEFLAGS) -o $@ $< $(LIBS_EXE)

# ARM64 import libraries from Wine's x86-64 ones, minus Wine's runtime helpers (__chkstk...): real
# Windows DLLs don't export them, so a link must fail here as it does in CI
lib-arm64/lib%.a: $(WINE_LIB)/lib%.a
	@mkdir -p lib-arm64
	{ echo "LIBRARY $*.dll"; echo EXPORTS; llvm-nm $< | sed -n 's/^.* I __imp_//p' | grep -v '^_'; } > lib-arm64/$*.def
	llvm-dlltool -m arm64 -d lib-arm64/$*.def -l $@

clean:
	rm -rf oncord.dll oncord-test.dll oncord-test-arm64.dll oncord-inject.exe oncord-arm64.dll oncord-inject-arm64.exe lib-arm64 *.lib *.a
