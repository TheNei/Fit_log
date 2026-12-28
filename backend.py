import asyncio
import hashlib
import json
import logging
import secrets
import sqlite3
import time
from collections import deque
from contextlib import asynccontextmanager, closing, suppress
from datetime import date,datetime
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, SecretStr, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware
from tools import storage, agent_food

AUTH=storage.DB.parent/'account.json'
sessions={}
attempts=deque()
lock=Lock()
TTL=12*3600
ORIGINS={f'http://{host}:{port}' for host in ('localhost','127.0.0.1') for port in (5173,8000)}
last_error=None


async def periodic():
    global last_error
    while True:
        try:
            await asyncio.to_thread(storage.snapshot)
            last_error=None
        except Exception:
            logging.exception('Daily backup failed')
            last_error='自动备份失败，请检查磁盘及服务日志'
        await asyncio.sleep(900)


@asynccontextmanager
async def lifespan(app):
    storage.protected()
    task=asyncio.create_task(periodic())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app=FastAPI(title='FitLog',version='2.0',lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1'])


@app.middleware('http')
async def guard(request:Request,call_next):
    origin=request.headers.get('origin')
    if request.method not in ('GET','HEAD') and (origin not in ORIGINS or request.headers.get('x-fitlog')!='1'):
        return JSONResponse({'detail':'请求来源不符'},403)
    token=request.cookies.get('fitlog')
    request.state.signed=sessions.get(token,0)>time.monotonic()
    if request.url.path.startswith('/api/') and request.url.path not in {
        '/api/health','/api/session','/api/login','/api/setup','/api/logout'
    } and not request.state.signed:
        if request.method=='POST':
            async for chunk in request.stream():
                if not chunk:
                    break
        return JSONResponse({'detail':'请先登录'},401)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    return response


@app.get('/api/health')
def health():
    return {'service':'fitlog','version':2}


@app.get('/api/session')
def session(request:Request):
    return dict(setup=not AUTH.exists(),signed=request.state.signed)


class Credentials(BaseModel):
    password: SecretStr = Field(min_length=10,max_length=128)


@app.post('/api/setup')
@app.post('/api/login')
def login(credentials:Credentials,request:Request,response:Response):
    password=credentials.password.get_secret_value().encode()
    with lock:
        now=time.monotonic()
        while attempts and attempts[0]<now-60:
            attempts.popleft()
        if len(attempts)>=6:
            raise HTTPException(429,'请稍后再试')
        setup=request.url.path=='/api/setup'
        if setup==AUTH.exists():
            raise HTTPException(409,'账户状态已改变，请刷新')
        account={'salt':secrets.token_hex(16)} if setup else json.loads(AUTH.read_text())
        digest=hashlib.scrypt(password,salt=bytes.fromhex(account['salt']),n=2**15,r=8,p=3,maxmem=96*1024*1024).hex()
        if setup:
            with AUTH.open('x') as f:
                json.dump(dict(**account,digest=digest),f)
        elif not secrets.compare_digest(account['digest'],digest):
            attempts.append(now)
            raise HTTPException(401,'密码不正确')
        attempts.clear()
        for k,end in list(sessions.items()):
            if end<=now:
                del sessions[k]
        sessions.pop(request.cookies.get('fitlog'),None)
        token=secrets.token_urlsafe(32)
        sessions[token]=now+TTL
    response.set_cookie('fitlog',token,httponly=True,samesite='strict',max_age=TTL,path='/api')
    return {'signed':True}


@app.post('/api/logout')
def logout(request:Request,response:Response):
    sessions.pop(request.cookies.get('fitlog'),None)
    response.delete_cookie('fitlog',path='/api')
    return {'signed':False}


@app.get('/api/backups')
def status():
    copies=sorted(storage.backups().glob('*.sqlite3'),key=lambda p:p.stat().st_mtime)
    return dict(count=len(copies),latest=datetime.fromtimestamp(copies[-1].stat().st_mtime).strftime('%Y-%m-%d %H:%M') if copies else None,error=last_error)


@app.get('/api/records')
def records(start:date=date.min,end:date=date.max):
    if start>end:
        raise HTTPException(422,'日期范围错误')
    return storage.records(start.isoformat(),end.isoformat())


@app.get('/api/records/{day}')
def detail(day:date):
    rows=storage.records(str(day),str(day))
    if not rows:
        raise HTTPException(404,'当天无记录')
    return rows[0]


class Entry(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    protein:float|None=Field(None,ge=0,le=5000)
    carbs:float|None=Field(None,ge=0,le=5000)
    fat:float|None=Field(None,ge=0,le=5000)
    weightKg:float|None=Field(None,gt=0,le=700)
    notes:list[str]=Field(default_factory=list,max_length=200)
    training:str=Field('',max_length=1000)
    remark:str=Field('',max_length=4000)


def change(day,action,entry=None):
    key=str(day)
    with closing(sqlite3.connect(storage.DB)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        found=c.execute('SELECT payload FROM daily_records WHERE day=?',(key,)).fetchone()
        if found and action=='create':
            raise HTTPException(409,'该日期已有记录，请选择编辑')
        if not found and action!='create':
            raise HTTPException(404,'记录不存在，请刷新')
        row=json.loads(found[0]) if found else {'date':key}
        storage.snapshot('change')
        c.execute('INSERT OR IGNORE INTO web_override VALUES (?)',(key,))
        if action=='delete':
            c.execute('DELETE FROM daily_records WHERE day=?',(key,))
            return {'deleted':key}
        data=entry.model_dump()
        data['notes']=[s.strip() for s in data['notes'] if s.strip()]
        if not any(v not in (None,[], '') for v in data.values()):
            raise HTTPException(422,'至少填写一项内容')
        if data['weightKg']!=row.get('weightKg'):
            row.update(rawWeight=data['weightKg'],weightUnit='kg')
        if data['notes']!=row.get('notes'):
            row.pop('calculation',None)
        if any(data[k]!=row.get(k) for k in ('protein','fat','carbs')):
            row.pop('kcal',None)
            row['nutritionSource']='网页录入' if any(data[k]!=None for k in ('protein','fat','carbs')) else None
        if row.get('agent') and any(data[k]!=row.get(k) for k in ('protein','fat','carbs','notes')):
            row.pop('agent')
            row.pop('kcal',None)
            row['nutritionSource']='网页录入' if any(data[k] is not None for k in ('protein','fat','carbs')) else None
        row.update(data)
        c.execute('INSERT OR REPLACE INTO daily_records VALUES (?,?)',(key,json.dumps(row,ensure_ascii=False)))
        return row


@app.post('/api/records/{day}',status_code=201)
def create(day:date,entry:Entry):
    return change(day,'create',entry)


@app.put('/api/records/{day}')
def update(day:date,entry:Entry):
    return change(day,'update',entry)


@app.delete('/api/records/{day}')
def delete(day:date):
    return change(day,'delete')

app.include_router(agent_food.router)
