# Violin Pro

Hand-controlled virtual instrument: webcam + [MediaPipe Hands](https://developers.google.com/mediapipe/solutions/vision/hand_landmarker) drive MIDI notes through [FluidSynth](https://www.fluidsynth.org/) (General MIDI soundfont).

## Features

- **Right hand:** number of extended fingers selects instrument (violin, cello, flute, guitar, piano). Index fingertip height sets channel volume.
- **Left hand:** index finger up “un-mutes”; vertical position maps pitch in C major; other extended fingers build wider chords; subtle vertical motion adds vibrato (MIDI CC 1).
- **Quit:** press `q` while the preview window is focused.

## Requirements

- Python 3.9 or newer (3.10+ is fine).
- A webcam.
- A **SoundFont 2** file named `FluidR3_GM.sf2` in the project directory (same folder as `violin_pro.py`), or change the `SOUNDFONT` path in the script.  
  The FluidR3 GM soundfont is widely available (e.g. Linux `fluid-soundfont-gm`, or search for `FluidR3_GM.sf2`). This repo does not include soundfonts (size and licensing vary).
- **FluidSynth native library** on your system. The `pyfluidsynth` package needs a working FluidSynth install (DLL on Windows, shared library on Linux/macOS). See [pyfluidsynth](https://github.com/nwhitehead/pyfluidsynth#installation).

### Windows audio driver note

The script uses `driver="dsound"` for FluidSynth. If audio fails to start, you may need to install FluidSynth for Windows or try another driver supported by your FluidSynth build (consult pyfluidsynth / FluidSynth docs).

## Setup

```bash
git clone <your-repo-url>
cd <your-cloned-repo-folder>
python -m venv .venv
```

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Place `FluidR3_GM.sf2` next to `violin_pro.py` (or edit `SOUNDFONT` in `violin_pro.py`).

## Run

```bash
python violin_pro.py
```

Ensure good lighting and keep your hands in frame. MediaPipe labels hands as “Left” / “Right” from the **camera’s** point of view; the preview is mirrored for a natural selfie view.

## License

Add your preferred license here. Third-party assets (soundfonts) are not included and may have their own terms.
