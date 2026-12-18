oncord_preload.so: oncord_preload.c oncord_ui.c oncord_native.c
	cc -O2 -Wall -Wextra -shared -fPIC -o $@.tmp oncord_preload.c oncord_ui.c oncord_native.c -ldl
	mv -f $@.tmp $@  # a new file, so a running Phoenix keeps its old copy

clean:
	rm -f oncord_preload.so
