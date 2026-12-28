import socket,time
h=socket.gethostname()
def go(p):
    t=time.time()
    try: a=socket.gethostbyname(h); c=socket.create_connection((h,p),5); r="connected"
    except Exception as e: r=repr(e)
    print(h,a,p,r,round(time.time()-t,2))
s=socket.socket(); s.bind(("0.0.0.0",0)); s.listen()
go(s.getsockname()[1]); go(9)
