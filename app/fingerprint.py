"""Local MP3 audio identities for cache invalidation and duplicate grouping."""
from pathlib import Path
import sqlite3,hashlib,sys
from concurrent.futures import ThreadPoolExecutor

def fingerprint(f):
    stat=f.stat()
    with f.open('rb') as stream:
        header=stream.read(10)
        offset=0
        if header[:3]==b'ID3' and len(header)==10:
            offset=10+sum((v&127)<<(7*(3-i)) for i,v in enumerate(header[6:10]))
        end=stat.st_size
        if end>128:
            stream.seek(-128,2)
            if stream.read(3)==b'TAG':end-=128
        if end<=offset:raise ValueError(f.name)
        stream.seek(offset)
        digest=hashlib.sha256()
        while stream.tell()<end:
            data=stream.read(min(1024*1024,end-stream.tell()))
            if not data:raise IOError(f.name)
            digest.update(data)
    if f.stat().st_mtime_ns!=stat.st_mtime_ns:raise ValueError('Track changed during scan')
    return f.name,stat.st_mtime_ns,stat.st_size,digest.hexdigest()
if __name__=='__main__':
    P=Path(sys.argv[1])
    db=sqlite3.connect('local/identity.sqlite')
    db.execute('create table if not exists files(name text primary key,stamp integer,size integer,sha text)')
    seen={k:(s,n) for k,s,n in db.execute('select name,stamp,size from files')}
    files=sorted(P.glob('*.mp3'))
    todo=[f for f in files if '--verify' in sys.argv or seen.get(f.name)!=(f.stat().st_mtime_ns,f.stat().st_size)]
    with ThreadPoolExecutor(3) as pool, db:
        db.executemany('insert or replace into files values(?,?,?,?)',pool.map(fingerprint,todo))
    print(len(todo),'audio hashes updated',flush=True)
