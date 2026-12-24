"""Build-time only. Export the exact hidden-state readout used in muq_features.py."""
from pathlib import Path
import os, sys
os.chdir(Path(__file__).resolve().parents[1])
sys.path.append('local/export-deps')
from muq import MuQ
import torch, numpy as np
from torchaudio.transforms import MelSpectrogram
torch.set_num_threads(3)
local=Path.home()/'.local/share/selecta2-models/muq'
model=MuQ.from_pretrained(str(local) if local.is_dir() else 'OpenMuQ/MuQ-large-msd-iter').eval()
mel=model.model.preprocessor_melspec_2048.mel_stft
print(mel,mel.spectrogram.__dict__.keys(),flush=True)
class Mid(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.net=model
    def forward(self,x):
        h=self.net(x,output_hidden_states=True).hidden_states
        return h[len(h)//2].mean(1)
mid=Mid().eval()
out=Path('local/windows-models')
with torch.no_grad():
    torch.manual_seed(42)
    wav=torch.randn(3,288000)*.05
    ref=mid(wav)
    # Keep the FFT in NumPy. Save the original Mel filters and Hann window.
    spec=mel.spectrogram
    print(spec.n_fft,spec.hop_length,spec.power,spec.center,spec.pad_mode,spec.normalized,flush=True)
    spec_input=mel(wav)
    np.savez(out/'filters.npz',window=spec.window.numpy(),filters=mel.mel_scale.fb.numpy())
    np.savez('local/muq-validation.npz',wav=wav.numpy(),ref=ref.numpy())
    mel.forward=lambda x:x
    print('shape',spec_input.shape,flush=True)
    torch.testing.assert_close(mid(spec_input),ref)
    torch.onnx.export(mid,spec_input,str(out/'muq-mid.onnx'),opset_version=17,
                      input_names=['mel'],output_names=['mid'],dynamo=False)
