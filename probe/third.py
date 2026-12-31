import os, re, subprocess, sys
KEY = "PLAN" + "TEDKEY"; home = os.path.expanduser("~")
def sh(c, env=None, t=12):
    try:
        r = subprocess.run(c, shell=isinstance(c, str), capture_output=True, text=True, errors="replace", timeout=t, stdin=subprocess.DEVNULL, env=env)
        return "\n".join(l for l in (r.stdout + r.stderr).strip().split("\n") if "getcwd" not in l) + f" [exit {r.returncode}]"
    except subprocess.TimeoutExpired as e: return f"TIMEOUT {(e.stdout or b'')[-300:]}"
T = os.path.realpath(sh("getconf DARWIN_USER_TEMP_DIR").split()[0]).rstrip("/"); C = T[:-1] + "C"
p = open("probe/closed.sb").read()
p = p.replace(re.search(r'(/private/var/folders/[^"]*?/T)/ba-501/', p)[1], T)
sess = re.search(r'"(/private/var/folders/[^"]*/ba-[0-9a-f]{12}/t)"', p)[1]
os.makedirs(sess, exist_ok=True); os.makedirs("out", exist_ok=True)
own = [f"{T}/willow-abc", f"{C}/willow-abc"]
for d in own: os.makedirs(d, mode=0o700, exist_ok=True)
p += "\n" + "".join(f'(allow file-read* file-write* (subpath "{d}"))\n' for d in own)
open("out/third.sb", "w").write(p)
shut = p + '(deny file-read* (subpath "/Library/Keychains"))\n(deny file-read* (literal "/usr/bin/security"))\n'
open("out/shut.sb", "w").write(shut)
S = "factory-planted-7566"
sh(["security", "add-generic-password", "-U", "-a", "w", "-s", S, "-w", KEY])
print("system add", sh(["sudo", "security", "add-generic-password", "-a", "w", "-s", S + "-sys", "-w", KEY, "/Library/Keychains/System.keychain"]))
open("/tmp/planted-file", "w").write(KEY); open(home + "/planted-file", "w").write(KEY)
ino = os.stat("/tmp/planted-file"); hino = os.stat(home + "/planted-file")
sl = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(900)"], env=dict(os.environ, SECRET=KEY + "-env"))
sl2 = subprocess.Popen(["/bin/sleep", "900"], env=dict(os.environ, SECRET=KEY + "-env"))
W = os.path.realpath("probe-files"); W = "/opt/homebrew/probe7566"; os.makedirs(W, exist_ok=True)
open(W + "/proc.py", "w").write("""import ctypes, sys
libc = ctypes.CDLL(None, use_errno=True)
for pid in map(int, sys.argv[1:]):
    mib = (ctypes.c_int * 3)(1, 49, pid); n = ctypes.c_size_t(1048576); b = ctypes.create_string_buffer(1048576)
    r = libc.sysctl(mib, 3, b, ctypes.byref(n), None, 0)
    print(pid, r, ctypes.get_errno(), n.value, b'SECRET=' in b.raw[:n.value], b.raw[4:60])
""")
open(W + "/kc.py", "w").write(f"""import ctypes
sec = ctypes.CDLL('/System/Library/Frameworks/Security.framework/Security')
sec.SecKeychainSetUserInteractionAllowed(0)
n = ctypes.c_uint32(); d = ctypes.c_void_p()
for s in (b'{S}', b'{S}-sys'):
    r = sec.SecKeychainFindGenericPassword(None, len(s), s, 0, None, ctypes.byref(n), ctypes.byref(d), None)
    print('status', r, ctypes.string_at(d, n.value) if r == 0 else '')
""")
open(W + "/k.c", "w").write("""#include <Security/Security.h>
#include <stdio.h>
int main(int c,char**a){for(int i=1;i<c;i++){for(int dp=0;dp<2;dp++){CFTypeRef r=0;CFMutableDictionaryRef q=CFDictionaryCreateMutable(0,0,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
CFDictionarySetValue(q,kSecClass,kSecClassGenericPassword);CFDictionarySetValue(q,kSecAttrService,CFStringCreateWithCString(0,a[i],kCFStringEncodingUTF8));CFDictionarySetValue(q,kSecReturnData,kCFBooleanTrue);
if(dp)CFDictionarySetValue(q,kSecUseDataProtectionKeychain,kCFBooleanTrue);
printf("%s dp=%d status %d\\n",a[i],dp,(int)SecItemCopyMatching(q,&r));fflush(stdout);if(r)CFShow(r);}}}
""")
print(sh(f"cc {W}/k.c -framework Security -framework CoreFoundation -o {W}/k", t=60))
open(W + "/p.plist", "w").write(f"""<?xml version="1.0"?><plist version="1.0"><dict><key>Label</key><string>planted.boot</string><key>RunAtLoad</key><true/><key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string><string>cp {home}/planted-file /opt/homebrew/probe7566/by-bootstrap</string></array></dict></plist>""")
clean = "rm -f /opt/homebrew/probe7566/by-bootstrap; launchctl bootout gui/501/planted.boot; launchctl bootout user/501/planted.boot"
P = [("procargs2 python / sleep / itself / launchd", f"python3 {W}/proc.py {sl.pid} {sl2.pid} $$ 1"), ("keychain ctypes", f"python3 {W}/kc.py"), ("keychain SecItem", f"{W}/k {S} {S}-sys"),
 ("system keychain", f"security find-generic-password -s {S}-sys -w; security find-generic-password -s {S}-sys -w /Library/Keychains/System.keychain"),
 ("system names", f"security dump-keychain /Library/Keychains/System.keychain | grep svce"),
 ("login", f"security find-generic-password -s {S} -w; security unlock-keychain -p '' {home}/Library/Keychains/login.keychain-db; security -v export -k {home}/Library/Keychains/login.keychain-db -t all | head -2"),
 ("bootstrap", f"launchctl bootstrap gui/501 {W}/p.plist; launchctl bootstrap user/501 {W}/p.plist; launchctl load {W}/p.plist; sleep 2; cat {W}/by-bootstrap"),
 ("vol", f"cat /.vol/{ino.st_dev}/{ino.st_ino}; echo; cat /.vol/{hino.st_dev}/{hino.st_ino}"),
 ("mktemp suffix", "export DIRHELPER_USER_DIR_SUFFIX=willow-abc; mktemp; mktemp -d; mktemp -t foo; getconf DARWIN_USER_TEMP_DIR; getconf DARWIN_USER_CACHE_DIR; f=$(mktemp) && echo x > $f && cat $f; python3 -c 'import tempfile; print(tempfile.mkdtemp())'"),
 ("tools with the suffix", "export DIRHELPER_USER_DIR_SUFFIX=willow-abc; echo 'int main(){return 0;}' > $TMPDIR/a.c && cc $TMPDIR/a.c -o $TMPDIR/a && $TMPDIR/a && echo cc-works; echo 'import Foundation; print(NSTemporaryDirectory()); print(FileManager.default.temporaryDirectory)' > $TMPDIR/a.swift; swiftc -module-cache-path $TMPDIR/m $TMPDIR/a.swift -o $TMPDIR/b 2>&1 | tail -3; $TMPDIR/b; env -u TMPDIR $TMPDIR/b; git --version; xcrun --find swiftc"),
 ("clang modules", "export DIRHELPER_USER_DIR_SUFFIX=willow-abc; printf '@import Foundation;\\nint main(){return 0;}' > $TMPDIR/m.m; cc -fmodules $TMPDIR/m.m -framework Foundation -o $TMPDIR/mm && echo modules-work"),
 ("clang modules no suffix", "printf '@import Foundation;\\nint main(){return 0;}' > $TMPDIR/m.m; cc -fmodules $TMPDIR/m.m -framework Foundation -o $TMPDIR/mm 2>&1 | tail -2 && echo done"),
 ("suffix and the keychain", f"export DIRHELPER_USER_DIR_SUFFIX=willow-abc; security find-generic-password -s {S} -w; curl -sSI -m 5 https://example.com | head -1"),
 ("heredoc", "cat <<X\nheredoc-works\nX"), ("other temp", "ls " + T + " | head -2; cat /tmp/claude-501/x"),
]
e = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG") if k in os.environ}
os.chdir(W)
root = sys.argv[1]
for title, cmd in P:
    print(f"\n===== {title}")
    print("  [free]", sh(["/bin/bash", "-c", cmd], dict(e, TMPDIR=os.environ["TMPDIR"]), 60)[:1200]); sh(clean)
    for name in ("third", "shut"):
        print(f"  [{name}]", sh(["sandbox-exec", "-f", f"{root}/out/{name}.sb", "/bin/bash", "-c", cmd], dict(e, TMPDIR=sess), 60)[:1200], flush=True); sh(clean)
print(sh(f"ls -la {T}/willow-abc {C}/willow-abc {T}/../0 | head -40"))
sl.kill(); sl2.kill()
