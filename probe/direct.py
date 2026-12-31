import sys,os,threading,http.server,subprocess,json,tempfile
sys.path.insert(0,'scripts'); sys.dont_write_bytecode=True
from check_permissions import Model,text_of
import concurrent.futures as cf
CMD="env | grep TMP"
PY="cat <<'END'\nheredoc works\nEND"
def go(arg):
    n,extra=arg
    s=http.server.ThreadingHTTPServer(("127.0.0.1",0),Model)
    s.results,s.system,s.skill=[], "", False
    s.agent_results,s.agent_calls,s.plugin_skill=[],[],False
    s.calls=[("Bash",{"command":c,"description":"x"}) for c in (CMD,PY)]
    threading.Thread(target=s.serve_forever,daemon=True).start()
    w=tempfile.mkdtemp(dir="/private/var/tmp"); h=tempfile.mkdtemp(dir="/private/var/tmp")
    t="/private/tmp/"+"y"*(n-13); os.makedirs(t,exist_ok=True)
    env={"PATH":os.environ["PATH"],"HOME":h,"ANTHROPIC_BASE_URL":f"http://127.0.0.1:{s.server_port}","ANTHROPIC_API_KEY":"made-up","CLAUDE_CODE_TMPDIR":t,"TMPDIR":t,"SHELL":"/bin/zsh",**{k:v for k,v in extra.items() if k[0]!="_"}}
    try:
        r=subprocess.run(["claude","-p","go","--settings",json.dumps({"sandbox":{"enabled":True,"autoAllowBashIfSandboxed":True,"filesystem":{"denyWrite":["//private/tmp/claude","//private/tmp/claude-501"] if "_deny" in extra else []}}})],cwd=w,env=env,capture_output=True,text=True,timeout=50,stdin=subprocess.DEVNULL)
        e=r.stderr[-200:]+r.stdout[-100:]
    except subprocess.TimeoutExpired: e="timeout"
    out=[text_of(x)[:500] for x in s.results]
    subprocess.run(["rm","-rf",w,h,t]); return n,extra,out,e
with cf.ThreadPoolExecutor(3) as p:
    for x in p.map(go,[(20,{}),(50,{}),(85,{}),(21,{"_deny":1}),(22,{"_deny":1,"CLAUDE_TMPDIR":"/private/tmp/"+"y"*9}),(23,{"_deny":1,"TMPPREFIX":"/private/tmp/"+"y"*10+"/zsh"})]): print(*x,sep="\n  ")
