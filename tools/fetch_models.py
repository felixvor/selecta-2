"""Fetch only the six Essentia models used by the desktop ranking."""
from pathlib import Path
import urllib.request, hashlib
paths = """feature-extractors/discogs-effnet/discogs-effnet-bsdynamic-1
feature-extractors/discogs-effnet/discogs_track_embeddings-effnet-bs64-1
feature-extractors/musicnn/msd-musicnn-1
classification-heads/deam/deam-msd-musicnn-2
classification-heads/mood_aggressive/mood_aggressive-discogs-effnet-1
classification-heads/mood_relaxed/mood_relaxed-discogs-effnet-1""".splitlines()
directory = Path(__file__).resolve().parents[1]/'local/windows-models'
directory.mkdir(exist_ok=True, parents=True)
for path in paths:
    out = directory/(path.split('/')[-1]+'.onnx')
    if not out.exists():
        data = urllib.request.urlopen("https://essentia.upf.edu/models/"+path+'.onnx', timeout=60).read()
        if len(data)<50000 or data.startswith(b'<'):
            raise ValueError(path)
        out.write_bytes(data)
    print(out.name, hashlib.sha256(out.read_bytes()).hexdigest(), flush=True)
