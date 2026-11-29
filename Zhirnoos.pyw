# ==========================================================================
#  Zhirnoos (ژیرنووس)  v2.0 — Video Transcription & Translation
#  Barro Agency | ArtView UI — Hussein Doski
#
#  What's new in v2.0
#   • Mode switch: TRANSCRIBE (same language) or TRANSLATE (to any language)
#   • New engine: faster-whisper (4x faster, built-in voice detection) with
#     automatic fallback to openai-whisper. Model choice incl. large-v3-turbo.
#   • Sync fix: subtitles start on the first spoken word (word timestamps +
#     voice detection + energy snap) instead of appearing before speech.
#   • Fake-credit fix: removes Whisper "ghost" lines such as
#     "Subtitles by…", "Translated by…", "ترجمة نانسي قنقر", "Thanks for watching".
#   • Full subtitle style: font, size, bold/italic, colours, outline, shadow,
#     background box, position, margins, lines, chars per line, live preview.
#   • 92 languages. Outputs SRT / ASS (styled) / VTT / TXT / JSON.
#   • One file, two roles: double-click = desktop app;
#     "Zhirnoos.exe --job job.txt" = silent engine for the After Effects panel.
#
#  pip install faster-whisper numpy PyQt6        (required)
#  pip install deep-translator                    (optional translate fallback)
#  pip install transformers torch                 (optional: Kurdish Sorani speech)
# ==========================================================================

import sys
import os

# ── ".pyw has no console" fix: give libraries a harmless stdout/stderr ──────
class _NullWriter:
    def write(self, *a, **k): pass
    def flush(self, *a, **k): pass
    def isatty(self): return False

if sys.stdout is None:
    sys.stdout = _NullWriter()
if sys.stderr is None:
    sys.stderr = _NullWriter()

import re
import json
import time
import shutil
import tempfile
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

APP_VERSION = "2.0"
SAMPLE_RATE = 16000
DESKTOP     = os.path.join(os.path.expanduser("~"), "Desktop")
DATA_DIR    = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Zhirnoos")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
LOG_FILE    = os.path.join(DATA_DIR, "zhirnoos_log.txt")


def log_error(context, exc=None):
    """Append full error details to the log file (for debugging)."""
    import traceback
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("\n" + "=" * 70 + "\n" + time.strftime("%Y-%m-%d %H:%M:%S") + "  " + context + "\n")
            if exc is not None:
                f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except Exception:
        pass


def error_location(exc):
    """'file.py line N' of the deepest frame — shown in the error popup."""
    import traceback
    try:
        fr = traceback.extract_tb(exc.__traceback__)[-1]
        return f"{os.path.basename(fr.filename)} line {fr.lineno} ({fr.name})"
    except Exception:
        return ""

# Sorani model (fine-tuned Whisper) used when the audio language is Kurdish (Sorani)
SORANI_HF_MODEL = "rzgar/whisper-large-v3-sorani-kurdish-ckb-v2"


# ==========================================================================
#  LANGUAGES  —  name : (whisper_code, google_code, rtl)
#  whisper_code None  → can be a subtitle (translate) target, but not audio.
#  whisper_code "ckb-hf" → Sorani audio, handled by the dedicated model.
#  Keep this list identical to the one in Zhirnoos.jsx.
# ==========================================================================
AUTO = "Auto (Detect)"

LANGUAGES = {
    AUTO:                    (None,     "auto",  False),
    "Afrikaans":             ("af",     "af",    False),
    "Albanian":              ("sq",     "sq",    False),
    "Amharic":               ("am",     "am",    False),
    "Arabic":                ("ar",     "ar",    True),
    "Armenian":              ("hy",     "hy",    False),
    "Azerbaijani":           ("az",     "az",    False),
    "Basque":                ("eu",     "eu",    False),
    "Belarusian":            ("be",     "be",    False),
    "Bengali":               ("bn",     "bn",    False),
    "Bosnian":               ("bs",     "bs",    False),
    "Bulgarian":             ("bg",     "bg",    False),
    "Burmese":               ("my",     "my",    False),
    "Catalan":               ("ca",     "ca",    False),
    "Chinese (Simplified)":  ("zh",     "zh-CN", False),
    "Chinese (Traditional)": ("zh",     "zh-TW", False),
    "Croatian":              ("hr",     "hr",    False),
    "Czech":                 ("cs",     "cs",    False),
    "Danish":                ("da",     "da",    False),
    "Dutch":                 ("nl",     "nl",    False),
    "English":               ("en",     "en",    False),
    "Estonian":              ("et",     "et",    False),
    "Filipino (Tagalog)":    ("tl",     "tl",    False),
    "Finnish":               ("fi",     "fi",    False),
    "French":                ("fr",     "fr",    False),
    "Galician":              ("gl",     "gl",    False),
    "Georgian":              ("ka",     "ka",    False),
    "German":                ("de",     "de",    False),
    "Greek":                 ("el",     "el",    False),
    "Gujarati":              ("gu",     "gu",    False),
    "Haitian Creole":        ("ht",     "ht",    False),
    "Hausa":                 ("ha",     "ha",    False),
    "Hebrew":                ("he",     "iw",    True),
    "Hindi":                 ("hi",     "hi",    False),
    "Hungarian":             ("hu",     "hu",    False),
    "Icelandic":             ("is",     "is",    False),
    "Indonesian":            ("id",     "id",    False),
    "Italian":               ("it",     "it",    False),
    "Japanese":              ("ja",     "ja",    False),
    "Javanese":              ("jw",     "jw",    False),
    "Kannada":               ("kn",     "kn",    False),
    "Kazakh":                ("kk",     "kk",    False),
    "Khmer":                 ("km",     "km",    False),
    "Korean":                ("ko",     "ko",    False),
    "Kurdish (Kurmanji)":    (None,     "ku",    False),
    "Kurdish (Sorani)":      ("ckb-hf", "ckb",   True),
    "Lao":                   ("lo",     "lo",    False),
    "Latin":                 ("la",     "la",    False),
    "Latvian":               ("lv",     "lv",    False),
    "Lithuanian":            ("lt",     "lt",    False),
    "Luxembourgish":         ("lb",     "lb",    False),
    "Macedonian":            ("mk",     "mk",    False),
    "Malagasy":              ("mg",     "mg",    False),
    "Malay":                 ("ms",     "ms",    False),
    "Malayalam":             ("ml",     "ml",    False),
    "Maltese":               ("mt",     "mt",    False),
    "Maori":                 ("mi",     "mi",    False),
    "Marathi":               ("mr",     "mr",    False),
    "Mongolian":             ("mn",     "mn",    False),
    "Nepali":                ("ne",     "ne",    False),
    "Norwegian":             ("no",     "no",    False),
    "Pashto":                ("ps",     "ps",    True),
    "Persian":               ("fa",     "fa",    True),
    "Polish":                ("pl",     "pl",    False),
    "Portuguese":            ("pt",     "pt",    False),
    "Punjabi":               ("pa",     "pa",    False),
    "Romanian":              ("ro",     "ro",    False),
    "Russian":               ("ru",     "ru",    False),
    "Serbian":               ("sr",     "sr",    False),
    "Sindhi":                ("sd",     "sd",    True),
    "Sinhala":               ("si",     "si",    False),
    "Slovak":                ("sk",     "sk",    False),
    "Slovenian":             ("sl",     "sl",    False),
    "Somali":                ("so",     "so",    False),
    "Spanish":               ("es",     "es",    False),
    "Swahili":               ("sw",     "sw",    False),
    "Swedish":               ("sv",     "sv",    False),
    "Tajik":                 ("tg",     "tg",    False),
    "Tamil":                 ("ta",     "ta",    False),
    "Tatar":                 ("tt",     "tt",    False),
    "Telugu":                ("te",     "te",    False),
    "Thai":                  ("th",     "th",    False),
    "Turkish":               ("tr",     "tr",    False),
    "Turkmen":               ("tk",     "tk",    False),
    "Ukrainian":             ("uk",     "uk",    False),
    "Urdu":                  ("ur",     "ur",    True),
    "Uyghur":                (None,     "ug",    True),
    "Uzbek":                 ("uz",     "uz",    False),
    "Vietnamese":            ("vi",     "vi",    False),
    "Welsh":                 ("cy",     "cy",    False),
    "Yiddish":               ("yi",     "yi",    True),
    "Yoruba":                ("yo",     "yo",    False),
    "Zulu":                  (None,     "zu",    False),
}

AUDIO_LANGS  = [n for n, v in LANGUAGES.items() if n == AUTO or v[0] is not None]
TARGET_LANGS = [n for n in LANGUAGES if n != AUTO]

# Whisper language code → our language name (for auto-detect results)
_WHISPER_TO_NAME = {}
for _n, (_w, _g, _r) in LANGUAGES.items():
    if _w and _w not in _WHISPER_TO_NAME and _w != "ckb-hf":
        _WHISPER_TO_NAME[_w] = _n
_WHISPER_TO_NAME["zh"] = "Chinese (Simplified)"

MODELS = [
    ("large-v3-turbo", "Turbo — fast + accurate (recommended)"),
    ("large-v3",       "Large v3 — most accurate, slower"),
    ("medium",         "Medium — older, lighter"),
    ("small",          "Small — fastest, least accurate"),
]

DEFAULT_STYLE = {
    "font": "Arial", "size": 54, "bold": True, "italic": False,
    "color": "#FFFFFF", "outline_color": "#000000", "outline": 3, "shadow": 1,
    "box": False, "box_color": "#000000", "box_opacity": 60,
    "position": "bottom", "margin_v": 60, "margin_h": 80,
    "lines": 2, "line_chars": 42, "max_dur": 6.0, "offset": 0.0, "upper": False,
}
DEFAULT_FORMATS = {"srt": True, "ass": True, "vtt": False, "txt": True, "json": False}


class Cancelled(Exception):
    """Raised when the user cancels."""


class EngineError(Exception):
    """A clear, user-facing error."""


def _no_window():
    """Stop ffmpeg from flashing a black console window on Windows."""
    return 0x08000000 if os.name == "nt" else 0


# ==========================================================================
#  FFMPEG
# ==========================================================================
def find_ffmpeg():
    cands = []
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(base, "ffmpeg.exe"))
    cands.append(os.path.join(os.path.dirname(os.path.abspath(sys.argv[0] or __file__)), "ffmpeg.exe"))
    w = shutil.which("ffmpeg")
    if w:
        cands.append(w)
    try:
        import imageio_ffmpeg
        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    cands.append("C:/ffmpeg/bin/ffmpeg.exe")
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def probe_media(ffmpeg, path):
    """Return (duration_sec, width, height, has_video) using ffmpeg's banner."""
    try:
        p = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           creationflags=_no_window())
        info = p.stderr
    except Exception:
        return 0.0, 1920, 1080, False
    dur = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    w, h, has_video = 1920, 1080, False
    for line in info.splitlines():
        if "Video:" in line and "attached pic" not in line:
            mm = re.search(r"\b(\d{2,5})x(\d{2,5})\b", line)
            if mm:
                w, h, has_video = int(mm.group(1)), int(mm.group(2)), True
                break
    rot = re.search(r"rotat\w*\s*(?:of|:)\s*(-?\d+)", info)
    if rot and abs(int(rot.group(1))) % 180 == 90:
        w, h = h, w
    return dur, w, h, has_video


def load_audio(ffmpeg, path, cancelled=lambda: False, proc_holder=None):
    cmd = [ffmpeg, "-nostdin", "-threads", "0", "-i", path, "-vn",
           "-f", "s16le", "-ac", "1", "-acodec", "pcm_s16le", "-ar", str(SAMPLE_RATE), "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=_no_window())
    if proc_holder is not None:
        proc_holder["proc"] = proc
    out, err = proc.communicate()
    if proc_holder is not None:
        proc_holder["proc"] = None
    if cancelled():
        raise Cancelled()
    if proc.returncode != 0 or not out:
        raise EngineError("Could not read audio from this file.\n" + err.decode(errors="replace")[-400:])
    return np.frombuffer(out, np.int16).astype(np.float32) / 32768.0


# ==========================================================================
#  SPEECH ENGINES
#  Every engine returns: segments = [ {start, end, text, words:[{start,end,word,prob}],
#                                      no_speech, logprob, cr} ], detected_whisper_code
# ==========================================================================
_MODEL_CACHE = {}      # keep the loaded model between runs (desktop app)


def transcribe(audio, audio_lang, model_name, progress, status, cancelled):
    wcode = LANGUAGES.get(audio_lang, (None,))[0]
    if audio_lang == AUTO:
        wcode = None
    elif wcode is None:
        raise EngineError(
            f"Speech in {audio_lang} can't be transcribed yet — Whisper wasn't trained on it.\n"
            "You can still pick it as the SUBTITLE language in Translate mode.")
    if wcode == "ckb-hf":
        return _transcribe_hf(audio, SORANI_HF_MODEL, progress, status, cancelled), "ckb-hf"

    # Try the best settings first; if an engine crashes, retry with safer ones.
    attempts = []
    try:
        import faster_whisper  # noqa: F401
        attempts += [("faster", True), ("faster", False)]
    except ImportError:
        pass
    try:
        import whisper  # noqa: F401
        attempts += [("openai", True), ("openai", False)]
    except ImportError:
        pass
    if not attempts:
        raise EngineError("No speech engine found.\nInstall it once with:  pip install faster-whisper")

    last = None
    for i, (engine, word_ts) in enumerate(attempts):
        if i:
            status("Retrying with safer settings…")
            progress(0)
        try:
            fn = _transcribe_faster if engine == "faster" else _transcribe_openai
            return fn(audio, wcode, model_name, progress, status, cancelled, word_ts)
        except (Cancelled, EngineError):
            raise
        except Exception as e:
            last = e
            log_error(f"Speech engine failed: {engine}, word_timestamps={word_ts}, model={model_name}", e)
    raise EngineError(f"Speech engine failed: {last}\n[{error_location(last)}]\nDetails: {LOG_FILE}")


def _transcribe_faster(audio, wcode, model_name, progress, status, cancelled, word_ts=True):
    from faster_whisper import WhisperModel
    device, ctype = "cpu", "int8"
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            device, ctype = "cuda", "float16"
    except Exception:
        pass

    def run(device, ctype):
        key = ("faster", model_name, device)
        model = _MODEL_CACHE.get(key)
        if model is None:
            status(f"Loading speech model ({model_name}, {device.upper()})…")
            model = WhisperModel(model_name, device=device, compute_type=ctype)
            _MODEL_CACHE.clear()
            _MODEL_CACHE[key] = model
        status("Listening and transcribing…")
        seg_iter, info = model.transcribe(
            audio, language=wcode, task="transcribe", beam_size=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=200),
            word_timestamps=word_ts,
            condition_on_previous_text=False,      # stops "runaway" repeated lines
            no_speech_threshold=0.6, log_prob_threshold=-1.0,
            compression_ratio_threshold=2.4)
        total = max(float(info.duration or 0), 0.1)
        segs = []
        for s in seg_iter:
            if cancelled():
                raise Cancelled()
            words = []
            for w in (getattr(s, "words", None) or []):
                try:
                    words.append(dict(start=float(w.start), end=float(w.end), word=str(w.word or ""),
                                      prob=float(w.probability or 0)))
                except Exception:
                    pass
            segs.append(dict(start=float(s.start), end=float(s.end), text=(s.text or "").strip(), words=words,
                             no_speech=float(getattr(s, "no_speech_prob", 0) or 0),
                             logprob=float(getattr(s, "avg_logprob", 0) or 0),
                             cr=float(getattr(s, "compression_ratio", 1) or 1)))
            progress(min(1.0, s.end / total))
        return segs, info.language

    try:
        return run(device, ctype)
    except Cancelled:
        raise
    except Exception as e:
        msg = str(e).lower()
        if device == "cuda" and any(k in msg for k in ("cuda", "cudnn", "cublas", "dll", "gpu")):
            status("GPU not usable — switching to CPU…")
            _MODEL_CACHE.clear()
            return run("cpu", "int8")
        raise


def _transcribe_openai(audio, wcode, model_name, progress, status, cancelled, word_ts=True):
    import whisper
    import whisper.transcribe as wt
    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        device = "cpu"
    key = ("openai", model_name, device)
    model = _MODEL_CACHE.get(key)
    if model is None:
        status(f"Loading speech model ({model_name}, {device.upper()})…")
        model = whisper.load_model(model_name, device=device)
        _MODEL_CACHE.clear()
        _MODEL_CACHE[key] = model
    status("Listening and transcribing…")

    orig_tqdm = wt.tqdm.tqdm

    class _ProgressTqdm(orig_tqdm):          # hook Whisper's progress bar
        def update(self, n=1):
            super().update(n)
            if self.total:
                progress(min(1.0, self.n / self.total))
            if cancelled():
                raise Cancelled()

    kw = dict(language=wcode, task="transcribe", fp16=(device == "cuda"), verbose=False,
              word_timestamps=word_ts, condition_on_previous_text=False,
              no_speech_threshold=0.6, logprob_threshold=-1.0, compression_ratio_threshold=2.4)
    if word_ts:
        kw["hallucination_silence_threshold"] = 2.0
    wt.tqdm.tqdm = _ProgressTqdm
    try:
        try:
            r = model.transcribe(audio, **kw)
        except TypeError:                       # older whisper without this option
            kw.pop("hallucination_silence_threshold", None)
            r = model.transcribe(audio, **kw)
    finally:
        wt.tqdm.tqdm = orig_tqdm

    segs = []
    for s in r.get("segments", []):
        words = [dict(start=float(w["start"]), end=float(w["end"]), word=str(w.get("word") or ""),
                      prob=float(w.get("probability", 1.0))) for w in (s.get("words") or [])]
        segs.append(dict(start=float(s["start"]), end=float(s["end"]), text=(s.get("text") or "").strip(),
                         words=words, no_speech=float(s.get("no_speech_prob", 0)),
                         logprob=float(s.get("avg_logprob", 0)), cr=float(s.get("compression_ratio", 1))))
    return segs, r.get("language", wcode or "en")


def _transcribe_hf(audio, model_id, progress, status, cancelled):
    """Kurdish Sorani via a fine-tuned Whisper on Hugging Face (segment timestamps)."""
    try:
        import torch
        from transformers import pipeline
    except ImportError:
        raise EngineError("Kurdish (Sorani) speech needs two extra packages:\n"
                          "pip install transformers torch")
    gpu = torch.cuda.is_available()
    status("Loading Kurdish Sorani speech model…")
    pipe = pipeline("automatic-speech-recognition", model=model_id,
                    device=0 if gpu else -1,
                    torch_dtype=torch.float16 if gpu else torch.float32,
                    chunk_length_s=30, stride_length_s=5)
    if cancelled():
        raise Cancelled()
    status("Listening and transcribing (Sorani)…")
    progress(0.2)
    out = pipe({"raw": audio.copy(), "sampling_rate": SAMPLE_RATE},
               return_timestamps=True, batch_size=8 if gpu else 1)
    progress(1.0)
    segs = []
    for ch in out.get("chunks", []):
        s, e = ch.get("timestamp", (None, None))
        if s is None:
            continue
        if e is None:
            e = s + 3.0
        t = (ch.get("text") or "").strip()
        if t:
            segs.append(dict(start=float(s), end=float(e), text=t, words=[],
                             no_speech=0.0, logprob=0.0, cr=1.0))
    return segs


# ==========================================================================
#  GHOST-LINE FILTER  (Whisper's fake credits / outros)
# ==========================================================================
_STRONG = [re.compile(p, re.I) for p in [
    r"amara\.org",
    r"\b(subtitles?|subtitled|subtitling|captions?|captioned|translated|translation|"
    r"transcribed|transcription|transcript|translator)\s*(by|from|:)",
    r"altyaz[ıi]\s*(m\.?\s*k|by|:)",
    r"untertitel(ung)?\s+(im auftrag|des|von|der)",
    r"sous-titr(age|es|é)",
    r"субтитр",
    r"редактор",
    r"字幕(由|提供|制作|:|：|组)",
    r"نانسي\s*قنقر",
    r"^\W*(ترجمة|تفريغ|ترجمه|ترجمہ|زیرنویس|وەرگێڕان|وەرگێڕانی)\s*(:|：|من|بواسطة|توسط|از|لە)?\s*\S+(\s+\S+)?\W*$",
    r"(زیرنویس|ترجمه)\s*(توسط|از)",
    r"ondertiteld door|ondertiteling",
    r"legendas?\s+(pela|por)",
    r"sottotitoli\s+(creati|a cura|di)",
    r"subt[ií]tul(os|ado)\s+(por|realizados|de la comunidad)",
    r"napisy\s+(stworzone|wykonane|by)",
]]
_WEAK = [re.compile(p, re.I) for p in [
    r"thanks?\s*(you)?\s*(so much\s*)?for\s*(watching|listening)",
    r"(please|don'?t forget to)?\s*(like\s*(and|&)\s*)?subscribe",
    r"see you (in the )?next (video|time)",
    r"شكر[اًا]\s*(لكم\s*)?(على|لل)\s*(المشاهدة|الاستماع)",
    r"اشترك(وا)?\s*(في|ب)\s*القناة",
    r"ممنون\s*(از|که)\s*(تماشا|دیدن)",
    r"سوپاس\s*(بۆ|بو)\s*(سەیرکردن|بینین)",
    r"ご視聴ありがとうございました",
    r"시청\s*해\s*주셔서\s*감사합니다",
    r"спасибо за (просмотр|внимание)",
    r"продолжение следует",
    r"merci d'avoir regard[ée]",
    r"danke (fürs|für's|für das) zuschauen",
    r"gracias por (ver|mirar)",
    r"izledi[ğg]iniz i[çc]in te[şs]ekk[üu]rler",
    r"bedankt voor het kijken",
    r"obrigad[oa] por assistir",
    r"grazie per la visione",
    r"^\W*(you|bye|\.+|♪+|music)\W*$",
]]


def is_strong_ghost(text):
    t = text.strip()
    if any(p.search(t) for p in _STRONG):
        return True
    if re.search(r"(www\.|https?://)\S+", t, re.I) and len(t.split()) <= 8:
        return True
    return False


def is_weak_ghost(text):
    return any(p.search(text.strip()) for p in _WEAK)


class EnergyMap:
    """Frame loudness (20 ms) used to find exactly where speech starts."""
    HOP = 0.02

    def __init__(self, audio, sr=SAMPLE_RATE):
        n = int(sr * self.HOP)
        frames = len(audio) // n
        self.ok = False
        self.voiced = np.zeros(0, bool)
        if frames < 25:
            return
        a = audio[:frames * n].reshape(frames, n).astype(np.float32)
        rms = np.sqrt(np.mean(a * a, axis=1) + 1e-12)
        db = 20.0 * np.log10(rms + 1e-9)
        floor, peak = np.percentile(db, 10), np.percentile(db, 95)
        thr = max(floor + max(8.0, 0.30 * (peak - floor)), -60.0)
        self.voiced = db > thr
        frac = float(self.voiced.mean())
        # Disable when there's no clear speech/silence contrast (e.g. music bed everywhere)
        self.ok = (peak - floor) > 12.0 and 0.05 < frac < 0.97
        k = np.ones(3, dtype=int)
        self.runs = np.convolve(self.voiced.astype(int), k, mode="same") >= 3

    def _idx(self, t):
        return int(max(0, min(len(self.voiced), round(t / self.HOP))))

    def voiced_ratio(self, s, e):
        if not self.ok:
            return 1.0
        i0, i1 = self._idx(s), max(self._idx(s) + 1, self._idx(e))
        seg = self.voiced[i0:i1]
        return float(seg.mean()) if len(seg) else 0.0

    def snap(self, s, e, max_start):
        """Move start forward to real voice onset; pull end in if trailing silence."""
        if not self.ok or e <= s:
            return s, e
        i0, i1 = self._idx(s), self._idx(e)
        seg = self.runs[i0:i1]
        if not seg.any():
            return s, e
        first = int(np.argmax(seg))
        last = len(seg) - 1 - int(np.argmax(seg[::-1]))
        ns = max(s, (i0 + first - 1) * self.HOP - 0.04)
        ns = min(ns, max_start)
        ne = (i0 + last + 2) * self.HOP + 0.10
        if e - ne < 0.4:
            ne = e
        ne = max(ne, ns + 0.3)
        return ns, min(e, ne)


def _norm(t):
    return re.sub(r"[\W_]+", "", t.lower())


def clean_segments(segs, audio, duration):
    """Remove ghost lines + silent hallucinations, and fix start times."""
    energy = EnergyMap(audio)
    out = []
    last_norm, repeats = None, 0
    for s in segs:
        text = (s.get("text") or "").strip()
        if not text or is_strong_ghost(text):
            continue
        words = [w for w in s.get("words", []) if w["word"].strip()]
        start = words[0]["start"] if words else s["start"]
        end = words[-1]["end"] if words else s["end"]
        if end <= start:
            end = start + 0.3
        vr = energy.voiced_ratio(start, end)
        suspicious = (s.get("no_speech", 0) > 0.5 or s.get("logprob", 0) < -1.0
                      or s.get("cr", 1) > 2.4)
        weak = is_weak_ghost(text)
        if energy.ok and vr < 0.03 and (suspicious or weak or len(text) < 60):
            continue                               # text over silence → hallucination
        if weak and (suspicious or end > duration - 25 or (energy.ok and vr < 0.25)):
            continue                               # "thanks for watching" outro etc.
        n = _norm(text)
        if n and n == last_norm:
            repeats += 1
            if repeats >= 2:                       # 3rd identical line in a row = loop
                continue
        else:
            repeats = 0
        last_norm = n

        # allow the start to move up to 0.5 s past Whisper's first-word end (its word times run early)
        max_start = min(words[0]["end"] + 0.5, end - 0.3) if words else (end - 0.3)
        ns, ne = energy.snap(start, end, max_start)
        if words:
            if ns > words[0]["start"]:
                words[0] = dict(words[0], start=ns)
            if ne < words[-1]["end"]:
                words[-1] = dict(words[-1], end=max(ne, words[-1]["start"] + 0.05))
        out.append(dict(start=ns, end=ne, text=text, words=words))

    out.sort(key=lambda x: x["start"])
    return out


# ==========================================================================
#  CUE BUILDING  (subtitle blocks with exact word timing)
# ==========================================================================
_SENT_END = tuple(".?!؟。！？…")


def _join_words(ws):
    return "".join(w["word"] for w in ws).strip()


def build_cues_from_words(words, max_chars, max_dur=6.0, gap_split=0.7):
    cues, cur = [], []

    def flush():
        if cur:
            cues.append(dict(start=cur[0]["start"], end=cur[-1]["end"], text=_join_words(cur)))
            cur.clear()

    for w in words:
        if not w["word"].strip():
            continue
        if cur:
            cand = len(_join_words(cur + [w]))
            gap = w["start"] - cur[-1]["end"]
            dur = w["end"] - cur[0]["start"]
            if cand > max_chars or gap > gap_split or dur > max_dur:
                flush()
        cur.append(w)
        if w["word"].strip().endswith(_SENT_END) and len(_join_words(cur)) >= 0.45 * max_chars:
            flush()
    flush()
    return cues


_NO_SPACE_SCRIPT = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff]")


def split_timed(text, start, end, max_chars):
    """Split text without word timing into chunks; time shared by length."""
    text = text.strip()
    if len(text) <= max_chars:
        return [dict(start=start, end=end, text=text)]
    tokens = text.split(" ")
    chunks = []
    if len(tokens) == 1:
        if _NO_SPACE_SCRIPT.search(text):                 # Chinese / Japanese / Thai…: split by characters
            chunks = [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
        else:                                             # one long word: never cut it
            return [dict(start=start, end=end, text=text)]
    else:
        cur = ""
        for t in tokens:
            cand = (cur + " " + t).strip()
            if len(cand) > max_chars and cur:
                chunks.append(cur)
                cur = t
            else:
                cur = cand
        if cur:
            chunks.append(cur)
    # don't leave a tiny orphan word on its own subtitle
    if len(chunks) > 1 and len(chunks[-1]) < 0.3 * max_chars and \
            len(chunks[-2]) + 1 + len(chunks[-1]) <= 1.3 * max_chars:
        tail = chunks.pop()
        chunks[-1] = chunks[-1] + " " + tail
    total = sum(len(c) for c in chunks) or 1
    out, t0 = [], start
    for c in chunks:
        t1 = t0 + (end - start) * len(c) / total
        out.append(dict(start=t0, end=t1, text=c))
        t0 = t1
    return out


def wrap_lines(text, lines, line_chars):
    text = " ".join(text.split())
    if lines < 2 or len(text) <= line_chars:
        return text
    mid = len(text) // 2
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return text[:mid] + "\n" + text[mid:]
    best = min(spaces, key=lambda i: abs(i - mid))
    return text[:best] + "\n" + text[best + 1:]


def finalize_timing(cues, offset=0.0, min_dur=0.7, hold=0.25, gap=0.04):
    cues = [c for c in cues if c["text"].strip()]
    cues.sort(key=lambda c: c["start"])
    for i, c in enumerate(cues):
        nxt = cues[i + 1]["start"] if i + 1 < len(cues) else None
        end = c["end"] + hold
        if end - c["start"] < min_dur:
            end = c["start"] + min_dur
        if nxt is not None:
            end = min(end, nxt - gap)
        c["end"] = max(end, c["start"] + 0.2)
    for c in cues:
        c["start"] = max(0.0, c["start"] + offset)
        c["end"] = max(c["start"] + 0.2, c["end"] + offset)
    return cues


# ==========================================================================
#  TRANSLATION  (free Google endpoint, no key)
# ==========================================================================
def google_translate(text, src, tgt, retries=3):
    if not text.strip():
        return text
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode(
        {"client": "gtx", "sl": src or "auto", "tl": tgt, "dt": "t", "q": text})
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))
            res = "".join(part[0] for part in data[0] if part and part[0])
            if res.strip():
                return res.strip()
        except Exception as e:
            last = e
            time.sleep(0.8 * (attempt + 1))
    try:                                          # fallback library
        from deep_translator import GoogleTranslator
        res = GoogleTranslator(source=src or "auto", target=tgt).translate(text)
        if res:
            return res.strip()
    except Exception as e:
        last = e
    raise EngineError(f"Translation failed (check internet): {last}")


def translate_texts(texts, src, tgt, progress, cancelled, workers=4):
    results = [None] * len(texts)
    done = [0]
    failures = [0]

    def job(i):
        if cancelled():
            return
        try:
            results[i] = google_translate(texts[i], src, tgt)
        except Exception:
            results[i] = texts[i]
            failures[0] += 1
        done[0] += 1
        progress(done[0] / max(1, len(texts)))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(job, range(len(texts))))
    if cancelled():
        raise Cancelled()
    if texts and failures[0] == len(texts):
        raise EngineError("Translation failed for every line — check your internet connection.")
    return results, failures[0]


# ==========================================================================
#  WRITERS
# ==========================================================================
def _ts(sec, sep=","):
    sec = max(0.0, float(sec))
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def _ass_ts(sec):
    cs = int(round(max(0.0, sec) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def write_srt(path, cues):
    with open(path, "w", encoding="utf-8") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{_ts(c['start'])} --> {_ts(c['end'])}\n{c['text']}\n\n")


def write_vtt(path, cues):
    with open(path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for c in cues:
            f.write(f"{_ts(c['start'], '.')} --> {_ts(c['end'], '.')}\n{c['text']}\n\n")


def write_txt(path, cues):
    with open(path, "w", encoding="utf-8") as f:
        for c in cues:
            f.write(f"[{_ts(c['start'])}] {c['text'].replace(chr(10), ' ')}\n")


def write_json(path, cues, meta):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(meta=meta, cues=cues), f, ensure_ascii=False, indent=1)


def _ass_color(hex_rgb, opacity=100):
    hex_rgb = hex_rgb.lstrip("#")
    r, g, b = int(hex_rgb[0:2], 16), int(hex_rgb[2:4], 16), int(hex_rgb[4:6], 16)
    a = int(round(255 * (1 - max(0, min(100, opacity)) / 100.0)))
    return f"&H{a:02X}{b:02X}{g:02X}{r:02X}"


def write_ass(path, cues, style, width, height, rtl=False):
    """Styled subtitles. All sizes are in '1080p units' so they look the same
    on any resolution (PlayResY is fixed at 1080)."""
    st = dict(DEFAULT_STYLE, **(style or {}))
    play_y = 1080
    play_x = int(round(1080 * (width / float(height or 1080))))
    align = {"bottom": 2, "middle": 5, "top": 8}.get(st["position"], 2)
    if st["box"]:
        border_style, outline_col = 3, _ass_color(st["box_color"], st["box_opacity"])
        outline = max(4, int(st["size"] * 0.18))
    else:
        border_style, outline_col = 1, _ass_color(st["outline_color"])
        outline = st["outline"]
    style_line = ",".join(str(x) for x in [
        "Default", st["font"], st["size"], _ass_color(st["color"]), _ass_color(st["color"]),
        outline_col, _ass_color("#000000", 55), -1 if st["bold"] else 0, -1 if st["italic"] else 0,
        0, 0, 100, 100, 0, 0, border_style, outline, st["shadow"], align,
        st["margin_h"], st["margin_h"], st["margin_v"], 1])
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("[Script Info]\nScriptType: v4.00+\n"
                f"PlayResX: {play_x}\nPlayResY: {play_y}\nWrapStyle: 0\n"
                "ScaledBorderAndShadow: yes\nYCbCr Matrix: TV.709\n\n")
        f.write("[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
                "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
                "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
                f"MarginV, Encoding\nStyle: {style_line}\n\n")
        f.write("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        for c in cues:
            t = c["text"].replace("{", "(").replace("}", ")").replace("\n", "\\N")
            f.write(f"Dialogue: 0,{_ass_ts(c['start'])},{_ass_ts(c['end'])},Default,,0,0,0,,{t}\n")


# ==========================================================================
#  JOB RUNNER — shared by the desktop app and the After Effects engine mode
# ==========================================================================
def run_job(job, progress, status, cancelled, proc_holder=None):
    """job keys: input, mode ('transcribe'|'translate'), src, tgt, model,
    style{...}, formats{...}, burn(bool), out_dir  OR  out_srt (AE mode)."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise EngineError("FFmpeg not found. Put ffmpeg.exe next to Zhirnoos or install it.")
    path = job["input"]
    if not os.path.exists(path):
        raise EngineError(f"File not found:\n{path}")
    style = dict(DEFAULT_STYLE, **(job.get("style") or {}))
    mode = job.get("mode", "transcribe")
    src, tgt = job.get("src", AUTO), job.get("tgt", "English")
    model_name = job.get("model", "large-v3-turbo")
    line_chars, lines = int(style["line_chars"]), int(style["lines"])
    max_chars = line_chars * lines

    # 1 — audio (0-5 %)
    status("Extracting audio…")
    progress(1)
    duration, vw, vh, has_video = probe_media(ffmpeg, path)
    audio = load_audio(ffmpeg, path, cancelled, proc_holder)
    duration = duration or len(audio) / SAMPLE_RATE
    progress(5)

    # 2 — speech (5-70 %)
    segs, detected = transcribe(audio, src, model_name,
                                lambda f: progress(5 + int(65 * f)), status, cancelled)
    if cancelled():
        raise Cancelled()
    status("Cleaning ghost lines and fixing sync…")
    try:
        segs = clean_segments(segs, audio, duration)
    except Exception as e:                      # never lose a transcript over the cleanup step
        log_error("clean_segments failed — using basic cleanup", e)
        segs = [dict(start=x["start"], end=x["end"], text=x["text"].strip(), words=[])
                for x in segs if x.get("text", "").strip() and not is_strong_ghost(x["text"])]
    if not segs:
        raise EngineError("No speech found. Check the audio track or the selected audio language.")
    progress(70)

    if src == AUTO:
        src_name = _WHISPER_TO_NAME.get(detected, None)
    else:
        src_name = src
    src_google = LANGUAGES[src_name][1] if src_name in LANGUAGES else "auto"
    if detected == "ckb-hf":
        src_name, src_google = "Kurdish (Sorani)", "ckb"

    # Same language → no translation needed
    if mode == "translate" and src_name and LANGUAGES.get(tgt, (0, None))[1] == src_google:
        mode = "transcribe"

    all_words = [w for s in segs for w in s["words"]
                 if isinstance(w.get("start"), float) and w.get("end", 0) >= w["start"]]
    has_words = len(all_words) > 0
    warnings = []

    if mode == "transcribe":
        out_lang = src_name or "Original"
        cues = None
        if has_words:
            try:
                cues = build_cues_from_words(all_words, max_chars, style["max_dur"])
            except Exception as e:
                log_error("build_cues_from_words failed — using sentence timing", e)
        if not cues:
            cues = [c for s in segs for c in split_timed(s["text"], s["start"], s["end"], max_chars)]
        progress(88)
    else:
        out_lang = tgt
        status(f"Translating → {tgt}…")
        # translate whole phrases (better meaning), then split into display cues
        if has_words:
            units = build_cues_from_words(all_words, max_chars * 2, max(8.0, style["max_dur"]), 0.9)
        else:
            units = [dict(start=s["start"], end=s["end"], text=s["text"]) for s in segs]
        texts, failed = translate_texts([u["text"] for u in units], src_google,
                                        LANGUAGES[tgt][1],
                                        lambda f: progress(70 + int(18 * f)), cancelled)
        if failed:
            warnings.append(f"{failed} line(s) could not be translated and were kept in the original language.")
        cues = []
        for u, t in zip(units, texts):
            if t and not is_strong_ghost(t):
                cues.extend(split_timed(t, u["start"], u["end"], max_chars))
        progress(88)

    for c in cues:
        c["text"] = wrap_lines(c["text"].upper() if style.get("upper") else c["text"], lines, line_chars)
    cues = finalize_timing(cues, offset=float(style.get("offset", 0.0)))
    rtl = LANGUAGES.get(out_lang, (0, 0, False))[2]

    # 3 — write (88-92 %)
    status("Writing subtitle files…")
    outputs = []
    meta = dict(app=f"Zhirnoos {APP_VERSION}", source=os.path.basename(path), mode=mode,
                audio_language=src_name, subtitle_language=out_lang, model=model_name)
    if job.get("out_srt"):                                    # After Effects engine mode
        write_srt(job["out_srt"], cues)
        write_json(os.path.splitext(job["out_srt"])[0] + ".json", cues, meta)
        outputs.append(job["out_srt"])
        progress(100)
        return dict(cues=cues, outputs=outputs, export_dir=os.path.dirname(job["out_srt"]),
                    warnings=warnings)

    base = os.path.splitext(os.path.basename(path))[0]
    safe = "".join(ch for ch in base if ch.isalnum() or ch in "._- ").strip() or "output"
    export_dir = os.path.join(job.get("out_dir") or DESKTOP, safe)
    os.makedirs(export_dir, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", out_lang.lower()).strip("_")
    stem = os.path.join(export_dir, f"{safe}_{slug}_{mode}")
    fm = dict(DEFAULT_FORMATS, **(job.get("formats") or {}))
    if fm.get("srt"):
        write_srt(stem + ".srt", cues); outputs.append(stem + ".srt")
    if fm.get("ass"):
        write_ass(stem + ".ass", cues, style, vw, vh, rtl); outputs.append(stem + ".ass")
    if fm.get("vtt"):
        write_vtt(stem + ".vtt", cues); outputs.append(stem + ".vtt")
    if fm.get("txt"):
        write_txt(stem + ".txt", cues); outputs.append(stem + ".txt")
    if fm.get("json"):
        write_json(stem + ".json", cues, meta); outputs.append(stem + ".json")
    progress(92)

    # 4 — burn (92-100 %)
    if job.get("burn") and has_video:
        status("Burning subtitles into video…")
        tmp_ass = os.path.join(export_dir, "_zhirnoos_burn.ass")
        write_ass(tmp_ass, cues, style, vw, vh, rtl)
        out_video = stem + "_subtitled.mp4"
        try:
            burn_video(ffmpeg, path, tmp_ass, out_video, duration,
                       lambda f: progress(92 + int(8 * f)), cancelled, proc_holder)
        finally:
            try:
                os.remove(tmp_ass)
            except OSError:
                pass
        outputs.append(out_video)

    progress(100)
    return dict(cues=cues, outputs=outputs, export_dir=export_dir, warnings=warnings)


def burn_video(ffmpeg, src, ass_path, out_path, duration, progress, cancelled, proc_holder=None):
    src, out_path = os.path.abspath(src), os.path.abspath(out_path)
    work = os.path.dirname(os.path.abspath(ass_path))
    err_log = tempfile.TemporaryFile()
    cmd = [ffmpeg, "-y", "-nostdin", "-i", src,
           "-vf", f"ass={os.path.basename(ass_path)}",     # relative name = no path escaping issues
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
           "-progress", "pipe:1", "-nostats", out_path]
    proc = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, stderr=err_log,
                            text=True, encoding="utf-8", errors="replace",
                            creationflags=_no_window())
    if proc_holder is not None:
        proc_holder["proc"] = proc
    for line in proc.stdout:
        if cancelled():
            proc.kill()
            break
        if line.startswith("out_time_ms=") and duration > 0:
            try:
                progress(min(1.0, int(line.split("=")[1]) / 1e6 / duration))
            except ValueError:
                pass
    proc.wait()
    if proc_holder is not None:
        proc_holder["proc"] = None
    if cancelled():
        raise Cancelled()
    if proc.returncode != 0:
        err_log.seek(0)
        raise EngineError("Subtitle burn failed:\n" + err_log.read().decode(errors="replace")[-400:])


# ==========================================================================
#  AFTER EFFECTS ENGINE MODE  (no window)
#  Zhirnoos.exe --job "C:\...\Zhirnoos_job.txt"
#  job file = UTF-8 lines  key=value  (input, src, tgt, mode, model, line_chars,
#  lines, max_dur, offset, out, progress)
#  Writes PROGRESS:<pct>:<msg>, SUCCESS or ERROR:<msg> to the progress file.
#  Cancel = create "<progress file>.cancel".
# ==========================================================================
def cli_main(argv):
    job_path = None
    if "--job" in argv:
        i = argv.index("--job")
        job_path = argv[i + 1] if i + 1 < len(argv) else None
    if not job_path or not os.path.exists(job_path):
        return 2
    kv = {}
    with open(job_path, "r", encoding="utf-8-sig") as f:
        for line in f:
            if "=" in line:
                k, v = line.rstrip("\r\n").split("=", 1)
                kv[k.strip()] = v
    prog_path = kv.get("progress") or os.path.splitext(job_path)[0] + "_progress.txt"
    cancel_flag = prog_path + ".cancel"
    try:
        os.remove(cancel_flag)
    except OSError:
        pass

    def write(line):
        with open(prog_path, "a", encoding="utf-8") as pf:
            pf.write(line + "\n")

    last_msg = ["Working…"]
    last_pct = [-1]

    def progress(p):
        p = int(p)
        if p != last_pct[0]:
            last_pct[0] = p
            write(f"PROGRESS:{p}:{last_msg[0]}")

    def status(m):
        last_msg[0] = m
        write(f"PROGRESS:{max(0, last_pct[0])}:{m}")

    cancelled = lambda: os.path.exists(cancel_flag)
    style = dict(DEFAULT_STYLE,
                 line_chars=int(kv.get("line_chars", 42) or 42),
                 lines=int(kv.get("lines", 1) or 1),
                 max_dur=float(kv.get("max_dur", 6) or 6),
                 offset=float(kv.get("offset", 0) or 0))
    job = dict(input=kv.get("input", ""), mode=kv.get("mode", "transcribe"),
               src=kv.get("src", AUTO), tgt=kv.get("tgt", "English"),
               model=kv.get("model", "large-v3-turbo"), style=style,
               out_srt=kv.get("out"))
    try:
        res = run_job(job, progress, status, cancelled)
        for w in res.get("warnings", []):
            write(f"PROGRESS:100:WARNING {w}")
        write("SUCCESS")
        return 0
    except Cancelled:
        write("ERROR:Cancelled.")
        return 1
    except Exception as e:
        log_error("After Effects engine job failed", e)
        where = "" if isinstance(e, EngineError) else f"  [{error_location(e)}]"
        write("ERROR:" + str(e).replace("\n", " | ") + where)
        return 1
    finally:
        try:
            os.remove(cancel_flag)
        except OSError:
            pass


def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# ==========================================================================
#  DESKTOP APP  (PyQt6)
# ==========================================================================
if __name__ == "__main__" and "--job" in sys.argv:
    sys.exit(cli_main(sys.argv))

from PyQt6.QtWidgets import (
    QApplication, QWidget, QPushButton, QLabel, QFileDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QComboBox, QProgressBar, QFrame, QSizePolicy, QDialog, QScrollArea,
    QSpinBox, QDoubleSpinBox, QCheckBox, QFontComboBox, QColorDialog, QButtonGroup,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QRectF, QPointF
from PyQt6.QtGui import (
    QDragEnterEvent, QDropEvent, QIcon, QPixmap, QColor, QFont, QFontMetricsF,
    QPainter, QPainterPath, QPen, QLinearGradient, QBrush,
)

# ── UI strings (EN / AR / KU-Sorani) ──────────────────────────────────────
UI_STRINGS = {
    "en": {
        "select_video": "1.  SELECT VIDEO / AUDIO", "drop_zone": "Drop video or audio here\nor click Browse",
        "browse_video": "📂  Browse", "output_folder": "📁  Output Folder", "output_prefix": "Output:",
        "mode_lang": "2.  MODE & LANGUAGE", "transcribe": "Transcribe", "translate": "Translate",
        "transcribe_tip": "Write exactly what is said, in the same language",
        "translate_tip": "Write the speech translated into the subtitle language",
        "accuracy": "Speech model", "video_language": "Audio Language",
        "export_language": "Subtitle Language", "same_as_audio": "Same as audio",
        "burn_subtitles": "Burn Subtitles", "dont_burn": "Don't Burn", "burn_into": "Burn into Video",
        "style": "3.  SUBTITLE STYLE", "font": "Font", "size": "Size", "bold": "Bold", "italic": "Italic",
        "text_color": "Text color", "outline": "Outline", "outline_width": "Outline width",
        "shadow": "Shadow", "box": "Background box", "box_color": "Box color", "box_opacity": "Box opacity %",
        "position": "Position", "pos_bottom": "Bottom", "pos_middle": "Middle", "pos_top": "Top",
        "margin": "Edge margin", "lines": "Lines", "one_line": "1 line", "two_lines": "2 lines",
        "line_chars": "Chars / line", "max_dur": "Max sec / sub", "offset": "Sync offset (s)",
        "upper": "UPPERCASE", "formats": "Save as", "progress": "3.  PROGRESS",
        "style_btn": "🎨  Subtitle Style", "style_title": "SUBTITLE STYLE", "save": "✓   Save", "open_log": "Open log",
        "start": "▶   Start", "cancel": "✕   Cancel", "ready": "Ready",
        "done_title": "Done!", "done_sub": "Your subtitles are ready", "go_folder": "📁   Go to Export Folder",
        "close": "✕   Close", "error_title": "Something went wrong", "no_file": "Please select a video or audio file first.",
        "footer": "© Hussein Doski — Barro Agency | ArtView UI",
    },
    "ar": {
        "select_video": "١.  اختر الفيديو / الصوت", "drop_zone": "أسقط الفيديو أو الصوت هنا\nأو انقر للتصفح",
        "browse_video": "📂  تصفح", "output_folder": "📁  مجلد الحفظ", "output_prefix": "الحفظ في:",
        "mode_lang": "٢.  الوضع واللغة", "transcribe": "تفريغ نصي", "translate": "ترجمة",
        "transcribe_tip": "كتابة الكلام كما قيل وبنفس اللغة",
        "translate_tip": "كتابة الكلام مترجماً إلى لغة الترجمة",
        "accuracy": "نموذج الكلام", "video_language": "لغة الصوت",
        "export_language": "لغة الترجمة", "same_as_audio": "نفس لغة الصوت",
        "burn_subtitles": "دمج الترجمة", "dont_burn": "عدم الدمج", "burn_into": "دمج في الفيديو",
        "style": "٣.  شكل الترجمة", "font": "الخط", "size": "الحجم", "bold": "عريض", "italic": "مائل",
        "text_color": "لون النص", "outline": "الحدود", "outline_width": "سماكة الحدود",
        "shadow": "الظل", "box": "خلفية مربعة", "box_color": "لون الخلفية", "box_opacity": "شفافية الخلفية %",
        "position": "الموضع", "pos_bottom": "أسفل", "pos_middle": "وسط", "pos_top": "أعلى",
        "margin": "الهامش", "lines": "الأسطر", "one_line": "سطر واحد", "two_lines": "سطران",
        "line_chars": "أحرف / سطر", "max_dur": "أقصى ثوانٍ", "offset": "تقديم/تأخير (ث)",
        "upper": "أحرف كبيرة", "formats": "حفظ بصيغة", "progress": "٣.  التقدم",
        "style_btn": "🎨  شكل الترجمة", "style_title": "شكل الترجمة", "save": "✓   حفظ", "open_log": "فتح السجل",
        "start": "▶   ابدأ", "cancel": "✕   إلغاء", "ready": "جاهز",
        "done_title": "تم!", "done_sub": "الترجمة جاهزة", "go_folder": "📁   فتح مجلد التصدير",
        "close": "✕   إغلاق", "error_title": "حدث خطأ", "no_file": "اختر ملف فيديو أو صوت أولاً.",
        "footer": "© Hussein Doski — Barro Agency | ArtView UI",
    },
    "ku": {
        "select_video": "١.  ڤیدیۆ / دەنگ هەڵبژێرە", "drop_zone": "ڤیدیۆ یان دەنگ لێرە دابنێ\nیان کلیک بکە",
        "browse_video": "📂  گەڕان", "output_folder": "📁  فۆڵدەری تۆمارکردن", "output_prefix": "تۆمارکراوە لە:",
        "mode_lang": "٢.  شێواز و زمان", "transcribe": "نووسینەوە", "translate": "وەرگێڕان",
        "transcribe_tip": "قسەکان وەک خۆیان و بە هەمان زمان دەنووسرێنەوە",
        "translate_tip": "قسەکان وەردەگێڕدرێنە سەر زمانی ژێرنووس",
        "accuracy": "مۆدێلی دەنگ", "video_language": "زمانی دەنگ",
        "export_language": "زمانی ژێرنووس", "same_as_audio": "هەمان زمانی دەنگ",
        "burn_subtitles": "جێگیرکردنی ژێرنووس", "dont_burn": "جێگیر مەکە", "burn_into": "جێگیر بکە لە ڤیدیۆ",
        "style": "٣.  شێوەی ژێرنووس", "font": "فۆنت", "size": "قەبارە", "bold": "ئەستوور", "italic": "لار",
        "text_color": "ڕەنگی دەق", "outline": "هێڵی دەورە", "outline_width": "ئەستووری هێڵ",
        "shadow": "سێبەر", "box": "باکگراوندی چوارگۆشە", "box_color": "ڕەنگی باکگراوند", "box_opacity": "ڕوونی باکگراوند %",
        "position": "شوێن", "pos_bottom": "خوارەوە", "pos_middle": "ناوەڕاست", "pos_top": "سەرەوە",
        "margin": "مەودای لێوار", "lines": "دێڕ", "one_line": "١ دێڕ", "two_lines": "٢ دێڕ",
        "line_chars": "پیت / دێڕ", "max_dur": "زۆرترین چرکە", "offset": "ڕێکخستنی کات (چ)",
        "upper": "پیتی گەورە", "formats": "پاشەکەوت وەک", "progress": "٣.  پرۆسەکە",
        "style_btn": "🎨  شێوەی ژێرنووس", "style_title": "شێوەی ژێرنووس", "save": "✓   پاشەکەوت", "open_log": "کردنەوەی لۆگ",
        "start": "▶   دەستپێکردن", "cancel": "✕   هەڵوەشاندنەوە", "ready": "ئامادەیە",
        "done_title": "تەواو بوو!", "done_sub": "ژێرنووسەکەت ئامادەیە", "go_folder": "📁   کردنەوەی فۆڵدەر",
        "close": "✕   داخستن", "error_title": "هەڵەیەک ڕوویدا", "no_file": "سەرەتا ڤیدیۆ یان دەنگێک هەڵبژێرە.",
        "footer": "© Hussein Doski — Barro Agency | ArtView UI",
    },
}

INFO_STRINGS = {
    "en": {
        "how_to": "HOW TO USE",
        "how_to_body": ("1.  Drop a video/audio file or click Browse.\n"
                        "2.  Choose Transcribe (same language) or Translate.\n"
                        "3.  Pick the audio language (or Auto) and the subtitle language.\n"
                        "4.  Style your subtitles — the preview updates live.\n"
                        "5.  Press  ► Start  and wait for the Done popup."),
        "formats": "OUTPUT FORMATS", "formats_body": ".srt  .ass (styled)  .vtt  .txt  .json  /  burned-in MP4",
        "requirements": "REQUIREMENTS",
        "req_body": ("Internet for translation (free, no API key).\n"
                     "Speech model downloads once on first run, then works offline."),
        "contact": "CONTACT & FOLLOW US", "credit": "by Hussein Doski — Barro Agency | ArtView UI", "close": "Close",
    },
    "ar": {
        "how_to": "كيفية الاستخدام",
        "how_to_body": ("١.  أسقط ملف فيديو/صوت أو انقر تصفح.\n"
                        "٢.  اختر تفريغ نصي (نفس اللغة) أو ترجمة.\n"
                        "٣.  اختر لغة الصوت (أو تلقائي) ولغة الترجمة.\n"
                        "٤.  نسّق شكل الترجمة — المعاينة تتحدث مباشرة.\n"
                        "٥.  اضغط  ► ابدأ  وانتظر نافذة الإنجاز."),
        "formats": "صيغ التصدير", "formats_body": ".srt  .ass (منسق)  .vtt  .txt  .json  /  فيديو MP4 مدمج",
        "requirements": "المتطلبات",
        "req_body": ("الإنترنت للترجمة (مجاناً بدون مفتاح API).\n"
                     "يُحمَّل نموذج الكلام مرة واحدة عند أول تشغيل ثم يعمل بدون إنترنت."),
        "contact": "تواصل معنا وتابعنا", "credit": " حسين دوسكي — وكالة بَرو | آرت فیو", "close": "إغلاق",
    },
    "ku": {
        "how_to": "چۆنیەتی بەکارهێنان",
        "how_to_body": ("١.  ڤیدیۆ/دەنگ دابنێ یان کلیک لە گەڕان بکە.\n"
                        "٢.  نووسینەوە (هەمان زمان) یان وەرگێڕان هەڵبژێرە.\n"
                        "٣.  زمانی دەنگ (یان Auto) و زمانی ژێرنووس هەڵبژێرە.\n"
                        "٤.  شێوەی ژێرنووس ڕێکبخە — پێشبینین ڕاستەوخۆ دەگۆڕێت.\n"
                        "٥.  ► دەستپێکردن دابگرە و چاوەڕێ بکە."),
        "formats": "فۆرماتەکانی دەرهێنان", "formats_body": ".srt  .ass  .vtt  .txt  .json  /  ڤیدیۆی MP4",
        "requirements": "پێویستییەکان",
        "req_body": ("ئینتەرنێت بۆ وەرگێڕان (بێبەرامبەر، بێ API).\n"
                     "مۆدێلی دەنگ یەکجار دادەبەزێت، دواتر بێ ئینتەرنێت کار دەکات."),
        "contact": "پەیوەندیمان پێوە بکە", "credit": " حسێن دوسکی — ئاژانسی بەڕوو | ArtView UI", "close": "داخستن",
    },
}

ACCENT = "#9FE000"


# ── Flag icons (base64 PNG 20x15) — flag-icons, MIT License ───────────────
FLAG_PNG_B64 = {
    "Kurdish (Kurmanji)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAA0ElEQVR4nKWTMU6GQBCFv2GnUCQK0dLa2sr/AHZWeiET44H0CrYURu9gDWjghwTcsaCTXUPwlfv22zeZl5XX4oKtSjaTgCKyHbZxjJpmwB+vq56dRuHkAMAPMV+muonETrQlQHaFaDjZ5SdBlM9n9A3ADRzfQmB4Ne8Xhx7fU71w/gDwcU96TZIuqxGbt7JMbp7o3sE4uiS/CyZLtf8KkIB905ZgZDvEzZd/w8XjTSgZgOQQwPcxX+uuiViGVTD3HK5axYVrWCONLGyV/vUxfgBiIzuMge7z/wAAAABJRU5ErkJggg==",
    "Kurdish (Sorani)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAA0ElEQVR4nKWTMU6GQBCFv2GnUCQK0dLa2sr/AHZWeiET44H0CrYURu9gDWjghwTcsaCTXUPwlfv22zeZl5XX4oKtSjaTgCKyHbZxjJpmwB+vq56dRuHkAMAPMV+muonETrQlQHaFaDjZ5SdBlM9n9A3ADRzfQmB4Ne8Xhx7fU71w/gDwcU96TZIuqxGbt7JMbp7o3sE4uiS/CyZLtf8KkIB905ZgZDvEzZd/w8XjTSgZgOQQwPcxX+uuiViGVTD3HK5axYVrWCONLGyV/vUxfgBiIzuMge7z/wAAAABJRU5ErkJggg==",
    "Arabic": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABOUlEQVQokWMUizVkIBcwka2TUs0syBw+Lh5hXsHff/78+//399+/ciLSbCwsd148/Pfv3////3/++fXr96/ff/9g16wtq5brm3jl4c2TN8/7mDo/efuCmYnZVE2fiZGJnZX9569fd1882Hx6D3Znf/j66dqjW8qSCmL8wm+/fLjx5M6//385WNn//P1z+eENeTGpH79/4vTzuy8fGBgYnr97+fXn9z9//sQ6BLOzst99/ujXn99i/MK3nt3n5eTG6WceDq7rT+4+efNMiFdw5/lDB64cf/7ulbSw+O3n9998eichKPb5+xdk9YwDFs8saHxmJiZXAzt2VlZeTt4vP76yMrOwMDOzs7J//v5165m9P379xKf5779/O84dQBMUFxTVklVlZmImYDNW8PL965fvX2OKD1zaBgDu7ohcPV2XPwAAAABJRU5ErkJggg==",
    "Persian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABJUlEQVQokdVSu27CQBC8PZ/ts2xwImMLREdIiygpKQl9Kiq+LBL/wXcgIqh4BduQQDjLJPdIgYNSOBKiiTLV7KxmtbNauHtqo2uBr3b+qZk81h+26U4qUS6UQxaVqLtisW95r8c3k9CibsfpJrBKLyy+pTfb484gho3NON0UdRe4FKcxGmCh5HmqShI+nSqF9Ps6WNZJBIQAQCqVleqb/YTc798HA1KrIQA+mRT6few4l2b+GI1kkmBKsWkKxj7H4/zMuarZbPLFgg2HSAjaahmNxi9mkWVGmnbmQIjd7fLZDClldzqAcdYCQABIZqeBVa8nDwclpV6p8OUS+76IIhIEPAxB1zXP4+s1CQI+n5NqVcYxIgQ7Dg9DzXXhOXehy/BP3/MLZwZ45cNQjo4AAAAASUVORK5CYII=",
    "English": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAACVUlEQVQokWO8k1Gt0FN15+XniNy5F68/YWBgYGBgqMhwz2F7+7hxIgMDg1RB0jJxzcquDRApUz35hcFa35r7JLJimf5+/nrFMVL264dja0vTIm0YcANGRsaKFKeV2kzf2yepLuiRzE9kapMwEEqJvOad+HHBqhktkWumpwnwcWLqFBHk2dYZGnNw8/fLN3UOLP+vpx2RO5dp0bqTbqtuskxqezlr+a2YQj8zxfNbq2WlBJF1ykoJHiuyEymv57Uy0lg/6+LLr0Y+bau3nWNiYGC4ee+lVeX6o6lZjMxMl+3ChZ48SotCcb+PGMunpn7V+d0ydXmTFx+0Cem99+gNAwMDw38c4Gn/3BMCeicE9B41TMClhvGUuAnW4Pn/9+//P38ZGBgYmZkYWViwqmH59/MXnhBmYGD4//ff/7/Y1TDh14kfMP79/gOrxPMpC5+0TmVgYJDMjZepysaqhoVFq5CBgYGRkTEvwaGrMujv/ce3k8rkmovg/mRkZmZkZ/9y4tyd1EohP5eVUtrVE7f9/fsP6mxRIZ6t87L7a0M/b9t/zSeJK9BjwxsUG1ZuOfNVRUXv2Npfz195rVm0tzNMWkKAgYGBycFC7fzWajdz5YcVnY9bJv9pr3XdcP/mvZfImh8+fWfg1brv0mPV+d0SGdE8FfWHUo29HHSYdi/OE/z49opT1O93H3dGJ9uUr33w5C2m9169/eyVOLV58jahMB/1NdM/TVs4iesF0/tVW655JfLGh+b/ka6YuOPP33+4wvbv33/1/VtcYyd+kpDUObDi/99/AL8rIssAyB5lAAAAAElFTkSuQmCC",
    "Turkish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABAUlEQVQokWN8zCXOQC5gIlvnYNPMoqossn6Z1Mu7ors38DfXMAkJ4tLMgs5XkBM7vOPPnfuvzBz+PHzMwMDAbmn+88IFhu8/CdvM31LHxMPzLi4NopOBgeHn8ZNsGupcYYGM7GxMAvz4NLMZG/x5+PjPvQfIgszSUrxFORIXjzNyc+Fz9t+371hVlRmYmRn+/oUL/r5159fpc/9//mJgZkYxtIiVB1X3X85A3//fvv86fgpmPguzoMD3HXu+b9jy/+MnfJp/X7rCxMvLV1bAoqrEyMrKZmLMLCv969jJ/9++M2AARqzJk1VXm93OiuHX7+87dv99/BRTAT7NRIKBS54ARFFZvmcqy7YAAAAASUVORK5CYII=",
    "French": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAANUlEQVQ4jWNkYJj4nwELyMvTPzFxor0FNrlnqkbH/9y5Z4lNjgmbICVg1MBRA0cNHDUQKwAA9T4KDYo8zJEAAAAASUVORK5CYII=",
    "German": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAJUlEQVQokWNkYGBkIBcwka1z6Gpm/D9QNg9RzSwMZwbI5iGqGQCNAAHr2gVOxwAAAABJRU5ErkJggg==",
    "Spanish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA0klEQVQokWNcJSrNQC5gIlsnpZpZBLV/kq2Z8eN+dKHvf1k4mf8QZTMy58s39qunuL/95+Zi+GZq/5GJiYARCD//+cXw6cW/P8/+/PvJyi6m+PTx////CdiM0Pz7J8f7l8YMnGxiv7SYWQq/vLX894uRaM2fmTkEBf+85990k/XHvQXs3CI/PxOtmZGfgVHq09/f753lXvx8cZ1d+QMDN4GIRATYTwbmXz+eGEexfePg4P/z89brR4IiLAwM+MKMcbeDCH7j8dn8/io72ZoHLm0DADyJSdjplMzEAAAAAElFTkSuQmCC",
    "Italian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAK0lEQVQokWNkmOTGgApCVexWeVajCd4vrv6wcy+aIBMDBWBU86jmUc1YAAAHkwdOKqvrbAAAAABJRU5ErkJggg==",
    "Portuguese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA1klEQVQokWNkSGPACv7Pwi6ODJgIKxmMmlnQ+cwMiSYMskIMnyUZGB4z8CxkYPyLUzMjWoAdymTQ2mDO/piB9R/DL5n/L+ROqeIIUXSbTeUYeHgYOHf9fTJrHQMDg0xqEI8dwx8tBpZr2DWj+NlDleHULQZG42/7b33Zf+sLk8m3n3IMHwKJs3nzDQY3ZYbfH5ns+J8zMPz//5lJTI6BbQZOzeh+XhjE8PuxRuAmMY6/DO+cXrHZ3BCzIFozCzNDmjmDnBBD9hWG/48YeGaTEtpwMIyTJwC/zzyo6waHNgAAAABJRU5ErkJggg==",
    "Russian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAKElEQVQokWP8//8/A7mAiWydQ1czI4PlsoGxeYhqZryqLTcwNg9RzQBC7wUWej9C8wAAAABJRU5ErkJggg==",
    "Chinese (Simplified)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAx0lEQVQoke2QSw4BQRCG/+5qhJgQj9gQj8QZnMHKAZzCDTiDLQewtLN1EolERIZJkHhM6x4LIkSPZu/bVKUqX6WqmFes4x0R4MIM9Vf4I2NZdc8IiZ4LEfwgxzseL1wAQOHQzVNVUs23yzynkoNlrL11JvNoaw8AkiEaPE02IwDoNZ2GaV6WekX+2Lk19CxiXVvcQuDSrlmiigQBCgBE4wjN5DTxQWaGbzPEO5tjPwNpebjpLI7zKGU1Q2QFvRBWM0T+mr/8I1fHUjVVCXGLMwAAAABJRU5ErkJggg==",
    "Chinese (Traditional)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAv0lEQVQokWNkYJjKgBfsZ5jgwHAbqxQLMkdHR0hRke/evU9Xr77DbyK6ZmtrSTs7KQMDkfv3P54583rt2rv//xOnmYmJUUmJz9lZ2tlZ5tu3P42Np3l4WD9//o1fMxOE+vfv/82bH+7c+cTAwHD+/OvXr78R1Ini7MuX354796qq6vOvX39XrLhLUCeK5u/f/8yde11YmOPt2x9//xLyLkRzPcM2BO8vA8MrdBUKDDhDnpEoK3AAJgr0jmomFQAAa1FKLXUbqxoAAAAASUVORK5CYII=",
    "Japanese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA10lEQVQokWP8//8/A7mAiWydBDT/fvPh95sPeBSwYAr9//P3Yee8J1NX/Hz+moGBgV1SVCYnUr4skZGFGU0lI6afr0ZXvFi2DU1QIsZHe3EbAWe/P3AaUycDA8OLJVveHzxDQPObLYcwdeKSQtf869U7XJp/vXhDQDObmBAuzWwSIgQ0i/ja49IsiiGFrlnQ3kQixgdTp2Scr4CdMZoglqj6/+fvw54Fjycs+fXyLQMDA5u4sFxhrFxxPFHxDDPj/48nLxkYGDhkxBkYGbEqwa2ZCEBRxgAAXo9Pw3dOwhgAAAAASUVORK5CYII=",
    "Korean": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAACNUlEQVQokWP8//8/A7mACc769+/fjh078Kvevn37v3//4FwWOGvy5Mnnz184dux4VlamhIQEmrbnz59PnTrt6dOnjx49Sk9PR9F87969I0eOfv/+/e3btzw8PAwMDP9///528zYjIyOnuiojCws/P//Vq1dZWVkfPnx0+/ZtVVVVhLNXrlz5798/Xl7esrJSHh6eNyvXXXLwvhmdeiMq5YpnyKejJ7i4uGpra4SEhG7evLl27VqILkZ4gB04cGDv3n3NzU2XD174lZ/L+B/hN0Y2Vs2VCziUFGpqal1cnB0cHNA1w8HEtC7bkxsh7K+MrKfZpXV+vdIM9ZCtKkZTycKAAY6wSuszsfP9+/mGjS9N2PchAzfv/1+b79+VxVCJRTOfimLw7TCDXy9Ps0t9ZmBjYGD4zMh2gkPWHkMlIp4PHTpUX9/AwMCQ66fxmY17H4fCZ0Y2iBQ7C5NHlBMDA0Ntbd3hw4fhWpgbGhoYGBg6OzvXrVv/8eNHMTExcwMNAyWh/RdffPnxh4GBQVqYa3mVvbWZ0rlz5w4dOrRv3/5Hjx5aW1sjAuz+/ft1dfWysrKXL19evnwZDw/P7z//Ltx7x8DAYKgszMLM+PXr15iYWH19PU5OruDgIBUVFYSzFRUVTUyMnz9/rqen9/nzZwYGBlYWJlM1EVM1ERZmRgYGho8fP2pqaj58+EhERBiik4GBgeE/DPz9+3fLli3//v37jwP8+/dvy5Ytf//+hYtgiWfiAQCyYQ5TKre8tAAAAABJRU5ErkJggg==",
    "Hindi": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Urdu": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA3klEQVQokWP8//8/Awxkz8pedGAhA9GAiXilg18zMxNzhE0EOys7AwMDGwsbaZorgyu///r+8/dPBgYGd0OPmZmzOFg5iNLMwsyS5ZF9+eFlCPfz909ff3yFuAJdJaaQMK8wLyevvKj8vZf3GBgYDl09dOjqoX///xFl85tPb95+flsSUMrCzMLAwPDv/z+sOrFr/vvvb/eGLjstu42Vm+y17RXEFP3N/A0UDYjSzMDAMHX71KL5hYpiiluqt26u2sTNzn3h/gVMZVj8DAGzd8+evXs2Lll8NhMJBk4zALcBShAt9UKSAAAAAElFTkSuQmCC",
    "Dutch": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAKElEQVQokWNcJ6PBQC5gIlvn0NXM+P///4GxeYhqZlR06x4Ym4eoZgDMvgT9djDz9QAAAABJRU5ErkJggg==",
    "Polish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAK0lEQVQ4jWP8////fwYqAiZqGjZq4CA1kPF5Uu0Bqhp4R8RmNB2OGkgiAABMmAjJX9LJeAAAAABJRU5ErkJggg==",
    "Swedish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAANUlEQVQokWNkCJrMgATqbbfV22xnYGBoPOLZeNiLAS9gwi89qhkdMP47PUA2U+bs0URCR80AbnQPrxFqgmUAAAAASUVORK5CYII=",
    "Greek": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAz0lEQVQ4jWPkjVv/nwEKFmabMgSaSTPwxW9gIBewEFJgpyV6S0uG7y3VDExyVFALMpMm1jwGxnUnn8C9bKYixCAtxMmw/tRTuIK1J54+uvrk01OsurEZ+P/////4FCRMPc2w7hTR5jEwEoqUBdmmDKR4mWAYbj777ParDz/eUM3AtSeeqq498VSVWAMZT915exPG4eNk42BjYWR98/nnZ5gYDwfLFzYWpp9EG0goUkgFKJFCDcCS4aZ8nJoGUt/LBqW7j1HTQJa7L79YUtNAAG+tS9ZPpGR/AAAAAElFTkSuQmCC",
    "Hebrew": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA9ElEQVQokWP8//8/A7mAJb3zKtmaGRksdpCveeb6x7jk/vz9z8LMiE/3f9ygeNKN45ff41HAiBlgD55/33Xy7eOX3x+9/PnwxfdIVwkWFsYEb2lmJnRXsGC6RUKY/dmbH3w8LAvTVe8/+7771Ntbj75h6mRgYGDCFOJgY/r89Y+eCi8DA4OiFOfeM2+TfaWxehmL5u8//3Jxspy5/omBgeHWo6+WugKLdzwnVvPLd79kxTh+/PrnkHU6rPoSByuTohTnv3/Y0hKewCyccOPAubf4Qnv3qTdYncTAwPDj1z8ONixOgwOKUhhLqJME2ZqxJBLiAQAIXsW4TkuieQAAAABJRU5ErkJggg==",
    "Romanian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAANUlEQVQ4jWNkMJzznwELyPPec2Ji0goLbHJP4vmO/37CZIlNjgmbICVg1MBRA0cNHDUQKwAAomwKLD5zfz0AAAAASUVORK5CYII=",
    "Hungarian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAJ0lEQVQokWO8YirGQC5gIlvn0NXM+P///4GxeYhqZrToHSCbh6hmADjhBP3fimeBAAAAAElFTkSuQmCC",
    "Ukrainian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAK0lEQVQ4jWNkCN/xn4GKgImaho0aOEgNZFy11vYAVQ38f51hNB2OGkgiAAAgGgdTJ224MwAAAABJRU5ErkJggg==",
    "Czech": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAwUlEQVQ4jWOIqFny//mbT/+pBZifsus0LN15nkGAl4PBQFWKgVLAzKls3/Dj1x+GnSduMVy49YzBRl+RgYeLnWwDmZA5O0/eYrBKncqwcNsZylyILECpa5lwSZDrWgwXIgNyXMso6Fr3nxibpVn+flsr8eYcN+P/v/jUsRBjmNOH+wzFj49y/fvzw+YzAbV4DRT884Oh+PFRBqcP94mxF7+BUFcxCP75QbRhWA0kx1U4DSTXVRgGUuoqFAOp4SpkAAAg4rAQyvObdQAAAABJRU5ErkJggg==",
    "Indonesian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAK0lEQVQ4jWN8ziD4n4GKgImaho0aOEgNZPy+av0Bqhr4////0XQ4aiCJAAAZQAkfeimARQAAAABJRU5ErkJggg==",
    "Malay": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABGElEQVQokWNkYkhlwA1OMczGI8vyj4ERwhLg/fXvH8Onr2zI0gbv3uHTzMDAwMT0v7/o+L2nfLtPSj9/85+RgeHnb+av31kYGBguiosT0BzsdP/zN9aJy3U42P6Gu92N8bo9d4PG+gMKP38xqx85QkCzpuKHS7eFGRgYODn+hLrcczF7+vkr647jsj9/Md/x9iagee8pqfTg66t2K334zD5ng8aNBwL7z0h9/MLGwMAgN20aHs2MDAxpDAwM8T635CS+7D4pc/GW0P//jL//MP39x8jAwHBV5xhhzbjAswYpfM6OVvmFR/rHjRv4NDeb/8YjzcDAjE8zh4YGXs34AON1c3PyNX/at498zReEhMjX/P//f7I1AwC7FGHX/QsBBgAAAABJRU5ErkJggg==",
    "Thai": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAS0lEQVQokWNcKmnIQC5gIlsnAwMDi2JsMNmaGb98/UG2ZoqczWhjGUa2ZpaPH7+QrZkiZw+cZsanT1+Tr5mSeGa5OWku+TYPWMYAAA2FEO5wFV43AAAAAElFTkSuQmCC",
    "Vietnamese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA5UlEQVQokWO8pSrLQC5gIlsnYc2MLP/J1Mwq/4fb9TuZmnlcv/Pg1cyCVZSR5T8j939ul+/sar+Zhf/+/8PIwMDw/ysjhIFQhh7ajAwCcZ9Fyj+i+fbzBu6XdYL/f6BoxnD2f4YPC3mfxov+ecUMFfjB+LJM6EWZEJpObJoZGBgYGL6fZv9xiQ3C/veV8dMmbqzKsGtmZP/PZfXjyw6ud5P5mAX+cej/wqoMe4Bxmv58N43v/Ww+hv8M305ycOj8+nGeDYsdWJMnIzPD/79IfGYGhr+YqnA4+z+aUmw6cWomElCkGQChxUm9ud1gkgAAAABJRU5ErkJggg==",
    "Bengali": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA+ElEQVQokWNkyPJjIBcwka2TgYGBBVOI789/t7d/FH7+/8bEcJyf+TwvM7GaY1/87rrzg/cPQmS/IEuyJscrNkZMzSjODnj9e9oNFJ0MDAyO7/+sv/Sd9f9/fJoZGRia7/7EYj4Dg/6Xv6Ev/2CKIzQrff+n+AOL8RDg/P4vPs0iv3HqZGBgEPn1D5/mN6xYnQwFr9mwRCpC6B4n031OnNG+VxBLpCJU/2dgqFZix+r0c7zMq8XxamZgYNgkypKuwfGRBcX9u4VYgvU4/2DzEyNm2ub9w+D8/rfSj//fmBiP8TNd4iE6hTEwMHxmYdggyopLA05nkwoAzntHTe2Sa9UAAAAASUVORK5CYII=",
    "Swahili": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABEElEQVQokWNkYGBkIBcwka0Tp2ZTU1NkrpmZGQmag4ICRYSF+9RU+9RURUVEAgMDsCpjrK+vxxT98+eP+OXLdkxMDP//H2JgeKGtzcrKiqmMxe/oUaymnjtxgsHZmeH/f859+4K/fsWqhuXdnj2Yoi8ZGLYzMGhdu8bAwLD9yxfOPXvEsWnG7ud3DAzvGBi41NW51NUhbOw2YxUVYmAQYmD4dvMmnI1ds5CLC1bNnidOcGtpMfz/7/n8uaaFBXbNm/KsMUX///kvIMnO8JmRgYHha5Djej99ZjZmTGWMDGlYjDRjMjv7+0z3QxUGBoZS+TvGrCan/p0iVjMjA+N/hv+4uHCAPbTRlGLViVMzkQAAaCNNbh8BX1YAAAAASUVORK5CYII=",
    "Azerbaijani": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAiElEQVQokWNk2PmEgVzARLbOoauZ8a2mJRZhVlbOpCgGdva/9x782rmf4fdvrJpZsIpyJkf///Hzx8yFDAwM7ME+f2/f/3PpKqYy7M5m0dP+ffQkxAnsIX6cRZkMrKzE2vzn0lVWa/O/t+8x/P79c82mv7fvY3U5RX5mtJ9jilWCGDBEEwlFmgGGKDSk/r9PIAAAAABJRU5ErkJggg==",
    "Armenian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAJ0lEQVQokWO8ySDEQC5gIlvn0NXMyGC8YGBsHqKaGT+tGCCbh6hmAFegA3R1LcKqAAAAAElFTkSuQmCC",
    "Georgian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAgUlEQVQokdWSzQnAIAyFX0sHcJYu5ggZw4k86ip69vJ6qdZC0x8olH7kYOB7hkBADRECBCiiKSMaOSNGnBMjcm5dDZcC52AtvFeT3sNaOIdS9uH7kP27khJDuNg5BKbUumn7xhjM88XYvTBQ827wfOf3wuRxiayKiOb86Uh6PjuSBfc16iVNNGOBAAAAAElFTkSuQmCC",
    "Kazakh": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAABqElEQVQokZ2TMW/TQBiG3zv77uzYbRXSljYIAi0KE+pCR+ZW6sTEf+AX8AeYkZj4BQxUILGC6FCEulQICcGAhEoBtaqa2rHT5Hw++44BFBKHgfCOz6tH+u77dATbu03eTcpav+SYMhTA/daru4v705q/ZeFoRsv/kF0A37MLX+X8ZLfqd1riTFn3Xe+KNOwvcuio0FFNL6kUt2a+3QyONhsfT/LZZZG+jm/EulaVLQgjZaq9USqoXhLpo/bT0FEA5lwZ5cFOt12Rab/kmXFH0UWeBo4OqPplAljxOpTYS6JblQHUXVlngyG613yz1fgQ6dpesgLAgrw4WzstwofXn63PHI6NDSAu/NH3fMnmM8OO1dyDw40mT3rGP1ahT3Jp2IEa2ysNnNynmhA7RE9O1i3IufUywz71lyNd6xU+gMdHtzt5MCYTWG3ZrCuHqLD0+elaWojPcjFw1U7cvuzFAPaSa9Vtn5ciLfiPrD5KjaWRDrKS9QW/s/D+QDb2ey1MxAVw1Y/iIng50Q0Mf5usTjp/xgYwKLkcv9Y/hmB7d4mnaeENzNS/6id/tapGrxz8/wAAAABJRU5ErkJggg==",
    # ── added: flags for every language ──
    "Auto (Detect)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADkUlEQVR42mWTXWibZRiG7+f9ftP8tOlPOhtXcD+yErF0YxM86ZxHc6igrMh0s0yHc0xwOFQQbBUVpSBDN0/cXDfplMSWgcOTicsGw1KdnVao9Q9c22xt0po2TfIl3/e+jwdJa6fP4cvDxX0/9/0SVg8zgYgBAP0T2xBu3Kc5tIukDIBIKlPPKs07j/npAexvH6vuAwAvI+h/sLPX/ZoVPcZ2YK8I2JZ/PPvyUjPWC6d8y3SsO51Y7TOYKS4omf+Ex5qOopcBAgMVIaJKIyQgcCTugz86RE75DpSK0+bo+MMLh8N90vDmXF9+PH+g7lkxMfUGSvm/tIIXw72ZfhApxBPidoVx1tBFkhKZE1p9wyG5sPizIP0elN2rBFGjDLGWlHIFaymlXGKfvRml4gg1122TqdRTeCI6sMzQ0cMCXSTR/1sMQuywxiafLK6tO27dXNyvS9MhVfbyLebTKHkpX9r9mgyNl+rd+2FaD9kTN/cWGuwXuSeewG64FY2XWK+onHlTxNMv4cOLDTSYHl6dlTg//zoSk4+tPJz6oYmG5q4BACVmhzBwoxMA0MNC/9e72qCQu4zGu7sATcfJqx2wAhaKOYel2giGho+T47BDBBd+kB7BqeF2FpwBEANwGdshdGyvRq4kTCP6LktPSiGCphG7ACKCxUoqLQzYZd3u2KeIDJgsPNIbDavtK2X6Ql7hxrUVN0hWg9F0l3OF57T5vx+HLF3f9E1tLJQKbb5rpLad2TsNt9DbOhraGh2hLaE/FztZuTPBb1NbeWnxLAy7DABIJrFimSVG3aDc4na3vkJfzOLHM5QFgDQA8WAmLVVh6tf3KQMA+GzUR2xPz51oS9GO9Abkih9VKElFABMgGMeH11DLxotk25+zK49CyTigLYDBEHgAzHNg+gkCDJabQFoHazxITqmNdzftBLMAkdIB4mqHbtG5mU9FXfg9ZGYvsN93wMgsDkLB8hr8jXC9Gj1XLkMI3W0K7BS5/CVuiRzRp7OdDgAkKqerNLyLJOKsyT3NfWJq7pw0mCUXvndq1ZfO89FHlPDOeJx/zTnY8qgTdK9IVRhWGpvGL6m3nIOtV5ZLfftfBhMY6KRe7buTL3zghmu65RqfT81m3gaJKMryDxhas4jUH9YnC2lzPn8sfyjyDq+C/QdYhZJgMKP+1Yn7Susj3Z6JXWBZA7AUwlrQi95Q8Pfs6VTfuonlu60m/APaHbck+QZgxwAAAABJRU5ErkJggg==",
    "Afrikaans": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADcUlEQVR42j2Tb2iVZRjGf8/7POd93/0725lzLbYpToYbs7EP0ociSDJF6kNGaQX9sRKWFhhFSagNqaA/FoX0KfRDFEEiBBFRMJlgtiBhNRe6ZZsLbfM0d7Zzjuec93meuw9ndsHNfX25L66Lm0uZj/eIiCDOkybgo61P80xnP9de30/5tzFMJoMkCYjgvMd6T+IcVgTvPXiPESFSCi2C9pvvHBKEQHluWss3E+coRSE7dr+M/XOK4sQ4urYOcQ4lggFCpYiVIgZqlCJSCiWCiKBP7A+HLi+H/JOPQQspE3BmYpSxwgKPvXSIKLvA0i/nMHX1iAjiPX5li0iVrwxKod/ZXBw63D9HR32Z0/NpSokmrokY/+sCw1cm2LX3IBkHN86cJtAahCqU4hbEeyRJsPk8CpRs3RTy4WAtzRuaefx8DyPZDHGNo7S0SE/bOr4ffI/2k6e4+vlxbKGAyy/jkwScQwClDalMM+m+O1BKVd2C4uATEW/uSfPGTDfvX+pEx4Ir5ujMtPH1s0cYiBuJlouQy0FuEUplSBnINCOtq5lOCQoQHYAXEIH+LsN3R2oZ1mvY+8d6ysqQlIugNN2tHaxddTtrmttY3dBEXRhzs1Lm2o15xmcu8fv0RQyA82A0WAfpWkVgoCN1kxplKSRgTIgITF6dZnLmIthq3P9dAOgUyoTVyIGqir72SMTbL6Y5MNXF0cl20A4TgK1UoFgA70FrCDSooCrkPSQWyiWwFmU0Yp3i08GIR3e18OBoD6PZRlJxgveCW87RkG7hlfsewmEZu3KZ2YUs2fwS5UqFVKBpratnoLOLbRs3Vb98fF/IPTvauWukl+uVkDh0lIpFSBy7797OBw8/T24mZH6uQMfaBuobAjAOlCCi8JWA63Nlzo7Ook7si6Rv+xru/amXogSkAkuSyzGwro9jO1+gp6aHd4/9zNHPRvH5CqoxoqUpIpOOiUJNpWLJLhT4d24RlkuokVPdcv+vvVR8AK4I5YRDDzzJ4S1P8cVXk7z61o9kZ5egKSbQgrcOErfyFA8KCACjMAGYLed7SCQAW+C22gxfDh5gvd7Atp0nGf5hCupCTEuMsw5vBYVAqFBiAAHxiHjEe6z1mMQrAluis76Vb587wt8XFBsHPyG/kGBW1eGcwya2esxKZwVEPIhfqeIt7vkPus29m5hWVf8AAAAASUVORK5CYII=",
    "Zulu": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADcUlEQVR42j2Tb2iVZRjGf8/7POd93/0725lzLbYpToYbs7EP0ociSDJF6kNGaQX9sRKWFhhFSagNqaA/FoX0KfRDFEEiBBFRMJlgtiBhNRe6ZZsLbfM0d7Zzjuec93meuw9ndsHNfX25L66Lm0uZj/eIiCDOkybgo61P80xnP9de30/5tzFMJoMkCYjgvMd6T+IcVgTvPXiPESFSCi2C9pvvHBKEQHluWss3E+coRSE7dr+M/XOK4sQ4urYOcQ4lggFCpYiVIgZqlCJSCiWCiKBP7A+HLi+H/JOPQQspE3BmYpSxwgKPvXSIKLvA0i/nMHX1iAjiPX5li0iVrwxKod/ZXBw63D9HR32Z0/NpSokmrokY/+sCw1cm2LX3IBkHN86cJtAahCqU4hbEeyRJsPk8CpRs3RTy4WAtzRuaefx8DyPZDHGNo7S0SE/bOr4ffI/2k6e4+vlxbKGAyy/jkwScQwClDalMM+m+O1BKVd2C4uATEW/uSfPGTDfvX+pEx4Ir5ujMtPH1s0cYiBuJlouQy0FuEUplSBnINCOtq5lOCQoQHYAXEIH+LsN3R2oZ1mvY+8d6ysqQlIugNN2tHaxddTtrmttY3dBEXRhzs1Lm2o15xmcu8fv0RQyA82A0WAfpWkVgoCN1kxplKSRgTIgITF6dZnLmIthq3P9dAOgUyoTVyIGqir72SMTbL6Y5MNXF0cl20A4TgK1UoFgA70FrCDSooCrkPSQWyiWwFmU0Yp3i08GIR3e18OBoD6PZRlJxgveCW87RkG7hlfsewmEZu3KZ2YUs2fwS5UqFVKBpratnoLOLbRs3Vb98fF/IPTvauWukl+uVkDh0lIpFSBy7797OBw8/T24mZH6uQMfaBuobAjAOlCCi8JWA63Nlzo7Ook7si6Rv+xru/amXogSkAkuSyzGwro9jO1+gp6aHd4/9zNHPRvH5CqoxoqUpIpOOiUJNpWLJLhT4d24RlkuokVPdcv+vvVR8AK4I5YRDDzzJ4S1P8cVXk7z61o9kZ5egKSbQgrcOErfyFA8KCACjMAGYLed7SCQAW+C22gxfDh5gvd7Atp0nGf5hCupCTEuMsw5vBYVAqFBiAAHxiHjEe6z1mMQrAluis76Vb587wt8XFBsHPyG/kGBW1eGcwya2esxKZwVEPIhfqeIt7vkPus29m5hWVf8AAAAASUVORK5CYII=",
    "Albanian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACVElEQVR42m2TzWoUQRSFv6rqnvRkJgkGFCKYkE22gv+gG12IIrgQETc+iWt3PoFbXyEgBlz4Bi4E3UgQDIRE8zeZSWa66x4XVT1GcdFw6ar73XPvueV2rlwXADJkhiQKQZRAhhfUOW7MaCSiicYs5UgEiQoIEkWCCU0P4Vdd03dggkFsuBAKGonzITCMxsRFSu9o5MEMADNDgE/KIpgwM0qJH+NT3uzusnG4z/Pvm6wfHTCOkZfb23w7PaGS2G8aZEbMnyB3Z4ZMIIEZEce89+zUE94e7nO/12djMGD96JDdJtKTUXnPSlHwqNtjIOEzTGZ4KcFkkVQmVVzwgWMzPo6GfBiNeD8ccqfb5fXhAZ/HY845T5TlcSUYQIElMxBgEQEFMJaYcY4vkwkAAXi1v8ei9yx4T6PsZRbUxv4vmAQmYozMOVj0PldNVwAm2fWyNULtiQDh/4VJRgc4NuNJr8+zXo8GMOBiCKyVBXPOYbndFiYJCfxZGGY4iWGMLIXA5c4MJxKPZ2dZKQruVhUven0EBBzT/c2w1HILk6VdjJEg4YCtpuZe1eVnNC6Fgp5LI1grSmraHKYwSRStMslwZkwklkNgtT9HBbwbjdhsagZmPKi6LIfA17pmyVzSMX0YU2CC0Q44z2VsRi1xe6bDw6rLp3rC1U7JjU6Hm2WHscRYwmVQa0oxheU9al1zElFi3jmezs5yrSm5VZbsRcPnNYpTAX8Uuq2VVSlXQkot5KdETppxCXBsZ17F2T08AyxaZXVu0bIhAQik+DSvqs8F/wuz9O83ElgMB+0ptSIAAAAASUVORK5CYII=",
    "Amharic": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADG0lEQVR42k2UvW9cVRDFfzPvvf20F9treZ04tnGASHGMKAgoQqIhpIiQSEGRjpK0/AVIlFT8A5CChpYCUYGUUEVghCUkLNsBb2zFdhKvP9a79r63785Q7MaiuNJI98yZe8/MGandv+1uBm7gziB23B1cgIBrCkEhj/CQQx7wYLgZgg9gCqgTn5MNic6PAdqDPEKPLuHFY0KphVAEVXBBUHyY6+ZgThxhgGFuBANzR8xBU+SkTmHlLtppYFGPsPCAbP4BhBiw4S8c3BBz1I34KBUIiopT0UBJAjlOPyi1v+9Q6dVJas8ZTVLWVj6hQI90/leifmlAiuPm9IMT+kJ8p7HPzclj3qydMVXISABKp/y0/B6fb19lYXKbpQtNykmPdrfIafN9TsdWSZNDyCMG2jjjhcBb9ZT4hxvroP/TLcQwesrBzhu8PrXFXP0ZcxPPyPoxxSTlcXORz27M8NEHyxwdjVCOA1OFnNdGUi5VcuI8jzAccUMAMyfOhL92LjJRafPh4jJH3VHGyh1uXfuDC6MtTp5f5uO5DkxmIC8fAnmuqIoRY0SADhuiBqUo47fVJbZeNFhpLnD/4U2mRg857FRZ3Zuif5KQZUraU7JMyXNFgNhzRxQkMogccYWKMz1+wEJjixftEa5Mb3Olsc3TgwlWt2e5NvsvajpsiiA+kNLN0WjckEIgHEO2qaSrEWFDuV5fY3NvhvZpmUbtkEbtgLXdGRq1FtPjB0RJH3NBBCQCrTjxmBO3vi5z9iihvylYR7C+kEiJq9XHTM7vUqt2+fH36xSLKW+/+g8/P3qHu+8+BDcsKOKGdSF7GtFdjpD14rwTGSSGqOM4OcorWYdvZ27xxew9GskuVT3DC7DfrvJ98yuWik/oFRLoO6ENeUsIZxDrWDi3jZkBoOS0C2U+3fuFfRnhm9nbtKRCOBa+3PmOxb0mh15Gh3giIHK05shGfcYHy2B46Y4DDphDJZzyZ/Uy6+VZFs+aLHae0I0GLkGGeB+MG4BsTFx0dx/YzQzDAUEdInEMpRJ6FDwjlQJdLaDD4v6yuA/IzI3/AJWCv4XoHqEaAAAAAElFTkSuQmCC",
    "Basque": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADRklEQVR42q2UW0xcZRSFv/8/5wDDTIfLMOBAB9uOF7xGDUrxmpgSLdQgVRMkjeVB0ECsl9T2QcuDJPqgL760agPF1NTEJmYKNU16jWnERNOqD5Kx1MbAgMAMMJ2UM8PMOf/vw1ibJu2b63FnZ2Xvtddegq/adG1ylU+jUzw2tULSayK1RmgK0JrbT/4IwOSmZhCiUAZcKaiyHSaCJbzxfD2xsBf5zolZZv0Wna9EGGoMUJZxMVWh+WZQQiCAgO0QvauMF7tvI1ZXSvfZeeS7Zxc4fPBPQuk8e15ax472MFlD4F9VODcgdaSgNK8wlWagpZb+bRG0hv2HLvHh8Vnkgtfk4bjNkQOTtP6U5MjGIFu3R/gl5KFqJY8rCusVyKDSdvirvIiurg0MbwqxMXaZseFJnp1Mk/CaSEtI0t4ifEqyb2yG90dnuBTy0fFqA8NNNQRyIDWAoCYDY/cGaO9t4NydFfSdnOfg4SnqbMWyrxhLSExneQmALJAR0HtskXsm4ux8LsyeFj/HK3J8JzWm0vQ+Ucro4+WsSSTZe2CaLbE0KY+BEiAVOALMyq7uawKJgkatGZcHlMXeUJD4NovVCj85DUZPDz0Zl965BA2NWRafNKlU+pomgNBaa/5HiPjuN68jdAyBb1WRNQX7moPEqkv47KEeAF47v5/6VI6+8QTVtkOqxMB0r5/HXDo08p9RlRRU2g7nq4rZ1Rbm1+Uy7hhPYUY6MV1N/OsRvn0wQFRc4ZPT0zwSt0mUGkgNVw0mJu5fr10hMLSmLOsSvbuc3VvCXPFb9J2aZef3c9SfGkcLmHuqmS+aggxuXgtK88GxGbrPLWIXSfKGwFAamdcKTzaPzDsMPF1Df+etGPk8n49c4L0TcWypcSUoIFUEr4/P8c3QH4STNgMda9nRVksWhc/OkdcKWWU7TJVbvNy1gaGWWppilxkdvkjrhTRJr/Xv5QorSQ1Jr0XT9ArRkYts/jlJ9NEgHdsj/HaLh+oVB/Hx1vv0YEuI9BqL/jNzvPXDAgC2JTGVvmE4uFJQ7CiKHc1QY4DBZ+owXM2u038j+LJV+7IuHx2N88LvKZY8Blpc/Y6bp40SBeNW2Q5n1vt4u72e+Yoi/gE4QWHMOSGyVQAAAABJRU5ErkJggg==",
    "Catalan": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAAYElEQVR42mP894bjPwMVAcunFezUNI+B8RqDDFVdyPhlPS91Dfxzl5O6Bt7il6JupPB4/aJupPz/yk5dLz9yEKOul39cYqGul/88oG4ss3zZxjbYc8oaKueUfy+pW9oAAH6qIp+H7PJ+AAAAAElFTkSuQmCC",
    "Galician": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACZklEQVR42o2UX2gNcBTHP+f3+113d4yxrGwIbf42b0tJWHnYUvaiFHngRVKSF/EkpUSJJzQePChPyBJProQSHrQaG7U/abiZ3bbZdu/9/X7Hw70z1rDzdur0+Z3z/Z7zE669VgARkKAsnTuHmztWsn1JBUEVQTDCrMNYKVarglqhfzRPS3s3lzu+YqUIC6qzB4a8x4ggJag4YULhWLqX1ocfyYx5rAiFoPigxP/Aza66KmLOFxORIlTApRLc7/nOpvZ3pDOjJKzgrGDk3/OLqurljgzHn/UTUVzC4oOCBZsNhK95XBKONFRTqZZtG6vYum4BomBmEFd8jGpFSA+McPBxD71DE7gyh08AXeNIVwHVFPgIP7KcOLSGc3tWkfORpDMzm+Kj0lRTwcvd62mtX4QfL2AUjDXYhHBl3wXaDlwkVV3O7Y+DPBoYJukMUSFOk9QAOCMEVarLHPea6zi7ZTnRB2KAOS7QuvYFO1c/R42nb6RAy4NuTr8awAgYAf+bUaI6lRVfU4wIjwaG2X+1k29vJ1hcM0YhKNnBCswaC/Up4nCB5rqFXG9aSW15Ah8Va+RP4GQUgpKwQrozy95LHXzJBCizmGQgbiiHKoeL4HOe2vlJ2ppW0LJsATq9w9/DR8UZ4dNQnqM33nO3axAa5mErLCGvIGCNEHyEoJxqrOFMY83fgQChNAbAnZ4hDj/rJ5PN4VIOX3LDCKAQc57Nyyv/DZw8yYhiRegdyXMg3cOT3iwm5YrnWqqzIoRC+D9wugQROPnyE+fffAYriMgvqBFmD5zcAin9TLc+fOfI0z5GfERlqtOfGZ4r5USXiwUAAAAASUVORK5CYII=",
    "Belarusian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACEklEQVR42n2UzY4URxCEv6yp7p1dxPKzcFgjgxCv4IPFAR6VE1eeAG4gWdwt+WLZwgIWI2PPLsP2TFdFcOieX2EOrezMqoqIisqqePfkqc9f/kL3xxuiaXCtYGNpiPY62qavlV6VIiGJsEk2LcHEJufjYzAggbQGWoNs5di0QBsJUuBIIKFxnmxyNA2khKqIyQi6Bbife49oe45t8pdff6PMziHYDOxtl/+psVWzh7W5/DfD/XK9yPqGyu34DW/lTS0d//wT7ekptet2QPe/bX89EsraAasSufvzDYv3Z8RkgmrdqPueShuzr3JUOL1/l+bmDdQXzIZVK192lHqnjo0kqlYeitz99Zbu3XtSBJNFhToMCFPDCBCGGFRtt5BWSldCwuTpvR85+uGUs49ndCdHFCDV4KATB5eFdiFyGRQooCaoAZUVgYhq2iKiiDx/8YpnD2a8fnwHTYKSBv+apTmcV66eF07+6bn9sefkU+H6rDCdV5repCpqmMU0+HTc8PudTNZiyd/3r/Fv+4ErfSANSpYHcD5NvL3VUh80WGZSTLuotJdi2lVSGQDnbXBxCJeNyTcePaQpz4koUPO648NiIkgatmUbYfqAxRHMjhIisAxVpCIOlyLX+Rd8NeOq9QEYDRfBgjEXjLdjeAxCYnBnPMSRMJfPc3pfUA+hLJYUVWwgIJLxiMOqNdjtO6PNv8RXR3yDIdvhS40AAAAASUVORK5CYII=",
    "Bosnian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACeklEQVR42mWTXWiOYRjHf/f9vO/efbRZSyJHIsnXZmc+2sHy1aJ2QA4oanKslEWWRUntwKLIZ2gTkYjmM7HCkWJoZjayNcmyUbzv9j73dTl47vdrnvr3nNz97v//f123YcVVjRkIR5O07llGzbwqGnfdpffEYRbM+YZLWgIroCAC6dAwmQbnIJ22LG/Zy8DwbGyRIBpgEcWFgimN0XFnkPaON6ypr+HQne0gRJ9GsgYScaW8VKmsUKZXKjZWAqYYsCCCRRUVwcQNn/rH6B9Kcr2tmhef6zl/r5agXHChLQCrgLrIJeIiqQCKRQRUEecwiYDx3xPsPPicRPCXY4938PN7MSauqJgsEAVDJFS9olss6stxiqIkUyE3rn2kbfcitjRupPnSOmyZIs7kXPq/KnmwSJFDUS/BqGJLArq6R+jtG+Dc/bX09MwkKJVCaFYyFehhGoFd6KA0xukLbxkaGef4kQYO3twa1WRyCTNdFgLVAz0se9opxkBqAuqWFXP72RI6H9YQlClhaKPpZx1qFhY5zMBEyMQXJ2jC8u7DKA1NXaxfPYtT3dv49SOODfyABA/Wgh5tFqZaCEZJpUJGvvymvaWWRdX17L+4iqDcDyjfIS6iZ4eSgWVu806NUUwcmo++5HVPH2e6N9D7vopYseSgSF5kzaxNfuRcHyqCLbLc6uhh6fwKzrZtYt+VjRgL6iek4nKRmRp5Sh8gIA5bFvB15A+EY9x+VE3ng4W5FzRlsWP/wwp2AieCKYnx+Okgr14Pc6B1JSefhNQvbmHGtEl/zHnhI6uChCApkCTIBGjav1FFPTz5N03T5rlMBvNpvlxHkFBE8tZGhH/FGOqVVl6t8QAAAABJRU5ErkJggg==",
    "Bulgarian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACL0lEQVR42p2Uy2oUQRSGv1NVPZfMTEyCEQQF0YWIK9c+kU/g2/gcrsStG125kXhBzIV4IY5mMtNddX4X1WMioogFRdOX81/O+btMkvjH5e50XUfXdeScKaUQQiClxGg0omka7CLgRWTj/1YqcgQEjGDnMEK4xJrODAz7K5GjXxUi0cpJZgQLfy6U0AU/dkFMerz/iicHr3n++YCj5TeWuSOZcakZcm0849bmZe5sXeH21hVuTLfZHU9pQvytKfN2yYvj9xiPHorcVU9rUjl46bfXZzExGYy5Op5xdWPG7nDCOCZWueNoMWfvyxFHJx9JMQ4IscG9IKmCKWAhVjsSSBQ5p6sFe4s5e8cZSumJ100OWEwk90KRY+4g/wngUh1Nfw/CAAsRswhJmFc38oK7o+KkUDIOyIAQqmv3uosT/JxsPT9XHWBV6CBhxQnFSWU8hLZl8n3B1tmKUe7IBvOm4duwITcRmqYCuFerufwCBqAYIAXSg6fPuP9un5ufTpi2LSkXCrBIiZPRkIPpBm+3Zrze2eTN9ozD6QafRgOWKZCBWJzJquP61+/c+3CMHd7aVMZYhfqBAyYwF7E4qRSi1/CvQuC0SXwdDpgPEm0INMWZnrXsLJZM2g57eXdXuKBU+X3/kWp0vU+TepLgTnQR5KDaz2xGZ0YGUsyO9y9RjUltS70Gr79hLRYOlGA4qc5F6mtEcJG8D2526Nz7WIkAJJ0fGusJr9UiYQjridTn8Qc6R3zwRqxqlgAAAABJRU5ErkJggg==",
    "Burmese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC30lEQVR42m2Uy2udVRTFf/uc7xHuTdqYBLHWx0ARaWsCvkVEo9OCUwVBi7OiCFZQrAgOBCcV6r+gA+lEREUcOFJBbUEQ2ypWi5VgbGIakpt77/c4ezn4biGUbtissydrbc7ea5vOIgA0Sa6Dk7c7NA3ULbQtyMEMYoCpAvII2bVkEtg1RFcxGJQFlOV1RL0TCC4jydCE1HYRuwIpGSqXUH8ZJZBih7vSU9e9uxGCiWjCJiSNAhAxM0IwIsL2HsbmnsMcDAOBMFyGT+ogiCay06N5zlRz/N5Ms5FyKolhs02fhhszcZttc+TOw8wUc2yqZEGOBcMkdn/XIEXO11Nkr125l5EbAQdvyENked/TDNoRF3f+5oI7L/aWUMg5svkImzvnub0smKFiNpa0iqy3GX81OStNTlbQUpiT5Mhg3A5JPuD9+94FAq2PyUIJGEcPvsHXq99webzBFU98u3GOnXpABmRKTClhy189IVdCEpKDjPVqnQfmH+TkQyeZLW9AEmbG7vj4j4848fMJUmq7AbpIEoHkyEVtzihzBnnL9PQ8323+wMunX6FKFUi4O61aVof/cOz7V3nzx7eo2pYkI7lQEtY62WbfyarEnoHoD0TRiBQTZVZg/ZpMAYsBAZmM4z+9zeeXvmB/eRNtakhykjlVIeogshc+M5Z+i9zyL/RGTtYKzwKDrYbp408Sn8pJl9fwYISFBQ75rZwZThGCI4mQRK+Cu/4zli4EbHTH40rmNDGREMK7Ba8b5r48Rb2ywtbr72B7Z5j/5EPqX37lz2eeZXjzHhq1xATTOzC37fQqYav3PCbzhKVOEUBVTdi/j/z+RcanPoUiR+Mx+eIhZj94j63nX8IvXiIUJS7HzWmC0yJs7cCjwlNnE6lzwWTiPtyBfg9kEAzf2CBfPIhipD57DqZKLDlIXTPu2NrdD0sSyZ3aHZdjQADyEDqTXl2pGNFw1F2JLIL7RHxyHVz8Dx5qxhxrN0DZAAAAAElFTkSuQmCC",
    "Croatian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACoElEQVR42o2TzW+MURTGf+feO2/LGNIgrZGmaSoRTbSViKgGJa2PiGAvwZ/BH2ApksaGxIJ1V1iRIEh8iwULND5ajbbUjCkd8773Hos7nZKQOMmTexf3POc55zlXFJT/DAWqYvAaSFlMzAHN9VP+IBSpJwqigdLqNj4tKVIqFGjWjL6XD4EUEP6lw2FtJAohAvAiOBEuHzrKtbCR3tJjnm3tpuPKXo7rTfrv3gIxiMb3siDGGAzeQ5ZFMmMgSRDnQJUNz59TWdlKNhGw09+ZXL+M+93bMQLqLGIjMAZUwXtE9+9XhoZg0yZoa4OmJkhTKJeovRpjavQqLXhmX4xzfcteBl/doOvRXXRB2UIUCtDXh6jqv035OAGnTsKu3fB+DD5/wW/owfb2wOQk1GqQJNDaCuvWQbGIa8xOpGFKdEZhTRE9dgLOn4ehYXRiGrtnOCb/dQ0UhzFgDKrQEKuKGANTU8joKAwMwNMnyMA26OqKMxeJRX8zBBGc9wFjBJEIFn2DH99RVSRNY1sPHhKWr0COHAHvwbrGhqpC8AFnrQGgUqkxO1ul9tPjcoZleUdLZxfu8EHCxUvI4CAyM4PZ0R/rOfNbr1IXKbizZ59y+/YEb16XKH/7SZZ6xEB+icXlE87s/sG+AzvhzhPYuYOxchOrXJWl+QTnwHulUqnx9u1X7t17j+TzI2qtkCSm7ouiGlBV5r5V6ehZy+X+d3QX5hiZ38zpcy8odq4in7ckiSFNPaWv80xNV5ibm0fa2y9oCAHvPapaNyYSGgPz1YycprS2OD6UwUkg+IwsC6gGQLEWcjnBGHBp6huK4nAXSbNMacpBwDFeVpptQFGsMeRygmJAI3EUFXALZKpZHb7+8QUQgsY1SmwgNFZLG+oW7xG/AF1KWdFUjvRpAAAAAElFTkSuQmCC",
    "Danish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACUklEQVR42pWUu27VQBCGv7Gdc0mIQiAoigg3IQISJaKjoEHiJagpqKhoKHmDSDQ8ABVPQAkdUICICCEBBAhCuHOSc3xs7/wUa5uAaJjCsvbyzb+z/6w9nr8oAMkRDhJelJy8e5Ops6fZunWH15dvkO2fIVQlBYFKTpDjCiBIgQ6QSGQtTA5o138dimNOnO9i9EgQhsxQvcflCJE1gAjxdsFvnnCcVA5yXEI4kmKydr3wBggCEzIDGZYYf0aEqVZBC4slamCSk5EaXlZ4nqOiivKrMR5CoxESUBqT4VDrilAjCjHAE7Ly81fSmSm6Jw4zsbCfZKpHGOak01M1TlS+jX8KiAAYlqaQJpHvjqqSoDHCsM3l25o+f4be8UMk/R5/R/XlO4NHT8lfvGG4ukG+8Ybxhy3CjwGhLLGJlGxulsnTJ5i9cA6TJP4zvCjx4QiFgKUZ2cwesFh3G718p5/3HrLz4Cnjd5v4cATAseXr9JeOMlxZJ3/9lslTx+ksHCCZ7P8ziYqSwZNnZCvnLlG83wJCXVzDPWfx8xX6S0f5dvc+a1ev0T1whIm5WXqHD9JZnCfbtxfrTuCjnPz9RwYrz9leXSfzwQ7ZvuloCRcyYeMUy9J4hH4HSybxUc5w7RWDZ2s4VX1BzX0nQIb1umRKQGWJapOComWa0gYhDygx6HVIkg5Je//x6y5cAXdvOmWX+63tl8aFOMIVN1GpxXndSUK7Ws9/PwpWL0LCzFpjOx6PqNbSsVn4ExaBdVsFRFFPuirGRcF0rYCYpoV5C1arsBn/Be6U0ofnJYnlAAAAAElFTkSuQmCC",
    "Estonian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAABwklEQVR42pWSTW4TMRTHf8/25IOQtkmIhJCQgC7oJeimXKscgCNxAQ6ACMmCRYrEIg2kg0irydh+LJxkJmmRmr9k+dny+3/YFj6OlaCggCrETb1e1+eo4EsIKwgBYkz7YsE0AIvbksU1GQpxn7BW2yw1u7pQhKAQIy4pKQkG1IDGdChqqjekyH2BqFWyGHE0u4CFsoDiDvwqEdsGNBopjip4n+JqCTHsEikgDmwbJ18+wffP8HOE/p2DL8A4pNlBu8+R3kvov0L7r+HoBbR74NpgbXIcYxJa/obrMbIJ8yg0nkBniHQGaLsHpglxhSx/ofkPWM4RxCgiyf4+RKpa48NndhsqhyKC1Ah03aw7JFKJ7IitX0oVcc5pCGGvsYIxBmPMlnwz7ocRjDGVw6OjYwaDPq1Wi7IsyfM/3NwsKMuSQ+AuLz9w8f6Cs7dnnJwck2UZIQRub++Yz6+ZXl0xmUwYfR0xHn9jOp0ym81YLpd477HW8rTb5fTNKefn7xBV1UMceO9ZLBbkeU5RFGRZRq/XZzh8lqKXZakigqzz17F/Z/X7/J/YwQ4fev36D9kSeu/x3hNjRESw1pJl2c5Xegz+AYHREelrTfIrAAAAAElFTkSuQmCC",
    "Filipino (Tagalog)": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACkElEQVR42nWTT2hdRRTGf2dmbt5ral9SU1rcFDcuRHDRiitBEFzqSlx0U+hSWlBwo5BlIQoaBIt2J0U3SoUuui0qdSFY1BRaC62JNLYQEpP4kubPmzmfi7mvfSm6GOa7d+785vvuOWPvX/hdn1xaYHNtl/REImcHB+QgQAJXqx08gw+glHbNQQGsAQVMKvr1Tp/T5+b48doK8UCDFyEfAT6ch5qRA4ZzHZZLUQwBB979fI7Zr24TxhNCqOh/oKOuhy7re5MkL9uQlwido5y7NM/pj37BUsACeGnt+GNAsQdUwQVT2RB5Gd+6SbEeTe8YX3+/yonpqzgBSwHPXqH6L/AjGBJBD35G6xehf5lU7pK9y5svP8W3H75KUsA3t0kUYimE4pjXUYsmkGNeMDnRC8HGj6ON7+Dv87Bzg7QzRy7O6y9c5+LM03SnjpBLlxLGcRtDBASYq4K8tH8gUqxD0vJ5yEtAAxhYJCLKzgqvvXiICweucuW32ywcPMp8OshS7NEPXbIlIAJG8l2ODFZ5futPkk2+ATu3EA10nkHNs1gM7C4e54+Tb/HctZ84tr9D3oAta/gn7GMljtMPXbYtkjwzUR5wOK8xUTYx7/8gBosQnwRP2OQrrF2+wsKpM5TVddTr4aUWJciJOEGFoFoEAQOMXQsMZJjyuvBNtHUH673E0mdfcPftaazTwNgYyhmg9iUjRW6fpVbJEV77UA4W4K/pGe6dnSVOToAZKqW9FI821was2tujXELUqieVgsXI4ntnuTczS5qaQqVeo70uWp+t3rtWYZJIFiP3P/iU+zMf0xw6XCO2MXwExAhYD8HDuPVbAFv+8hvNn3oH7e8ycMdVg5ggGtjjoEreAxvGF+Jfq9Tx2aOEHTUAAAAASUVORK5CYII=",
    "Finnish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACUUlEQVR42pWTv2pUQRTGf2fu3OyuMWtiFGNiYkRJbFIIQkCxs/Ad7Cx8AMFnsBIra+19AysbQbSyUoSARshqQjZZuWaz986cYzF3s4kawQ+GgeHMd/583xEzMwAzEIGiX7J87zkbWwWUgdWVOd48vYsZmClVVdUnoKo4J3jvaTab5HmO53cYaDQwBdV013DO0Wg0aDQaHAefqjOiJrYwJFFLhAr2l491YwCIyIhQzXAi+AxAmDzZxAHEVKGZIkBQY0gtAsKIRE0xI/E4Eb53Cz5+6dLpFmz/2KfYKxExTI0QUss+EzhEchSjd7n98IW9+9Cht1NAGVObrRwRsGjkmWPpwiTL86e5evEMSwvTLMy0mWq3aI5lDMrI1k7B+08dXr1dQ7jxyMgznAPBEDNCpdSypgSDKiULMRXjHeQOlwkaAuyXKUYM78fHRgKYYbEmqoURIGvm0PBphmaoKhoVjREwXCvHtTyY4UO/hH4JVazNCLTy4bSxGAllSBU5wQk4DJfVGpmkOFXioMSfmzrB6s3LXLtyjoWZU2DKgycv6fX6gDExPsbs4jTrnR36vZ/ooEoO4HAnCpkwcbaNdHt7NtVuHdHs/J3HfNvchUHF6vVLvH52n43NHp87u6x93WZ9Y4fNbsHefslYnjF3ZoKVpVmur8zjp9otohqqllZvr8Q0HIgSYyRzwvzMJPMzk9y6tsi/4M2MrJ6NiJA5qdWNYIqYYoCq/bEhvztRnOCHazO8nXMjy5hilpQeJjze3Id2GSCEQAiBouhjYQBaHVjpf/ALoEpStdUN1SMAAAAASUVORK5CYII=",
    "Haitian Creole": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACMklEQVR42n2TPWtUQRSGn7kf2UVJVklIIgRNQEUlUUGwCVjZWIpV/o11Sn+AtVoZK7FSg2ijnYVgEUWNssTEJfs9c16LmbvZaAiXywwz5zznnXfOOG5uCAnMiKPiOPoBBAYogHmQBwsHOThQCWQUx8MS8BC8BApwgiytmQEGMorDMEsBx4Ht/z1TPIWsUpgCbSx5dBxwCOdE5hzBC/1bkKqQUWDxyG68mgwMnAMbBuRLFIT123CihJwjYUjk+ey9+86E5EAu+eSgHzgzW2Pz8R0ac1tMTu1x4/olvm3vM+gMcRkRgnAynIxcRhaoYZTk5mmEfWZ9i+nQpu57ZGXB1aWS5ctNbt9t8ujBLVauTKOOJ3cHoOhSTmCCYq39gdX+Fuf9Do3QpZQnuIzdjufk4gpPnzTYfvOepYUGG923zNc8eejjVQA5KFBqwJy1uOZ/UKy3XoBEH4dXbEk50VCPYucz72ovMTb5+vo3p89eYL31ibXWK3r5DD1zFAo01GU2tDilLsUeNUTAJWMlIYm8rNH82eTPw2d05xfoXJxBO88592WX5aKLH37HmSHEEBiSsetquI8zq4qgCEOKc0SGo943BgTa9ZxfEwOmBmIylAxjY6J0MdW8GIcpXX31eYxWXSBHGTyL7QKfCU8gS3ERBCIyinGYUl9Vm7ElYrsFwOchtp0MUqQqAYp5xbgyl2CMwOlVJcVYpepo2CGFAWMowxTSc4Mcl4ooKR6hD6xJflc+/gWI1AyEU6yUfgAAAABJRU5ErkJggg==",
    "Hausa": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAABIUlEQVR42o2TwU3DUBBE38YOEhLQAx1woQuUQrhzoRWudEAnNMCRBjhEIX+Gw7d/1sFy/CXLK9v7NLszDt6ejQ0WSHQRlP0PH7sXnu4fKBZdbAAoKuhY+Pz+4vH9FcuEjQPogA30cIJVsEFm7kRs2F513NzdwvW29o3fqzL6sWgvodbMQwEkQSlJgNq9bzCdAy+cEZRriX46rkYJSwKxjScrUgaabEoDLhGzqgy0z3eo08htfCBmFzkFGiimRyU9VO3O+1xS18am9fdt3KbKC6ZUuW57HmClzLicXdOl/ZHyl43x4PIkNrEuNmUUQoP9j40EsWKHnBz27J+SIzDU8trYMJPDDBtiExErRvY0IXJSeCz1MrA/8ns4rDBFE0OQ+ANHKW1MX0a60AAAAABJRU5ErkJggg==",
    "Yoruba": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAABIUlEQVR42o2TwU3DUBBE38YOEhLQAx1woQuUQrhzoRWudEAnNMCRBjhEIX+Gw7d/1sFy/CXLK9v7NLszDt6ejQ0WSHQRlP0PH7sXnu4fKBZdbAAoKuhY+Pz+4vH9FcuEjQPogA30cIJVsEFm7kRs2F513NzdwvW29o3fqzL6sWgvodbMQwEkQSlJgNq9bzCdAy+cEZRriX46rkYJSwKxjScrUgaabEoDLhGzqgy0z3eo08htfCBmFzkFGiimRyU9VO3O+1xS18am9fdt3KbKC6ZUuW57HmClzLicXdOl/ZHyl43x4PIkNrEuNmUUQoP9j40EsWKHnBz27J+SIzDU8trYMJPDDBtiExErRvY0IXJSeCz1MrA/8ns4rDBFE0OQ+ANHKW1MX0a60AAAAABJRU5ErkJggg==",
    "Icelandic": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC4ElEQVR42mWUz2skRRTHP6+7unt6skkmyWyiu1FBxd8bZBUWvUhED+YsInj0uIcV9LIHD3sWPCx4Ev8F8aaiB0HEgyKIqBFiZCcuEzfumMzOTKa7q97z0D2Ji6eqol5961PwPiXu8seGGmKGD4F2K+WnK5fIXnuThSce4uur77J17VOSPCWEAMFDqEADqIIZEAEOI8JhBmaYGQTF1ABADZppva+YgYiDOK4zzJo6xVRBFYcapoo0wfXIaZE14WrIjMgMtAm0BsLqHBdhiEAIhnnFl76maQ4LhhOIT2GxWZhq/bIGJBZw5eEEgkIrpZU6FuZzosSBKoJSFB5/cAc/34JYII6IRIgABMwMVUXLCp0UuNe3Nnjp8TUuLKd0o0CexCxZRb/yTL3y9FPneevyi2zfPGKnd5v+wZDxcIIWVQ2CQeI4e3aRZy+sI/bFV+a/+Y7Rj9tM9w8I0wJvoEdDZK5NZ2uTzsYj8MB9jLqrDLI5/gox/5TKcaVksdBNhfulYGXvD+SX9mNGJORrK2TdDpI4yvEx4XCIVRXl/gGFnxCRkC13aJ9bpXV+jbTbQVoZWpRM+7cYbu8wvNlD9PqHJpcuMuyuchhn+CjmnJTsb75KtH4v91x7m3SvR/XbLuPtHca/9zju36Ic3kErD5GQLJ5h4dEHWdp8Hvf+xst8+e2f/Lr7PX8PRsRZwg9XXyBFyTtn+PnJZ/joRsbFV57j4TdarGfGipbkxZTYe0IcMcly9izlkxtD3DvvfQYikMSgShoMqzxmRiJGb7fPB9c/h7kUEkc232K502ZpPidNBF8Fbg9G9PsDGIxw6WKOhbopQ2VEUrfDzJ40c7jlOeI8ofKBYjylfzSm7/2pepEgseCW2jjvtTHhVB8xUFMMw9TqZk8iNCgSgSQRkiT/0a4G8j78Xz0zQ0SAxu9GQ5rLjLt1mxkzG93JInjwBVYak+MJyUwr7CRMTE+cFbgLZPb7/AuZcO8QhxlfGAAAAABJRU5ErkJggg==",
    "Khmer": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC4UlEQVR42lWUzWudVRDGf3POufe9H/kkSdMYW1tt051NpWJrBUEQFxVXrsSd+wqCIK5cuXPhX6AL/wMXuhR05UpMUYzSQpVggs3HTXI/3vc987i4bwPlcJhhmPPMnJl5xlpvfavgGXMhd0yAOxIg4TIkgQRy8BrlGnkGCZMjBSCBAil6piTgFiFOQTCBO7hjXpPcCXKQkCKyCIGzQKHxlTJpHNosDQ+5fPqY1ckxRV1SW+QgddhNffZafQ5jF2IBTpNlnkocZECEYOA19tXye3r56B/OVce0qTAcR9QYIxKPWz12Up8HxSLbvVUedhbZSTMMYodSgeSZxXzKtdEut04fYAOua0SkxHATQhgCBBF69Sl7V9bJvcSVX39jTMGEyMgCFYGE09GEggoB4cAKSgxwgjKRTFLJaLbF/XdfJXPIv3de4tHbb/BfTOzOLDBMkahMVxVRNWMS+9Zj3zqEqBrIzRUKACP27t6C9+/y6NIGk82rtK5epMrHPHznNvuX14iUVMHIAIigmqBM0rTSjdmnmjk2HhPPLbHz5Sd0eh1ynfnjo3vY6zc5Wlth6YttaF49OTTD0xinGSKjlqPzy0yOBhRmFCFB0eLgzVdozfSJufG1p8GECA7UJmozcgzITxi9doeVzz9mbm6RjRs3aHe7lJMJz/bm8JMhuVNM/yV/CsyB1GFCoRLI5BypGdG+sEj7hx/R4JD15XlY6DNYnOW5jWtMtu7T+/ADRr/8Rev771CageyYRIsK+6m4rZ/7F9jqnmc3zTC0SBoPmZ8MWGtVXJp1nplz1tZ7PH/9BQ5TxcrNF4lb2/innxHoIZwRgb/TAtbZ/Frj2Adv6HbWJIPsUJUwGTI/PmJ1vM9FnbDCkOV2pluXVBh7scefrSV+b69gtvmNUq4bnjZkR1izDIRwsynXLUxjueBJY84WRw25JIWcp/1VxrxC8idTBASmU5QJqjGmtTJN5dkWwpELl/gfhGCuh5tOZD8AAAAASUVORK5CYII=",
    "Lao": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACqklEQVR42m2Uv2ueVRTHP+c892mavNHG8iZQqmgHsREVwaGTguQfcBEnsYODuDoUFxfRoYirCvpfOLgJSgZdJELrD1pRlCYUCUmamrzPc8/5Otw3KYIXDtzh3u8553s+99rPj78oAaFEEpIAgQSZGAISJDLFSFLVQhlI0CEWBI4oCZSsnM3AldhcNEkqMAKBUQUABSgYYOAFJJRJJQmgTGJg23t+PzPhri9wDPRKzsWM1ZyxlgPLwzHnLTGSsbaLAaQESlxJIagyytXps2wtrLBrPYjWbraDjAPl8JD1FbF2sMul2SHrk2B1/IeH6kCvyoixbx23yoTv+xXK15MLEBXLiqUwNb+IpO86Pnz/DV66cpnbO3t88OlXfL55A8712DjQKwmJsK75ocS6K9ekTJImgkTnRuze46P3XuOdqxucrKyVl1//mG83b2LLi2QEqBXhitZ+Ss2LuZhJxDBSHl7klY3niEhqJMNY8VK4/u6rWOcQgUmYAikJREi4MuF/wt3p3HF33I2+FCR4/vJjXHxijZwNGDnHLJvnEk7mKXNkokw6d4bdA27c2sYMoibQcOrcKA5kfSCUDwbplkkXlS4Tz4aAZ9Apuf7JlyDR9x2ScDe2fvmLP3/bxs8UMk4qa9G8lBEUwgqJkzLGgFhe5pvNX9l4+zN+/ONvjgNu3t7mrWtfoGFGsaRTnIYpEcIurr+pF2a7PD3bZxpHLGRlxNk3Z6df4qf74nB1jf7RC/xwZ5/h3hEsnYX5hDnxMCvTOMK+mz6jaT2CTKppzrbaG5ZQZxxUcXc09haX2Okn3KFnz3sGjKLgfMy4FPd5sh5iW488pUFq5Tbr20cwxwCgMyiILgNX4GqJBUiN4YpxhFGijZpADCeAN+wpGAZkitk8ZVr5j5jMT/eG+Bcub/EFTmgHyQAAAABJRU5ErkJggg==",
    "Latin": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACjElEQVR42nWSu28cVRSHv3NnPLtmZcertcGxLQs7UQziYURhLKUMshKJYilo6BEQya4suYj4FxAVBTRA6wZRkZYGCYE2SqQlIUSRpTgv2Xi9fuxj5t4fxa6X2LucZjTnar77nTM/A0yCtWskH39KeazEh0nCQuQYajbs0Gf686AxcntP31RuV3f+2thY3QHagK2trb1cLpfLWZZdWFlZ2ZBkJhGZ4X+/ydeLi3wex7xQBkGQldhLfqPRfGmv0Tx8EoJqQJJLkpmp6enJSqVyc2lp6aqkqPf5cM7m4oLEASkiJmAYAoTDiqVxV2S0CBQ5XcF73zx56QG9V0seMxF1EIC6SEA+Q+YFyLlIXf0gWWxmdsJxvWtEp9sF9J4nwxs4F5lzkXtQ/T6q7dxx4MzMCCHQZ9gd7jSs1xOSONz/m3rtEf88+JbG/hUaLc8rk6/hXESf4SnwGUMFYVGOu3e3ePjwHqXW+9hxia3qFyjdIjDcD1Sw/zXsrCLjjcUrzF+6xjOXMDRW5O3lL4nyl8jatQEj97Y/yNQh3+bg2SYWnnJ85xbtdJ5G7pC5mV2SJBlgqBd21gcVWIwPsLeVMvXOJ4yP5GjXa+SG86RpOsAwDPoZ3T7CzJia+4jzr8L9H39g+s3LjM5eACDLsn5gECiAiXAGaMEwC96wDnj6rffIj092jkOQpNAHNBFsCMgz1A11z9AFgzgWWAAoXFw4CbJ3zkWSCn1ABQq7j9Dzp/zRavE4TWkmMWNxzPlCwc+OJLvnxkqjUeT+S5r3Ptne3m7X6/VfATY3NzGpk4qfv2PVt7j1wWf8ciaZ0Y3r+ZmF5a9en5iYf7dQyM8BE5KOj46O7lWr1Z/W19crkszM9C8wDjLbKZPO8gAAAABJRU5ErkJggg==",
    "Latvian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACJ0lEQVR42o2UTW4TQRCFv+7psZ2A7cRYIEUiUUgQCxArTsGW+7DiHFyBSyAhVog1LPhL5CQQMPhn4umux2LG9lgCREkjzbSqvnrTXa/di8dPpJRAQiZkhiRMVq3VDxJmRjSjtERKhtW5HgiAlwhrmCEzrAmpC5ZAJAKQOQ+ZQ96vBKS6NiChRjexVinbVLkEq1bbfJdqtRLgHHiHHDW0Cuc9eF99NH57BbNNIYYjlLMZsSgwqQIAsoSVkRQjIJzPcHnAZRnOOZxzVVPvcTIksARlMSf0jw4ZPnzA7r1jtoZDQqdNWpQU4zGz0Rm/Pp8w/vCRn19OmF98ZTGZEBeLxuEJA7JOm/7BPs5S0lLZvyIWBbPzCyanIyajEfPL78SiwOc528Mb7B4fMbh7jLNkcq7exz9FvVfO+7/nrFKFk6RYXDE5OWX+7ZJ4VeBDTrvXpTPYZWswIGu3+N8IL58+4/zNW6ajM8p5gVkCgcsywvYWncEO1/f26B8esHPnkN7+ba7dukm718XnOVaWFD/GfHv3nk+vXuOe338kn+e4EFayl+NgqTrpuChJZYkQPgSyToes3YYsI8XIYjrlajIhWSK0ul1SSiil9UzJECDvcXmL0GoRGs2SJeJ0hskQAudo9XuVU1KMa0VmgGr7gbF2hpbAekzkHeDXwx4jkgjraa9gq6Kl1WDt7xpqso11a1gwLGHVLWKYVTaq+28oW3m90cCs2h6rwb8ByNsYGn6mMv8AAAAASUVORK5CYII=",
    "Lithuanian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACI0lEQVR42lWUvY4USRCEv6yqpm93QCzidNIeBgZICLBweId7intNHGyEg4GFgda4k/gRCHbFwsx2V0VgVM/PGlWtlCojMjIyO/TqgTFggb0/bL/sYsnMs5mqqVVYJoCc4GgwQzblEMw7QBEHQFvgBPwx9APpoICerwalSViQMBl1AIwEwjvMwP2YPcmBGgskKKVUQFBBNZgFGSi5kUIQS5IABRia6Grwlp+CyaVRXnw44eWXW7w5X/Fpk9k0KIiTMnNvnHh4vOHxzTWPVmvuH0/8NUwMpe6JHNDgYpN5821F+ef1E5gNtF7p1pw2LlUtiamxGiqn4xV/jzN/DjNjNKYWfFoXzn4UPl4OlBQzqTS8NUW9j5EFycTSp2b4OQXv1yPvNXYibQ0VhIioFDUhQ2hxV8bWznEfND9sIpkI78gsgfpIWaZkGVmYboCT9zJtQiItsRfXr6kxhNi9K60YqlhtKrenxo1qapjLBD8zzBlaWaZJ0UG0B0PqRAmIoPz77oLnXzfcv5xZzY0k0YB1wMUAn8fEf0eZs+PM/0eZz2NwPgRXEVRMljiaxemvytPziXj76JmrzVWIupPV+5MkskxylzpFr/pHDi5zMIXJNjenxskkxtoo3wtYixkshtDXWwkU0Wd3uZLMnSruLj0WpmImYJ2DktrByFi76feBs/sfBMi9xw5f2z7bJEPZgs1qVBstcdBXsGMthByu3BJLyyOQxW9jIPQDW2/awgAAAABJRU5ErkJggg==",
    "Luxembourgish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAB+klEQVR42pWTzWpUQRCFv+rue4coIRNidCMRBEVwI4JZuBJfwWfyOXwQdz6DG0GCBBLQOPkZk8mduX3ruLh/YzCgDX1/6DrnVNXpsou374Q7uIOE1r6RACEJ3HGJ7M7KnexNGyuRJCYYSSL1ZD1onUwSaPwPEhNgYgYWIYT23B13IUQCwKwlapr2jRCADY+B1F1romuJdJikizmqaygSNimhSChnqCpULSFnECgGLCWIoU1gEBMYaJXRdUVKb16TXr0gPnmM7WxjZYlyRpdX6PsJzeERzcE3/OCQ5ugYzU7RYoFWNXjTZh8jNp2S9l9iksQ/Li0W+I8ZfvITnV3AsoKUsHs7xL2HhAe7mBoX8raMvp+iLWVdK4Qx5lZFjRmKP/ED/w3AEHQzuNtWuxQMwi2iLnDU9t4M4++JukDrGc5XzmzpVC5Kg80ysF0GimD8z0rvP5/z8bjiy3zF2VLULiJiIxq7ZWDvTuLpVsHzacGzrZJHmwX3NyJ3k5GCkV38qp2v5zWfjq4wPhy0zehr1lBnd9nVbgnMSIWxVQSmZaA0qBtxet1welnDsiGl0trpkUaiziYLXd9i67xL5Cxmq8xs7l2sBl/iJJJy07sHyEa7uzEezzpjJDBhwYZBkQu5yA5pAOQMdd3bBRYgpI5svFfqxfor5IwYF78BVpd2X592hXYAAAAASUVORK5CYII=",
    "Macedonian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC0ElEQVR42j3TS2jdVRAG8N//lXuTNGnTpA01xqZNKbFRwQciqFhFoRVarAtbF4obkUrBnbpxoy504UYsQjeKioqlKD4XxQcIrkQX1rahxiRN24S0NOZVb+/9P1yci2czhzkz35z55pvo4j7Vhufo2kP1D7P7Wf2FNKUqKCu2naS2i4ldNJbII4qIvCTpYccJ+u7jyivEq19x4THmnqFYZfhLOsfJc2SUaF0iX6BcooZ1ET0VfQm3HmPgEa6+ytxbxFFMlbP4EVN3s/YzIz/ScRNFkyqiOU1rlgJVRl5RVNz4Ad2HmDvChTeIYuKyRESaUSxw/gBXjzHyLclASMznac5StYtXFduO07uPmf3MHyVJgj86G+z/p4oCyMBheh9l6imy9aSbWPmVtIftJ4g3Mv0k186RZFQlZUkK8QaiOlWDYhkVl96lMcGGPfTsDfw1F9l6lGt/cPFlyhZJStEKdEA68hPJpgAYVRRrNGdonGbxM2o76H0a1ylWmD7M6hRJG6DMyQbpe4D+g6S1u4TRtSjnKZbQpGNraDmuUy22qw9SH2PjwdBFOkBtO51jJFvaMcVlVr5j+Quu/UZ+JUglD7Oy5XmiDB2U/waeOm+ncyfZEOrt4AblCunfu2nMBPRYGH1Zsv5ehl5n7k2WPqH7wVCweZ4/D1KLSftJN5P0Bh5bC0SnqKIYSXBWGHyJzS8w8yxXvqFrOCSvTbLzfS5/yvzxMNFC6Khqd5SKwi1vkW1m+D267+TcXlZ/Dz/u2U3HCFdfY/IIu74OfM6+Q9zWcJkH4FRMq6BrnJHPSdYxcT9r50jrXG9QG6U+GpIbc5x5glu+p34zUy/SXCOOg6DjoqDnHkZPBoC/HgpiTdOgM6iNkN3QTshYneTUXvof57Yf6H+YogwrGXfdwdYPKTLOHGLhLK2URh6CInQMkfWHjShawS6f4eyB8Db2MWNv0zvOf2iNHGcM4E7UAAAAAElFTkSuQmCC",
    "Malagasy": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAABdElEQVR42pWTu47UQBBFT7W9iy1em0BEuIiEL+MTCPkvAhJCpP2HhQwhLQgWt+teAj/GM5oZoKWSpXL5+FbV7bBttkeCUtC7t/DhPTx8BJlgI4kqUTMZJWQTMq1NF3Bh03Lq2BN8CZti0wF9KRAx1YTWn/l/gdh4CYlYcst76R+A2+cmYs57yUkAp4GWiAN1h/B9mEFnWm7muaSFPc9QszILzAo3YBn5jMJ7TJeiDIKakwKAMMJoVhiYJqdtMx5RmAEN8Oa68Olby6toePndvP4hrn+KF/fmahBdsrb+q8DnPvj4OE4r/PIguLkq3PQNPDeogVE8GcSzwTwdTJ/id8DXxtxeQG3OzPBSplTRFqEUxqThroG7HugAz15MIEUz+NyWd0vJeYOLXcLAsiAZW1iQfzf21irMHy92WWYo0K7+NFDbm7IByAe+9M5Cx25KiTK5Y4VuIewr3uvCkBuFmUmtlTqOXLYtY61HgBvwmtNaEzZ/AEo+mUWQytTaAAAAAElFTkSuQmCC",
    "Maltese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAABVklEQVR42pWTwU7CQBRFz7RF2wRMIGiEKKYJiQv/wa/w6xUwbogf4AKl866LDkOLiPZtmsx0Ts57d8Z9rN+1Wi64mUzpX13SG/SJJYFzqKp4eXxi8/yKz8/Y+opKhslAkEqcUX+z1XLBYv3GZvNJufli/HCPJJxztMqEA3pAzyVh0QFCGGaGITIPjAZD5mXJxfQajsHCMcmQGZhHUt2BDElhXyTzu5JJMWA4uyUtCjgCQyAzJA+yCDqECZEV4xGz/BylCUdQDaiB7YxqqGQIWtAsLXLSIudkOSIAqbZFKAS3gxkia6Z5UjAC9zDJQl5hRTvgH7D633peNOZ1CNsb/qMsgGiFQAsmdQASrRSsonqEdQLGNBstKt5P7a53B2AwcY22TbRm2tGwPuBotIhAYOwD6zBDC1b68Tqa6Ueg957tdot5j0sS0jSll2XxXVu4Igm/w0ziGxR6Z/Y3xwQNAAAAAElFTkSuQmCC",
    "Maori": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC10lEQVR42oWSX2jVZRjHP+/zvucc57azzVSEqJmCHmMIiZhZZBAtGCWUpBTeVFd2ZyCC3QoJEe6miy4KlLIIISIqd1MWCf3ZGFuOIrAYZjnH8jjn+Z2z3+99ni5+v3NgInTx8MDz5/M87/d53dVjJ633yUf5IFuHTf/GoQufcOrplxma+Znh3RuZqO3k6Oi3jM/M4coey1LQDCziYgQHZg7MA45wesMOXv1nnsOP30/dqvz1cZ0jWz2V2sMs7drFVx9OUuqvUumu00pa4DyIQKZYpQRpChbBNB/y6/FRC1O/sDRxCZpNQk8XrfoivrcbX/LcU9uIbn6APRM9XFlURAyLiojnyPYyF65FxmcbSDBUlbD6zFmSwUHWHxwhWGTu/Hdseu0llv6ep/nvTfTKLMnY12jYC6EPNMWZoVEZ8JGyRYgRcwYYYfrtUzy1dwtzY99zuVTl3h8nmXrmBfb0K1fHLvJudoANy7fRjyZhPsE8WFRwyhtTAq0WrBKcOKzZJKTVKvUz53j280WGHxzgrbUVDp/4DFkzwLnn11N770sOXeqB5RTEwAekFNBGgiQNtKW8+FAvZYHT4w3kiZmLHPgmYXoOgjP+WPZ0V7s4f/Yn9n26wP7X9zM5IvSXFJaN5wY9x7cBThAMnPLnLWNmIQVT3O6RUfthNsGLEgRCltLCA5Bdv8nWx2ocvM9454vfWUgrPDJYZtuA8P7UEs4phkHU/MpOcQy9aYKi1k5QfAMQ79BbDVCB1QEsAwQANAUMzHCmgGGqBHGGqoEqDgUzzPJCTQ3pKiMoWcwAw1kGplhOLepzjylBVaGwNgjVznQtjPYWQPEMXBHPgTk00AFaJ9huxuwuvpBFYxGO4KzTJyth/2ex0CzivTC8pY9N67ogtuVSZCXsblvpHXkFjSDCK303GOrOIBaHMSV0ijXmV2w3OsBcR68VwwBtJZy4voZrN24DWZ5C+Q/5B99JgYGALwAAAABJRU5ErkJggg==",
    "Mongolian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACF0lEQVR42m2TO44UMRiEP7u7Z/b9EiAgWSGyjTgCEUIQEHMDDsUROAAxARkSAWRIwG6yoF2kmX3MTI9dRdCepkcisOSW1eWv6i+Hz0+fW8k0R1csLzfIgu204M3xCz7sPaZOC7INQFQmG46vf/P22zuwkE1laDCVTVQysVly59l3wrhFCWyBARkksMseoCFUI3ZjZC9G9mNkO0BtY0yNMkqmvdxEbQALZCx1e7sTt8sSKJMlQiFEQnQQMbeB5uiW+6/OGD+4QQuA3JGtCOXBKt8WVlm4mDA1EvXBDIKpNlqchSqvi/SEAiJIOAsQtouJzlWdZ4E0qZl8OmB5VUGV+5v/CXZDQYbQnQkR7O6uIiabuPfkguZozux0i92TCQ9f/yRNIwEVe6uhqAyru8B2cV7EANvU916eoTZy9XWXnZMpaRZR6n7oCem+gwthsbmqjYuYgTrfVjhDaDLLiwbGGTv3ZLYwoackBEKh7fOzSstErWVg69E1o7tzqs3M5MtOCXtgd1gZIlbu6tJnWAht6liJxfmY9rJhdNhCMMoadE7rPQy5zxC7z87FfrRNuq5I0xo7QFWslIFYA/E+CvVEK7GesNrMxFEgTTPz8wbF7gkNC7zWw1B6uJo0XhOv/3zc5+bHmNvTESEaRRhvtTjzH8sqPTQqFRrmZ5v61/tDiJlciaVNkpEzyglULJYpe5CrSo36V1LO/wL1VEj9MDWXeQAAAABJRU5ErkJggg==",
    "Nepali": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADTElEQVR42o2TbWxTVRzGn3Pupe26lsu6gW4KhThm7GBLaDAkmFSUoCYYv3BrxJCpGEzMsPiSLFk0XQcYZYbMyRIxAZkRSHoNGr+yDzQhBMx0TiY6XubYXC0be8F2Xe+558UPXSbDl+x8+icn+Z3nPL9zEInEdQCofOZI897I/vSLm1vOVW3teBu7+wMAoAAKxCkWuejjc0MVl8ubbw9Vtmf6ImcyfR+19J3oCW5pf5kQIjUkpGkmtUUB5ycpeBZScclZMH1D7Lv63ZpTo98f37Wh6VuxNbnKsqIiCVMDFFkckCpCGCNiYpqqpzdrhd3PyYcmh8Sh0d5n20bPXjIe/WBHFJbQQNRcTeR/gXImD23VCvgbo6g8eQD3HX6Lejvf1dSGatZw65f7vxjvtbatb/pUmBcCqVSCa4Aq1mAuqEKfJ1MKMXEHtMyH2e5LYEqBDaXhuTbiYlB4YnpQ1s+Mv9aV++PJo/WtB9OvvHfaihH73oTzQBAKOZ3FVMtROJSCSYXWsnWClDx4Pmz4gsu5vbrGyWFPbqR6i5P7/Kv2lw6fCTWfTUN1G4XryalB68+FQCEBCpBSD+AtgeGi8p07wzTmrxs9FevcjhMda1faY3UrnWz1ajvr10AIkew3qdHzbwyGsokiRel3t6kKNtwbQ6hINAJ+L116zJLHu7p3Nn2yV/964MjzI0DvCIAL91wz8a9SZm0QoxTlh96EJ/wIPDVBuPfHaFn9A7w1czm6LbQvibjSVTi8xAyZrjgietH2wmc0n1AyDur3QnH+927mNnIc+lI2wT+c6DdxspGT93t26VEiLJgaUgmxMN/dll0usN9vYez1A5JuqhcEQP5iH/KXB6gsKdWWFcZ5m7Bf8Da9GvhmU3KndjE6+VgkrqdSLQIg6p+WpVAlkkn3jz+7WM8VCABuHfAsIeDCwSwINewp+6Dof8rH7XNf1n3ckErFev8zIZHKPeAup7+6jWs3XcbwDIhjsLy3wskGq/hsZVAUXAFpu708j7bpn9bXsqkfjq1p/OwmlR3sRucVUvw4Sk+sqFUAMEjo9YZlD+8Zq9lxGta63NwxgJnx4WpX9drc8MZaZzJcwQu1fql8XlmQHl4od3RPgIKoohyCvwB2l3PDJqck5wAAAABJRU5ErkJggg==",
    "Norwegian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC7UlEQVR42k2Tu28cVRSHv/vY2Zm1dx3bixXH4RUnRrKCQKIACUhl0dAhJKhSICSEQk0XKGgIBW74Eyio+AuoQFRIKYjzAtk4DzvrrHcDHrO787jnUMysyUijuffOPed3Z/R9Jt14R1UUUGQ0onX+HP1rm7z4wSZx1GD7+8+Y/fRjJvceQtSgCIFChDIERBSD4lVpAl4Vr6IgAQBEINRjVVCpnkFABVsXxsaAc2C1qlFFRFBV/HTh5DKmbq7VPW0uiopAXVit1WORepviMUAQNM8J6TEhTQlhmlxvNAa1BjMNe7qZan0IBWvxRf8QNztDdOY08flVorVVkiSqGoogopTDIUXvMS6JMc5inUOtPflNWpbIZILkOX7h2ldw8WXS1hwHBeQCw70hlAGcZXahQ+u7b2n/vgXbO5Q7u2S9A8JRihQFxhr8XIfkwir27bcw3/z4m/708xY3b9/ncHhENinwzhJCwAGXXlvl4qsXWF9bYe3sIs8tJHQjQ0tKvARKYzm2nt205Ncb9zAsXVZUoZNgZxOihqMsAmVZVp/dewLHI3AW2gluoU2322F+foa42SDPcg77f/P4fg8e9THvX/1BN95c55VzS3RnImJveLg/5NLlTbyzfHnlXfbTjJt3HrC9vcf+Xp/8yRGMJlCWYICkyamVLq+/sY7Ru7eU69fhxhb57gOi5SUOP7/KysYXxJFj8MvX+D9vQfsUo/Y8/QJ6acbweMw4K2g2PM90Yl6Yi1lKB/jhex8iaYrxDiYZrfWXGE9yUEFx9A+GzHz0CdnhgPjZs5xeWeb5M8uwuABJAlmGPuoxuvMH/dt38S5q4LqLFe3+X2ycYAw1Y4L3Dt9pUwwG5Hv7ZDt/8U9RoCFUoANYi40amKhZm1JDqmVAaw2NBNCnWFOwzQamUblQAf5/MHWARwQVwQCm9tVMyZ+aUlujIdSOa/UaPZlrranX2uUSmNTUj8djkBLEnqimqtXJtKKsClMQThRUVf4DDmnMBXJmz+cAAAAASUVORK5CYII=",
    "Serbian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC3UlEQVR42o2UzWtdVRTFf/vc+76Tl5c+k8aPgCAETEeddKQgDlREcKKiA+nQuXNHOvUP6MxJBw4rzkRQ0Zm1FRtsSQppq22az76X5H3ce85eDu4zA1FwwWHDXofF2mvDtl/ffleSwB25o+SEbpeHT0U6g5LuHyNS5mCGS5QxUspJyXF3kAhAHcgkcmZNSahMpPWnmXYbdNMxYb5NubKE3XoA0wKAuhl1AmSGQgB3XEKzmieBu0BOJlEO9xnNjWg5pLGY9vu0zrXh/hjySgCpMuHO39O5RHKRd7wgpMRUUJjB9gn1CxO8PUZBxK0J2XagmTtFcqLApcqVBC4QBHeaiuTfW4+fa11uW4fkzudrgflyHybnKetDWsUj9hqJB3JW44QFL2gqkrljqpwVggE5d0KP/OPaOgUgdxZ9TP/yO0y+vML5Dz/g8OaPtHpNfnljnY++2mC5ndMrx5xTQdcLGkqUgkNy/qTBY2rkTUXanpgk0TRQv0fj5TfZ2dpksl+w9NZ7NLeHWHGDUavOkbXZtBYyqiw9gURdkbqXBHen9CoK5KTRiOzZZVoWqC/Mw3MrxPEYGQQ5dY90vGTOp7NXMucFeYrIRR7MSBIxOqfjU5hOyTGsO48aDYIgTabkZpiBmZALaeaQauNmkJmR7x+e0KxlLC52WO0t4ju7HFMw3dpmEkuWLrxIefCEeDBgoIQBtSyQzUaWOyklyqKASYF99sU3euXiC6yt9lnotNm48gnD6z+w/P6njO7+jh/d4mTpEtdO5tm8t8O9nUMOjo45HU2JMZKZ0WnVeP6ZPi9dXAP9A7s/favvLl/So9193b52VV+/3tfgtxtnfFlG7R0OtXn/sTbuPtSd7R3tHQ7PeCtjkhkEsyqLEDi4fpPTwRPiaEi73WTl1deIMRJCRgjGfyEmx6rL8G9sBAzyrAqeSqj6LWYFYLasij8TTClRluXZBckbDWp5Dp6wkPF/8RdwJfVjQnvUjgAAAABJRU5ErkJggg==",
    "Sinhala": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC+klEQVR42lWRTWtcdRSHn//LvXcyk5hoYidtx1JKQUUo0SLahXSjfoCCgp/ATyD4MXTpwl23LhTFXRFf0GiEEmxNqrHRJm0zNp1kXu/ce885Lu5U6+LAWT38fr/HvfvB2/b53hKrxQHfnPyUSeVIFzL03AV2t4Ubnyyw8JSxfFZYOl3SXK5I5itCquAFU6hyx2A/MOob8aObT4J5Ts0pZmBi4AyZOMY9z3gE3a05bv1QEpOMJDWShhJSI0RBxMhHRu+e4+I7x8Q0VpRVADVMgZqHCax/vEhIlLl2TtYZ8XBjkSJX5KEjeKMykNKRtYx0Qbi5HogiiqkDVTBAqcFeyRowHXia5yasnC8oB31WX5ggYnTveJ57bcrhbwlbX87jnFLsZURUQRyo/QczBRXEBBFPo6WMjxwvXhnw/CVhPBQ2vlc211NWOjnLl6f0flwEBV8nM7B6QxSQGmoKqgoo5pQ/7xb0H8DBXSiPE1ZPGt1bCa70VFNDMSJmoIqJ1qDZjphhKqgCQZBBoPtHi97aAJ/BL1/MUx1H5pYrWvNTzBlqzCqrm6Ws25rWVswUM0d8OmfSd6y2I61FQyaet94b4UvPE52Kre8Cv1+DuZY+BnzMcg1WRBUfHPu/BpYu9nl1rUGnnVAeQ3J6tnUK7VMGXlHT2YaPzh6rDKgZBGN05DhzFjrnBRtBkikyrciPFSuNw/tQVYY6eyRFMa0l1H6sfrxRFspSW/jr55Rrn3mGQ2FzAz58v8HOjuFSYf/2LBf2/8oo/56pkg9raP9epLcX+GknIwlH3Pg2Yfd6k+1nK/pDJWkJREVKI3pTMIfDZkIAdZga7bUxvf1Afj9BFc5cGNNcKciHKY2swrySj4x8orXAVokvC5AJTEtwgHfgFGKmXLoyoZg4poUhKPmR56urTQ53I9l8xUEXtq9HdjYjZWW88kZBfOlEzpvPjLh84gjf6pCq4QLEqNg48PLrU7p3PA/2Pb0Dz+jvlJAZWjpuf91E1AipElOj3w38Azcm9ZzcFiclAAAAAElFTkSuQmCC",
    "Slovak": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAC40lEQVR42q2Uz2tcVRTHP+e++15eZsw0mZmmaUgT24o/im4tFQqCdeOPhaCbglulC3XpIutSKgjiP+DOjW5EFxbRRUIVUUSii2KrNUabgcZM5mU6mTfv3XNcvOm04tYv93AOnHvOPeeeH2Jmxl2YgWoli9zjY1lVKYpiQmqGE8F7T5qmxHGM/Mvh/wAf1DAznBOkl1GuXYU0RdotXGsOabeQeh1VAwFB7qbzH2dqgN2HYv1r67ZXbHduyQ7eec96Tz1j3eXHbPju+/dfs6BqZbhHqjrR+S83Oqz91GF9c8Br3OSV2RrD1y8QP/s0srTI6OJl+t98z8+bGUdrjvlmDR85JoGOkQ0Kfryxg3/x0jpFXlD6aV5e7BHNHiJsb1Ne/43w1y2idIp+XvL8xTVGu3scOzzDkdmUdiMh9RF5UdLpHnDjzz22tjN8LYnwHnYkJrFAqNWwkyeJDzcxJ9jpJ4mu/8F0HHF7f0R2p8tGESBo1RGmIBBFQi1x+BAU1NAyp5vOEG3dpPbmG9x+e5XGV18w9cs17Ow5yiLgBZLYgZeqKKaYVq1mqoSg+CiESleUXJUWy0+8wHetIZ9eW+C8PMJLvoM2F+j1cxILWAmGYePuEFPEqqAiDQjnP7EkjJgbZixzwOOnH+WDH/aZGmTkBRxfmObMiQYffrsLXpFQElkg0oAzxcwoTShNwAS/unmFs71feXi4Q7rfo9k5ykPPvcXqRp35xZTLi9vsf/YRdZr8nrbZihv87VKG4ikQIlVmwpCV4S5n7mwieuy4BYMhDhWHDgY8sHSEz8+9yoPZLU5d+Ziw38fFnhxH3yXsuYQsmiInIrbAofKA+aJPXXNkZ+WUYQGnipmCCJrnNCgZFYFBMg3eY6o4DGcBb4pTRTDMoEQopErbR1pWpTdDzMAMF8dkJBAbkSqEEhuPmhqMxtlMRtAUMcOb4Rl/bFClANSqbRMZ+IlJ9dBkIwFuzKvdYtUx5R9I08YqfIgWZgAAAABJRU5ErkJggg==",
    "Slovenian": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACkklEQVR42pWTzYtcRRTFf7eqXn9M93zoZKIjQToSCAGDK8GFgu6y8h9woQtX7t27cunGrX+BuHNhXAQCIhgwCEEhzgxxnCBmTJOZ6XS6p997dY+L92bohYJeqFvf5957TpVJEv/RXKIqS8qyIucadwczipTo9XoURYFJDWRd1Xx26z53Hhzy7vWX+eCtKzhGMP6XpTo3UcrpMz79+mcmkwV/HBzz/puXyUS8zd8As6ZvvP6hAkgphga5X/DqxSEb10f0n4yxECmwfy19mSgzCGZEA7v5yyPd2nnMD/cO+PD1l3jvxmt88sVtvvl9xujSc7yyOeDa9ipXX1xjdGHA1mqXok1i2Sbzip8ejEk3Pv8OKsFszttbBT/uH7FzMObu3il394+hzi05keGgYHutx/ZGnwvDDr0UWFSZw6MZe3+e8OhwQopFJCbIacCX9w55wb/n24cz4toK5g5KIJFdTJ+V7J6csvvbGLI3pLnABNGwImB89JXIwiSUHaYzGPQxFwgkgZqxoaadzV1IDnI8O8pOSjmTHUSAkGB9A+oa4aBMcCe4A0KtGN44JGE0mVp2ojKpTitQlayePmWznNHLFSWBSegwiV3K2MFTp3klniHXoAxqgzggQyHhKkgf/3qTd8a7XJk+Zr2akzxTC+YhcVT0edhZY2dlk/srF9nrPc9Bd51x6jOzRI0R3RnWp1yeP+GN431Ml0aqMBYEaoEa4ghykpzkmeQZIUpLPI0djmOXk9hlYZFCmY1qxlY5ZZgX2F+jazJ3zM/KACTEuRa0qwQ50Z0oJ8gxOQJqjNKMLEgp1w3QmZpLgC5hQGjXJZGBbAE3A8X2TiNMlEjIm4PuVC0IEgEo4PzzaSkYiLBED9L5/t8vMpK5CY+OVAAAAABJRU5ErkJggg==",
    "Somali": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACEklEQVR42m2UPWsVURCGnzm7uevekBQaEMEPSCWoqJ12afxoLKz9AZYi+A/E1trGTrCxtLdTJPgHBAmKWKiJxOTem3t3z7wWe/bjBrthOfvMvDPvjD14+V0ucBcSuEASLgBwCfcUeyTWNV5XeKxxT+8sw7IChYy8hfkAJpHgbZySEbCsIGQFJjCJIJCDuyN38iWYCydV6AkEuDdwo69eg2TtW3dSha1keulSozk6FBkECxwcOWZNYrGswL35Hob9i64kX1QRpgtnfxq5eq5k6+Iqk3kkC6kdLpQgLUwuggawNq6jWB0Zl84UZAY3Nktubo7Zm0T2DiKL6B10CHNXIzm6Br0BBJO5c/fyGk/vn6bIA1UUj29tsHtYs70z49ffisysgykxQguLXcamP1UUz97+5OOXKUVujEfGw62TXDlbMp07dO+9a5O7CF1lg2nHKFaCMa/Ep68zzCALxqsPf3jy+geTWcQkPHpjmQSTizx6b4V+wlBFp8iNe9fWebO9Tzkyrp8vWSuMYCJG9cORuuHk/4NJoo5ivQy8eLfL+88T8mA8urPBhVMrfPu9YCWjH8jANnb7+Y66tfNjm+HiaCHGI6Oqm8mWI2Myc8yUNiT900pehrWubx4AnMihrr3bksNZE/fVHbONBrss2VKFUtP04ZrZ8HgMgN75sK2wvSLuIAMMWZ4uDu3lGHi1VeYD6eIfNIR1tOtFYsoAAAAASUVORK5CYII=",
    "Tajik": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACJElEQVR42oWUS08UURCFv7rdPTM9GB4LIcwYo6IRw4IFO0Pi/2DlL9OfwoK1K4MLQ8BB0BAeRsTpmZ6+dVz0DI9MwEoqlUrqnjp1b51rX0Citv9FB0Zjj+McIAEa45gSAoQwPqnazWqfmITcMaAh0bynmZuRujvRfYqRbuU2dgBCQCFMA8ZIlEizly+Z29wk39gg7XYJ7TYqS6qLC8pej3Jvn+HeAcODfUYnx0R35D7VHKDV6WA+HMgaTR60ap/q4pLqNGN4sE95+J3q9BTv97Fmk7TTIV9bo72+jkmSYry5u0lfCWKBBntYNotlDQh9SFYf7G1y150HuB7EYHSCqisITYgFhBxVBdZ6flNzjWRYCKTTYLdgqyus9RSNzkB9LFuCpIml6TTg5M3qrRAuJ3q84y7Hh8do0EOKkMzCoPfwyFWslITk/oqTj5SXn1Ayh7VWCPPvCK1nYGAEhEDgOIaRJiGhKAu+nR3w4/dPilFBI2mw0J5jaXaZx9lr8rkKQglpBu2Vu4xqZEI9LLb1YUs7X3c4+nWEhqo1pVpHeTNn8dESLxbfsLrYZXVxmVdP3tJd6DA/s0Ajzahixfmfc3YPd9n+vI3xHpHWtxkUMBmSkAtFQQWUY/FOZJNB3shJQ0qMkX6/D3/rmjRpJyjWh11es/OapWFYYlhumAwk3IW7UxTFTS2QzCSYG2ms4s3XMYleMxFC0l1xa7J2dr05chFjBId/kEUvKGjXbgAAAAAASUVORK5CYII=",
    "Turkmen": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAChElEQVR42m2UTWskZRSFn7fq7a6qTkjiJOkIQVD8YBhxBBlwqy5EXPgH/C3+GDduXQuKu3GjMDIE/GCiJmRM1I7Tne7qrq6657qo/kjiLF7qFkU995x7blV499vP/KM/5nwyO+RocsJB/Tvfd7f44v4+e03gTr7F2fQSkyEJbwzVhll7D44nAToBTyA2acr29Jzs4QmHSc7hqOLogykhJGykXbIk8kJng+1OwfH4gnkUdCKJpwR3HEcuZAIZCYiqigzyGeXBFU9eKng2zEgRmzGntIqfRqf08x1e3uxT1hWYI7P1aQwk3J0kqOHZLOPksMAKZ9QL1EqorOJ4fM5gNiJ44MHua+C0ahByRwt1uOMuJBErD+zmE955eMXTboe7kxFPPwTzHWpV9Ds7fPrmewznEx5dHlOknXae7iuQa3kV0dV2PMsCP+4XlJfGeJrgGDiclQM+f/INf8+GZEnEXPhKld+AuURMMS6uuvzcz9nfLTi1in+nkcRbWyYxa8YLZe2ccNEK1AK6tp3M3dnOKt44Kxn9NuT+6RX7GxMqgdOqCUAjWwDWENcSJlyGy4mNO710Rr+e8k+dQtdIGkMLGwq+sreyuayvKdaijqkazquML9/fI4ldHoWCauCkMswFzk2I6xZ8GUrbIDZAbsYrx1MGVvLWcMLj17epcQoJhdvA6+lq9WxZJ7WczW7Fg1/+4u3eHq/SJ+3OV12ldYLrY/+D4Q4SMbgxmmXw8T36d+7i98aMfj0iqGlhXFOGrxq1tW7MUxJRiKQUVfMiZbyg990PFAdbWKD9nFi8/LxQbq2MuxEbQREr8q++5k/rsdOZ4v0Cm9Xt3yRc2zd/TuKLxcYFcv4DC+V+a4BbrnEAAAAASUVORK5CYII=",
    "Uzbek": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACdklEQVR42n2Uz46URRTFf7e+qu5p6GmamZEQkvEPQ+KGDcaNiRtXvo4P4WPIM7DAlTuNC1fGxIWwUBMCDAjdQ8+fnu6vqu5h8X09IBpqU6mbqnNO1Tm37Osff9eqOj8dzphsDYhAdae6WFenrQ4AErhDLlBbKBVcgMACxAShIX463uL7pzNUncadZBAkRsGIMtrsWI8HQIoQIwz7ouiA3cErcZkLt6+O+ac4MSVW7iCoEmsywSpBDu5IQqgDVzebBBLmThDE7x7P+DyI7SfPma7WNLVSgfMUKU3CQ8RHWzBIEEKn0r1TJb9QLgdfr4nf/PmQL3e2uXOwx3Q6IQ2HeM4cH58yX5zy6GjBg/lLHixbHlZ4EiIv4oDzpsEtYLVyuW35eHXGF0mYlksxGvH+IVgcw8s5Jy/mzOavWJyec94WBqlhd3yJG/vXSZ98iBVJuGMCs39jCJCBQsCAANh7aCtg8t4qCb2zwTYMZheOXpjyzg3MDDMjVipmDcHsP+wCuhR656ToD75FtomUREWYJLHI8OyQs5MjSl7TNImt0Zg43YErU5g0//eqqH+Ct4XE+3e/5eeT3/jDnjGPK1orNA6XS+JaucS+driVbnAwvclHezf5YG+f7eketj3BYoJa0Ksjnj/9m1//+gW7fu8z5fGApmkIMnDhCHenqFBKxlYt6SwzOYPdZWI3j7hahyQaWs/MWPJoeMLhpGAHP3wl5YKr4nLkm5bSm34zcDNKEBmnqFK9IDk4BALJA6mIWEqm14QMMPXr3nmpc0YiCIYuhhIogELXjnJchSonSt4ViqPsyPvfxdQFD+tAN+BdcHpjNvW+z128BkCFm6518s2XAAAAAElFTkSuQmCC",
    "Welsh": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAADdklEQVR42m2UTWhcVRSAv/vefZkfJz8zSSbJMCZF1NCibaRVqiLZiBAxZCVa2lKpiEIXrnVhFdRVC4KgSCsoYhVqtSiKVERFbLRtaDrpmNQ0fWmaTKeTZJJJJvPz3rv3upgUET1wNmfxne9wOEcYYwz/EwbQgAUYrUFrtDZ4vofv+zRFo3i1GloppJSEw2Ecx0HcBio/ID/5F8XVFea/PIOXK7C8tMj2lw+ya+TJ/zScm7xCoruLWLztX3XJpoElbWbHJ7h49nfcDz5mSKaoBKuU9o4wNX6JidPfEmqKEE4lcTMZCgt5Xjz6NrF4G9oYLCEA/jEE8IGFTJYLx09QHx2nN5vjj+EB3J/Pcm+hSJIYNhDF8NCl70hu34b723m8wKd/8JGG2G3ecu4mx4aeJdHZwdDRw1ilDXTY4Ybr0ldWdMRT2IlWWtvbyYcEK8rjujvLpwcOkdp6T8NICGSgAyzLopS7RXQuT2ksy7WJy7ROu8g7t1AXhi7h0KEFBkGltMTAsTdZHLvM1U8+p3fPMM3JTrRWaAGWYzvYwib1wDYGnt/HuXc/xP3xV7SMkF1fpnNynrglyQc1ihEL94mdsOs+wtNzrGay9IeawYAlbKSwke/PfsMPt86TrV1HLl7hwNQ60SqshzQxX7GDEDPUSGBRLZd56uICMwdfheFB+nrvpqm4gScUc6vzjC5lEJzabTAajIS4zStHagx/X2Um4tMfiuGqCgW/TqdsIjCGuLHoCTSFwKcYl7zzxl0s94W4sTSPVy8ibScGRiMChQ4Moz0e6aTiz5aAx/KCnG/w7rCYLldIWBLXVuywIrSHoux5SbGSnodcAFJiOy3Y5pne141WaAxGa9aE4tT+MM0VePCCx0e7FUcON7MY0uzL2Li9Nr/0eHTlFINzFlNtglI6hPANWitkY1yN0BrjQPdCQKKseDwD+19rIi8FLXnFtZ1hCmd8ptMBn+2N8fWy5r236vhljTI2QmvAIDFmE2gwApJj6zw3arGRdqgBW6Z8nj6xSl9blK+2ak4eitEx4RPP+VxNQ7VbgtI0OAbBF482lqIN2IZIzsMJNDpkIdcC6o4hdVMTRC2Ckkf+/jDdYxVeOF4l1Rnlp1TA6RFJtUdC3SA4+bDBGAgU+Boss/liNi9dAY4BZRrFukFUFNE1hSdBSTB2I1GavwFZWMMDVmbsAQAAAABJRU5ErkJggg==",
    "Yiddish": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAACy0lEQVR42o2TTW9bVRCGn7lfub6OHSupo5gmoaFRkdIPVeoCBJuKRQVix7Iq6oY/gdRFEb+g6gYkFmzYABKLIlgAq1aquqjUJhSFpmkpqevETWI7jn3t+3GGxW0du6CKVzoa6ZyZd+admSNXr1X159sNVh51qO/FpKliAQXPYrrksjjjc3w+4ORCnmNzOWZKFuM+eLZBRFEVejFsNeHW722ED68rfQOpAVUwCsqBVQUAR/ByNlMFl3LRpTTu4DsWUWzYafb5e7NLa7uHQ2Iolz2OzvhUSi7BmEU/Muy0YrZ2I2o7fRqtCMKUaD+mthlSMzqa0BhAwRXkx1vb+tabRQ5NuLyMNFXqjYjN3YjVxx1W1tusV0M26j2a7YR+lOLZMFVwOf5GnrNnphDVTFOmVkcIbUsAuHbjGe1uwvlzlYNkRokTxbEFx5bBvZMaxRJBBGzJHlSzgE+/WMM28P31OsGYxdKRPEdnA4IxG9sWbG/UH8CyrYxsGEazzMfm8nzzS41LFxe4cK7Cx5eXOX/pLvthejA/BREGlTq8AicW8sxVclx4/zUAbq40ePtEiYlxh9TooCXDsP6LSERQhSvfPqZW6/LlDxv88XCfBxsdgjHrVTUgqTFqzAsiEJ6voVEeVkMeVbt89tUau62YpdcDxBa+vnyaYt4ZyB1uFfo/8N2vT/WTz5dVVbXdibXbSzROzMgxJvOV9WpHb9xpcnt1j6fPenR6CZ5jMVl0mC37LM4GzFdyHJ72WZzN/2uAw6jWQyR47zftbvchSrKNfzE+yPTbAjmLqZJL5ZDPkYrP/EzA9KSH71n0Y0OtHnLvfpPl1QbCqZ8UF8YLDhN5B88R4tjQDRP29iOSbgzR87+OMrIvaoYsgMG5+NFhPninzNJCwGRBcKwsttNTtlsp6xsd7j1os7LW5M+/2jzZCknidEAuqpAYJoou754p8w/fWZ/zZxKA1QAAAABJRU5ErkJggg==",
    "Gujarati": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Kannada": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Malayalam": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Marathi": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Punjabi": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Tamil": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Telugu": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAf0lEQVQokWP8P9OYgVzARLbOoauZ8f///1glvn79vWbNLQYGhpAQNW5uVtJsnjr1vJISv5IS39Sp53GpYcElISrKdeTIM0ZGRnFxLpI1v3791cZGioGB8fjxp7jU4PTzt2+/16y59f8/Q2ioGhcXdj8zCnWw4zKYIBiiiYQizQBUpyPK2VB0kQAAAABJRU5ErkJggg==",
    "Javanese": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAYAAADkmO9VAAAABmJLR0QA/wD/AP+gvaeTAAAAK0lEQVQ4jWN8ziD4n4GKgImaho0aOEgNZPy+av0Bqhr4////0XQ4aiCJAAAZQAkfeimARQAAAABJRU5ErkJggg==",
    "Pashto": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA3klEQVQokWP8//8/Awxkz8pedGAhA9GAiXilg18zMxNzhE0EOys7AwMDGwsbaZorgyu///r+8/dPBgYGd0OPmZmzOFg5iNLMwsyS5ZF9+eFlCPfz909ff3yFuAJdJaaQMK8wLyevvKj8vZf3GBgYDl09dOjqoX///xFl85tPb95+flsSUMrCzMLAwPDv/z+sOrFr/vvvb/eGLjstu42Vm+y17RXEFP3N/A0UDYjSzMDAMHX71KL5hYpiiluqt26u2sTNzn3h/gVMZVj8DAGzd8+evXs2Lll8NhMJBk4zALcBShAt9UKSAAAAAElFTkSuQmCC",
    "Sindhi": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAA3klEQVQokWP8//8/Awxkz8pedGAhA9GAiXilg18zMxNzhE0EOys7AwMDGwsbaZorgyu///r+8/dPBgYGd0OPmZmzOFg5iNLMwsyS5ZF9+eFlCPfz909ff3yFuAJdJaaQMK8wLyevvKj8vZf3GBgYDl09dOjqoX///xFl85tPb95+flsSUMrCzMLAwPDv/z+sOrFr/vvvb/eGLjstu42Vm+y17RXEFP3N/A0UDYjSzMDAMHX71KL5hYpiiluqt26u2sTNzn3h/gVMZVj8DAGzd8+evXs2Lll8NhMJBk4zALcBShAt9UKSAAAAAElFTkSuQmCC",
    "Tatar": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAKElEQVQokWP8//8/A7mAiWydQ1czI4PlsoGxeYhqZryqLTcwNg9RzQBC7wUWej9C8wAAAABJRU5ErkJggg==",
    "Uyghur": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAPCAIAAABr+ngCAAAABmJLR0QA/wD/AP+gvaeTAAAAx0lEQVQoke2QSw4BQRCG/+5qhJgQj9gQj8QZnMHKAZzCDTiDLQewtLN1EolERIZJkHhM6x4LIkSPZu/bVKUqX6WqmFes4x0R4MIM9Vf4I2NZdc8IiZ4LEfwgxzseL1wAQOHQzVNVUs23yzynkoNlrL11JvNoaw8AkiEaPE02IwDoNZ2GaV6WekX+2Lk19CxiXVvcQuDSrlmiigQBCgBE4wjN5DTxQWaGbzPEO5tjPwNpebjpLI7zKGU1Q2QFvRBWM0T+mr/8I1fHUjVVCXGLMwAAAABJRU5ErkJggg==",
}
_FLAG_CACHE = {}


def flag_icon(name):
    if name in _FLAG_CACHE:
        return _FLAG_CACHE[name]
    b64 = FLAG_PNG_B64.get(name)
    icon = None
    if b64:
        import base64
        pm = QPixmap()
        pm.loadFromData(base64.b64decode(b64))
        icon = QIcon(pm)
    _FLAG_CACHE[name] = icon
    return icon


# ── Worker thread ─────────────────────────────────────────────────────────
class Worker(QThread):
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, job):
        super().__init__()
        self.job = job
        self._cancel = False
        self._holder = {"proc": None}

    def cancel(self):
        self._cancel = True
        p = self._holder.get("proc")
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass

    def run(self):
        try:
            res = run_job(self.job, lambda p: self.progress.emit(int(p)), self.status.emit,
                          lambda: self._cancel, self._holder)
            self.finished_ok.emit(res)
        except Cancelled:
            self.failed.emit("Cancelled.")
        except EngineError as e:
            log_error("Job failed", e)
            self.failed.emit(str(e))
        except Exception as e:
            log_error("Job crashed", e)
            self.failed.emit(f"{e}\n[{error_location(e)}]")


# ── Drop zone ─────────────────────────────────────────────────────────────
class DropZone(QLabel):
    file_dropped = pyqtSignal(str)
    VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".mxf", ".mts")
    AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus")
    SUPPORTED = VIDEO_EXTS + AUDIO_EXTS

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(90)
        self.loaded = False
        self._style("idle")

    def _style(self, kind):
        col = {"idle": ("rgba(255,255,255,0.18)", "#666", "rgba(255,255,255,0.02)", "dashed"),
               "hover": (ACCENT, ACCENT, "rgba(159,224,0,0.07)", "dashed"),
               "loaded": ("rgba(159,224,0,0.55)", ACCENT, "rgba(159,224,0,0.06)", "solid")}[kind]
        self.setStyleSheet(f"QLabel {{ border: 2px {col[3]} {col[0]}; border-radius: 14px; "
                           f"color: {col[1]}; font-size: 13px; background: {col[2]}; }}")

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            p = e.mimeData().urls()[0].toLocalFile()
            if p.lower().endswith(self.SUPPORTED):
                e.acceptProposedAction()
                self._style("hover")
                return
        e.ignore()

    def dragLeaveEvent(self, e):
        self._style("loaded" if self.loaded else "idle")

    def dropEvent(self, e: QDropEvent):
        urls = e.mimeData().urls()
        if urls:
            p = urls[0].toLocalFile()
            if p.lower().endswith(self.SUPPORTED):
                self.file_dropped.emit(p)
                return
        self._style("loaded" if self.loaded else "idle")
        e.ignore()


# ── Colour swatch button ──────────────────────────────────────────────────
class ColorButton(QPushButton):
    changed = pyqtSignal()

    def __init__(self, hex_color):
        super().__init__()
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_color(hex_color)
        self.clicked.connect(self._pick)

    def set_color(self, hex_color):
        self.color = QColor(hex_color).name().upper()
        txt = "#000" if QColor(self.color).lightness() > 140 else "#fff"
        self.setText(self.color)
        self.setStyleSheet(f"QPushButton {{ background-color: {self.color}; color: {txt}; "
                           "border: 1px solid rgba(255,255,255,0.25); border-radius: 7px; "
                           "padding: 2px; font-size: 10px; }}"
                           "QPushButton:disabled { background-color: #2a2a2a; color: #555; }")

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.color), self, "Pick colour")
        if c.isValid():
            self.set_color(c.name())
            self.changed.emit()


# ── Live preview ──────────────────────────────────────────────────────────
class StylePreview(QWidget):
    def __init__(self, w=400, h=225):
        super().__init__()
        self.setFixedSize(w, h)
        self.style_data = dict(DEFAULT_STYLE)
        self.rtl = False

    def update_style(self, style, rtl):
        self.style_data, self.rtl = dict(style), rtl
        self.update()

    def paintEvent(self, _):
        st = self.style_data
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#3a4a5c"))
        g.setColorAt(0.55, QColor("#7d8b6a"))
        g.setColorAt(1, QColor("#c9a46b"))
        p.fillRect(0, 0, w, h, QBrush(g))
        p.fillRect(0, int(h * 0.62), w, h, QColor(20, 24, 20, 90))
        scale = h / 1080.0

        if self.rtl:
            sample = "ئەمە نموونەی ژێرنووسی ژیرنووسە بۆ تاقیکردنەوە"
        else:
            sample = "This is how your subtitles will look on screen"
        if st.get("upper"):
            sample = sample.upper()
        if int(st["lines"]) >= 2:
            lines = wrap_lines(sample, 2, int(st["line_chars"])).split("\n")
        else:
            lines = [sample[: int(st["line_chars"])].rstrip()]

        font = QFont(st["font"])
        font.setPixelSize(max(6, int(st["size"] * scale)))
        font.setBold(bool(st["bold"]))
        font.setItalic(bool(st["italic"]))
        fm = QFontMetricsF(font)
        lh = fm.height()
        block_h = lh * len(lines)
        mv = st["margin_v"] * scale
        if st["position"] == "top":
            y0 = mv
        elif st["position"] == "middle":
            y0 = (h - block_h) / 2
        else:
            y0 = h - mv - block_h

        for i, line in enumerate(lines):
            tw = fm.horizontalAdvance(line)
            x = (w - tw) / 2
            base = y0 + i * lh + fm.ascent()
            path = QPainterPath()
            path.addText(QPointF(x, base), font, line)
            if st["box"]:
                pad = max(2.0, st["size"] * 0.18 * scale)
                bc = QColor(st["box_color"])
                bc.setAlpha(int(255 * st["box_opacity"] / 100))
                p.fillRect(QRectF(x - pad, y0 + i * lh - pad * 0.3, tw + 2 * pad, lh + pad * 0.6), bc)
            if st["shadow"] > 0:
                sd = max(1.0, st["shadow"] * scale * 2)
                p.fillPath(path.translated(sd, sd), QColor(0, 0, 0, 150))
            if not st["box"] and st["outline"] > 0:
                pen = QPen(QColor(st["outline_color"]), max(1.0, st["outline"] * 2 * scale))
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.strokePath(path, pen)
            p.fillPath(path, QColor(st["color"]))
        p.setPen(QColor(255, 255, 255, 120))
        f2 = QFont("Arial")
        f2.setPixelSize(10)
        p.setFont(f2)
        p.drawText(8, 16, "PREVIEW")
        p.end()


# ── Popups ────────────────────────────────────────────────────────────────
def _frameless(dlg, w, h):
    dlg.setModal(True)
    dlg.setFixedSize(w, h)
    dlg.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
    dlg.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    dlg.setStyleSheet("QDialog { background: transparent; }")
    box = QFrame(dlg)
    box.setObjectName("popupbox")
    box.setFixedSize(w, h)
    box.setStyleSheet("QFrame#popupbox { background-color: #1a1a1a; border: 1px solid rgba(159,224,0,0.45); }"
                      "QLabel { border: none; background: transparent; }")
    try:
        from ctypes import windll, c_int, byref, sizeof
        windll.dwmapi.DwmSetWindowAttribute(int(dlg.winId()), 33, byref(c_int(1)), sizeof(c_int))
    except Exception:
        pass
    return box


def _center_on(dlg, parent):
    if parent:
        g = parent.window().geometry()
        dlg.move(g.x() + (g.width() - dlg.width()) // 2, g.y() + (g.height() - dlg.height()) // 2)


def _open_path(path):
    try:
        if os.name == "nt":
            os.startfile(os.path.normpath(path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
    except Exception:
        pass


_BTN_NEUTRAL = ("QPushButton { background-color: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14);"
                " border-radius: 10px; padding: 10px 14px; color: #d8d8d8; font-size: 12px; }"
                "QPushButton:hover { border-color: rgba(159,224,0,0.45); color: #9FE000; }")
_BTN_GREEN = ("QPushButton { background-color: rgba(159,224,0,0.16); border: 1px solid rgba(159,224,0,0.45);"
              " border-radius: 10px; padding: 10px 14px; color: #9FE000; font-size: 12px; font-weight: bold; }"
              "QPushButton:hover { background-color: rgba(159,224,0,0.26); }")
_BTN_RED = ("QPushButton { background-color: rgba(200,50,50,0.12); border: 1px solid rgba(200,50,50,0.32);"
            " border-radius: 10px; padding: 10px 14px; color: #e05a5a; font-size: 12px; }"
            "QPushButton:hover { background-color: rgba(200,50,50,0.22); }")


class MessagePopup(QDialog):
    """Done / error popup in the app's dark style."""

    def __init__(self, parent, s, ok, message, folder=None):
        super().__init__(parent)
        self._folder = folder
        box = _frameless(self, 400, 280 if ok else 330)
        v = QVBoxLayout(box)
        v.setContentsMargins(28, 22, 28, 18)
        v.setSpacing(8)
        ico = QLabel("✓" if ok else "!")
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ico.setStyleSheet(f"color: {ACCENT if ok else '#e05a5a'}; font-size: 36px; font-weight: 900;")
        title = QLabel(s["done_title"] if ok else s["error_title"])
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color: #fff; font-size: 19px; font-weight: 800;")
        sub = QLabel(message)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        sub.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        sub.setStyleSheet("color: #999; font-size: 11px;")
        for wdg in (ico, title, sub):
            v.addWidget(wdg)
        v.addStretch()
        if ok and folder:
            b = QPushButton(s["go_folder"])
            b.setStyleSheet(_BTN_NEUTRAL)
            b.clicked.connect(lambda: (_open_path(self._folder), self.accept()))
            v.addWidget(b)
        if not ok and os.path.exists(LOG_FILE) and message != s.get("no_file"):
            b = QPushButton("📄   " + s["open_log"])
            b.setStyleSheet(_BTN_NEUTRAL)
            b.clicked.connect(lambda: _open_path(LOG_FILE))
            v.addWidget(b)
        c = QPushButton(s["close"])
        c.setStyleSheet(_BTN_RED)
        c.clicked.connect(self.accept)
        v.addWidget(c)
        _center_on(self, parent)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape, Qt.Key.Key_Space):
            self.accept()
        else:
            super().keyPressEvent(e)


class InfoPopup(QDialog):
    def __init__(self, parent, lang="en"):
        super().__init__(parent)
        s = INFO_STRINGS.get(lang, INFO_STRINGS["en"])
        box = _frameless(self, 500, 600)
        v = QVBoxLayout(box)
        v.setContentsMargins(36, 28, 36, 24)
        v.setSpacing(2)
        row = QHBoxLayout()
        t = QLabel("Zhirnoos ژیرنووس")
        t.setStyleSheet("color: #fff; font-size: 16px; font-weight: 800;")
        ver = QLabel(f"V{APP_VERSION}")
        ver.setStyleSheet(f"color: {ACCENT}; font-size: 9px; font-weight: 800; padding-top: 6px;")
        x = QPushButton("X")
        x.setFixedSize(24, 24)
        x.clicked.connect(self.accept)
        x.setStyleSheet("QPushButton { background: transparent; border: none; color: #999; font-size: 14px; font-weight: 700; padding: 0; }"
                        "QPushButton:hover { color: #fff; }")
        row.addWidget(t)
        row.addWidget(ver)
        row.addStretch()
        row.addWidget(x)
        v.addLayout(row)

        def sec(txt):
            l = QLabel(txt)
            l.setStyleSheet(f"color: {ACCENT}; font-size: 12px; font-weight: 700; margin-top: 10px; margin-bottom: 4px;")
            return l

        def body(txt):
            l = QLabel(txt)
            l.setStyleSheet("color: #aaa; font-size: 13px;")
            l.setWordWrap(True)
            if lang != "en":
                l.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
            return l

        def ig(handle, url):
            l = QLabel(f"Instagram  >  <a href='{url}' style='color:{ACCENT}; text-decoration:none;'>{handle}</a>")
            l.setStyleSheet("color: #aaa; font-size: 13px;")
            l.setTextFormat(Qt.TextFormat.RichText)
            l.setOpenExternalLinks(True)
            return l

        for a, b in (("how_to", "how_to_body"), ("formats", "formats_body"), ("requirements", "req_body")):
            v.addWidget(sec(s[a]))
            v.addWidget(body(s[b]))
        v.addWidget(sec(s["contact"]))
        v.addWidget(ig("@artview.ui", "https://www.instagram.com/artview.ui"))
        v.addWidget(ig("@barroagency", "https://www.instagram.com/barroagency"))
        v.addWidget(ig("@husseindoski", "https://www.instagram.com/husseindoski"))
        cr = QLabel(s["credit"])
        cr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cr.setStyleSheet("color: #555; font-size: 11px; margin-top: 6px;")
        v.addWidget(cr)
        v.addStretch()
        c = QPushButton(s["close"])
        c.setFixedHeight(36)
        c.setStyleSheet("QPushButton { background-color: rgba(159,224,0,0.08); border: 1px solid rgba(159,224,0,0.35);"
                        " border-radius: 8px; color: #9FE000; font-size: 12px; font-weight: 700; padding: 0; }"
                        "QPushButton:hover { background-color: rgba(159,224,0,0.18); }")
        c.clicked.connect(self.accept)
        v.addWidget(c)
        _center_on(self, parent)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.accept()
        else:
            super().keyPressEvent(e)


# ── Subtitle style window ─────────────────────────────────────────────────
class StyleDialog(QDialog):
    """Compact pop-up with every subtitle style option + live preview."""

    def __init__(self, parent, style, formats, rtl, lang):
        super().__init__(parent)
        s = UI_STRINGS[lang]
        self.rtl = rtl
        st = dict(DEFAULT_STYLE, **style)
        box = _frameless(self, 640, 620)
        if lang != "en":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        v = QVBoxLayout(box)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(8)

        head = QHBoxLayout()
        t = QLabel(s["style_title"])
        t.setStyleSheet(f"color: {ACCENT}; font-size: 13px; font-weight: 800;")
        x = QPushButton("X")
        x.setFixedSize(24, 24)
        x.setStyleSheet("QPushButton { background: transparent; border: none; color: #999; font-size: 14px; font-weight: 700; padding: 0; }"
                        "QPushButton:hover { color: #fff; }")
        x.clicked.connect(self.reject)
        head.addWidget(t)
        head.addStretch()
        head.addWidget(x)
        v.addLayout(head)

        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)

        def field(row, col, key, widget, span=1):
            b = QVBoxLayout()
            b.setSpacing(2)
            lab = QLabel(s[key])
            lab.setStyleSheet("color: #888; font-size: 10px;")
            b.addWidget(lab)
            b.addWidget(widget)
            g.addLayout(b, row, col, 1, span)

        def spin(lo, hi, val, dec=None, step=None):
            w = QDoubleSpinBox() if dec is not None else QSpinBox()
            w.setRange(lo, hi)
            if dec is not None:
                w.setDecimals(dec)
            if step:
                w.setSingleStep(step)
            w.setValue(val)
            return w

        self.font_box = QFontComboBox()
        self.font_box.setCurrentFont(QFont(st["font"]))
        self.size_spin = spin(12, 200, st["size"])
        self.col_text = ColorButton(st["color"])
        self.col_outline = ColorButton(st["outline_color"])
        self.outline_spin = spin(0, 12, st["outline"])
        self.shadow_spin = spin(0, 12, st["shadow"])
        self.chk_box = QCheckBox(s["box"]); self.chk_box.setChecked(st["box"])
        self.col_box = ColorButton(st["box_color"])
        self.box_opacity = spin(0, 100, st["box_opacity"])
        self.pos_box = QComboBox(); self.pos_box.addItems([s["pos_bottom"], s["pos_middle"], s["pos_top"]])
        self.pos_box.setCurrentIndex({"bottom": 0, "middle": 1, "top": 2}.get(st["position"], 0))
        self.margin_spin = spin(0, 600, st["margin_v"])
        self.lines_box = QComboBox(); self.lines_box.addItems([s["one_line"], s["two_lines"]])
        self.lines_box.setCurrentIndex(1 if st["lines"] == 2 else 0)
        self.chars_spin = spin(10, 90, st["line_chars"])
        self.maxdur_spin = spin(1.5, 15, st["max_dur"], 1, 0.5)
        self.offset_spin = spin(-3, 3, st["offset"], 2, 0.05)
        self.chk_bold = QCheckBox(s["bold"]); self.chk_bold.setChecked(st["bold"])
        self.chk_italic = QCheckBox(s["italic"]); self.chk_italic.setChecked(st["italic"])
        self.chk_upper = QCheckBox(s["upper"]); self.chk_upper.setChecked(st["upper"])

        field(0, 0, "font", self.font_box, 2)
        field(0, 2, "size", self.size_spin)
        field(0, 3, "text_color", self.col_text)
        field(1, 0, "outline", self.col_outline)
        field(1, 1, "outline_width", self.outline_spin)
        field(1, 2, "shadow", self.shadow_spin)
        field(1, 3, "position", self.pos_box)
        field(2, 0, "box_color", self.col_box)
        field(2, 1, "box_opacity", self.box_opacity)
        field(2, 2, "margin", self.margin_spin)
        field(2, 3, "lines", self.lines_box)
        field(3, 0, "line_chars", self.chars_spin)
        field(3, 1, "max_dur", self.maxdur_spin)
        field(3, 2, "offset", self.offset_spin)
        v.addLayout(g)

        checks = QHBoxLayout()
        checks.setSpacing(14)
        for cb in (self.chk_box, self.chk_bold, self.chk_italic, self.chk_upper):
            checks.addWidget(cb)
        checks.addStretch()
        v.addLayout(checks)

        fm = QHBoxLayout()
        fm.setSpacing(10)
        lab = QLabel(s["formats"])
        lab.setStyleSheet("color: #888; font-size: 10px;")
        fm.addWidget(lab)
        self.fmt_checks = {}
        fsaved = dict(DEFAULT_FORMATS, **formats)
        for k in ("srt", "ass", "vtt", "txt", "json"):
            cb = QCheckBox("." + k)
            cb.setChecked(fsaved[k])
            self.fmt_checks[k] = cb
            fm.addWidget(cb)
        fm.addStretch()
        v.addLayout(fm)

        self.preview = StylePreview(400, 225)
        self.preview.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        pr = QHBoxLayout(); pr.addStretch(); pr.addWidget(self.preview); pr.addStretch()
        v.addLayout(pr)
        v.addStretch()

        btns = QHBoxLayout()
        ok = QPushButton(s["save"]); ok.setStyleSheet(_BTN_GREEN); ok.clicked.connect(self.accept)
        cancel = QPushButton(s["cancel"]); cancel.setStyleSheet(_BTN_RED); cancel.clicked.connect(self.reject)
        btns.addWidget(ok)
        btns.addWidget(cancel)
        v.addLayout(btns)

        for w in (self.size_spin, self.outline_spin, self.shadow_spin, self.box_opacity,
                  self.margin_spin, self.chars_spin):
            w.valueChanged.connect(self._refresh)
        for w in (self.chk_bold, self.chk_italic, self.chk_upper, self.chk_box):
            w.toggled.connect(self._refresh)
        for w in (self.pos_box, self.lines_box):
            w.currentIndexChanged.connect(self._refresh)
        for w in (self.col_text, self.col_outline, self.col_box):
            w.changed.connect(self._refresh)
        self.font_box.currentFontChanged.connect(self._refresh)
        self._refresh()
        _center_on(self, parent)

    def style(self):
        return dict(
            font=self.font_box.currentFont().family(), size=self.size_spin.value(),
            bold=self.chk_bold.isChecked(), italic=self.chk_italic.isChecked(), upper=self.chk_upper.isChecked(),
            color=self.col_text.color, outline_color=self.col_outline.color, outline=self.outline_spin.value(),
            shadow=self.shadow_spin.value(), box=self.chk_box.isChecked(), box_color=self.col_box.color,
            box_opacity=self.box_opacity.value(),
            position=["bottom", "middle", "top"][self.pos_box.currentIndex()],
            margin_v=self.margin_spin.value(), margin_h=80,
            lines=2 if self.lines_box.currentIndex() == 1 else 1, line_chars=self.chars_spin.value(),
            max_dur=self.maxdur_spin.value(), offset=self.offset_spin.value())

    def formats(self):
        return {k: cb.isChecked() for k, cb in self.fmt_checks.items()}

    def _refresh(self, *_):
        box = self.chk_box.isChecked()
        self.col_outline.setEnabled(not box)
        self.outline_spin.setEnabled(not box)
        self.col_box.setEnabled(box)
        self.box_opacity.setEnabled(box)
        self.preview.update_style(self.style(), self.rtl)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(e)


# ── Main window ───────────────────────────────────────────────────────────
APP_QSS = """
QWidget { background-color: #141414; color: #d8d8d8; font-family: 'Segoe UI', Arial; font-size: 13px; }
QLabel, QCheckBox { background: transparent; }
QFrame#card { background-color: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.10); border-radius: 14px; }
QPushButton { background-color: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14);
              border-radius: 10px; padding: 9px 14px; color: #d8d8d8; }
QPushButton:hover { background-color: rgba(255,255,255,0.12); }
QPushButton:disabled { color: #3a3a3a; background-color: rgba(255,255,255,0.02); border-color: #222; }
QPushButton#mode { padding: 9px; font-weight: 700; }
QPushButton#mode:checked { background-color: rgba(159,224,0,0.18); border: 1px solid #9FE000; color: #9FE000; }
QComboBox, QSpinBox, QDoubleSpinBox { background-color: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.14);
              border-radius: 7px; padding: 5px 8px; color: #e8e8e8; }
QComboBox:disabled, QSpinBox:disabled { color: #555; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background-color: #1a1a1a; border: 1px solid #333;
              selection-background-color: #9FE000; selection-color: #111; color: #e8e8e8; outline: none; }
QCheckBox { spacing: 6px; font-size: 12px; }
QCheckBox::indicator { width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(255,255,255,0.3); background: rgba(0,0,0,0.3); }
QCheckBox::indicator:checked { background: #9FE000; border-color: #9FE000; }
QProgressBar { border: none; border-radius: 6px; background-color: rgba(0,0,0,0.35); height: 14px;
              text-align: center; color: #ffffff; font-size: 10px; font-weight: bold; }
QProgressBar::chunk { border-radius: 6px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9FE000, stop:1 #5FD068); }
"""


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Zhirnoos — Transcription & Translation")
        self.setAcceptDrops(True)
        self.settings = load_settings()
        self.video_path = None
        self.output_dir = self.settings.get("output_dir") or DESKTOP
        self.worker = None
        self._lang = self.settings.get("ui_lang", "en")
        if self._lang not in UI_STRINGS:
            self._lang = "en"
        self.style_data = dict(DEFAULT_STYLE, **self.settings.get("style", {}))
        self.formats = dict(DEFAULT_FORMATS, **self.settings.get("formats", {}))
        self._t = {}
        self._build_ui()
        self._apply_language(self._lang)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].toLocalFile().lower().endswith(DropZone.SUPPORTED):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        p = e.mimeData().urls()[0].toLocalFile() if e.mimeData().hasUrls() else ""
        if p.lower().endswith(DropZone.SUPPORTED):
            self.set_video(p)

    # ── helpers ──
    def _card(self, key):
        frame = QFrame()
        frame.setObjectName("card")
        v = QVBoxLayout(frame)
        v.setSpacing(9)
        v.setContentsMargins(16, 12, 16, 14)
        lbl = QLabel()
        lbl.setStyleSheet(f"color: {ACCENT}; font-size: 12px; font-weight: 700;")
        self._t[key] = lbl
        v.addWidget(lbl)
        return frame, v

    def _field(self, grid, row, col, key, widget):
        box = QVBoxLayout()
        box.setSpacing(3)
        lbl = QLabel()
        lbl.setStyleSheet("color: #888; font-size: 11px;")
        self._t[key] = lbl
        box.addWidget(lbl)
        box.addWidget(widget)
        grid.addLayout(box, row, col)

    def _build_ui(self):
        self.setStyleSheet(APP_QSS)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(22, 16, 22, 14)

        # Header
        head = QHBoxLayout()
        base_dir = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
        logo = QLabel()
        logo.setPixmap(QIcon(os.path.join(base_dir, "Zhirnoos.ico")).pixmap(QSize(44, 44)))
        title = QLabel("Zhirnoos ژیرنووس")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #fff;")
        ver = QLabel(f"V{APP_VERSION}")
        ver.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {ACCENT};")
        head.addWidget(logo)
        head.addSpacing(6)
        head.addWidget(title)
        head.addWidget(ver)
        head.addStretch()
        self._lang_btns = {}
        for code, label in (("en", "EN"), ("ar", "عربي"), ("ku", "کوردی")):
            b = QPushButton(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
            b.clicked.connect(lambda _=False, c=code: self._apply_language(c))
            self._lang_btns[code] = b
            head.addWidget(b)
        info = QPushButton("INFO")
        info.setFixedSize(58, 28)
        info.setStyleSheet(f"QPushButton {{ background: transparent; border: 1px solid rgba(159,224,0,0.35); border-radius: 6px;"
                           f" color: {ACCENT}; font-size: 10px; font-weight: 700; padding: 0; }}"
                           "QPushButton:hover { background-color: rgba(159,224,0,0.10); }")
        info.clicked.connect(lambda: InfoPopup(self, self._lang).exec())
        head.addSpacing(4)
        head.addWidget(info)
        layout.addLayout(head)

        # 1 — file
        card1, c1 = self._card("select_video")
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self.set_video)
        c1.addWidget(self.drop_zone)
        r = QHBoxLayout()
        self.btn_browse = QPushButton()
        self.btn_browse.clicked.connect(self.select_file)
        self.btn_output = QPushButton()
        self.btn_output.clicked.connect(self.select_output)
        r.addWidget(self.btn_browse)
        r.addWidget(self.btn_output)
        c1.addLayout(r)
        self.lbl_output = QLabel()
        self.lbl_output.setStyleSheet("color: #4FA8FF; font-size: 10px;")
        self.lbl_output.setWordWrap(True)
        c1.addWidget(self.lbl_output)
        layout.addWidget(card1)

        # 2 — mode, language, style
        card2, c2 = self._card("mode_lang")
        mrow = QHBoxLayout()
        self.btn_transcribe = QPushButton()
        self.btn_translate = QPushButton()
        self.mode_group = QButtonGroup(self)
        for b in (self.btn_transcribe, self.btn_translate):
            b.setObjectName("mode")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.mode_group.addButton(b)
            mrow.addWidget(b)
        (self.btn_translate if self.settings.get("mode") == "translate" else self.btn_transcribe).setChecked(True)
        self.mode_group.buttonClicked.connect(lambda _: self._on_mode())
        c2.addLayout(mrow)

        g2 = QGridLayout()
        g2.setHorizontalSpacing(10)
        g2.setVerticalSpacing(6)
        self.lang_src = self._lang_combo(AUDIO_LANGS, self.settings.get("src", AUTO))
        self.lang_export = self._lang_combo(TARGET_LANGS, self.settings.get("tgt", "Kurdish (Sorani)"))
        self.burn_box = QComboBox()
        self.burn_box.addItems(["", ""])
        self.model_box = QComboBox()
        for mid, label in MODELS:
            self.model_box.addItem(label, mid)
        mi = self.model_box.findData(self.settings.get("model", "large-v3-turbo"))
        self.model_box.setCurrentIndex(max(0, mi))
        self._field(g2, 0, 0, "video_language", self.lang_src)
        self._field(g2, 0, 1, "export_language", self.lang_export)
        self._field(g2, 1, 0, "accuracy", self.model_box)
        self._field(g2, 1, 1, "burn_subtitles", self.burn_box)
        g2.setColumnStretch(0, 1)
        g2.setColumnStretch(1, 1)
        c2.addLayout(g2)

        srow = QHBoxLayout()
        self.btn_style = QPushButton()
        self.btn_style.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_style.clicked.connect(self.open_style)
        self.lbl_style = QLabel()
        self.lbl_style.setStyleSheet("color: #777; font-size: 10px;")
        srow.addWidget(self.btn_style)
        srow.addWidget(self.lbl_style, 1)
        c2.addLayout(srow)
        layout.addWidget(card2)

        # 3 — progress
        card3, c3 = self._card("progress")
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(14)
        self.progress_bar.setFormat("%p%")
        c3.addWidget(self.progress_bar)
        self.lbl_status = QLabel()
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_status.setStyleSheet("color: #777; font-size: 11px;")
        c3.addWidget(self.lbl_status)
        br = QHBoxLayout()
        self.btn_start = QPushButton()
        self.btn_start.clicked.connect(self.start)
        self.btn_start.setStyleSheet("QPushButton { background-color: rgba(159,224,0,0.16); border: 1px solid rgba(159,224,0,0.45);"
                                     " border-radius: 10px; padding: 13px; font-size: 14px; font-weight: bold; color: #9FE000; }"
                                     "QPushButton:hover { background-color: rgba(159,224,0,0.26); }"
                                     "QPushButton:disabled { color: #333; background-color: rgba(255,255,255,0.02); border-color: #222; }")
        self.btn_cancel = QPushButton()
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_cancel.setStyleSheet(_BTN_RED.replace("padding: 10px 14px", "padding: 13px") +
                                      "QPushButton:disabled { color: #333; background-color: rgba(255,255,255,0.02); border-color: #222; }")
        br.addWidget(self.btn_start)
        br.addWidget(self.btn_cancel)
        c3.addLayout(br)
        layout.addWidget(card3)

        self.lbl_footer = QLabel()
        self.lbl_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_footer.setStyleSheet("color: #555; font-size: 10px;")
        layout.addWidget(self.lbl_footer)

        self.setFixedWidth(620)
        self._on_mode()

    def _lang_combo(self, names, default):
        combo = QComboBox()
        combo.setIconSize(QSize(20, 15))
        combo.setMaxVisibleItems(18)
        for n in names:
            ic = flag_icon(n)
            if ic is not None:
                combo.addItem(ic, n, n)
            else:
                combo.addItem(n, n)
        combo.setCurrentIndex(max(0, combo.findData(default)))
        return combo

    # ── state ──
    def _mode(self):
        return "translate" if self.btn_translate.isChecked() else "transcribe"

    def _on_mode(self):
        self.lang_export.setEnabled(self._mode() == "translate")

    def _out_rtl(self):
        lang = self.lang_export.currentData() if self._mode() == "translate" else self.lang_src.currentData()
        return LANGUAGES.get(lang, (0, 0, False))[2]

    def _style_summary(self):
        s, st = UI_STRINGS[self._lang], self.style_data
        pos = s["pos_" + st["position"]]
        lines = s["two_lines"] if st["lines"] == 2 else s["one_line"]
        extra = s["box"] if st["box"] else f"{s['outline']} {st['outline']}"
        self.lbl_style.setText(f"  {st['font']} · {st['size']}px · {st['color']} · {extra} · {pos} · {lines}")

    def open_style(self):
        dlg = StyleDialog(self, self.style_data, self.formats, self._out_rtl(), self._lang)
        if dlg.exec():
            self.style_data = dlg.style()
            self.formats = dlg.formats()
            self._style_summary()
            self._save()

    # ── language ──
    def _apply_language(self, lang):
        self._lang = lang
        s = UI_STRINGS[lang]
        for key, wdg in self._t.items():
            if key in s:
                wdg.setText(s[key])
        self.drop_zone.setText(f"✓  {os.path.basename(self.video_path)}" if self.video_path else s["drop_zone"])
        self.btn_browse.setText(s["browse_video"])
        self.btn_output.setText(s["output_folder"])
        self.btn_transcribe.setText("🎙  " + s["transcribe"])
        self.btn_translate.setText("🌐  " + s["translate"])
        self.btn_transcribe.setToolTip(s["transcribe_tip"])
        self.btn_translate.setToolTip(s["translate_tip"])
        self.btn_style.setText(s["style_btn"])
        self.burn_box.setItemText(0, s["dont_burn"])
        self.burn_box.setItemText(1, s["burn_into"])
        self.btn_start.setText(s["start"])
        self.btn_cancel.setText(s["cancel"])
        self.lbl_output.setText(f"{s['output_prefix']} {self.output_dir}")
        self.lbl_footer.setText(s["footer"])
        if not self.worker:
            self.lbl_status.setText(s["ready"])
        self._style_summary()
        for code, b in self._lang_btns.items():
            b.setStyleSheet(
                f"QPushButton {{ background: transparent; border: {'2px solid ' + ACCENT if code == lang else '1px solid #333'};"
                f" border-radius: 6px; padding: 2px 8px; font-size: 11px; color: {ACCENT if code == lang else '#999'}; }}")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if lang != "en" else Qt.LayoutDirection.LeftToRight)
        self.adjustSize()

    # ── files ──
    def select_file(self):
        exts = " ".join("*" + e for e in DropZone.SUPPORTED)
        path, _ = QFileDialog.getOpenFileName(self, "Select Video or Audio", "", f"Media Files ({exts})")
        if path:
            self.set_video(path)

    def set_video(self, path):
        self.video_path = path
        self.drop_zone.loaded = True
        self.drop_zone.setText(f"✓  {os.path.basename(path)}")
        self.drop_zone._style("loaded")
        is_audio = path.lower().endswith(DropZone.AUDIO_EXTS)
        self.burn_box.setEnabled(not is_audio)
        if is_audio:
            self.burn_box.setCurrentIndex(0)

    def select_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder", self.output_dir)
        if folder:
            self.output_dir = folder
            self.lbl_output.setText(f"{UI_STRINGS[self._lang]['output_prefix']} {folder}")
            self.lbl_output.setStyleSheet(f"color: {ACCENT}; font-size: 10px;")

    def _save(self):
        save_settings(dict(ui_lang=self._lang, output_dir=self.output_dir, mode=self._mode(),
                           src=self.lang_src.currentData(), tgt=self.lang_export.currentData(),
                           model=self.model_box.currentData(), style=self.style_data, formats=self.formats))

    # ── run ──
    def start(self):
        s = UI_STRINGS[self._lang]
        if not self.video_path:
            MessagePopup(self, s, False, s["no_file"]).exec()
            return
        if self.worker and self.worker.isRunning():
            return
        job = dict(input=self.video_path, mode=self._mode(),
                   src=self.lang_src.currentData(), tgt=self.lang_export.currentData(),
                   model=self.model_box.currentData(), style=dict(self.style_data),
                   formats=dict(self.formats),
                   burn=(self.burn_box.currentIndex() == 1 and self.burn_box.isEnabled()),
                   out_dir=self.output_dir)
        self._save()
        self.progress_bar.setValue(0)
        self.btn_start.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        w = Worker(job)
        self.worker = w
        w.progress.connect(self.progress_bar.setValue)
        w.status.connect(self.lbl_status.setText)
        w.finished_ok.connect(lambda res: self._on_done(w, res))
        w.failed.connect(lambda msg: self._on_fail(w, msg))
        w.start()

    def cancel(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
        self.worker = None
        self._idle()

    def _idle(self):
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.progress_bar.setValue(0)
        self.lbl_status.setText(UI_STRINGS[self._lang]["ready"])

    def _on_done(self, w, res):
        if w is not self.worker:
            return
        self.worker = None
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.progress_bar.setValue(100)
        s = UI_STRINGS[self._lang]
        msg = s["done_sub"] + f"  ({len(res['cues'])})"
        if res.get("warnings"):
            msg += "\n" + "\n".join(res["warnings"])
        self.lbl_status.setText("✓ " + os.path.basename(res["export_dir"]))
        MessagePopup(self, s, True, msg, res["export_dir"]).exec()

    def _on_fail(self, w, msg):
        if w is not self.worker:
            return
        self.worker = None
        self._idle()
        if msg != "Cancelled.":
            MessagePopup(self, UI_STRINGS[self._lang], False, msg).exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = App()
    window.show()
    sys.exit(app.exec())
