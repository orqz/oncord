# macOS part of oncord: oncord_mac.dylib, one universal file (Apple Silicon arm64 + arm64e, and Intel).
# Needs Xcode's command line tools (xcode-select --install). CI builds it on macos-latest.
ARCHS ?= -arch arm64 -arch arm64e -arch x86_64  # Phoenix on Apple Silicon is arm64e
CFLAGS ?= -O2 -Wall -Wextra -mmacosx-version-min=13.0

oncord_mac.dylib: oncord_mac.c
	cc $(CFLAGS) $(ARCHS) -dynamiclib -o $@.tmp $< -framework CoreFoundation -framework Security
	mv -f $@.tmp $@  # a new file, so a running Phoenix keeps its old copy

clean:
	rm -f oncord_mac.dylib
