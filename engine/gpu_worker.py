"""Private line protocol from the Windows library process to the WSL2 worker."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import traceback
from win_audio import Analyzer, np


def emit(**data):
    print("SELECTA "+json.dumps(data,allow_nan=False),flush=True)


def ready():
    root=Path('Modelle') if Path('Modelle').is_dir() else Path('../local/windows-models')
    if 'setup' in sys.argv:
        for name,digest in json.loads(Path('models-win.json').read_text()).items():
            with (root/name).open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                    raise RuntimeError('Damaged model · '+name)
    cpu='cpu' in sys.argv
    gpu='CPU' if cpu else subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader','-i','0'],text=True).strip()
    model=Analyzer(root,cpu)
    # Force real execution on all seven CUDA sessions before accepting the first file.
    batch=np.zeros((64,128,96),dtype='f4')
    eff=model.run('discogs-effnet',batch)
    music=model.run('msd-musicnn',batch[:1].repeat(2,axis=1)[:,:187])
    outputs=[eff,music,model.run('discogs_track',batch),model.run('deam',music),
             model.run('mood_aggressive',eff),model.run('mood_relaxed',eff),
             model.muq(np.zeros((3,288000),dtype='f4'))]
    if not all(np.isfinite(v).all() for v in outputs):
        raise RuntimeError('Invalid device test results')
    emit(info='CPU · Float32' if cpu else gpu+' · CUDA · Float32')
    return model


if __name__=='__main__':
    try:
        model=ready()
        if 'setup' not in sys.argv:
            for line in sys.stdin:
                request=json.loads(line)
                path=Path(subprocess.check_output(['wslpath','-u',request['path']],text=True).strip())
                try:
                    meta,vec,art=model.analyze(path,request.get('needs'))
                    emit(meta=meta,vec=base64.b64encode(vec).decode(),art=base64.b64encode(art or b'').decode())
                except Exception as e:
                    traceback.print_exc(file=sys.stderr)
                    if 'onnxruntime' in type(e).__module__ or 'CUDA' in str(e):
                        raise
                    emit(error=str(e))
    except Exception as e:
        emit(fatal=str(e))
        raise
