"""Selecta for Windows. Offline search and playback, optional WSL2 CUDA worker."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import traceback
import time
import webview
from win_library import database,Index,scan,folder_stats

FROZEN=getattr(sys,'frozen',False)
BASE=Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
RES=Path(__file__).resolve().parent
HOME=BASE/'Daten' if FROZEN else BASE/'local/desktop-data'
ENGINE=BASE/('Analyse' if FROZEN else 'engine')
PACK=ENGINE/'Modelle' if FROZEN else BASE/'local/windows-models'
MANIFEST=(RES if FROZEN else ENGINE)/'models-win.json'
WSL=['wsl.exe','--exec','bash','gpu.sh']
HIDDEN=subprocess.CREATE_NO_WINDOW


def unblock():
    """Windows marks files from a downloaded ZIP, and .NET then refuses to load the window DLLs."""
    for root in (RES,ENGINE):
        for p in root.rglob('*'):
            try:
                os.remove(f'{p}:Zone.Identifier')
            except OSError:
                pass


def check_pack():
    for name,digest in json.loads(MANIFEST.read_text()).items():
        with (PACK/name).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                raise RuntimeError(f'Damaged model · {name}. Extract the package again.')


class Worker:
    def __init__(self,cpu=False):
        check_pack()
        self.log=(HOME/'gpu.log').open('w',encoding='utf-8')
        self.p=subprocess.Popen(WSL+['run','cpu' if cpu else 'gpu'],cwd=ENGINE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=self.log,creationflags=HIDDEN,text=True,encoding='utf-8',errors='replace')
        try:
            self.info=self.read()['info']
        except Exception:
            self.close()
            raise

    def read(self):
        for line in self.p.stdout:
            if line.startswith('SELECTA '):
                obj=json.loads(line[8:])
                if 'fatal' in obj:
                    raise RuntimeError(obj['fatal'])
                if 'error' in obj:
                    raise ValueError(obj['error'])
                return obj
        self.log.flush()
        tail=(HOME/'gpu.log').read_text(encoding='utf-8',errors='replace')[-350:]
        raise RuntimeError('Analysis unavailable. Run setup. '+tail)

    def analyze(self,path,needs=None):
        self.p.stdin.write(json.dumps(dict(path=str(path),needs=needs))+'\n')
        self.p.stdin.flush()
        item=self.read()
        return item['meta'],base64.b64decode(item['vec']),base64.b64decode(item['art'])

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.terminate()
        self.log.close()


class App:
    def __init__(self):
        self._stop=threading.Event()
        self._lock=threading.Lock()
        self._index=None
        self._status=dict(busy=False,message='Ready',gpu='',revision=0)
        self._window=None

    def catalog(self):
        db=database(HOME)
        try:
            index=Index(db,HOME)
            self._index=index
            return index.items
        finally:
            db.close()

    def compare(self,start,goal):
        idx=self._index
        return [idx.similarities(start),idx.similarities(goal,True) if goal is not None else None]

    def status(self):
        return self._status.copy()

    def devices(self):
        def probe(command):
            try:
                result=subprocess.run(command,cwd=ENGINE,stdin=subprocess.DEVNULL,
                    capture_output=True,timeout=12,creationflags=HIDDEN)
                if result.returncode==0:
                    return result.stdout.decode('utf-8','replace').strip()
            except (OSError,subprocess.TimeoutExpired):
                pass
            return ''
        query=['nvidia-smi','--query-gpu=name','--format=csv,noheader','-i','0']
        gpu=probe(query)
        state=probe(WSL+['status'])
        return dict(gpu=gpu or next((l[5:] for l in state.splitlines() if l.startswith('card=')),''),
                    cuda='cuda-ok' in state,cpu='cpu-ok' in state,wsl='wsl-ok' in state,
                    models=all((PACK/f).is_file() for f in json.loads(MANIFEST.read_text())))

    def folders(self):
        db=database(HOME)
        try:
            return folder_stats(db)
        finally:
            db.close()

    def reveal_database(self):
        subprocess.Popen(f'explorer.exe /select,"{HOME / "library.sqlite"}"')

    def folder(self,action,i=None):
        if not self._lock.acquire(False):
            return False
        db=database(HOME)
        try:
            with db:
                if action=='toggle':
                    db.execute('update folders set enabled=1-enabled where id=?',(i,))
                elif action=='remove':
                    db.execute('delete from folders where id=?',(i,))
                elif action in ('add','move'):
                    paths=self._window.create_file_dialog(webview.FileDialog.FOLDER)
                    if not paths:
                        return False
                    root=Path(paths[0]).resolve()
                    if not root.is_dir() or len(root.drive)!=2:
                        raise ValueError('Choose a folder on a local drive.')
                    if action=='add':
                        db.execute('insert or ignore into folders(path) values(?)',(str(root),))
                    else:
                        # Verify audio content before reusing a vector after a laptop move.
                        from fingerprint import fingerprint
                        rows=list(db.execute('select path,uid from files where folder=?',(i,)))
                        replacements=[]
                        for old,uid in rows:
                            new=root/Path(old).name
                            if not new.is_file() or fingerprint(new)[3]!=uid:
                                raise ValueError('Missing or mismatched audio · '+new.name)
                            replacements.append((str(new),new.stat().st_mtime_ns,new.stat().st_size,i,old))
                        db.executemany('update files set path=?,stamp=?,size=? where folder=? and path=?',replacements)
                        db.execute('update folders set path=? where id=?',(str(root),i))
                else:
                    raise ValueError(action)
            return True
        finally:
            db.close()
            self._lock.release()

    def setup(self,cpu=False):
        os.startfile(str(ENGINE/'GPU-Setup.cmd'),arguments='cpu' if cpu else 'gpu')

    def cancel(self):
        self._stop.set()

    def start(self,mode,cpu=False):
        if mode!='scan' or not self._lock.acquire(False):
            return False
        self._stop.clear()
        self._status.update(busy=True,failure=False,message='Checking files …',gpu='',done=0,total=0,completed={})
        threading.Thread(target=self._job,args=(mode,cpu),daemon=True).start()
        return True

    def _job(self,mode,cpu=False):
        worker=None
        try:
            def open_worker():
                nonlocal worker
                if worker is None:
                    worker=Worker(cpu)
                    self._status.update(gpu=worker.info)
                return worker
            if mode=='check':
                open_worker()
                self._status.update(message='Device test passed · 7 models')
            else:
                db=database(HOME)
                start=time.monotonic()
                def update(j,n,title,completed):
                    eta=round((time.monotonic()-start)/j*(n-j)/60) if j else None
                    self._status.update(done=j,total=n,completed=completed,message=f'{j+1}/{n} · {title}'+
                        (f' · about {eta} min left' if eta else ''))
                try:
                    ready,skipped,errors=scan(db,open_worker,self._stop,update)
                finally:
                    db.close()
                msg='Stopped' if self._stop.is_set() else 'Done'
                msg+=f' · {ready} analyzed · {skipped} up to date · {len(errors)} errors'
                if errors:
                    (HOME/'errors.txt').write_text('\n'.join(errors),encoding='utf-8')
                    msg+=' · '+errors[0]+' · '+str(HOME/'errors.txt')
                self._status.update(message=msg)
        except Exception as e:
            self._status.update(message='Stopped · '+str(e),gpu='',failure=True)
            (HOME/'errors.txt').write_text(traceback.format_exc(),encoding='utf-8')
        finally:
            try:
                if worker:
                    worker.close()
            finally:
                self._status.update(busy=False,revision=self._status['revision']+int(mode!='check'))
                self._lock.release()


def main():
    HOME.mkdir(exist_ok=True,parents=True)
    if FROZEN:
        unblock()
    api=App()
    if '--gpu-test' in sys.argv:
        api._lock.acquire()
        api._job('check', '--cpu' in sys.argv)
        (HOME/'test.json').write_text(json.dumps(api.status()))
        return
    url=(RES/'desktop.html' if FROZEN else BASE/'local/ui/desktop.html').as_uri()
    window=webview.create_window('Selecta 2',url,js_api=api,width=1400,height=900,
        min_size=(850,540),background_color='#101216',hidden='--test' in sys.argv)
    api._window=window
    def test():
        try:
            for _ in range(160):
                if window.evaluate_js('window.desktopReady===true'):
                    break
                time.sleep(.25)
            window.evaluate_js("if(!document.querySelector('#library').open)document.querySelector('#manage').click()")
            for _ in range(80):
                if window.evaluate_js("!!hw && !checking"):
                    break
                time.sleep(.25)
            result=window.evaluate_js("""({devices:hw,hardware:document.querySelector('#hardware').textContent,
                ready:window.desktopReady,rows:document.querySelectorAll('#list .row').length,
                name:document.querySelector('#current .line')?.textContent,error:document.querySelector('#progress').textContent})""")
            (HOME/'test.json').write_text(json.dumps(result))
        finally:
            window.destroy()
    webview.start(test if '--test' in sys.argv else None,gui='edgechromium',private_mode=False,storage_path=str(HOME/'webview'))


if __name__=='__main__':
    try:
        main()
    except Exception:
        (BASE/'selecta-error.txt').write_text(traceback.format_exc(),encoding='utf-8')
        raise
