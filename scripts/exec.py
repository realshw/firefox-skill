#!/usr/bin/env python3
"""exec.py — pipe one Python block into the live REPL and echo what it printed.

usage: scripts/exec.py <<'PY' ... PY      (the block comes from stdin)

    scripts/exec.py <<'PY'
    print(driver.current_url)
    PY

The block runs in the REPL's globals, so the browser session survives between runs, and travels through
send-keys as one base64 line (send-keys mangles literal newlines). Raised exceptions print their traceback
and exit 1, and sys.last_exc keeps the exception for a later block to inspect. Blocks run in the REPL's cwd,
not exec.py's, so a snippet's `exec(open("snippets/..."))` lines resolve against wherever that REPL was
started.

COWORK_TARGET and COWORK_TIMEOUT override the tmux window and the wait; a block is refused while the pane
is not at its ">>>" prompt.
"""

import base64
import os
import pathlib
import socket
import subprocess
import sys

PROG = pathlib.Path(__file__).name
TARGET = os.environ.get("COWORK_TARGET", "cowork:firefox")
TIMEOUT = float(os.environ.get("COWORK_TIMEOUT", "600"))

# Runs in a throwaway locals dict, so it leaves no names in the shared globals. The socket file object is
# the sink, so output streams out as the block prints, and the status byte it writes last says whether the
# block raised - that byte is the whole exit code. Braces are doubled: this template goes through format.
WRAPPER = '''\
import contextlib
import socket
import sys
import traceback

with (
    socket.create_connection({addr!r}) as conn,
    conn.makefile("w", encoding="utf-8", errors="backslashreplace") as sink,
    contextlib.redirect_stdout(sink),
    contextlib.redirect_stderr(sink),
):
    try:
        exec(compile({block!r}, "<block>", "exec"), globals())
    except BaseException as exc:
        sys.last_exc = exc  # keeps the exception reachable, as a REPL's own post-mortem would
        # tb_next skips this wrapper's own frame, so the traceback starts at the block the user sent.
        tb = exc.__traceback__.tb_next if exc.__traceback__ else None
        traceback.print_exception(exc, exc, tb, file=sink)
        sink.write("\\x01")
    else:
        sink.write("\\x00")
'''


def fail(message):
    print(f"{PROG}: {message}", file=sys.stderr)
    return 1


def pane_tail(target):
    """The last line of the pane that has anything on it; None when tmux cannot read the pane.

    The busy REPL is the thing to catch here: send-keys types into whatever is on screen, so a block sent
    while the last one is still running is echoed after it and only runs later, which looks like a hang and
    mixes its output into a run whose status byte has already been read.
    """
    captured = subprocess.run(["tmux", "capture-pane", "-p", "-t", target], capture_output=True, text=True)
    if captured.returncode:
        return None

    lines = [line.rstrip() for line in captured.stdout.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def read_block():
    """The block from stdin; None when stdin is a tty, i.e. nothing was piped in."""
    return None if sys.stdin.isatty() else sys.stdin.buffer.read()


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0

    block = None if len(sys.argv) > 1 else read_block()
    if block is None:  # a usage error either way: an argument, or nothing piped in
        print(__doc__.strip(), file=sys.stderr)  # the heading docstring is the usage text
        return 2

    tail = pane_tail(TARGET)
    if tail is None:
        return fail(f"cannot read {TARGET} - is tmux still running?")
    if tail != ">>>":
        return fail(f"{TARGET} is not at the '>>>' prompt - a block is still running, so nothing was sent; "
                    f"try again later.")

    socket.setdefaulttimeout(TIMEOUT)
    with socket.create_server(("127.0.0.1", 0)) as server:
        wrapper = WRAPPER.format(addr=server.getsockname(), block=block)
        encoded = base64.b64encode(wrapper.encode()).decode()
        command = f"exec(__import__('base64').b64decode({encoded!r}).decode(), globals(), {{}})"

        argv = ["tmux", "send-keys", "-t", TARGET, command, "Enter"]
        sent = subprocess.run(argv, capture_output=True, text=True)
        if sent.returncode:
            reason = (sent.stderr or sent.stdout).strip() or f"tmux exited {sent.returncode}"

            if "can't find" in reason or "no server" in reason:
                return fail(f"{TARGET} is gone - ask the user to start it again, then retry.")

            # tmux refuses a command string over its size limit and types nothing at all: say so, and how
            # big the block was, instead of blaming a dead pane. base64 inflates a block by 4/3 first.
            return fail(f"tmux refused the block ({reason}); its command was {len(command)} chars - "
                        f"over tmux's command-size ceiling, so split the block into two runs")

        try:
            conn, _ = server.accept()
            data = conn.makefile("rb").read()  # to EOF: output plus its status byte
        except TimeoutError:
            return fail(f"no completion within {TIMEOUT:g}s (stuck?) - check the tmux pane")

        sys.stdout.buffer.write(data[:-1])  # what the block printed, minus that byte
        return int(data[-1:] != b"\x00")


if __name__ == "__main__":
    sys.exit(main())
