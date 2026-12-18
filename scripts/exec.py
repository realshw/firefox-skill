#!/usr/bin/env python3
"""Pipe one Python block into the live REPL and echo what it printed.

usage: scripts/exec.py <<'PY' ... PY      (the block comes from stdin)

    scripts/exec.py <<'PY'
    print(driver.current_url)
    PY

The block runs in the REPL's globals; the browser session survives between runs. It travels through
send-keys as one repr'd line because send-keys mangles literal newlines. Raised exceptions print their
traceback. Exit status reports delivery, not the block's own success; a traceback is payload, so exec.py
still exits 0. Blocks run in the REPL's cwd, not exec.py's; a snippet's `exec(open("snippets/..."))` lines
resolve against wherever that REPL was started.

COWORK_TARGET and COWORK_TIMEOUT override the tmux window and the wait. A block is refused while the
pane is not at its ">>>" prompt.
"""

import os
import socket
import subprocess
import sys

PROG = os.path.basename(__file__)
TARGET = os.environ.get("COWORK_TARGET", "cowork:selenium")
TIMEOUT = float(os.environ.get("COWORK_TIMEOUT", "600"))

# Runs in a throwaway locals dict; it leaves no names in the shared globals. The socket file object is
# the sink; output streams out as the block prints, and closing it signals the end of the block.
# tb_next skips this wrapper's frame; the traceback starts at the block. No comments inside; every
# char is sent over tmux with each block. Braces are doubled; this template goes through format.
WRAPPER = '''\
import contextlib
import socket
import traceback

with (
    socket.create_connection({addr!r}) as conn,
    conn.makefile("w", encoding="utf-8", errors="backslashreplace") as sink,
    contextlib.redirect_stdout(sink),
    contextlib.redirect_stderr(sink),
):
    try:
        sink.reconfigure(line_buffering=True, write_through=True)
        exec(compile({block!r}, "<block>", "exec"), globals())
    except BaseException as exc:
        tb = exc.__traceback__.tb_next if exc.__traceback__ else None
        traceback.print_exception(exc, exc, tb, file=sink)
'''


def fail(message):
    print(f"{PROG}: {message}", file=sys.stderr)
    return 1


def pane_tail(target):
    """The last non-empty line of the pane, or None when tmux cannot read the pane.

    This catches the busy REPL: send-keys types into whatever is on screen. A block sent while the
    previous one runs is echoed after it and runs later; it looks like a hang and mixes its output
    into a run whose output has already been collected.
    """
    captured = subprocess.run(["tmux", "capture-pane", "-p", "-t", target], capture_output=True, text=True)
    if captured.returncode:
        return None

    lines = [line.rstrip() for line in captured.stdout.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0

    # The block from stdin; None when stdin is a tty, meaning nothing was piped in.
    block = None if len(sys.argv) > 1 or sys.stdin.isatty() else sys.stdin.buffer.read()
    if block is None:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    tail = pane_tail(TARGET)
    if tail is None:
        return fail(f"cannot read {TARGET}; is tmux still running?")
    if tail != ">>>":
        return fail(f"{TARGET} is not at the '>>>' prompt; a block is still running, so nothing was sent; "
                    f"try again later.")

    socket.setdefaulttimeout(TIMEOUT)
    with socket.create_server(("127.0.0.1", 0)) as server:
        # repr keeps the command to one line; newlines, quotes and backslashes come back escaped.
        wrapper = WRAPPER.format(addr=server.getsockname(), block=block)
        command = f"exec({wrapper!r}, globals(), {{}})"

        argv = ["tmux", "send-keys", "-t", TARGET, command, "Enter"]
        sent = subprocess.run(argv, capture_output=True, text=True)
        if sent.returncode:
            reason = (sent.stderr or sent.stdout).strip() or f"tmux exited {sent.returncode}"

            if "can't find" in reason or "no server" in reason:
                return fail(f"{TARGET} is gone; ask the user to start it again, then retry.")

            # tmux refuses an over-size command and types nothing; report both and the command length.
            return fail(f"tmux refused the block ({reason}); its command was {len(command)} chars, "
                        f"over tmux's command-size ceiling; split the block into two runs")

        try:
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as lines:
                for line in lines:
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
        except TimeoutError:
            return fail(f"no completion within {TIMEOUT:g}s (stuck?); check the tmux pane")

        return 0


if __name__ == "__main__":
    sys.exit(main())
