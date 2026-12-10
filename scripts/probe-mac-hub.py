import os, http.server, shutil, socket, resource, sys, tempfile, hashlib, subprocess, threading, functools, time
from pathlib import Path
from collections import Counter
import base64

import gzip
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
    if sys.argv[1]=='archive':
        for name in contents:
            data=registry/pkg/name
            with data.open('rb') as src, gzip.open(str(data)+'.gz','wb',compresslevel=1) as gz:
                shutil.copyfileobj(src,gz)
    class Handler(http.server.SimpleHTTPRequestHandler):
        protocol_version='HTTP/1.1' if sys.argv[1]=='keepalive' else 'HTTP/1.0'
        def send_head(self):
            if sys.argv[1]=='archive' and self.path.split('/')[-1] in contents:
                f=open(self.translate_path(self.path)+'.gz','rb')
                self.send_response(200);self.send_header('Content-Encoding','gzip');self.send_header('Content-Length',str(os.fstat(f.fileno()).st_size));self.end_headers();return f
            return super().send_head()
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
            (root/'fetch.mjs').write_text('''const root=process.env.BEND_HUB+'/'+process.env.PKG
const manifest=await (await fetch(root+'/manifest')).text();
let failures=0;
await Promise.all(manifest.trim().split('\\n').map(async line=>{
 const [hash,name]=line.split(' ');let response;
 try {response=await fetch(root+'/'+name,{signal:AbortSignal.timeout(30000)});
 const src=await response.text();
 const sum=Buffer.from(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(src))).toString('hex');
 if (!response.ok || sum!==hash) throw Error(JSON.stringify([name,response.status,src.length,response.headers.get('Content-Length'),sum,hash]))
 } catch(e){if(++failures<10)console.log(name,String(e),e.code,e.cause);}
}));
console.log('failed fetches',failures);
''')
            if sys.argv[1]=='limited': os.environ['BUN_CONFIG_MAX_HTTP_REQUESTS']='16'
            import_env=dict(os.environ,BEND_LIB=str(root/'empty'),BEND_HUB=f'http://127.0.0.1:{server.server_port}')
            repro=subprocess.run([Path.home()/'.bend/bin/bend',str(root/'fetch.mjs')],env=dict(import_env,BUN_BE_BUN='1',PKG=pkg),timeout=120)
            print('diagnostic',repro.returncode,flush=True)
            result.clear()
            proc=subprocess.run([Path.home()/'.bend/bin/bend','main.bend','-o','app'],cwd=root,env=dict(os.environ,BEND_LIB=str(root/'empty'),BEND_HUB=f'http://127.0.0.1:{server.server_port}'),stdout=subprocess.PIPE, stderr=subprocess.STDOUT,text=True,timeout=240)
            print('Bend',proc.returncode,repr(proc.stdout),time.monotonic()-start,flush=True)
        finally:server.shutdown();server_thread.join()
    print(Counter(r[0] for r in result),sorted(result,key=lambda r:r[-1],reverse=True)[:5],flush=True)
    raise SystemExit(proc.returncode)
