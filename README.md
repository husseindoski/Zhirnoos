<div align="center">

# Zhirnoos ژیرنووس

**Automatic subtitles — transcribe & translate in 90+ languages**
**After Effects panel + Windows desktop app**

by **Hussein Doski** — Barro Agency | ArtView UI

[⬇️ Download the latest version](../../releases/latest) ·
[کوردی](README_Kurdish.txt) ·
[عربي](README_Arabic.txt)

</div>

---

## ✨ Features

- 🎙️ **Transcribe** — write exactly what is said, in the same language
- 🌐 **Translate** — subtitles in another language (incl. Kurdish Sorani & Kurmanji)
- ⏱️ **Accurate sync** — subtitles start on the first spoken word
- 🧹 **No fake credits** — removes Whisper "ghost" lines like *"Subtitles by…"*
- 🎬 **After Effects panel** — captions as editable text layers, 5 animations, RTL support,
  one-click rebuild & remove
- 🖥️ **Desktop app** — full subtitle styling with live preview, burn subtitles into video
- 📄 Exports **SRT · ASS · VTT · TXT · JSON** and subtitled **MP4**
- 🗣️ Interface in **English · عربي · کوردی**
- 🔒 Runs on your PC — transcription works offline after the first run, no API key

---

## ⬇️ Download & install (no Python needed)

1. Go to **[Releases](../../releases/latest)** and download `Zhirnoos_Windows.zip`
2. Unzip it. You get:
   ```
   Zhirnoos.jsx
   Zhirnoos\
      Zhirnoos.exe
      _internal\
   ```

### After Effects panel
1. Close After Effects.
2. Copy **`Zhirnoos.jsx`** and the **`Zhirnoos`** folder into
   `C:\Program Files\Adobe\Adobe After Effects (version)\Support Files\Scripts\ScriptUI Panels\`
3. In After Effects: **Edit → Preferences → Scripting & Expressions** →
   turn on **Allow Scripts to Write Files and Access Network**
4. Restart After Effects → **Window → Zhirnoos.jsx**

### Desktop app
Double-click **`Zhirnoos\Zhirnoos.exe`**.
If Windows says *"Windows protected your PC"* → **More info → Run anyway**.

> The first run downloads the speech model once (~1.5 GB). After that, **Transcribe works offline**.
> **Translate** always needs internet.

---

## ▶️ How to use

**After Effects**
1. Select your footage layer → **Detect Selected Layer**
2. Choose **Transcribe** or **Translate**, the audio language (or *Auto*) and caption language
3. Set subtitle settings and caption style
4. Click **Transcribe + Build Captions**
5. Changed your mind about the style? **Rebuild Captions** — no new transcription needed

**Desktop app**
1. Drop a video/audio file
2. Choose mode, languages and **🎨 Subtitle Style**
3. Optional: **Burn into Video**
4. Press **▶ Start**

Full guide: [English](README_English.txt) · [کوردی](README_Kurdish.txt) · [عربي](README_Arabic.txt)

---

## 🛠️ Build from source (for developers)

Requirements: Windows, [Python 3.11+](https://www.python.org), `ffmpeg.exe`

**Run directly**
```
pip install -r requirements.txt
```
Then double-click `Zhirnoos.pyw`. The After Effects panel also uses `Zhirnoos.pyw`
automatically when no `Zhirnoos` folder is next to it.

**Build `Zhirnoos.exe`**
1. Put `Zhirnoos.pyw`, `Zhirnoos.ico`, `ffmpeg.exe` and `Build_Zhirnoos.bat` in one folder
   (not inside Program Files)
2. Double-click `Build_Zhirnoos.bat` → press **L**
3. The result is in `dist\Zhirnoos`

---

## 📁 Files

| File | What it is |
|---|---|
| `Zhirnoos.pyw` | Desktop app + transcription engine (source) |
| `Zhirnoos.jsx` | After Effects ScriptUI panel |
| `Build_Zhirnoos.bat` | One-click builder for `Zhirnoos.exe` |
| `README_English.txt` · `README_Kurdish.txt` · `README_Arabic.txt` | Install & usage guides |

---

## ⚠️ Known limits

- Windows only (macOS not supported yet)
- Kurdish Sorani speech recognition needs the Full (F) build. The Light build can still translate INTO Kurdish.
- The first run downloads the speech model once (internet needed one time). After that, Transcribe works offline.
- Translate mode uses Google Translate, so it needs internet every time.

---

## 📩 Contact

Instagram: [@husseindoski](https://www.instagram.com/husseindoski) ·
[@barroagency](https://www.instagram.com/barroagency) ·
[@artview.ui](https://www.instagram.com/artview.ui)

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the open-source projects Zhirnoos uses.
