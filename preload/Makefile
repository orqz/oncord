# SPDX-License-Identifier: GPL-3.0-or-later
ARCH ?= $(shell uname -m)
ifeq ($(ARCH),arm64)
override ARCH = aarch64
endif
ifeq ($(ARCH),x86_64)
LIB = oncord_preload.so
else
LIB = oncord_preload.$(ARCH).so
endif
CC = cc

# native/: native plugins, built into oncord_native.c (docs/native-plugins.md)
$(LIB): oncord_preload.c oncord_native.c $(wildcard core/* ui/* native/* ../plugins/*/native.*)
	$(CC) -O2 -Wall -Wextra -shared -fPIC -o $@.tmp oncord_preload.c oncord_native.c -ldl
	mv -f $@.tmp $@  # a new file, so a running Phoenix keeps its old copy

clean:
	rm -f oncord_preload.so oncord_preload.*.so
