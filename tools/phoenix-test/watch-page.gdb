# Run Phoenix until oncord's settings hook first sees the page byte, then
# watch it: every write prints a backtrace (who changed the settings page).
#   GDB=tools/phoenix-test/watch-page.gdb ONCORD_NATIVE_TRAP=1 tools/phoenix-test/run.sh
set pagination off
set confirm off
set print thread-events off
set breakpoint pending on
handle SIGPIPE SIGUSR1 SIGUSR2 SIG32 SIG33 SIG34 SIG35 nostop noprint pass
handle SIGTRAP stop print nopass
run
python
addr = int(gdb.parse_and_eval("oncord_page_byte"))
gdb.write("watching page byte at %#x\n" % addr)
gdb.execute("watch -l *(unsigned char *)%d" % addr)
end
commands 1
silent
printf "== page byte now %d\n", *(unsigned char *)oncord_page_byte
bt 14
continue
end
continue
