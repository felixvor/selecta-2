"""GPU-only ONNX inference with the original Essentia and FFmpeg front ends."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',TF_CPP_MIN_LOG_LEVEL='3')
import subprocess
import base64
import io
import json
from pathlib import Path
import numpy as np
from features import read_existing_tags, note_to_openkey

def groove(x):
    if len(x)<8000:raise ValueError('Audio too short')
    frames=np.lib.stride_tricks.sliding_window_view(x,256)[::80]
    power=abs(np.fft.rfft(frames*np.hanning(256)))**2
    bands=np.array([v.mean(1) for v in np.split(power,[5,36],axis=1)])
    flux=np.maximum(np.diff(np.log1p(bands/(bands.mean(1,keepdims=True)*.04+1e-8)),axis=1),0)
    flux-=flux.mean(1,keepdims=True)
    ac=np.fft.irfft(abs(np.fft.rfft(flux,n=2*flux.shape[1]))**2)
    ac/=np.maximum(ac[:,:1],1e-9)
    # Choose the local quarter-note period from low-band onsets plus harmonics.
    grid=np.arange(34,68,.1)
    def lag(row,t): return np.interp(t,np.arange(len(row)),row)
    mean=(ac[0]*2+ac[1]+ac[2])/4
    period=grid[np.argmax(sum(lag(mean,grid*k) for k in (1,2,4,8)))]
    vec=np.concatenate([lag(row,period*np.arange(1,65)/16) for row in ac])
    return vec.astype('<f4'), round(6000/period, 1)


def music_mel(y):
    mel = np.linspace(0,15+np.log(8)*27/np.log(6.4),98)
    hz = np.where(mel<15, mel*200/3,1000*np.exp((mel-15)*np.log(6.4)/27))
    left,center,right = hz[:-2],hz[1:-1],hz[2:]
    freq = np.arange(257)[:,None]*16000/512
    filters = np.maximum(0,np.minimum((freq-left)/(center-left),(right-freq)/(right-center)))*2/(right-left)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y,256),512)[::256]
    power = abs(np.fft.rfft(frames*np.hanning(512).astype('f4')))**2
    return np.log10(1+10000*(power@filters.astype('f4'))).astype('f4')


def patches(mel, width, step):
    if len(mel)<width:
        mel = np.pad(mel, ((0,width-len(mel)),(0,0)))
    return np.lib.stride_tricks.sliding_window_view(mel,width,axis=0)[::step].transpose(0,2,1)


def cover(path):
    from PIL import Image, ImageOps
    from mutagen.id3 import ID3
    try:
        art = ID3(path).getall('APIC')[0]
        with Image.open(io.BytesIO(art.data)) as img:
            buf = io.BytesIO()
            ImageOps.fit(img.convert('RGB'),(128,128)).save(buf,format='JPEG',quality=84)
            return buf.getvalue()
    except Exception:
        return None


class Analyzer:
    def __init__(self, models, cpu=False):
        import onnxruntime as rt
        if not cpu and 'CUDAExecutionProvider' not in rt.get_available_providers():
            raise RuntimeError('ONNX Runtime without CUDA')
        if not cpu: rt.preload_dlls(directory='')
        opts=rt.SessionOptions()
        if not cpu: opts.add_session_config_entry('session.disable_cpu_ep_fallback','1')
        opts.intra_op_num_threads=3
        opts.inter_op_num_threads=1
        self.bank=np.load(models/'filters.npz')
        self.models={}
        for prefix in ['discogs_track','discogs-effnet','msd-musicnn','mood_aggressive','mood_relaxed','deam','muq-mid']:
            file=next(models.glob(prefix+'*.onnx'))
            session=rt.InferenceSession(str(file),opts,providers=['CPUExecutionProvider'] if cpu else [('CUDAExecutionProvider',{
                'use_tf32':'0','cudnn_conv_algo_search':'HEURISTIC','arena_extend_strategy':'kSameAsRequested'})])
            session.disable_fallback()
            if not cpu and session.get_providers()[0]!='CUDAExecutionProvider':
                raise RuntimeError(f'{prefix}: CUDA unavailable. Analysis stopped.')
            self.models[prefix]=session

    def run(self, name, x):
        session=self.models[name]
        inp=session.get_inputs()[0]
        n=inp.shape[0]
        out=[]
        for i in range(0,len(x),64):
            batch=x[i:i+64]
            if isinstance(n,int) and len(batch)<n:
                batch=np.pad(batch,[(0,n-len(batch))]+[(0,0)]*(batch.ndim-1))
            pred=session.run([session.get_outputs()[-1].name],{inp.name:np.ascontiguousarray(batch,dtype='f4')})[0]
            out.append(pred[:len(x)-i])
        return np.concatenate(out)

    def analyze(self,path,needs=None):
        from essentia.standard import MonoLoader, KeyExtractor, RhythmExtractor2013
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)]))
        if not 2<=duration<=3600:
            raise ValueError('Duration must be between 2 seconds and 60 minutes')
        def excerpt(start,seconds,rate):
            raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(start),'-i',str(path),'-t',str(seconds),'-vn','-ac','1','-ar',str(rate),'-f','f32le','-'])
            return np.frombuffer(raw,'<f4')
        full_scan=needs is None
        wanted=set(needs) if not full_scan else {'track','style','groove','muq','bpm','key','energy','release','wave'}
        meta={}
        vec=np.zeros(5056,dtype='<f4')
        if wanted & {'wave','track','style','energy'}:
            y=MonoLoader(filename=str(path),sampleRate=16000,resampleQuality=4)()
        if 'wave' in wanted:
            rms=np.sqrt((y[:len(y)//960*960].reshape(960,-1)**2).mean(1))
            if not np.isfinite(rms).all() or rms.max()<1e-6:
                raise ValueError('No usable signal')
            wave=base64.b64encode(np.clip(255*rms/rms.max(),0,255).astype('u1')).decode()
            meta['wave']=wave
        if 'groove' in wanted:
            vec[1792:1984],_=groove(excerpt(40 if duration>=50 else 0,165,8000))
        if wanted & {'bpm','key','release'}:
            tags=read_existing_tags(path)
            if 'release' in wanted:
                meta['release']=tags['year']
            try:
                bpm=float(tags['bpm'])
            except (TypeError,ValueError):
                bpm=0
            key=tags['key']
            if ('bpm' in wanted and not 0<bpm<1000) or ('key' in wanted and not key):
                full=MonoLoader(filename=str(path),sampleRate=44100)()
            if 'bpm' in wanted:
                if not 0<bpm<1000:
                    bpm=round(float(RhythmExtractor2013(method='multifeature')(full)[0]),1)
                if not 0<bpm<1000:
                    raise ValueError('Could not determine BPM')
                meta['bpm']=bpm
            if 'key' in wanted:
                if not key:
                    tonic,mode,_=KeyExtractor(profileType='edmm',sampleRate=44100)(full)
                    key=note_to_openkey(tonic,mode)
                meta.update(key=key,est=not tags['key'])
        if wanted & {'track','style','energy'}:
            mel=music_mel(y)
            segments=patches(mel,128,62)
        if 'track' in wanted:
            vec[:512]=self.run('discogs_track',segments).mean(0)
        if wanted & {'style','energy'}:
            eff=self.run('discogs-effnet',segments)
            if 'style' in wanted:
                vec[512:1792]=eff.mean(0)
        if 'energy' in wanted:
            agg,rel=[self.run('mood_'+k,eff)[:,0].mean() for k in ('aggressive','relaxed')]
            music=self.run('msd-musicnn',patches(mel,187,93))
            arousal=self.run('deam',music)[:,1].mean()
            energy=float((agg+1-rel+(arousal-1)/8)/3)
            meta['energy']=energy
        if 'muq' in wanted:
            chunks=[]
            for p in (.2,.5,.8):
                part=excerpt(max(0,p*duration-6),12,24000)[:288000]
                chunks.append(np.pad(part,(0,288000-len(part))))
            muq=self.muq(np.stack(chunks))
            vec[1984:]=muq.ravel()
        if not np.isfinite(vec).all() or not np.isfinite(meta.get('energy',0)):
            raise ValueError('Invalid model output')
        return meta,vec.tobytes(),cover(path) if full_scan else None

    def muq(self,chunks):
        frames=np.lib.stride_tricks.sliding_window_view(
            np.pad(chunks,((0,0),(1024,1024)),mode='reflect'),2048,axis=1)[:,::240]
        power=np.abs(np.fft.rfft(frames*self.bank['window']))**2
        mel=(power@self.bank['filters']).transpose(0,2,1)
        return self.run('muq-mid',mel)
