# ◤ SELECTA 2 ◢

A Windows app for set preparation and DJing: finds the right next track, or
the track that gets you from A to B. One track as the query, your own MP3
folders as the answer, ranked by audio embeddings, groove, BPM, key, energy and
release date. The successor to [SELECTA](https://github.com/felixvor/selecta),
with a graphical interface, waveform preview and weights you can change live.

![Ranking for the current track](docs/ranking.png)

- **Your music, wherever it came from.** SELECTA listens to the audio signal,
  not to catalog metadata.
- **Local and offline.** Analysis, search and playback run on your machine. No
  cloud, no account. Your MP3s are only read.
- **Transparent.** Every column shows how well a criterion matches, and you
  decide how much it counts.
- **Hear it right there.** Click any waveform to preview from that point.
- **A to B.** Set a destination and get bridge tracks, with a slider that leans
  the list towards the start or the destination.

SELECTA 2 does not talk to your DJ software or hardware: you pick the current
track yourself.

## Requirements

- Windows 10/11 x64 with the
  [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)
  (preinstalled on Windows 11)
- For analyzing new tracks: WSL 2 with Ubuntu, internet for the one-time setup
  and several GB of free disk space
- An NVIDIA GPU is recommended. Without one, analysis runs on the CPU and a
  large library can take hours

Search and preview of already analyzed tracks need neither WSL nor internet.

## Setup (Windows)

1. Download `Selecta-2-Windows-x64.zip` from the
   [latest release](https://github.com/felixvor/selecta-2/releases/latest)
   (~790 MB, models included).
2. Extract the **whole** ZIP into a writable folder and open `Selecta.exe`. The
   executable is unsigned, so SmartScreen may ask you to confirm
   (*More info → Run anyway*).
3. **Library → Add folder.** MP3 files directly inside the folder are used,
   subfolders are skipped.
4. **Set up GPU** (or **Set up CPU**) when prompted. This installs the analysis
   environment inside Ubuntu (about 2 GB of downloads for CUDA). If Ubuntu is
   missing, the setup window offers to install it: restart if asked, open
   Ubuntu once to create a user, then run the setup again. Click **Check
   again** when it is done.
5. **Start analysis.** It is resumable, and later runs only process new or
   changed files.

All results live in `Daten/library.sqlite` next to `Selecta.exe`. To move the
app, copy the folder including `Daten`.

![Music library and analysis](docs/library.png)

## Usage

Type to search, **Enter** takes a track as the current one, and the list shows
what fits next. Enter on a suggestion makes it the current track, **Back**
returns to the previous one.

| Key | Function |
|---|---|
| any letter, `/` | Search artist or title |
| `↑` `↓` | Navigate |
| `Enter`, double-click | Select track |
| `Shift` + `Enter` | Set a search result as destination |
| `Space`, click on cover | Preview / pause |
| click on waveform | Preview from there |
| `←` `→` | Seek ±10 s on a waveform, otherwise energy filter or destination priority |
| `Shift` + `←` `→` | Energy filter, also with a destination |
| `,` `.` | BPM filter |
| `1`–`6`, `+` `−` | Choose and change a ranking weight |
| `Esc` | Close, or clear the destination |
| `?` | Help |

### What the columns mean

| Column | Default weight | Meaning |
|---|---:|---|
| **Sound** | 35 % | Similarity of tone and production, including how the end of one track fits the start of the next |
| **Groove** | 20 % | Similarity of rhythmic accents |
| **BPM** | 15 % | Tempo distance |
| **Key** | 10 % | Steps on the circle of fifths. `*` marks a major/minor change, `~` an estimated key |
| **Energy** | 15 % | Estimated intensity from 0 to 100 |
| **Release** | 5 % | Newer tracks score higher, the score halves every 540 days |

**Score** is the weighted result out of 100. BPM and key come from your tags if
present and are estimated otherwise.

### A to B

![Bridge tracks between two tracks](docs/transition.png)

With a destination set, **Start** rates the step from the current track to the
suggestion and **End** the step from the suggestion to the destination. At the
centre position the weaker side counts 80 %, so a bridge has to work in both
directions. Move the slider to favour one side. This is a preference, not a
measured position on a path.

## How tracks are analyzed

| Data | Technology |
|---|---|
| Sound | [Discogs track and style embeddings](https://essentia.upf.edu/models.html) (Essentia, MTG-UPF) and [MuQ](https://github.com/tencent-ailab/MuQ) on three excerpts |
| Groove | Periodicity of onsets in three frequency bands |
| BPM, key | ID3 tags, otherwise Essentia RhythmExtractor2013 and KeyExtractor (`edmm`) |
| Energy | Mean of aggressive, not-relaxed and arousal model outputs |

Inference uses ONNX Runtime with Float32 models, on CUDA or CPU.

## Building from source

You need Python 3.14 on Windows. The model files are not part of the
repository: copy `Analyse/Modelle` from the release ZIP into
`local/windows-models`. (`tools/fetch_models.py` and `tools/export_muq.py` document where
they come from.)

```powershell
py -3.14 -m venv local\winenv
local\winenv\Scripts\activate
pip install -r requirements.txt
python tools\build_windows.py    # creates local\Selecta-2-Windows-x64.zip
```

To run without packaging: `python tools\build_windows.py --ui`, then
`python app\desktop.py`.

Tests and screenshots (need Node.js and Edge):

```powershell
python -m unittest discover -s tests
npm install --prefix tests
python tools\build_windows.py --ui
node tests\desktop_test.cjs
node tests\make_screens.cjs
```

## Layout

| Folder | Content |
|---|---|
| `app/` | Windows app: library, search, ranking, user interface |
| `engine/` | Audio analysis running in WSL (CUDA or CPU) |
| `tools/` | Build and model scripts |
| `tests/` | Tests and screenshot generator |

## Dependencies & license

The analysis uses [Essentia](https://essentia.upf.edu) (AGPLv3 or commercial).
The bundled Essentia and MuQ model weights are **non-commercial** only, see
[NOTICE.md](NOTICE.md).
