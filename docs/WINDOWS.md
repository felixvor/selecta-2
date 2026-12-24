# Selecta 2 for Windows x64

Extract the entire ZIP into a writable folder and open Selecta.exe. WebView2 Runtime is required. The package includes models and excludes personal tracks and library data.

1. Open Library and click Add folder. Selecta reads MP3s directly inside each checked folder. Uncheck a folder to exclude it from search and analysis while keeping its results.
2. Selecta uses an NVIDIA GPU when available. Turn off GPU acceleration to use the slower CPU. Both modes use the same Float32 models and preprocessing. GPU mode never switches to CPU automatically.
3. If prompted, click Set up GPU or Set up CPU. Setup uses Ubuntu in WSL 2. If you install Ubuntu, restart Windows if prompted, open Ubuntu, create a user and run setup again. Initial setup needs internet, about 2 GB of downloads for CUDA and several GB of free space. Ubuntu may ask for your password to install FFmpeg. After the automatic device test, close the setup window and click Check again.
4. Click Start analysis to check the selected folders. Selecta analyzes new and changed files and repairs missing or invalid analysis values. Stop after this track keeps completed results. Errors are logged in Daten/errors.txt. Search and preview work offline without WSL.
5. Show database selects Daten/library.sqlite in File Explorer. All music folders share this database next to Selecta.exe. To move Selecta, close it and copy the app including Daten. Move your MP3s separately. If a folder is unavailable, choose Locate folder. The original file names and audio must match. The red trash button removes the folder and its analysis from Selecta after confirmation. It leaves MP3s untouched.

Model sources and terms for personal use
https://essentia.upf.edu/models.html
https://huggingface.co/OpenMuQ/MuQ-large-msd-iter
https://github.com/tencent-ailab/MuQ

MuQ and Essentia weights are subject to their respective licenses. Review the authors’ terms before distribution or commercial use. The included MuQ model is an ONNX export through the middle layer. The executable is unsigned.
