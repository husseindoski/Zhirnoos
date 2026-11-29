// ============================================================
//  Zhirnoos (ژیرنووس)  v2.0 — Barro Agency - ArtView UI (Hussein Doski)
//
//  What's new in v2.0
//   • Mode switch: TRANSCRIBE (same language) or TRANSLATE
//   • Captions start on the first spoken word (engine sync fix)
//     and follow the footage layer's position/trim/stretch in the comp
//   • Fake credits removed ("Subtitles by…", "ترجمة نانسي قنقر", …)
//   • 92 languages, Auto-detect, speech model choice
//   • Rebuild Captions: restyle / re-animate without transcribing again
//   • Cancel button, clear error messages, Kurdish/Arabic file names OK
//   • Engine (first one found, next to this script):
//       1) Zhirnoos\Zhirnoos.exe   (PyInstaller --onedir build, recommended)
//       2) Zhirnoos.pyw            (runs with your installed Python — no exe needed)
//       3) Zhirnoos.exe            (single-file build)
// ============================================================

(function Zhirnoos(thisObj) {

    var VERSION = "2.0";

    // ── COLORS (ScriptUI 0-1 range) ───────────────────────────
    var C_GREEN = [0.682, 1.000, 0.369];   // #aeff5e
    var C_BLUE  = [0.251, 0.588, 0.957];   // #4096f4
    var C_RED   = [0.900, 0.250, 0.250];
    var C_GRAY  = [0.600, 0.600, 0.600];
    var C_WHITE = [1.000, 1.000, 1.000];

    // ── LANGUAGES  [name, can be audio language (1/0), RTL (1/0)] ──
    // Must match LANGUAGES in Zhirnoos.pyw (names are sent to the engine).
    var AUTO = "Auto (Detect)";
    var LANG_TABLE = [
        ["Afrikaans", 1, 0],
        ["Albanian", 1, 0],
        ["Amharic", 1, 0],
        ["Arabic", 1, 1],
        ["Armenian", 1, 0],
        ["Azerbaijani", 1, 0],
        ["Basque", 1, 0],
        ["Belarusian", 1, 0],
        ["Bengali", 1, 0],
        ["Bosnian", 1, 0],
        ["Bulgarian", 1, 0],
        ["Burmese", 1, 0],
        ["Catalan", 1, 0],
        ["Chinese (Simplified)", 1, 0],
        ["Chinese (Traditional)", 1, 0],
        ["Croatian", 1, 0],
        ["Czech", 1, 0],
        ["Danish", 1, 0],
        ["Dutch", 1, 0],
        ["English", 1, 0],
        ["Estonian", 1, 0],
        ["Filipino (Tagalog)", 1, 0],
        ["Finnish", 1, 0],
        ["French", 1, 0],
        ["Galician", 1, 0],
        ["Georgian", 1, 0],
        ["German", 1, 0],
        ["Greek", 1, 0],
        ["Gujarati", 1, 0],
        ["Haitian Creole", 1, 0],
        ["Hausa", 1, 0],
        ["Hebrew", 1, 1],
        ["Hindi", 1, 0],
        ["Hungarian", 1, 0],
        ["Icelandic", 1, 0],
        ["Indonesian", 1, 0],
        ["Italian", 1, 0],
        ["Japanese", 1, 0],
        ["Javanese", 1, 0],
        ["Kannada", 1, 0],
        ["Kazakh", 1, 0],
        ["Khmer", 1, 0],
        ["Korean", 1, 0],
        ["Kurdish (Kurmanji)", 0, 0],
        ["Kurdish (Sorani)", 1, 1],
        ["Lao", 1, 0],
        ["Latin", 1, 0],
        ["Latvian", 1, 0],
        ["Lithuanian", 1, 0],
        ["Luxembourgish", 1, 0],
        ["Macedonian", 1, 0],
        ["Malagasy", 1, 0],
        ["Malay", 1, 0],
        ["Malayalam", 1, 0],
        ["Maltese", 1, 0],
        ["Maori", 1, 0],
        ["Marathi", 1, 0],
        ["Mongolian", 1, 0],
        ["Nepali", 1, 0],
        ["Norwegian", 1, 0],
        ["Pashto", 1, 1],
        ["Persian", 1, 1],
        ["Polish", 1, 0],
        ["Portuguese", 1, 0],
        ["Punjabi", 1, 0],
        ["Romanian", 1, 0],
        ["Russian", 1, 0],
        ["Serbian", 1, 0],
        ["Sindhi", 1, 1],
        ["Sinhala", 1, 0],
        ["Slovak", 1, 0],
        ["Slovenian", 1, 0],
        ["Somali", 1, 0],
        ["Spanish", 1, 0],
        ["Swahili", 1, 0],
        ["Swedish", 1, 0],
        ["Tajik", 1, 0],
        ["Tamil", 1, 0],
        ["Tatar", 1, 0],
        ["Telugu", 1, 0],
        ["Thai", 1, 0],
        ["Turkish", 1, 0],
        ["Turkmen", 1, 0],
        ["Ukrainian", 1, 0],
        ["Urdu", 1, 1],
        ["Uyghur", 0, 1],
        ["Uzbek", 1, 0],
        ["Vietnamese", 1, 0],
        ["Welsh", 1, 0],
        ["Yiddish", 1, 1],
        ["Yoruba", 1, 0],
        ["Zulu", 0, 0]
    ];
    var AUDIO_LANGS = [AUTO], TARGET_LANGS = [], RTL = {};
    for (var li = 0; li < LANG_TABLE.length; li++) {
        if (LANG_TABLE[li][1]) AUDIO_LANGS.push(LANG_TABLE[li][0]);
        TARGET_LANGS.push(LANG_TABLE[li][0]);
        RTL[LANG_TABLE[li][0]] = LANG_TABLE[li][2] === 1;
    }

    var MODELS = [
        ["large-v3-turbo", "Turbo — fast + accurate"],
        ["large-v3",       "Large v3 — most accurate"],
        ["medium",         "Medium — lighter"]
    ];

    // ── ANIMATIONS  (None first, index 0 = None) ──────────────
    var ANIM_PRESETS = ["None (Static)", "Fade Up", "Scale Pop", "Slide In", "Cinematic Fade"];

    var FONT_SIZES = ["28", "32", "36", "42", "48", "54", "60", "72", "84", "96"];

    var FILL_COLOR_NAMES  = ["White", "Yellow", "Cyan", "Orange", "Pink", "Green"];
    var FILL_COLOR_VALUES = [
        [1.00, 1.00, 1.00], [1.00, 0.95, 0.00], [0.00, 1.00, 1.00],
        [1.00, 0.55, 0.00], [1.00, 0.35, 0.70], [0.68, 1.00, 0.37]
    ];

    var STROKE_NAMES  = ["None", "Black - Thin", "Black - Thick", "White - Thin"];
    var STROKE_VALUES = [
        { color: [0,0,0], width: 0 }, { color: [0,0,0], width: 2 },
        { color: [0,0,0], width: 5 }, { color: [1,1,1], width: 2 }
    ];

    // ── INFO DIALOG ───────────────────────────────────────────
    var INFO = {
        how_to:       "HOW TO USE",
        how_to_body:  "1.  Select your footage layer and click Detect Selected Layer.\n" +
                      "2.  Choose Transcribe (same language) or Translate.\n" +
                      "3.  Choose the audio language (or Auto) and, for Translate, the caption language.\n" +
                      "4.  Set subtitle settings and caption style.\n" +
                      "5.  Press Transcribe + Build Captions and wait.\n" +
                      "6.  Changed the style? Press Rebuild Captions — no new transcription needed.\n" +
                      "7.  Remove All Caption Layers removes every [CAPTION] layer in the comp.",
        formats:      "OUTPUT",
        formats_body: "After Effects text layers (one layer or one layer per subtitle)",
        requirements: "REQUIREMENTS",
        req_body:     "Zhirnoos folder (with Zhirnoos.exe) or Zhirnoos.pyw next to this script.\n" +
                      "Speech model downloads once on first run, then works offline.\n" +
                      "Internet is needed for Translate mode (free, no API key).",
        contact:      "CONTACT & FOLLOW US",
        credit:       "by Hussein Doski — Barro Agency | ArtView UI",
        close:        "Close"
    };

    // ── PATHS ─────────────────────────────────────────────────
    var SCRIPT_FOLDER = File($.fileName).parent.fsName;
    var ASSET_FOLDER  = SCRIPT_FOLDER + "/Zhirnoos_asset";
    var ENGINE_EXE_DIR = SCRIPT_FOLDER + "/Zhirnoos/Zhirnoos.exe";   // PyInstaller --onedir folder
    var ENGINE_PYW    = SCRIPT_FOLDER + "/Zhirnoos.pyw";
    var ENGINE_EXE    = SCRIPT_FOLDER + "/Zhirnoos.exe";
    var LOGO_FILE     = ASSET_FOLDER  + "/zhirnoos.png";
    var SETTINGS_SECTION = "Zhirnoos";

    // Temporary job/progress/subtitle files go to %APPDATA%\Zhirnoos\runs
    // (Program Files is read-only for normal users).
    var DATA_FOLDER = Folder.userData.fsName + "/Zhirnoos";
    var RUN_FOLDER  = DATA_FOLDER + "/runs";
    var dataDir = new Folder(DATA_FOLDER); if (!dataDir.exists) dataDir.create();
    var runDir  = new Folder(RUN_FOLDER);  if (!runDir.exists)  runDir.create();

    // ── STATE ─────────────────────────────────────────────────
    var state = {
        segments: [], mode: "transcribe", videoLang: AUTO, captionLang: "English",
        animPreset: 0, fontSize: 48, verticalPos: 85, selectedLayer: null,
        fillColor: [1, 1, 1], strokeWidth: 0, strokeColor: [0, 0, 0], shadowOn: false,
        charsPerSub: 40, oneLayer: true, oneLine: true, offset: 0, lastSrt: null
    };
    try {
        if (app.settings.haveSetting(SETTINGS_SECTION, "lastSrt"))
            state.lastSrt = app.settings.getSetting(SETTINGS_SECTION, "lastSrt");
        if (app.settings.haveSetting(SETTINGS_SECTION, "lastLang"))
            state.captionLang = app.settings.getSetting(SETTINGS_SECTION, "lastLang");
    } catch (e) {}

    // ════════════════════════════════════════════════════════
    //  UI HELPERS
    // ════════════════════════════════════════════════════════
    function setColor(ctrl, rgb) {
        try { ctrl.graphics.foregroundColor = ctrl.graphics.newPen(ctrl.graphics.PenType.SOLID_COLOR, rgb, 1); } catch (e) {}
    }
    function markChanged(ctrl) { setColor(ctrl, C_BLUE); }

    function addSection(parent, title, col) {
        var p = parent.add("panel", undefined, title);
        p.orientation = "column"; p.alignChildren = ["fill", "top"];
        p.alignment = ["fill", "top"]; p.margins = [10, 16, 10, 8]; p.spacing = 5;
        try { p.graphics.foregroundColor = p.graphics.newPen(p.graphics.PenType.SOLID_COLOR, col || C_GREEN, 1); } catch (e) {}
        return p;
    }
    function addRow(parent) {
        var g = parent.add("group");
        g.orientation = "row"; g.alignChildren = ["left", "center"]; g.spacing = 6;
        g.alignment = ["fill", "top"];
        return g;
    }
    function addLabel(parent, txt, w) {
        var lb = parent.add("statictext", undefined, txt);
        if (w) lb.preferredSize.width = w;
        return lb;
    }
    function indexIn(arr, name, fallback) {
        for (var i = 0; i < arr.length; i++) if (arr[i] === name) return i;
        return fallback || 0;
    }
    function smallRadio(parent, txt) {
        var rb = parent.add("radiobutton", undefined, txt);
        rb.graphics.font = ScriptUI.newFont("Arial", "REGULAR", 9);
        rb.preferredSize.width = 82;
        return rb;
    }
    function openUrl(url) {
        try {
            if ($.os.indexOf("Windows") !== -1) system.callSystem('cmd /c start "" "' + url + '"');
            else system.callSystem('open "' + url + '"');
        } catch (e) {}
    }
    function writeText(path, text) {
        var f = new File(path);
        f.encoding = "UTF-8"; f.lineFeed = "Windows";
        f.open("w"); f.write(text); f.close();
        return f;
    }
    function removeFile(path) { try { var f = new File(path); if (f.exists) f.remove(); } catch (e) {} }

    // ════════════════════════════════════════════════════════
    //  BUILD UI
    // ════════════════════════════════════════════════════════
    function buildUI(thisObj) {

        var win = (thisObj instanceof Panel)
            ? thisObj
            : new Window("palette", "Zhirnoos ژیرنووس v" + VERSION, undefined, { resizeable: true });

        win.orientation = "column"; win.alignChildren = ["fill", "top"];
        win.spacing = 4; win.margins = [8, 8, 8, 8];

        // ── HEADER ────────────────────────────────────────────
        var HEADER_FONT_SIZE = 24;
        var headerRow = win.add("group");
        headerRow.orientation = "row"; headerRow.alignChildren = ["left", "center"];
        headerRow.alignment = ["fill", "top"]; headerRow.spacing = 8;
        headerRow.preferredSize.height = HEADER_FONT_SIZE + 24;
        headerRow.margins = [0, 2, 8, 0];

        var logoFile = new File(LOGO_FILE);
        if (logoFile.exists) {
            try { var logoImg = headerRow.add("image", undefined, logoFile); logoImg.preferredSize = [34, 34]; } catch (e) {}
        }

        var headerCanvas = headerRow.add("group");
        headerCanvas.alignment = ["fill", "top"];
        headerCanvas.preferredSize.height = HEADER_FONT_SIZE + 20;
        headerCanvas.onDraw = function () {
            var g = this.graphics, h = this.size.height;
            var fnt1 = ScriptUI.newFont("Arial", "BOLD", 22);
            var fnt2 = ScriptUI.newFont("Tahoma", "BOLD", 16);
            var fnt3 = ScriptUI.newFont("Arial", "BOLD", 10);
            var s1 = "Zhirnoos", s2 = "ژیرنووس", s3 = "v" + VERSION;
            var tw1 = s1.length * 22 * 0.52, tw2 = s2.length * 16 * 0.56;
            var baseY = (h - HEADER_FONT_SIZE) / 2;
            g.drawString(s1, g.newPen(g.PenType.SOLID_COLOR, C_WHITE, 1), 4, baseY, fnt1);
            g.drawString(s2, g.newPen(g.PenType.SOLID_COLOR, C_GREEN, 1), 4 + tw1 + 8, baseY, fnt2);
            g.drawString(s3, g.newPen(g.PenType.SOLID_COLOR, C_GREEN, 1), 4 + tw1 + tw2 + 18, baseY, fnt3);
        };
        headerCanvas.addEventListener("click", function () { openUrl("https://www.instagram.com/husseindoski/"); });

        var btnInfo = headerRow.add("button", undefined, "?");
        btnInfo.preferredSize = [24, 24];
        btnInfo.alignment = ["right", "center"];
        setColor(btnInfo, C_GREEN);
        btnInfo.onClick = function () {
            var dlg = new Window("dialog", "Zhirnoos Info");
            dlg.orientation = "column"; dlg.alignChildren = ["fill", "top"];
            dlg.spacing = 8; dlg.margins = [16, 16, 16, 16];
            var pairs = [[INFO.how_to, INFO.how_to_body, C_WHITE], [INFO.formats, INFO.formats_body, C_WHITE],
                         [INFO.requirements, INFO.req_body, C_WHITE], [INFO.contact, INFO.credit, C_GRAY]];
            for (var i = 0; i < pairs.length; i++) {
                var t = dlg.add("statictext", undefined, pairs[i][0]);
                t.graphics.font = ScriptUI.newFont("Arial", "BOLD", 11); setColor(t, C_GREEN);
                var b = dlg.add("statictext", undefined, pairs[i][1], { multiline: true });
                b.preferredSize.width = 330; setColor(b, pairs[i][2]);
                dlg.add("panel", undefined, "").alignment = ["fill", "top"];
            }
            var btnClose = dlg.add("button", undefined, INFO.close);
            btnClose.alignment = ["center", "center"]; setColor(btnClose, C_GREEN);
            btnClose.onClick = function () { dlg.close(); };
            dlg.show();
        };

        win.add("panel", undefined, "").alignment = ["fill", "top"];

        // ── 1. SELECT LAYER ───────────────────────────────────
        var p1 = addSection(win, "  1.  SELECT VIDEO / AUDIO LAYER");
        var btnDetect = p1.add("button", undefined, "Detect Selected Layer");
        btnDetect.alignment = ["fill", "center"]; setColor(btnDetect, C_GREEN);
        var noteLayer = p1.add("statictext", undefined, "Select your footage layer in the timeline, then click Detect.");
        noteLayer.alignment = ["fill", "top"]; setColor(noteLayer, C_BLUE);

        // ── 2. MODE & LANGUAGE ────────────────────────────────
        var p2 = addSection(win, "  2.  MODE & LANGUAGE");

        var gMode = addRow(p2); addLabel(gMode, "Mode:", 120);
        var gModeG = gMode.add("group"); gModeG.orientation = "row"; gModeG.spacing = 0; gModeG.margins = [4, 0, 0, 0];
        var rbTranscribe = smallRadio(gModeG, "Transcribe");
        var rbTranslate  = smallRadio(gModeG, "Translate");
        rbTranscribe.helpTip = "Write exactly what is said, in the same language";
        rbTranslate.helpTip  = "Write the speech translated into the caption language";
        rbTranscribe.value = true;

        var g1 = addRow(p2); addLabel(g1, "Audio language:", 120);
        var ddVideoLang = g1.add("dropdownlist", undefined, AUDIO_LANGS);
        ddVideoLang.selection = 0; ddVideoLang.preferredSize.width = 160;

        var g2 = addRow(p2); addLabel(g2, "Caption language:", 120);
        var ddCaptionLang = g2.add("dropdownlist", undefined, TARGET_LANGS);
        ddCaptionLang.selection = indexIn(TARGET_LANGS, state.captionLang, indexIn(TARGET_LANGS, "English"));
        ddCaptionLang.preferredSize.width = 160;
        ddCaptionLang.enabled = false;

        var gM = addRow(p2); addLabel(gM, "Speech model:", 120);
        var modelNames = []; for (var mi = 0; mi < MODELS.length; mi++) modelNames.push(MODELS[mi][1]);
        var ddModel = gM.add("dropdownlist", undefined, modelNames);
        ddModel.selection = 0; ddModel.preferredSize.width = 160;

        // ── 3. SUBTITLE SETTINGS ──────────────────────────────
        var p3 = addSection(win, "  3.  SUBTITLE SETTINGS");

        var gCPS = addRow(p3); addLabel(gCPS, "Chars per subtitle:", 120);
        var etChars = gCPS.add("edittext", undefined, "40");
        etChars.preferredSize.width = 160; etChars.helpTip = "Allowed between 10 and 200 characters";
        etChars.onChanging = function () {
            var raw = etChars.text.replace(/[^0-9]/g, "");
            if (raw !== etChars.text) etChars.text = raw;
        };
        etChars.onChange = function () {
            var v = parseInt(etChars.text, 10) || 40;
            if (v < 10) v = 10; if (v > 200) v = 200;
            etChars.text = String(v);
        };

        var gLay = addRow(p3); addLabel(gLay, "Layout:", 120);
        var gLayG = gLay.add("group"); gLayG.orientation = "row"; gLayG.spacing = 0; gLayG.margins = [4, 0, 0, 0];
        var rbOneLayer = smallRadio(gLayG, "One Layer");
        var rbMultiLayer = smallRadio(gLayG, "Multiple");
        rbOneLayer.value = true;

        var gLn = addRow(p3); addLabel(gLn, "Lines per sub:", 120);
        var gLnG = gLn.add("group"); gLnG.orientation = "row"; gLnG.spacing = 0; gLnG.margins = [4, 0, 0, 0];
        var rbOneLine = smallRadio(gLnG, "One Line");
        var rbTwoLines = smallRadio(gLnG, "Two Lines");
        rbOneLine.value = true;

        var gOff = addRow(p3); addLabel(gOff, "Sync offset (sec):", 120);
        var etOffset = gOff.add("edittext", undefined, "0");
        etOffset.preferredSize.width = 160;
        etOffset.helpTip = "Shift all captions. -0.1 = 0.1 sec earlier, 0.2 = later. Applies on Rebuild too.";
        etOffset.onChange = function () {
            var v = parseFloat(etOffset.text.replace(",", "."));
            if (isNaN(v)) v = 0; if (v < -5) v = -5; if (v > 5) v = 5;
            etOffset.text = String(v);
        };

        // ── 4. CAPTION STYLE ──────────────────────────────────
        var p4 = addSection(win, "  4.  CAPTION STYLE");

        var gA = addRow(p4); addLabel(gA, "Animation:", 120);
        var ddAnim = gA.add("dropdownlist", undefined, ANIM_PRESETS);
        ddAnim.selection = 0; ddAnim.preferredSize.width = 160;

        var gFs = addRow(p4); addLabel(gFs, "Font size (px):", 120);
        var ddFontSize = gFs.add("dropdownlist", undefined, FONT_SIZES);
        ddFontSize.selection = 4; ddFontSize.preferredSize.width = 160;

        var gFc = addRow(p4); addLabel(gFc, "Text color:", 120);
        var ddFillColor = gFc.add("dropdownlist", undefined, FILL_COLOR_NAMES);
        ddFillColor.selection = 0; ddFillColor.preferredSize.width = 160;

        var gSt = addRow(p4); addLabel(gSt, "Stroke:", 120);
        var ddStroke = gSt.add("dropdownlist", undefined, STROKE_NAMES);
        ddStroke.selection = 0; ddStroke.preferredSize.width = 160;

        var gSh = addRow(p4); addLabel(gSh, "", 123);
        var chkShadow = gSh.add("checkbox", undefined, "Drop Shadow");
        chkShadow.value = false; setColor(chkShadow, C_GREEN);

        var gVp = addRow(p4); addLabel(gVp, "Vertical pos:", 120);
        gVp.preferredSize.height = 32;
        var sliderVert = gVp.add("slider", undefined, 85, 0, 100);
        sliderVert.alignment = ["fill", "center"]; sliderVert.preferredSize.height = 25;
        sliderVert.helpTip = "Where the BOTTOM of the caption sits (% of comp height)";
        var lblVert = gVp.add("statictext", undefined, "85%");
        lblVert.preferredSize.width = 34;

        // ── 5. MARKERS ────────────────────────────────────────
        var p5 = addSection(win, "  5.  MARKERS");
        var chkMarkers = p5.add("checkbox", undefined, "Add timeline markers per segment");
        chkMarkers.value = false; setColor(chkMarkers, C_GREEN);

        // ── 6. RUN ────────────────────────────────────────────
        var p6 = addSection(win, "  6.  RUN");
        var pbar = p6.add("progressbar", undefined, 0, 100);
        pbar.alignment = ["fill", "center"]; pbar.preferredSize.height = 14;

        var lblStatus = p6.add("statictext", undefined, "Ready.", { truncate: "end" });
        lblStatus.alignment = ["fill", "center"]; setColor(lblStatus, C_GRAY);

        var btnRun = p6.add("button", undefined, "Transcribe + Build Captions");
        btnRun.alignment = ["fill", "center"];
        btnRun.graphics.font = ScriptUI.newFont("Arial", "Bold", 11);
        try { btnRun.graphics.backgroundColor = btnRun.graphics.newBrush(btnRun.graphics.BrushType.SOLID_COLOR, C_BLUE); } catch (e) {}
        setColor(btnRun, C_WHITE);

        var gRunRow = p6.add("group"); gRunRow.orientation = "row"; gRunRow.alignment = ["fill", "center"]; gRunRow.spacing = 4;
        var btnRebuild = gRunRow.add("button", undefined, "Rebuild Captions");
        btnRebuild.alignment = ["fill", "center"]; setColor(btnRebuild, C_GREEN);
        btnRebuild.helpTip = "Rebuild from the last transcript with the current style, layout, offset and animation (no new transcription).";
        var btnCancel = gRunRow.add("button", undefined, "Cancel");
        btnCancel.preferredSize.width = 70; btnCancel.enabled = false; setColor(btnCancel, C_RED);

        var btnClear = p6.add("button", undefined, "Remove All Caption Layers");
        btnClear.alignment = ["fill", "center"]; setColor(btnClear, C_RED);

        var logTxt = win.add("edittext", undefined, "", { multiline: true });
        logTxt.visible = false; logTxt.preferredSize = [0, 0];

        var gF = win.add("group");
        gF.orientation = "row"; gF.alignChildren = ["center", "center"];
        var footerTxt = gF.add("statictext", undefined, "Barro Agency | ArtView UI - Hussein Doski");
        footerTxt.graphics.font = ScriptUI.newFont("Arial", "REGULAR", 9);
        setColor(footerTxt, [0.35, 0.35, 0.35]);

        // ════════════════════════════════════════════════════
        //  EVENTS
        // ════════════════════════════════════════════════════
        function setStatus(text, col) {
            lblStatus.text = text; setColor(lblStatus, col || C_GRAY);
            log(logTxt, text);
        }
        function setRunning(on) {
            btnRun.enabled = !on; btnRebuild.enabled = !on; btnCancel.enabled = on;
        }

        footerTxt.addEventListener("click", function () { openUrl("https://www.instagram.com/barroagency/"); });

        sliderVert.onChanging = function () {
            var v = Math.round(sliderVert.value);
            lblVert.text = v + "%"; state.verticalPos = v; markChanged(lblVert);
        };

        function onModeChange() {
            ddCaptionLang.enabled = rbTranslate.value;
            markChanged(rbTranscribe); markChanged(rbTranslate);
        }
        rbTranscribe.onClick = onModeChange;
        rbTranslate.onClick = onModeChange;

        ddVideoLang.onChange   = function () { markChanged(ddVideoLang); };
        ddCaptionLang.onChange = function () { markChanged(ddCaptionLang); };
        ddModel.onChange       = function () { markChanged(ddModel); };
        ddAnim.onChange        = function () { markChanged(ddAnim); };
        ddFontSize.onChange    = function () { markChanged(ddFontSize); };
        ddFillColor.onChange   = function () { markChanged(ddFillColor); };
        ddStroke.onChange      = function () { markChanged(ddStroke); };
        chkShadow.onClick      = function () { markChanged(chkShadow); };
        chkMarkers.onClick     = function () { markChanged(chkMarkers); };
        rbOneLayer.onClick     = function () { markChanged(rbOneLayer); };
        rbMultiLayer.onClick   = function () { markChanged(rbMultiLayer); };
        rbOneLine.onClick      = function () { markChanged(rbOneLine); };
        rbTwoLines.onClick     = function () { markChanged(rbTwoLines); };

        // ── DETECT ───────────────────────────────────────────
        btnDetect.onClick = function () {
            var comp = app.project.activeItem;
            if (!(comp instanceof CompItem)) { noteLayer.text = "Open a composition first."; setColor(noteLayer, C_RED); return; }
            var found = null;
            for (var i = 1; i <= comp.layers.length; i++) {
                if (comp.layers[i].selected) { found = comp.layers[i]; break; }
            }
            if (!found) { noteLayer.text = "No layer selected. Click a footage layer first."; setColor(noteLayer, C_BLUE); return; }
            if (!(found instanceof AVLayer) || !found.source || !found.source.file) {
                noteLayer.text = "Invalid layer — it has no source file."; setColor(noteLayer, C_RED); return;
            }
            state.selectedLayer = found;
            var extra = "";
            try { if (found.timeRemapEnabled) extra = "  (time remap is ignored)"; } catch (e) {}
            noteLayer.text = "OK: " + found.name + extra;
            setColor(noteLayer, C_GREEN);
        };

        function layerStillValid() {
            try { var n = state.selectedLayer.name; return !!n || n === ""; } catch (e) { return false; }
        }

        function readStyle() {
            state.captionLang = rbTranslate.value ? TARGET_LANGS[ddCaptionLang.selection.index]
                                                  : AUDIO_LANGS[ddVideoLang.selection.index];
            state.animPreset  = ddAnim.selection.index;
            state.fontSize    = parseInt(FONT_SIZES[ddFontSize.selection.index], 10);
            state.verticalPos = Math.round(sliderVert.value);
            state.fillColor   = FILL_COLOR_VALUES[ddFillColor.selection.index];
            var so = STROKE_VALUES[ddStroke.selection.index];
            state.strokeColor = so.color; state.strokeWidth = so.width;
            state.shadowOn    = chkShadow.value;
            state.charsPerSub = parseInt(etChars.text, 10) || 40;
            state.oneLayer    = rbOneLayer.value;
            state.oneLine     = rbOneLine.value;
            state.offset      = parseFloat(etOffset.text) || 0;
        }

        // ── BUILD CAPTIONS (from an SRT) ─────────────────────
        function doBuildCaptions(srtPath, replaceExisting) {
            setRunning(false);
            if (!layerStillValid()) { setStatus("Layer was deleted — click Detect again.", C_RED); return; }
            var L = state.selectedLayer;
            var comp = L.containingComp;
            readStyle();

            var srtFile = new File(srtPath);
            if (!srtFile.exists) { setStatus("No transcript found. Run Transcribe first.", C_RED); return; }

            var segs;
            try { segs = parseSRT(srtFile, state.charsPerSub, state.oneLine); }
            catch (e) { setStatus("Could not read transcript: " + e.message, C_RED); pbar.value = 0; return; }

            segs = mapToComp(segs, L, comp, state.offset);
            if (segs.length === 0) { setStatus("No captions fall inside the layer's time range.", C_RED); pbar.value = 0; return; }
            state.segments = segs;

            try {
                app.beginUndoGroup("Zhirnoos Captions");
                if (replaceExisting) clearCaptionLayers(comp);
                if (state.oneLayer) buildCaptionsSingleLayer(comp, state, chkMarkers.value, pbar);
                else buildCaptionsMultiLayer(comp, state, chkMarkers.value, pbar);
                app.endUndoGroup();
                pbar.value = 100;
                setStatus("Done!  " + segs.length + " captions placed.", C_GREEN);
            } catch (e) {
                app.endUndoGroup();
                setStatus("Error building layers: " + e.message, C_RED);
                pbar.value = 0;
            }
        }

        // ── ENGINE COMMAND ───────────────────────────────────
        function engineCommand(jobPath) {
            // returns [command, description]
            if (new File(ENGINE_EXE_DIR).exists)
                return ['"' + ENGINE_EXE_DIR + '" --job "' + jobPath + '"', "Zhirnoos\\Zhirnoos.exe"];
            if (new File(ENGINE_PYW).exists)        // opened like a double-click → your Python runs it
                return ['"' + ENGINE_PYW + '" --job "' + jobPath + '"', "Zhirnoos.pyw"];
            if (new File(ENGINE_EXE).exists)
                return ['"' + ENGINE_EXE + '" --job "' + jobPath + '"', "Zhirnoos.exe"];
            return null;
        }

        function cleanupOldRuns() {
            var files = runDir.getFiles("Zhirnoos_run_*");
            for (var i = 0; i < files.length; i++) {
                if (files[i].name.indexOf(".cancel") === -1) { try { files[i].remove(); } catch (e) {} }
            }
        }

        // ── RUN ──────────────────────────────────────────────
        btnRun.onClick = function () {
            if (!state.selectedLayer || !layerStillValid()) { setStatus("No layer detected. Click Detect first.", C_RED); return; }
            if ($.os.indexOf("Windows") === -1) { setStatus("The engine launcher is Windows-only for now.", C_RED); return; }

            readStyle();
            var mode = rbTranslate.value ? "translate" : "transcribe";
            var src  = AUDIO_LANGS[ddVideoLang.selection.index];
            var tgt  = mode === "translate" ? TARGET_LANGS[ddCaptionLang.selection.index] : src;
            var model = MODELS[ddModel.selection.index][0];
            var srcFile = state.selectedLayer.source.file.fsName;

            cleanupOldRuns();
            var runId = String(new Date().getTime());
            var base = RUN_FOLDER + "/Zhirnoos_run_" + runId;
            var jobPath = base + "_job.txt", srtPath = base + ".srt", progPath = base + "_progress.txt";
            var eng = engineCommand(jobPath);
            if (!eng) {
                setStatus("Engine not found — see the alert.", C_RED);
                alert("Zhirnoos engine not found.\n\nPut ONE of these next to Zhirnoos.jsx:\n" +
                      "  • the Zhirnoos folder (with Zhirnoos.exe inside)  — recommended\n" +
                      "  • Zhirnoos.pyw  (needs Python + pip install faster-whisper numpy PyQt6)\n\n" +
                      "Script folder:\n" + SCRIPT_FOLDER);
                return;
            }
            var cmd = eng[0];

            var chars = state.charsPerSub;
            var lines = state.oneLine ? 1 : 2;
            var lineChars = state.oneLine ? chars : Math.max(10, Math.floor(chars / 2));
            writeText(jobPath,
                "input=" + srcFile + "\n" + "mode=" + mode + "\n" + "src=" + src + "\n" + "tgt=" + tgt + "\n" +
                "model=" + model + "\n" + "line_chars=" + lineChars + "\n" + "lines=" + lines + "\n" +
                "max_dur=6\noffset=0\n" + "out=" + srtPath + "\n" + "progress=" + progPath + "\n");

            var vbsPath = base + "_launch.vbs";
            var Q = function (t) { return t.replace(/"/g, '""'); };        // VBS string escaping
            var vbs = 'On Error Resume Next\r\n' +
                      'Set sh = CreateObject("WScript.Shell")\r\n' +
                      'Set fso = CreateObject("Scripting.FileSystemObject")\r\n';
            if (eng[1] === "Zhirnoos.pyw") {
                // Try the Python launchers in order: Windows py launcher, per-user launcher, pythonw on PATH, file association
                var args = ' ""' + Q(ENGINE_PYW) + '"" --job ""' + Q(jobPath) + '""';
                vbs += 'l1 = sh.ExpandEnvironmentStrings("%WINDIR%") & "\\pyw.exe"\r\n' +
                       'l2 = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\\Programs\\Python\\Launcher\\pyw.exe"\r\n' +
                       'If fso.FileExists(l1) Then\r\n' +
                       '  sh.Run """" & l1 & """' + args + '", 0, False\r\n' +
                       'ElseIf fso.FileExists(l2) Then\r\n' +
                       '  sh.Run """" & l2 & """' + args + '", 0, False\r\n' +
                       'Else\r\n' +
                       '  Err.Clear\r\n' +
                       '  sh.Run "pythonw' + args + '", 0, False\r\n' +
                       '  If Err.Number <> 0 Then\r\n' +
                       '    Err.Clear\r\n' +
                       '    sh.Run "' + args.substring(1) + '", 0, False\r\n' +
                       '  End If\r\n' +
                       'End If\r\n';
            } else {
                vbs += 'sh.Run "' + Q(cmd) + '", 0, False\r\n';
            }
            writeText(vbsPath, vbs);

            try {
                app.settings.saveSetting(SETTINGS_SECTION, "lastSrt", srtPath);
                app.settings.saveSetting(SETTINGS_SECTION, "lastLang", state.captionLang);
            } catch (e) {}
            state.lastSrt = srtPath;

            $.global._ZHIRNOOS2 = {
                active: true, lastLine: 0, started: new Date().getTime(), sawOutput: false,
                progFile: progPath, srtFile: srtPath, taskId: null, engineName: eng[1],
                onProgress: function (pct, msg) { pbar.value = pct; lblStatus.text = msg; setColor(lblStatus, C_GRAY); },
                onDone: function () { setStatus("Transcription done — building captions…", C_GREEN); doBuildCaptions(srtPath, false); },
                onError: function (msg) { pbar.value = 0; setRunning(false); setStatus("Error: " + msg, C_RED); }
            };

            $.global._ZHIRNOOS2_POLL = function () {
                var st = $.global._ZHIRNOOS2;
                if (!st || !st.active) return;
                var f = new File(st.progFile);
                if (!f.exists) {
                    if (new Date().getTime() - st.started > 120000) {
                        st.active = false;
                        try { app.cancelTask(st.taskId); } catch (e) {}
                        st.onError(st.engineName + " did not respond. If it is the OLD Zhirnoos.exe, delete it and use Zhirnoos.pyw or the new Zhirnoos folder.");
                    }
                    return;
                }
                f.encoding = "UTF-8"; f.open("r");
                var content = f.read(); f.close();
                var lines = content.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
                for (var i = st.lastLine; i < lines.length; i++) {
                    var line = lines[i]; if (line === "") continue;
                    if (line.indexOf("PROGRESS:") === 0) {
                        var c2 = line.indexOf(":", 9);
                        var pct = parseInt(line.substring(9, c2), 10);
                        if (!isNaN(pct)) st.onProgress(pct, line.substring(c2 + 1));
                    } else if (line.indexOf("SUCCESS") === 0) {
                        st.active = false;
                        try { app.cancelTask(st.taskId); } catch (e) {}
                        try { st.onDone(); } catch (e) { st.onError(e.message); }
                        return;
                    } else if (line.indexOf("ERROR:") === 0) {
                        st.active = false;
                        try { app.cancelTask(st.taskId); } catch (e) {}
                        st.onError(line.substring(6));
                        return;
                    }
                }
                st.lastLine = lines.length;
            };

            system.callSystem('wscript.exe "' + vbsPath + '"');
            $.global._ZHIRNOOS2.taskId = app.scheduleTask(
                "if(typeof _ZHIRNOOS2_POLL==='function'){_ZHIRNOOS2_POLL();}", 1000, true);

            setRunning(true); pbar.value = 1;
            setStatus((mode === "translate" ? "Translating: " + src + " → " + tgt : "Transcribing: " + src) +
                      "   [" + eng[1] + "]", C_GRAY);
        };

        // ── CANCEL ───────────────────────────────────────────
        btnCancel.onClick = function () {
            var st = $.global._ZHIRNOOS2;
            if (st) {
                st.active = false;
                try { app.cancelTask(st.taskId); } catch (e) {}
                writeText(st.progFile + ".cancel", "cancel");
            }
            pbar.value = 0; setRunning(false);
            setStatus("Cancelled.", C_GRAY);
        };

        // ── REBUILD ──────────────────────────────────────────
        btnRebuild.onClick = function () {
            if (!state.lastSrt || !new File(state.lastSrt).exists) { setStatus("No previous transcript. Run Transcribe first.", C_RED); return; }
            if (!state.selectedLayer || !layerStillValid()) { setStatus("Click Detect on the footage layer first.", C_RED); return; }
            var replace = confirm("Replace the existing [CAPTION] layers in this comp with rebuilt ones?");
            doBuildCaptions(state.lastSrt, replace);
        };

        // ── CLEAR ────────────────────────────────────────────
        btnClear.onClick = function () {
            var comp = app.project.activeItem;
            if (!(comp instanceof CompItem)) { setStatus("Open a composition first.", C_RED); return; }
            app.beginUndoGroup("Zhirnoos Clear");
            var n = clearCaptionLayers(comp);
            app.endUndoGroup();
            pbar.value = 0;
            setStatus("Removed " + n + " caption layer(s).", C_GRAY);
        };

        if (win instanceof Window) { win.center(); win.show(); }
        else { win.layout.layout(true); win.layout.resize(); win.onResizing = win.onResize = function () { win.layout.resize(); }; }
        return win;
    }

    // ════════════════════════════════════════════════════════
    //  TIME MAPPING — transcript time (seconds in the source file)
    //  → comp time, using the layer's start, stretch and trims
    // ════════════════════════════════════════════════════════
    function mapToComp(segs, L, comp, offset) {
        var start = 0, stretch = 1, inP = 0, outP = comp.duration;
        try { start = L.startTime; stretch = L.stretch / 100; inP = Math.min(L.inPoint, L.outPoint); outP = Math.max(L.inPoint, L.outPoint); } catch (e) {}
        if (!stretch) stretch = 1;
        var lo = Math.max(0, inP), hi = Math.min(comp.duration, outP);
        var out = [];
        for (var i = 0; i < segs.length; i++) {
            var a = start + segs[i].start * stretch + offset;
            var b = start + segs[i].end * stretch + offset;
            if (b < a) { var t = a; a = b; b = t; }
            if (b <= lo || a >= hi) continue;
            if (a < lo) a = lo;
            if (b > hi) b = hi;
            if (b - a < 0.05) continue;
            out.push({ index: out.length + 1, start: a, end: b, text: segs[i].text });
        }
        return out;
    }

    // ════════════════════════════════════════════════════════
    //  BUILD CAPTIONS — MULTIPLE LAYERS
    // ════════════════════════════════════════════════════════
    function buildCaptionsMultiLayer(comp, state, addMarkers, pbar) {
        var vertPos = comp.height * (state.verticalPos / 100);
        var compW = comp.width;
        var nullLyr = comp.layers.addNull(comp.duration);
        nullLyr.name = "[CAPTION] " + state.captionLang; nullLyr.enabled = false;

        for (var i = 0; i < state.segments.length; i++) {
            var seg = state.segments[i];
            var tl = comp.layers.addText(seg.text);
            tl.name = "[CAPTION] " + pad(seg.index, 3) + " " + truncate(seg.text.replace(/\r/g, " "), 28);
            tl.inPoint = seg.start; tl.outPoint = seg.end; tl.label = 9;
            applyTextStyle(tl, state, vertPos, compW);
            try { applyAnimation(tl, state.animPreset, seg.start, seg.end, vertPos, compW); } catch (e) {}
            if (addMarkers) {
                try {
                    var mk = new MarkerValue(truncate(seg.text.replace(/\r/g, " "), 40));
                    mk.duration = seg.end - seg.start;
                    tl.property("Marker").setValueAtTime(seg.start, mk);
                } catch (e) {}
            }
            if ((i + 1) % 5 === 0 || (i + 1) === state.segments.length)
                pbar.value = Math.round(((i + 1) / state.segments.length) * 100);
        }
        nullLyr.moveToBeginning();
    }

    // ════════════════════════════════════════════════════════
    //  BUILD CAPTIONS — SINGLE LAYER (source-text keyframes)
    // ════════════════════════════════════════════════════════
    function buildCaptionsSingleLayer(comp, state, addMarkers, pbar) {
        var vertPos = comp.height * (state.verticalPos / 100);
        var tl = comp.layers.addText("");
        tl.name = "[CAPTION] " + state.captionLang + " (Single)";
        tl.inPoint = 0; tl.outPoint = comp.duration; tl.label = 9;
        applyTextStyle(tl, state, vertPos, comp.width);

        var srcTextProp = tl.property("ADBE Text Properties").property("ADBE Text Document");
        for (var i = 0; i < state.segments.length; i++) {
            var seg = state.segments[i];
            var docIn = srcTextProp.valueAtTime(seg.start, false);
            docIn.text = seg.text;
            docIn.justification = ParagraphJustification.CENTER_JUSTIFY;
            srcTextProp.setValueAtTime(seg.start, docIn);

            var next = state.segments[i + 1];
            if (!next || next.start - seg.end > 0.001) {          // blank only when there's a gap
                var docOut = srcTextProp.valueAtTime(seg.end, false);
                docOut.text = "";
                srcTextProp.setValueAtTime(seg.end, docOut);
            }
            if (addMarkers) {
                try {
                    var mk = new MarkerValue(truncate(seg.text.replace(/\r/g, " "), 40));
                    mk.duration = seg.end - seg.start;
                    tl.property("Marker").setValueAtTime(seg.start, mk);
                } catch (e) {}
            }
            if ((i + 1) % 5 === 0 || (i + 1) === state.segments.length)
                pbar.value = Math.round(((i + 1) / state.segments.length) * 100);
        }
    }

    // ════════════════════════════════════════════════════════
    //  APPLY TEXT STYLE
    // ════════════════════════════════════════════════════════
    function applyTextStyle(tl, state, vertPos, compW) {
        var docProp = tl.property("ADBE Text Properties").property("ADBE Text Document");
        var doc = docProp.value;
        doc.resetCharStyle();
        doc.fontSize  = state.fontSize;
        doc.fillColor = state.fillColor;
        doc.applyFill = true;
        doc.font      = "Arial";
        if (state.strokeWidth > 0) {
            doc.strokeColor = state.strokeColor; doc.strokeWidth = state.strokeWidth;
            doc.applyStroke = true; doc.strokeOverFill = false;
        } else {
            doc.applyStroke = false;
        }
        doc.justification = ParagraphJustification.CENTER_JUSTIFY;

        // Right-to-left paragraphs for Arabic, Sorani, Persian, Urdu, Hebrew… (AE 2024+; ignored if unsupported)
        var isRTL = RTL[state.captionLang] === true;
        try { doc.composerEngine = ComposerEngine.UNIVERSAL_TYPE_ENGINE; } catch (e) {}
        try {
            doc.direction = isRTL ? ParagraphDirection.DIRECTION_RIGHT_TO_LEFT
                                  : ParagraphDirection.DIRECTION_LEFT_TO_RIGHT;
        } catch (e) {}
        docProp.setValue(doc);

        // Anchor stays at the bottom-centre of the text, whatever its length or line count
        tl.property("Transform").property("Position").setValue([compW / 2, vertPos]);
        try {
            tl.property("Transform").property("Anchor Point").expression =
                "var r = sourceRectAtTime(time, false);\n[r.left + r.width / 2, r.top + r.height];";
        } catch (e) {}

        if (state.shadowOn) {
            try {
                var fx = tl.property("ADBE Effect Parade").addProperty("ADBE Drop Shadow");
                fx.property("ADBE Drop Shadow-0002").setValue(128);
                fx.property("ADBE Drop Shadow-0003").setValue(135);
                fx.property("ADBE Drop Shadow-0004").setValue(3);
                fx.property("ADBE Drop Shadow-0005").setValue(5);
            } catch (e) {}
        }
    }

    // ════════════════════════════════════════════════════════
    //  ANIMATIONS  ap: 0=None 1=FadeUp 2=ScalePop 3=SlideIn 4=CinFade
    // ════════════════════════════════════════════════════════
    function applyAnimation(tl, ap, inT, outT, vertPos, compW) {
        var dur = outT - inT;
        if (ap === 0 || dur <= 0) return;
        var op = tl.property("Transform").property("Opacity");
        var pos = tl.property("Transform").property("Position");
        var sc = tl.property("Transform").property("Scale");
        if (ap === 1) {
            var ft = Math.min(0.4, dur * 0.35);
            op.setValueAtTime(inT, 0); op.setValueAtTime(inT + ft, 100);
            pos.setValueAtTime(inT, [compW / 2, vertPos + 30]); pos.setValueAtTime(inT + ft, [compW / 2, vertPos]);
        } else if (ap === 2) {
            var pt = Math.min(0.3, dur * 0.25);
            op.setValueAtTime(inT, 0); op.setValueAtTime(inT + pt, 100);
            sc.setValueAtTime(inT, [70, 70]); sc.setValueAtTime(inT + pt, [100, 100]);
        } else if (ap === 3) {
            var st = Math.min(0.35, dur * 0.3);
            op.setValueAtTime(inT, 0); op.setValueAtTime(inT + st, 100);
            pos.setValueAtTime(inT, [compW / 2 - 80, vertPos]); pos.setValueAtTime(inT + st, [compW / 2, vertPos]);
        } else if (ap === 4) {
            var fi = Math.min(0.5, dur * 0.2), fo = Math.min(0.5, dur * 0.2);
            op.setValueAtTime(inT, 0); op.setValueAtTime(inT + fi, 100);
            op.setValueAtTime(outT - fo, 100); op.setValueAtTime(outT, 0);
        }
    }

    // ════════════════════════════════════════════════════════
    //  GHOST-LINE FILTER (second safety net — the engine already filters)
    // ════════════════════════════════════════════════════════
    var GHOST_STRONG = [
        /amara\.org/i,
        /\b(subtitles?|subtitled|captions?|captioned|translated|translation|transcribed|transcription|transcript|translator)\s*(by|from|:)/i,
        /altyaz[ıi]\s*(m\.?\s*k|by|:)/i, /untertitel(ung)?\s+(im auftrag|des|von|der)/i, /sous-titr/i,
        /субтитр/i, /字幕(由|提供|制作|:|：|组)/, /نانسي\s*قنقر/,
        /^\W*(ترجمة|تفريغ|ترجمه|زیرنویس|وەرگێڕان)\s*(:|：|من|بواسطة|توسط|از|لە)?\s*\S+(\s+\S+)?\W*$/,
        /ondertiteld door/i, /legendas?\s+(pela|por)/i, /sottotitoli\s+(creati|a cura)/i
    ];
    var GHOST_WEAK = [
        /thanks?\s*(you)?\s*for\s*(watching|listening)/i, /subscribe/i,
        /شكر[اًا]\s*(لكم\s*)?(على|لل)\s*المشاهدة/, /اشترك(وا)?\s*(في|ب)\s*القناة/,
        /ご視聴ありがとうございました/, /спасибо за просмотр/i, /продолжение следует/i
    ];
    function matchesAny(list, t) { for (var i = 0; i < list.length; i++) if (list[i].test(t)) return true; return false; }

    // ════════════════════════════════════════════════════════
    //  SRT PARSER
    // ════════════════════════════════════════════════════════
    function parseSRT(file, charsPerSub, oneLine) {
        file.encoding = "UTF-8"; file.open("r");
        var raw = file.read(); file.close();
        raw = raw.replace(/^﻿/, "").replace(/\r\n/g, "\n").replace(/\r/g, "\n");
        var blocks = raw.split(/\n\n+/);
        var segments = [];
        var maxChars = charsPerSub || 40;

        for (var b = 0; b < blocks.length; b++) {
            var block = strTrim(blocks[b]); if (block === "") continue;
            var lines = block.split("\n");
            var tcLine = -1;
            for (var l = 0; l < lines.length; l++) { if (lines[l].indexOf("-->") !== -1) { tcLine = l; break; } }
            if (tcLine < 0) continue;
            var times = parseTimes(lines[tcLine]); if (!times) continue;
            var parts = [];
            for (var t = tcLine + 1; t < lines.length; t++) { var piece = strTrim(lines[t]); if (piece !== "") parts.push(piece); }
            if (parts.length === 0) continue;

            var flat = parts.join(" ");
            if (matchesAny(GHOST_STRONG, flat)) continue;

            if (flat.length > maxChars * 1.25) {                     // legacy / over-long SRT → re-chunk
                var words = flat.split(" "), chunk = "", chunks = [];
                for (var w = 0; w < words.length; w++) {
                    var cand = chunk ? chunk + " " + words[w] : words[w];
                    if (cand.length > maxChars && chunk !== "") { chunks.push(chunk); chunk = words[w]; }
                    else chunk = cand;
                }
                if (chunk) chunks.push(chunk);
                var total = 0; for (var c0 = 0; c0 < chunks.length; c0++) total += chunks[c0].length;
                var t0 = times.start;
                for (var c = 0; c < chunks.length; c++) {
                    var t1 = t0 + (times.end - times.start) * chunks[c].length / total;
                    segments.push({ start: t0, end: t1, text: oneLine ? chunks[c] : wrapToTwoLines(chunks[c], Math.floor(maxChars / 2)) });
                    t0 = t1;
                }
            } else {
                var txt = oneLine ? flat : (parts.length > 1 ? parts.join("\r") : wrapToTwoLines(flat, Math.floor(maxChars / 2)));
                segments.push({ start: times.start, end: times.end, text: txt });
            }
        }
        // drop "thanks for watching"-type lines only at the very end
        while (segments.length && matchesAny(GHOST_WEAK, segments[segments.length - 1].text)) segments.pop();
        return segments;
    }

    function wrapToTwoLines(text, lineLen) {
        if (text.length <= lineLen) return text;
        var mid = Math.floor(text.length / 2), best = -1, bestD = text.length;
        for (var i = 0; i < text.length; i++) {
            if (text.charAt(i) === " ") { var d = Math.abs(i - mid); if (d < bestD) { bestD = d; best = i; } }
        }
        if (best < 0) return text;
        return text.substring(0, best) + "\r" + text.substring(best + 1);
    }

    function parseTimes(line) {
        var m = line.match(/(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})/);
        if (!m) return null;
        return { start: num(m[1]) * 3600 + num(m[2]) * 60 + num(m[3]) + num(m[4]) / 1000,
                 end:   num(m[5]) * 3600 + num(m[6]) * 60 + num(m[7]) + num(m[8]) / 1000 };
    }

    // ════════════════════════════════════════════════════════
    //  HELPERS
    // ════════════════════════════════════════════════════════
    function clearCaptionLayers(comp) {
        var n = 0;
        for (var i = comp.layers.length; i >= 1; i--) {
            var nm = comp.layers[i].name;
            if (nm.indexOf("[CAPTION]") === 0 || nm.indexOf("[ARTVIEW]") === 0) { comp.layers[i].remove(); n++; }
        }
        return n;
    }
    function log(box, msg) {
        var d = new Date();
        box.text = box.text + "\n[" + pad(d.getHours(), 2) + ":" + pad(d.getMinutes(), 2) + ":" + pad(d.getSeconds(), 2) + "] " + msg;
    }
    function strTrim(s) { return s.replace(/^\s+/, "").replace(/\s+$/, ""); }
    function num(s) { return parseInt(s, 10); }
    function pad(n, l) { var s = String(Math.floor(n)); while (s.length < l) s = "0" + s; return s; }
    function truncate(s, l) { return s.length > l ? s.substring(0, l) + "..." : s; }

    buildUI(thisObj);

}(this));
