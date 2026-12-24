# Third-party models

The Windows release contains model weights that are **not** covered by this
repository. They are redistributed for non-commercial use only.

| Files in `Analyse/Modelle` | Source | License |
|---|---|---|
| `muq-mid.onnx`, `filters.npz` | [MuQ-large-msd-iter](https://huggingface.co/OpenMuQ/MuQ-large-msd-iter), Tencent AI Lab. Modified: exported to ONNX up to the middle layer, Mel filters saved separately | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| all other `.onnx` files | [Essentia models](https://essentia.upf.edu/models.html), Music Technology Group, Universitat Pompeu Fabra. Unmodified | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), see also their [licensing page](https://essentia.upf.edu/licensing_information.html) |

The analysis setup installs [Essentia](https://essentia.upf.edu) (AGPLv3) from
PyPI into WSL. Commercial use of the models or Essentia needs a license from
their authors.
