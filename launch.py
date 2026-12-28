"""Start only missing FitLog services and wait until both respond."""
import json
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

root=Path(__file__).resolve().parent
http=build_opener(ProxyHandler({}))
url='http://127.0.0.1:5173/'

def ready(base):
    try:
        with http.open(base+'api/health',timeout=1) as res:
            return json.load(res)['service']=='fitlog'
    except (OSError,ValueError,KeyError,TypeError):
        return False

def ensure(base,args,name):
    if ready(base):
        return
    with (root/'data'/(name+'.log')).open('ab') as log:
        proc=subprocess.Popen(args,cwd=root,stdout=log,stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(60):
        if proc.poll() is not None:
            break
        if ready(base):
            return
        time.sleep(.25)
    if proc.poll() is None:
        proc.terminate()
    raise SystemExit(f'{name} failed. Check data/{name}.log and port availability.')

if __name__=='__main__':
    ensure('http://127.0.0.1:8000/',[sys.executable,'-m','uvicorn','backend:app','--host','127.0.0.1','--port','8000'],'api')
    ensure(url,[root/'package/bin/node.exe','node_modules/vite/bin/vite.js'],'vite')
    print('FitLog ready:',url)
    if '--check' not in sys.argv:
        webbrowser.open(url)
