"""Build the portable Windows app and a clean laptop ZIP without personal data."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

os.chdir(Path(__file__).resolve().parents[1])
local=Path('local')
ui=local/'ui'
ui.mkdir(exist_ok=True)
def read(name):
    return Path(name).read_text(encoding='utf-8')
html=read('app/index.html')
html=html.replace('</head>','<link rel="stylesheet" href="desktop.css"></head>')
html=html.replace('<button id="guide"', '<button id="manage">Library</button><button id="guide"')
html=html.replace('<script src="local/data.js"></script><script src="local/media.js"></script>',
                  read('app/desktop-panel.html')+'<script src="desktop.js"></script>')
(ui/'desktop.html').write_text(html,encoding='utf-8')
for name in ['app/desktop.js','app/desktop.css','app/style.css','app/app.js','app/player.js','app/score.js','engine/models-win.json']:
    shutil.copyfile(name,ui/Path(name).name)
if '--ui' in sys.argv:
    sys.exit(0)
dist=local/'dist'
app=dist/'Selecta'
if '--package' not in sys.argv:
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onedir',
        '--name','Selecta','--specpath','local/spec','--workpath','local/build','--distpath',str(dist),
        '--add-data',str(ui.resolve())+':.','--exclude-module','scipy','--exclude-module','tkinter',
        '--exclude-module','onnxruntime','--exclude-module','PIL','app/desktop.py'],check=True)
release=local/'Selecta 2'
release.mkdir(exist_ok=True)
shutil.copytree(app,release,dirs_exist_ok=True)
engine=release/'Analyse'
models=engine/'Modelle'
models.mkdir(exist_ok=True,parents=True)
for name in ['win_audio.py','features.py','gpu_worker.py','gpu.sh','GPU-Setup.cmd','models-win.json',
             'cpu-requirements.txt','gpu-requirements.txt']:
    if name.endswith('.sh'):
        (engine/name).write_bytes(read('engine/'+name).encode())
    else:
        shutil.copyfile('engine/'+name,engine/name)
for name,digest in json.loads(read('engine/models-win.json')).items():
    source=local/'windows-models'/name
    with source.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==digest
    shutil.copyfile(source,models/name)
shutil.copyfile('docs/WINDOWS.md',release/'Readme.txt')
shutil.copyfile('NOTICE.md',release/'NOTICE.txt')
if (release/'Liesmich.txt').exists():
    shutil.copyfile('docs/WINDOWS.md',release/'Liesmich.txt')
with zipfile.ZipFile(local/'Selecta-2-Windows-x64.zip','w',zipfile.ZIP_STORED) as archive:
    for root in [release/'Selecta.exe', release/'_internal',engine,release/'Readme.txt',release/'NOTICE.txt']:
        for p in ([root] if root.is_file() else root.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                archive.write(p,p.relative_to(local))
print('Windows build complete')
