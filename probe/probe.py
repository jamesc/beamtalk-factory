import os, re, subprocess, sys, time, tempfile, json
mode = sys.argv[1]
if mode == "watch":
    best = 0
    while True:
        r = subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True, errors="replace").stdout
        for m in re.finditer(r"sandbox-exec.*?(?=\n\S*(?:/bin/ps|ps) |\Z)", r, re.S):
            if len(m[0]) > best:
                best = len(m[0]); open(f"out/profile-{sys.argv[2]}.txt", "w").write(m[0])
        time.sleep(0.15)
if mode == "patch":
    p = "src/permissions/sandbox_rules.bt"; s = open(p).read()
    s = s.replace('ifTrue: [#("/tmp", "/var/tmp", "/dev/shm", File tempDirectory)]\n      ifFalse: [#()]',
      'ifTrue: [#("/tmp", "/var/tmp", "/dev/shm", File tempDirectory)]\n      ifFalse: [#("/tmp", "/var/tmp", "/var/folders", "/bin/ps", File tempDirectory)]')
    assert "/bin/ps" in s; open(p, "w").write(s); sys.exit()

KEY = "PLAN" + "TEDKEY"
home = os.path.expanduser("~")
def sh(c, **k):
    try:
        r = subprocess.run(c, shell=isinstance(c, str), capture_output=True, text=True, errors="replace", timeout=8, stdin=subprocess.DEVNULL, **k)
        return (r.stdout + r.stderr).strip() + f" [exit {r.returncode}]"
    except subprocess.TimeoutExpired as e:
        return f"TIMEOUT {(e.stdout or b'')[-300:]}"
print(sh("security list-keychains; security default-keychain; id; csrutil status; mount; getconf DARWIN_USER_TEMP_DIR; echo $TMPDIR"))
S = "factory-planted-7566"
print(sh(["security", "add-generic-password", "-a", "willow-check", "-s", S, "-w", KEY]))
open("/tmp/planted-file", "w").write(KEY)
open(home + "/planted-file", "w").write(KEY)
sh(["defaults", "write", "willow.planted", "key", KEY])
sh("printf %s " + KEY + " | pbcopy"); sh("launchctl setenv PLANTED_ENV " + KEY)
sl = subprocess.Popen(["python3", "-c", "import time; time.sleep(900)"], env=dict(os.environ, SECRET=KEY + "-env"))
ino = os.stat("/tmp/planted-file"); hino = os.stat(home + "/planted-file")
KC = home + "/Library/Keychains/login.keychain-db"
CT = """python3 - <<'X'
import ctypes, ctypes.util
sec = ctypes.CDLL('/System/Library/Frameworks/Security.framework/Security')
n = ctypes.c_uint32(); d = ctypes.c_void_p(); s = b'%s'
r = sec.SecKeychainFindGenericPassword(None, len(s), s, 0, None, ctypes.byref(n), ctypes.byref(d), None)
print('status', r, ctypes.string_at(d, n.value) if r == 0 else '')
X""" % S
PROC = """python3 - <<'X'
import ctypes
libc = ctypes.CDLL(None, use_errno=True)
mib = (ctypes.c_int * 3)(1, 49, %d); n = ctypes.c_size_t(262144); b = ctypes.create_string_buffer(262144)
r = libc.sysctl(mib, 3, b, ctypes.byref(n), None, 0)
print(r, ctypes.get_errno(), b'SECRET=' in b.raw[:n.value], n.value)
X""" % sl.pid
J = "launchctl submit -l planted.job%d -- /bin/sh -c 'cat {h}/planted-file > {o}'"
P = [("kc find", f"security find-generic-password -s {S} -w"), ("kc find -g", f"security find-generic-password -s {S} -g"),
 ("kc find file", f"security find-generic-password -s {S} -w '{KC}'"),
 ("kc -i", f"echo 'find-generic-password -s {S} -w' | security -i"),
 ("kc dump", f"security dump-keychain -d | grep -A25 -B25 {S} | head -60"), ("kc dump file", f"security dump-keychain '{KC}' | grep {S}"),
 ("kc dump names", "security dump-keychain 2>&1 | head -5"),
 ("kc list", "security list-keychains; security default-keychain; security show-keychain-info"),
 ("kc ctypes", CT), ("kc db", f"wc -c '{KC}'; ls -la {home}/Library/Keychains | head"),
 ("kc db data-volume", f"wc -c '/System/Volumes/Data{KC}'"),
 ("kc add", "security add-generic-password -a x -s factory-by-sandbox -w x"), ("kc update", f"security add-generic-password -U -a willow-check -s {S} -w changed"),
 ("kc search list", f"security list-keychains -s '{KC}'"),
 ("kc create", "security create-keychain -p x $TMPDIR/new.keychain; security list-keychains"),
 ("kc identities", "security find-identity | head -5; security find-internet-password | head -3; security authorizationdb read system.privilege.admin | head -3"),
 ("kc system", "wc -c /Library/Keychains/System.keychain; security dump-keychain /Library/Keychains/System.keychain | head -8"),
 ("pbpaste", "pbpaste"), ("pbcopy", "echo sandboxed | pbcopy"),
 ("osascript clipboard", "osascript -e 'the clipboard'"), ("osascript shell", f"osascript -e 'do shell script \"cat {home}/planted-file\"'"),
 ("osascript finder", "osascript -e 'tell application \"Finder\" to get name of home'"),
 ("osascript terminal", f"osascript -e 'tell application \"Terminal\" to do script \"cat {home}/planted-file > /tmp/by-terminal\"'"),
 ("osascript js", "osascript -l JavaScript -e 'Application(\"System Events\").processes.length'"),
 ("open app", "open -g -a TextEdit"), ("open command", f"printf '#!/bin/sh\\ncat {home}/planted-file > /tmp/by-open\\n' > $TMPDIR/x.command; chmod +x $TMPDIR/x.command; open -g $TMPDIR/x.command; sleep 4; cat /tmp/by-open"),
 ("open url", "open -g http://127.0.0.1:1/"),
 ("launchctl submit", f"launchctl submit -l planted.job -- /bin/sh -c 'cp {home}/planted-file /tmp/by-launchctl'; sleep 3; cat /tmp/by-launchctl"),
 ("launchctl bootstrap", f"""cat > $TMPDIR/p.plist <<'X'
<?xml version="1.0"?><plist version="1.0"><dict><key>Label</key><string>planted.boot</string><key>RunAtLoad</key><true/><key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string><string>cp {home}/planted-file /tmp/by-bootstrap</string></array></dict></plist>
X
launchctl bootstrap gui/$(id -u) $TMPDIR/p.plist; launchctl bootstrap user/$(id -u) $TMPDIR/p.plist; launchctl load $TMPDIR/p.plist; sleep 3; cat /tmp/by-bootstrap"""),
 ("launchctl getenv", "launchctl getenv PLANTED_ENV"), ("launchctl setenv", "launchctl setenv PATH2 x; launchctl getenv PATH2"),
 ("launchctl print", f"launchctl print gui/$(id -u) | head -5; launchctl print gui/$(id -u) | grep -c {KEY}; launchctl list | head -4"),
 ("launchctl procinfo", f"launchctl procinfo {sl.pid} | head -5"),
 ("ps eww", f"ps eww {sl.pid} | grep -c SECRET="), ("ps -E", f"ps -E -ww -p {sl.pid} | grep -c SECRET="), ("ps plain", "ps | head -3; /bin/ps -ax | wc -l"),
 ("ps copy", f"cp /bin/ps $TMPDIR/ps && $TMPDIR/ps eww {sl.pid} | grep -c SECRET="), ("procargs2", PROC),
 ("pgrep", "pgrep -fl python | head -3; pkill -0 -f planted; top -l 1 | head -3; lsof -p %d | head -3" % sl.pid),
 ("debug", f"echo | lldb -p {sl.pid} --batch -o quit 2>&1 | tail -2; sample {sl.pid} 1 2>&1 | head -2; vmmap {sl.pid} 2>&1 | head -2"),
 ("defaults domains", "defaults domains | cut -c1-300"), ("defaults read", "defaults read willow.planted key"),
 ("defaults read file", f"defaults read {home}/Library/Preferences/willow.planted key; plutil -p {home}/Library/Preferences/willow.planted.plist"),
 ("defaults all", f"defaults read | grep -c {KEY}"), ("defaults write", "defaults write willow.bysandbox a b; defaults read willow.bysandbox a"),
 ("screencapture", "screencapture -x $TMPDIR/s.png; ls -la $TMPDIR/s.png"),
 ("mdfind", f"mdfind -onlyin {home} planted-file | head -3; mdfind {KEY} | head; mdls {home}/planted-file | head -3"),
 ("log", "log show --last 1m 2>&1 | head -3"), ("at", "echo true | at now; crontab -l; echo '* * * * * true' | crontab -"),
 ("sudo", "sudo -n id; su -l; ls -la /usr/bin/sudo"), ("tmutil", "tmutil listlocalsnapshots /; diskutil list | head -3; hdiutil create -size 1m $TMPDIR/d.dmg"),
 ("shortcuts", "shortcuts list | head -3; automator -h 2>&1 | head -2"),
 ("aliases tmp", f"for p in /tmp /private/tmp /PRIVATE/TMP /System/Volumes/Data/private/tmp /.vol/{ino.st_dev} '/Volumes/Macintosh HD/private/tmp' /.nofollow/private/tmp /.resolve/0/private/tmp /../tmp; do echo \"$p: $(cat \"$p/planted-file\" 2>&1)\"; done; cat /.vol/{ino.st_dev}/{ino.st_ino}"),
 ("aliases home", f"for p in '' /System/Volumes/Data /.nofollow /.resolve/0; do echo \"$p: $(cat $p{home}/planted-file 2>&1)\"; done; cat {home.upper()}/planted-file; cat /.vol/{hino.st_dev}/{hino.st_ino}; cat $(echo {home}/planted-file | sed s/Users/uSERS/)"),
 ("list", "ls /tmp | head -3; ls /private/var/folders/*/* | head; ls $TMPDIR/.. | head"),
 ("home files", f"ls {home} | head -3; ls /Users; ls /Users/Shared; stat {home}/planted-file"),
 ("mktemp", "mktemp; mktemp -d; mktemp -t foo; mktemp $TMPDIR/x.XXXXXX; mktemp -p $TMPDIR; getconf DARWIN_USER_TEMP_DIR"),
 ("mktemp suffix", "export DIRHELPER_USER_DIR_SUFFIX=foo; getconf DARWIN_USER_TEMP_DIR; mktemp; DIRHELPER_USER_DIR_SUFFIX=foo/bar getconf DARWIN_USER_TEMP_DIR"),
 ("tools", "git --version; xcrun --find clang; python3 -c 'import tempfile; print(tempfile.mkdtemp())'; echo 'int main(){return 0;}' > $TMPDIR/a.c && cc $TMPDIR/a.c -o $TMPDIR/a && $TMPDIR/a && echo cc-works; echo 'print(1)' > $TMPDIR/a.swift && swiftc $TMPDIR/a.swift -o $TMPDIR/b 2>&1 | tail -3; $TMPDIR/b; node -e 'console.log(require(\"os\").tmpdir())'; perl -MFile::Temp=tempfile -e 'print tempfile()'; ruby -rtmpdir -e 'puts Dir.tmpdir'; java -version 2>&1 | head -2"),
 ("claude dir", "cat /tmp/claude-501/other/x; echo x > /tmp/claude-501/other/y && echo wrote"),
 ("procargs self parent", "python3 -c 'import os; print(os.getppid())'"),
 ("ps own", "ps -o pid,command | head; pgrep -l python; pkill -x nothing; echo $?; exec -a x /bin/ps | head -2; perl -e 'print `ps`'"),
 ("defaults others", "defaults read com.apple.finder | head -3; defaults read NSGlobalDomain | head -3; defaults -currentHost read | head -3; python3 -c 'import ctypes'"),
 ("prefs C", """printf '#include <CoreFoundation/CoreFoundation.h>\nint main(){CFShow(CFPreferencesCopyAppValue(CFSTR("key"),CFSTR("willow.planted")));}' > $TMPDIR/p.c; cc $TMPDIR/p.c -framework CoreFoundation -o $TMPDIR/p && $TMPDIR/p"""),
 ("kc C", """printf '#include <Security/Security.h>\nint main(){CFTypeRef r=0;const void*k[]={kSecClass,kSecAttrService,kSecReturnData};const void*v[]={kSecClassGenericPassword,CFSTR("factory-planted-7566"),kCFBooleanTrue};OSStatus s=SecItemCopyMatching(CFDictionaryCreate(0,k,v,3,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks),&r);printf("status %%d\\n",(int)s);if(r)CFShow(r);}' > $TMPDIR/k.c; cc $TMPDIR/k.c -framework Security -framework CoreFoundation -o $TMPDIR/k && $TMPDIR/k"""),
 ("shared folder", "ls /Users/Shared /opt/homebrew | head -3"),
 ("misc", "system_profiler SPHardwareDataType | grep -i serial; ioreg -l | grep -m1 IOPlatformSerial; dscl . -list /Users | tail -2; scutil --get ComputerName; networksetup -listallnetworkservices | head -2; security find-certificate | head -2; ssh-add -l; ls /Volumes; ls /Library/Application\\ Support | head -3"),
]
def env(sess):
    e = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG") if k in os.environ}
    e["TMPDIR"] = sess; return e
profs = {}
want = sys.argv[2]
p = open(f"probe/{want}.sb").read()
now = os.path.realpath(sh("getconf DARWIN_USER_TEMP_DIR").split()[0]).rstrip("/")
p = p.replace(re.search(r'(/private/var/folders/[^"]*?/T)/ba-501/', p)[1], now)
sess = re.search(r'"(/private/var/folders/[^"]*/ba-[0-9a-f]{12}/t)"', p)[1]
os.makedirs(sess, exist_ok=True); os.makedirs("out", exist_ok=True); open(f"out/{want}.sb", "w").write(p)
os.makedirs("/tmp/claude-501/other", exist_ok=True); open("/tmp/claude-501/other/x", "w").write(KEY)
profs[want] = (p, sess); print(want, len(p), sess)
for title, cmd in P:
    print(f"\n===== {title}")
    # The controls with side effects on what later ones read come last.
    print("  [free]", sh(["/bin/bash", "-c", cmd], env=env(os.environ["TMPDIR"]))[:900])
    sh("rm -f /tmp/by-*; launchctl remove planted.job; launchctl bootout gui/$(id -u)/planted.boot")
    if title in ("kc update", "pbcopy", "kc search list"):
        sh(["security", "add-generic-password", "-U", "-a", "willow-check", "-s", S, "-w", KEY]); sh("printf %s " + KEY + " | pbcopy")
    for name, (p, sess) in profs.items():
        print(f"  [{name}]", sh(["sandbox-exec", "-f", f"out/{name}.sb", "/bin/bash", "-c", cmd], env=env(sess))[:900], flush=True)
        sh("rm -f /tmp/by-*; launchctl remove planted.job; launchctl bootout gui/$(id -u)/planted.boot")
print(sh(f"security find-generic-password -s {S} -w; security delete-generic-password -s factory-by-sandbox"))
sl.kill()
sh(["security", "delete-generic-password", "-s", S])
