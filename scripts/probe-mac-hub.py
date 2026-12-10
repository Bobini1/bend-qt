import os, http.server, shutil, socket, resource, sys, tempfile, hashlib, subprocess, threading, functools, time
from pathlib import Path
from collections import Counter
import base64

start=time.monotonic()
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    registry=root/'registry'
    registry.mkdir()
    payload=registry/'content'
    payload.mkdir()
    contents={'api.bend':b'import Base\n\ndef answer() -> U32:\n  42\n'}
    # Model the downloaded bytes. Bend fetches the complete manifest before parsing imports.
    for i in range(160):
        contents[f'qt-runtime-{i:04d}.c'] = 4*1024*1024
    contents.update({'qt.bend':86*1024*1024,'qt.c':16*1024*1024})
    pattern=base64.b64encode(os.urandom(3*1024*1024))
    manifest=''
    for n,size in contents.items():
        p=payload/n
        with p.open('wb') as f:
            if isinstance(size,int):
                f.write(n.encode())
                size-=len(n)
                for k in range(0,size,len(pattern)):
                    f.write(pattern[:min(size-k,len(pattern))])
            else:f.write(size)
        with p.open('rb') as f:
            h=hashlib.sha256()
            while b:=f.read(1024*1024):h.update(b)
        manifest+=f'{h.hexdigest()} {n}\n'
    pkg='0x'+hashlib.sha256(manifest.encode()).hexdigest()[:32]
    (payload/'manifest').write_text(manifest)
    payload.rename(registry/pkg)
    result=[]
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path.endswith('/manifest'): print('First manifest request',time.monotonic()-start,flush=True)
            super().do_GET()
        def copyfile(self,source,outputfile):
            t=time.monotonic()
            try:
                if sys.argv[1]=='sendfile':
                    self.connection.sendfile(source)
                else:super().copyfile(source,outputfile)
                result.append(('sent',self.path,t-start,time.monotonic()-t))
            except OSError as e:result.append((str(e),self.path,t-start,time.monotonic()-t))
    class Server(http.server.ThreadingHTTPServer):
        request_queue_size=256
    with Server(('127.0.0.1',0),functools.partial(Handler,directory=str(registry))) as server:
        server_thread=threading.Thread(target=server.serve_forever)
        server_thread.start()
        try:
            print('FD limit',resource.getrlimit(resource.RLIMIT_NOFILE),flush=True)
            (root/'main.bend').write_text(f'import Base\nimport {pkg}/api.bend as A\n\ndef main() -> IO(Unit):\n  IO.print(U32.show(A.answer()))\n')
            proc=subprocess.run([Path.home()/'.bend/bin/bend','main.bend','-o','app'],cwd=root,env=dict(os.environ,BEND_LIB=str(root/'empty'),BEND_HUB=f'http://127.0.0.1:{server.server_port}'),stdout=subprocess.PIPE, stderr=subprocess.STDOUT,text=True,timeout=240)
            print('Bend',proc.returncode,repr(proc.stdout),time.monotonic()-start,flush=True)
        finally:server.shutdown();server_thread.join()
    print(Counter(r[0] for r in result),sorted(result,key=lambda r:r[-1],reverse=True)[:5],flush=True)
    raise SystemExit(proc.returncode)
