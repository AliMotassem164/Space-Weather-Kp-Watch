"""Loopback-only site and four independently cached observation sources."""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from typing import Literal
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from sources import ROOT, Missing, lock, nifi, noaa, kafka
from spark_logs import spark

app=FastAPI(title='Kp Watch observer',version='2.0')
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1'])
pool=ThreadPoolExecutor(max_workers=4)
sources=dict(nifi=nifi,noaa=noaa,kafka=kafka,spark=spark)
jobs={}


class Snapshot(BaseModel):
    at: datetime
    status: str
    error: str | None = None
    data: dict | None = None


def poll(name):
    try:
        if name in ('noaa','nifi'):
            with lock:
                data=sources[name]()
        else:
            data=sources[name]()
        return Snapshot(at=datetime.now(timezone.utc),status=data.pop('status'),data=data)
    except Exception as exc:
        error = str(exc) if isinstance(exc,Missing) else {
            'noaa':'Check NiFi access, provenance retention and NOAA response format.',
            'nifi':'Check NiFi login, group and status fields.',
            'kafka':'Check broker 9092 and space-kp availability.',
            'spark':'Check Spark console log and checkpoint access.'}[name]
        return Snapshot(at=datetime.now(timezone.utc),status='Unavailable',error=error)


@app.get('/api/watch/{source}')
async def snapshot(source:Literal['noaa','nifi','kafka','spark'])->Snapshot:
    previous=jobs.get(source)
    if not previous or (previous[1].done() and time.monotonic()-previous[0]>=12):
        jobs[source]=(time.monotonic(),asyncio.get_running_loop().run_in_executor(pool,poll,source))
    try:
        return await asyncio.wait_for(asyncio.shield(jobs[source][1]),12)
    except asyncio.TimeoutError:
        return Snapshot(at=datetime.now(timezone.utc),status='Timeout',error='No response within 12 seconds.')


dist=ROOT/'watch/dist'
if dist.exists():
    app.mount('/',StaticFiles(directory=dist,html=True))


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8765,access_log=False)
