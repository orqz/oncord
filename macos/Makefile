# SPDX-License-Identifier: GPL-3.0-or-later
# macOS part of oncord: oncord_mac.dylib, one universal file (Apple Silicon arm64 + arm64e, and Intel).
# Needs Xcode's command line tools (xcode-select --install). CI builds it on macos-latest.
ARCHS ?= -arch arm64 -arch arm64e -arch x86_64  # Phoenix on Apple Silicon is arm64e
CFLAGS ?= -O2 -Wall -Wextra -mmacosx-version-min=13.0

# oncord_native.c, shared with Linux, includes native_mac.c when built for macOS
SRC = oncord_mac.c ../preload/oncord_native.c

# ../plugins/*/native.*: native plugins, built into oncord_native.c (docs/native-plugins.md)
oncord_mac.dylib: $(SRC) native_builds.h native_prints.h native_mac.c $(wildcard ../preload/core/* ../preload/ui/* ../preload/native/* ../plugins/*/native.*)
	cc $(CFLAGS) $(ARCHS) -dynamiclib -o $@.tmp $(SRC) -framework CoreFoundation -framework Security
	mv -f $@.tmp $@  # a new file, so a running Phoenix keeps its old copy

clean:
	rm -f oncord_mac.dylib
