"""Runs a command in a terminal and answers it: terminal.py SECONDS COMMAND [PATTERN ANSWER]...
Each pair answers every time its pattern comes; the answer ^C ends the command."""
import os, pty, re, select, signal, sys, time
limit, command, pairs = int(sys.argv[1]), sys.argv[2], list(zip(sys.argv[3::2], sys.argv[4::2]))
pid, fd = pty.fork()
if pid == 0:
    os.execvp("bash", ["bash", "-c", command])
seen, end = "", time.time() + limit
while time.time() < end:
    if not select.select([fd], [], [], 1)[0]:
        continue
    try:
        data = os.read(fd, 65536)
    except OSError:
        break
    if not data:
        break
    text = data.decode(errors="replace")
    sys.stdout.write(text); sys.stdout.flush()
    seen += text
    for pattern, answer in pairs:
        if re.search(pattern, seen):
            seen = ""
            time.sleep(0.5)
            os.write(fd, b"\x03" if answer == "^C" else answer.encode() + b"\n")
            break
else:
    print("\nTTY: not at its end after", limit, "seconds"); os.kill(pid, signal.SIGKILL)
sys.exit(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) & 255)
