━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ZHIRNOOS ژیرنووس — Auto Subtitles
  Transcribe & Translate • 90+ languages
  by Hussein Doski — Barro Agency | ArtView UI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📦 WHAT'S IN THE ZIP
   Zhirnoos.jsx        → the After Effects panel
   Zhirnoos (folder)   → the engine + desktop app
        ├─ Zhirnoos.exe
        └─ _internal   (don't touch, don't separate it from the exe)

💻 REQUIREMENTS
   • Windows 10 or 11 (64-bit)
   • About 3 GB free disk space
   • Internet the FIRST time (to download the speech model)
     and whenever you use Translate mode
   • Nothing else to install — no Python, no ffmpeg


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 🎬 INSTALL — AFTER EFFECTS PANEL
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Close After Effects.
2. Unzip, then copy BOTH  Zhirnoos.jsx  and the  Zhirnoos  folder into:
   C:\Program Files\Adobe\Adobe After Effects (your version)\Support Files\Scripts\ScriptUI Panels\
   (Windows asks for permission → click Continue)
3. Open After Effects →
   Edit → Preferences → Scripting & Expressions →
   ✅ turn ON "Allow Scripts to Write Files and Access Network"
4. Restart After Effects.
5. Open the panel:  Window → Zhirnoos.jsx

It must look like this:
   ScriptUI Panels\
      Zhirnoos.jsx
      Zhirnoos\
         Zhirnoos.exe
         _internal\


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 🖥️ DESKTOP APP (no After Effects needed)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Double-click  Zhirnoos\Zhirnoos.exe
Tip: right-click Zhirnoos.exe → Send to → Desktop (create shortcut)

If Windows shows "Windows protected your PC":
→ click "More info" → "Run anyway"


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 ▶️ HOW TO USE — AFTER EFFECTS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Select your video/audio layer in the timeline
   → click  "Detect Selected Layer"
2. Mode:
   • Transcribe = write what is said, same language
   • Translate  = write it in another language
3. Audio language: choose it, or "Auto (Detect)"
   Caption language: choose it (Translate mode only)
4. Speech model: Turbo is best for most work
5. Subtitle settings: characters per subtitle, one or two lines,
   one layer or multiple layers, sync offset
6. Caption style: animation, font size, color, stroke, shadow, position
7. Click  "Transcribe + Build Captions"  and wait
   → captions appear as editable text layers named [CAPTION]

• Rebuild Captions = change style/animation without transcribing again
• Cancel = stop a running job
• Remove All Caption Layers = delete all [CAPTION] layers in the comp


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 ▶️ HOW TO USE — DESKTOP APP
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Drop a video or audio file in the box (or click Browse)
2. Output Folder: where files are saved (default: Desktop)
3. Choose Transcribe or Translate
4. Choose Audio language (or Auto) + Subtitle language
5. 🎨 Subtitle Style: font, size, colors, outline, shadow,
   background box, position, lines — with live preview
6. Burn Subtitles: "Burn into Video" creates a new MP4 with subtitles on it
7. Click  ▶ Start  → when done, click "Go to Export Folder"

You get: .srt  .ass  .vtt  .txt  (+ subtitled .mp4 if burn is on)
Works with: mp4 mkv mov avi webm m4v mxf mts / wav mp3 m4a aac flac ogg opus
Interface languages: English • عربي • کوردی (switch at the top of the app)


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 🌐 INTERNET — WHEN IS IT NEEDED?
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   First run ............ YES, once (downloads the speech model, about 1.5 GB)
   Transcribe ........... NO — works offline after the first run
   Translate ............ YES — always
   Burn into video ...... NO


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 🛠️ PROBLEMS?
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• "Engine not found" → the Zhirnoos folder is not next to Zhirnoos.jsx
• Nothing happens in AE → turn on "Allow Scripts to Write Files and
  Access Network" (Install step 3)
• First run looks stuck → it is downloading the model, wait a few minutes
• Translate fails → check your internet
• Kurdish SPEECH is not supported in this version
  (translating INTO Kurdish Sorani & Kurmanji works)

📩 Instagram: @husseindoski • @barroagency • @artview.ui
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
