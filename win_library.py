"""Local library, incremental indexing and per-query Float32 cosine search."""
import base64
import hashlib
import json
from pathlib import Path
import sqlite3
import re
import numpy as np
from fingerprint import fingerprint


def database(home):
    home.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect((home/'library.sqlite').resolve().as_uri(),uri=True,timeout=30)
    db.execute('pragma foreign_keys=on')
    db.executescript("""
    create table if not exists folders(id integer primary key, path text unique collate nocase, enabled integer default 1);
    create table if not exists files(folder integer references folders on delete cascade, path text,
        stamp integer, size integer, uid text, metadata text, vectors blob, art blob,
        primary key(folder,path));
    create index if not exists by_uid on files(uid);
    """)
    return db


def put(db,folder,path,stamp,size,uid,t,vec,art):
    db.execute("insert or replace into files values(?,?,?,?,?,?,?,?)",
               (folder,str(path),stamp,size,uid,json.dumps(t,allow_nan=False),vec,art))


# Fixed-width feature blocks in the original portable database.
BLOCKS={'track':(0,512),'style':(512,1792),'groove':(1792,1984),'muq':(1984,5056)}


def missing(meta,raw):
    try:
        t=json.loads(meta)
    except (ValueError,TypeError):
        t={}
    if not isinstance(t,dict):
        t={}
    needs=set()
    for k,low,high in [('bpm',0,1000),('energy',0,1)]:
        v=t.get(k)
        if type(v) not in (int,float) or not low<=v<=high or (k=='bpm' and v in (0,1000)):
            needs.add(k)
    if not isinstance(t.get('key'),str) or not t['key'].strip() or type(t.get('est')) is not bool:
        needs.add('key')
    if not isinstance(t.get('release'),str) or not re.fullmatch(r'(?:[0-9]{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12][0-9]|3[01]))?)?)?',t['release']):
        needs.add('release')
    try:
        samples=base64.b64decode(t['wave'],validate=True) if isinstance(t.get('wave'),str) else b''
        if len(samples)!=960 or not any(samples):
            needs.add('wave')
    except ValueError:
        needs.add('wave')
    if not isinstance(raw,bytes) or len(raw)!=5056*4:
        needs.update(BLOCKS)
    else:
        vec=np.frombuffer(raw,'<f4')
        for k,(i,j) in BLOCKS.items():
            blocks=vec[i:j].reshape(3 if k=='muq' else 1,-1)
            if not np.isfinite(blocks).all() or not blocks.any(axis=1).all() or np.max(np.abs(blocks))>1e10:
                needs.add(k)
    return t,needs


def valid_id(uid):
    return isinstance(uid,str) and len(uid)==64 and all(c in '0123456789abcdef' for c in uid)


def inventory(db,folder,root):
    paths={str(p):p.stat() for p in root.iterdir() if p.suffix.lower()=='.mp3' and p.is_file()}
    stale=[]
    for path,stamp,size,uid,meta,raw in db.execute(
            'select path,stamp,size,uid,metadata,vectors from files where folder=?',(folder,)):
        stat=paths.get(path)
        if stat is None:
            stale.append(path)
        elif (stat.st_mtime_ns,stat.st_size)==(stamp,size) and valid_id(uid) and not missing(meta,raw)[1]:
            paths[path]=None
    return paths,stale


def folder_stats(db):
    result=[]
    for i,p,active in db.execute('select id,path,enabled from folders order by path'):
        try:
            files,_=inventory(db,i,Path(p))
            count=sum(v is None for v in files.values())
            total=len(files)
        except OSError:
            count=total=None
        result.append(dict(id=i,path=p,active=bool(active),online=total is not None,count=count,total=total))
    return result


def analyze_file(db,folder,path,open_worker):
    _,stamp,size,uid=fingerprint(path)
    old=db.execute('select stamp,size,uid,metadata,vectors,art from files where folder=? and path=?',
                   (folder,str(path))).fetchone()
    if old and old[:2]==(stamp,size) and (old[2]==uid or not valid_id(old[2])):
        t,needs=missing(old[3],old[4])
        vec=bytearray(old[4]) if isinstance(old[4],bytes) and len(old[4])==20224 else bytearray(20224)
        art=old[5]
        if needs:
            patch,raw,_=open_worker().analyze(path,sorted(needs))
            t.update(patch)
            for k,(i,j) in BLOCKS.items():
                if k in needs:
                    vec[i*4:j*4]=raw[i*4:j*4]
        vec=bytes(vec)
    else:
        t,vec,art=open_worker().analyze(path)
    if missing(json.dumps(t),vec)[1]:
        raise ValueError('Incomplete analysis')
    stat=path.stat()
    if (stat.st_mtime_ns,stat.st_size)!=(stamp,size):
        raise ValueError('File changed during analysis')
    with db:
        put(db,folder,path,stamp,size,uid,t,vec,art)


def scan(db,open_worker,stop,update):
    errors=[]
    work=[]
    completed={}
    skipped=ready=0
    for folder,root in db.execute("select id,path from folders where enabled"):
        try:
            files,stale=inventory(db,folder,Path(root))
        except OSError:
            errors.append(root+' · Folder unavailable')
            continue
        skipped+=sum(v is None for v in files.values())
        work.extend((folder,Path(p)) for p,v in sorted(files.items()) if v is not None)
        with db:
            db.executemany('delete from files where folder=? and path=?',((folder,p) for p in stale))
    for j,(folder,path) in enumerate(work):
        if stop.is_set():
            break
        update(j,len(work),path.name,completed.copy())
        try:
            analyze_file(db,folder,path,open_worker)
            ready+=1
            completed[folder]=completed.get(folder,0)+1
        except Exception as e:
            errors.append(f'{path.name} · {e}')
            if isinstance(e,(RuntimeError,BrokenPipeError)):
                raise
    return ready,skipped,errors


# Reference quantiles from the original collection. Reserve 2% at either end
# instead of clipping the closest matches into a single score.
def scale(x,low,high):
    return np.interp(x,[-1.,low,high,1.],[0.,.02,.98,1.]).astype('f4')


def unit(x):
    return np.ascontiguousarray(x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-8))


class Index:
    def __init__(self,db,home):
        self.items=[]
        vectors=[]
        cache=home.resolve()/'covers'
        cache.mkdir(exist_ok=True)
        for path,uid,meta,raw,art in db.execute("""select f.path,uid,metadata,vectors,art from files f
                join folders d on f.folder=d.id where enabled order by f.path"""):
            file=Path(path)
            t,needs=missing(meta,raw)
            if needs or not valid_id(uid) or not file.is_file():
                continue
            t.update(uid=uid,name=file.stem,url=file.as_uri())
            if isinstance(art,bytes) and art:
                image=cache/(hashlib.sha256(art).hexdigest()+'.jpg')
                if not image.exists():
                    image.write_bytes(art)
                t['art']=image.as_uri()
            vectors.append(np.frombuffer(raw,'<f4'))
            self.items.append(t)
        if not vectors:
            return
        track,style,groove,early,middle,late=np.split(np.stack(vectors),[512,1792,1984,3008,4032],axis=1)
        self.track=unit(track)
        self.style=unit(style)
        self.groove=unit(groove)
        self.mean=unit((early+middle+late)/3)
        self.early=unit(early)
        self.late=unit(late)

    def similarities(self,i,reverse=False):
        if not 0<=i<len(self.items):
            raise IndexError(i)
        def compare(matrix,low,high):
            return scale(matrix@matrix[i],low,high)
        sound=.7*compare(self.track,.86815190,.98610950)+.1*compare(self.style,.73210895,.97398436)+.2*compare(self.mean,.59954715,.89285713)
        direction=self.late@self.early[i] if reverse else self.early@self.late[i]
        timbre=.8*sound+.2*scale(direction,.47592674,.86150824)
        rhythm=compare(self.groove,.61297023,.96705985)
        return base64.b64encode(np.stack([timbre,rhythm]).astype('<f4').tobytes()).decode()
