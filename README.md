# KekwTools

Small Windows app to batch convert or resize all images in a folder.

- **Convert** — all images / png / jpeg / webp in a folder → png, jpeg, webp or ico, into the same or another folder. Optionally deletes the originals (after each one converts successfully).
- **Resize** — all images / png / jpeg / webp in a folder to height × width, overwriting them in place. With *Original ratio* on, set one side and the other follows each image's proportions.

Only the chosen folder is processed, not subfolders. Name clashes get a number (`a.png`, `a (1).png`). Transparent images become white-backed in JPEG; icons are squared and capped at 256 px; animated GIFs keep only the first frame.

## Download

Grab `KekwTools.exe` from [Releases](../../releases). Needs Windows 10/11 (uses the built-in WebView2 runtime).

## Run from source

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install pillow pywebview pyinstaller
.\.venv\Scripts\python app.py
```

Build the .exe:

```powershell
.\.venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --name KekwTools --add-data "ui;ui" app.py
```

`core.py` holds the image processing (Pillow, no UI), `app.py` the pywebview window, `ui/index.html` the interface.
