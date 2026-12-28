"""Run API tests against an isolated temporary SQLite database."""
import http.cookiejar
import json
import secrets
import socket
import sqlite3
import tempfile
import threading
import time
import urllib.request
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
import uvicorn
import backend
from tools import storage


def run(folder):
    storage.DB=folder/'test.sqlite3'
    backend.AUTH=folder/'account.json'
    with closing(socket.socket()) as sock:
        sock.bind(('127.0.0.1',0))
        url='http://127.0.0.1:%s/api/' % sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(backend.app,log_level='error'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            def api(path,method='GET',body=None,code=200,origin='http://127.0.0.1:5173'):
                req=urllib.request.Request(url+path,method=method,headers={'Origin':origin,'Content-Type':'application/json','X-FitLog':'1'},data=json.dumps(body).encode() if body else None)
                try:
                    with op.open(req,timeout=6) as res:
                        assert res.status==code
                        return json.load(res)
                except HTTPError as e:
                    assert e.code==code,(e.code,path,e.read())
            api('records',code=401)
            api('backups',code=401)
            assert api('session')['setup']
            pw={'password':secrets.token_urlsafe(20)}
            api('setup','POST',pw,403,origin='https://example.com')
            api('setup','POST',pw)
            api('setup','POST',pw,409)
            api('logout','POST')
            api('login','POST',{'password':secrets.token_urlsafe(15)},401)
            api('login','POST',pw)
            day='2026-01-01'
            path='records/'+day
            api(path,'POST',{'protein':-1},422)
            api(path,'POST',{'protein':100,'notes':['sample']},201)
            api(path,'POST',{'protein':55},409)
            assert api(path)['protein']==100
            api(path,'PUT',{'protein':125,'weightKg':95,'notes':['中午炒肉（里脊肉180g+花生油20g）4成']})
            task=api('agent/task?end='+day)
            source=task['entries'][0]
            assert source['meals'][0]['dishes'][0]['ingredients'][0]['consumed']==72
            result=dict(date=day,revision=source['revision'],kcal=1560,protein=125,fat=60,carbs=130,coverage='partial',assumptions='test')
            api('agent/import','POST',[result,result],422)
            api('agent/import','POST',[dict(result,kcal=-1)],422)
            api('agent/import','POST',[result,dict(result,date='2026-01-02')],409)
            assert 'agent' not in api(path)
            api('agent/import','POST',[result])
            api('agent/import','POST',[result],409)
            assert api(path)['kcal']==1560 and api(path)['notes'][0]==source['meals'][0]['raw']
            assert api(path)['weightKg']==95 and api(path)['nutritionSource']=='Agent 小计'
            storage.save([{'date':day,'protein':1}])
            assert api('records')[0]['protein']==125
            api(path,'DELETE')
            with closing(sqlite3.connect(sorted(storage.backups().glob('change-*'))[-1])) as db:
                assert json.loads(db.execute('SELECT payload FROM daily_records').fetchone()[0])['protein']==125
                assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
            storage.save([{'date':day}])
            assert api('records')==[]
            assert api('backups')['count']>=4
            assert len(list(storage.backups().glob('daily-*')))==1
            api('logout','POST')
            api(path,'DELETE',code=401)
            api('agent/task?end='+day,code=401)
            api('agent/import','POST',[result],401)
            print('PASS: authentication, origin, CRUD, backup contents, import overrides')
        finally:
            server.should_exit=True
            thread.join(5)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))
