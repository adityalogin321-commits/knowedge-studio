"""Audio Beat & Drop Analyzer + Multilingual Word-Level Lyric Sync + ASS Subtitle Generator."""
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

from app.services.media_proxy import search_lrclib_lyrics



_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "अं": "an",
}
_DEV_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h", "्": "",
}
_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
}
_KANA_MAP = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "ni": "ni", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "を": "wo", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ア": "a", "イ": "i", "ウ": "u", "エ": "e", "オ": "o",
    "カ": "ka", "キ": "ki", "ク": "ku", "ケ": "ke", "コ": "ko",
    "サ": "sa", "シ": "shi", "ス": "su", "セ": "se", "ソ": "so",
    "タ": "ta", "チ": "chi", "ツ": "tsu", "テ": "te", "ト": "to",
    "ナ": "na", "ニ": "ni", "ヌ": "nu", "ネ": "ne", "ノ": "no",
    "ハ": "ha", "ヒ": "hi", "フ": "fu", "ヘ": "he", "ホ": "ho",
    "マ": "ma", "ミ": "mi", "ム": "mu", "メ": "me", "モ": "mo",
    "ヤ": "ya", "ユ": "yu", "ヨ": "yo",
    "ラ": "ra", "リ": "ri", "ル": "ru", "レ": "re", "ロ": "ro",
    "ワ": "wa", "ヲ": "wo", "ン": "n",
    "ガ": "ga", "ギ": "gi", "グ": "gu", "ゲ": "ge", "ゴ": "go",
    "ザ": "za", "ジ": "ji", "ズ": "zu", "ゼ": "ze", "ゾ": "zo",
    "ダ": "da", "デ": "de", "ド": "do",
    "バ": "ba", "ビ": "bi", "ブ": "bu", "ベ": "be", "ボ": "bo",
    "パ": "pa", "ピ": "pi", "プ": "pu", "ペ": "pe", "ポ": "po",
    "ー": "", "。": ".", "、": ",", "！": "!", "？": "?",
}


def to_english_script(text: str) -> str:
    """Strictly convert Devanagari (Hindi) and Japanese Kana to clean English/Latin script
    so captions & lyrics ALWAYS stay in crisp English letters (never Devanagari/Kanji boxes).
    """
    if not text:
        return ""
    s = str(text)
    if all(ord(ch) < 128 for ch in s):
        return s

    out: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        nxt = s[i + 1] if i + 1 < n else ""
        # Nukta combinations (e.g. ज़, फ़)
        if nxt == "़" and (ch + nxt) in _DEV_CONSONANTS:
            base = _DEV_CONSONANTS[ch + nxt]
            i += 2
            nxt2 = s[i] if i < n else ""
            if nxt2 in _DEV_MATRAS:
                out.append(base + _DEV_MATRAS[nxt2])
                i += 1
            elif nxt2 == "" or nxt2.isspace() or not ("ऀ" <= nxt2 <= "ॿ"):
                out.append(base)
            else:
                out.append(base + "a")
            continue
        if ch in _DEV_CONSONANTS:
            base = _DEV_CONSONANTS[ch]
            if nxt in _DEV_MATRAS:
                out.append(base + _DEV_MATRAS[nxt])
                i += 2
            elif nxt == "" or nxt.isspace() or not ("ऀ" <= nxt <= "ॿ"):
                out.append(base)
                i += 1
            else:
                out.append(base + "a")
                i += 1
            continue
        if ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
            i += 1
            continue
        if ch in _DEV_MATRAS:
            out.append(_DEV_MATRAS[ch])
            i += 1
            continue
        if ch in _KANA_MAP:
            out.append(_KANA_MAP[ch])
            i += 1
            continue
        if ch in ("।", "॥"):
            out.append(".")
            i += 1
            continue
        if ord(ch) < 128 or ch in "’‘“”–—…×·":
            out.append(ch)
        i += 1

    cleaned = re.sub(r"\s+", " ", "".join(out)).strip()
    return cleaned

def _build_weighted_words(text: str, start: float, end: float) -> List[dict]:
    """Distribute word timestamps proportionally to character/syllable weight."""
    words_raw = (text or "").split()
    if not words_raw:
        return []
    total_dur = max(0.2, float(end) - float(start))

    def _word_weight(w: str) -> float:
        clean = re.sub(r"[^\w]", "", w.lower())
        vowels = len(re.findall(r"[aeiouy]+", clean)) or 1
        return max(0.8, 0.55 * len(clean) + 0.85 * vowels)

    weights = [_word_weight(w) for w in words_raw]
    w_sum = sum(weights) or 1.0
    out: List[dict] = []
    cur = float(start)
    for wi, (w, wt) in enumerate(zip(words_raw, weights)):
        wd = total_dur * (wt / w_sum)
        nxt = float(end) if wi == len(words_raw) - 1 else cur + wd
        out.append({
            "word": w,
            "start": round(cur, 3),
            "end": round(max(cur + 0.04, nxt), 3),
        })
        cur = nxt
    return out


def parse_lrc(lrc_text: str) -> List[dict]:
    """Parse standard [mm:ss.xx] LRC lyrics into timestamped lines with weighted word timings."""
    lines: List[dict] = []
    pattern = re.compile(r"\[(\d{1,2}):(\d{2})(?:\.(\d{1,3}))?\]\s*(.*)")
    for raw in (lrc_text or "").splitlines():
        m = pattern.match(raw.strip())
        if not m:
            continue
        mins = int(m.group(1))
        secs = int(m.group(2))
        frac = m.group(3) or "0"
        ms = int(frac.ljust(3, "0")[:3])
        t = mins * 60.0 + secs + ms / 1000.0
        text = m.group(4).strip()
        if text:
            lines.append({"start": round(t, 3), "text": text})

    out: List[dict] = []
    for i, item in enumerate(lines):
        start = item["start"]
        end = lines[i + 1]["start"] - 0.08 if i + 1 < len(lines) else start + 3.2
        end = max(start + 0.6, min(end, start + 6.5))
        words = _build_weighted_words(item["text"], start, end)
        out.append({
            "id": f"line_{i+1}",
            "start": round(start, 3),
            "end": round(end, 3),
            "text": item["text"],
            "main_word": _pick_main_word(item["text"]),
            "words": words,
            "is_dialogue": False,
        })
    return out


def detect_script_and_language(text: str) -> str:
    """Detect script/language across en, hi (Devanagari), hi-roman (Hinglish), and ja."""
    s = (text or "").strip()
    if not s:
        return "en"
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", s):
        return "ja"
    if re.search(r"[\u0900-\u097f]", s):
        return "hi"
    low_words = set(re.findall(r"[a-z']+", s.lower()))
    hinglish_markers = {
        "hai", "nahi", "dil", "pyaar", "pyar", "ishq", "yaad", "tere", "mera",
        "meri", "tum", "hum", "kaise", "kyun", "kyon", "waqt", "khwaab", "raat",
        "chand", "chandni", "duniya", "kismat", "saath", "zindagi", "aankh",
        "aankhein", "safar", "dost", "lekin", "magar", "suno", "ruko", "dekho",
    }
    if len(low_words & hinglish_markers) >= 1:
        return "hi-roman"
    return "en"


def _pick_main_word(line: str) -> str:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "your", "have", "will",
        "are", "was", "were", "you", "but", "not", "all", "can", "had", "her", "him",
        "his", "our", "out", "into", "just", "like", "then", "than", "when", "what",
        "hai", "hain", "nahi", "nahin", "aur", "mein", "main", "mera", "meri", "mere",
        "tera", "teri", "tere", "kaise", "kyun", "kyon", "bhi", "kuch", "sab", "koi",
        "a", "an", "in", "on", "of", "to", "is", "it", "be", "me", "my", "we", "i",
        "tha", "thi", "thee", "ho", "hota", "hoti", "kar", "ki", "ke", "ka", "se", "pe",
    }
    power_words = {
        # English emotional/cinematic peaks
        "freedom", "forever", "tonight", "heart", "dream", "shadow", "light", "world",
        "promise", "memory", "always", "never", "death", "alive", "destiny", "eyes",
        "fall", "burn", "silence", "alone", "stay", "leave", "remember", "broken",
        "dawn", "sky", "rain", "star", "soul", "truth", "secret", "power",
        # Hindi / Hinglish emotional/cinematic peaks
        "dil", "ishq", "pyaar", "pyar", "yaad", "khwaab", "kismat", "waqt", "raat",
        "chandni", "duniya", "zindagi", "aankhein", "safar", "raaz", "sach", "shakti",
        "tanhai", "khamoshi", "junoon", "dhadkan", "rooh", "aasmaan", "barish", "chaand",
    }
    words = [re.sub(r"[^\w'-]", "", w) for w in (line or "").split()]
    cands = [w for w in words if len(w) >= 3 and w.lower() not in stop]
    if not cands:
        return words[-1] if words else ""
    return max(cands, key=lambda w: (12 if w.lower() in power_words else 0) + len(w))


def analyze_audio_beats(audio_path: str, shorts_target_sec: float = 42.0) -> Dict[str, Any]:
    """Extract BPM, beat timestamps, onset energy curve, and peak climax window using librosa."""
    path = Path(audio_path)
    if not path.exists():
        return {"error": "Audio file not found"}

    try:
        import librosa
        y, sr = librosa.load(str(path), sr=11025, mono=True, duration=300.0)
        dur = float(librosa.get_duration(y=y, sr=sr))
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        beat_times = [round(float(t), 3) for t in librosa.frames_to_time(beat_frames, sr=sr)]

        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        hop = 512
        times = librosa.frames_to_time(np.arange(len(onset_env)), sr=sr, hop_length=hop)
        rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0]

        # Downsample energy curve for UI waveform
        bins = max(20, min(96, int(dur * 2)))
        idx_groups = np.array_split(rms, min(bins, max(1, len(rms))))
        peak_rms = float(np.max(rms)) if len(rms) else 1.0
        energy_curve = [round(float(np.mean(g) / max(peak_rms, 1e-6)), 3) for g in idx_groups if len(g)]

        # Fast sub-bass (25-135 Hz) & treble (1.8-5.0 kHz) spectral energy curves + centroid
        stft = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
        freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
        bass_mask = (freqs >= 25.0) & (freqs <= 135.0)
        treble_mask = (freqs >= 1800.0) & (freqs <= 5200.0)
        bass_raw = np.sqrt(np.mean(stft[bass_mask, :] ** 2, axis=0) + 1e-12) if np.any(bass_mask) else np.zeros(stft.shape[1])
        treble_raw = np.sqrt(np.mean(stft[treble_mask, :] ** 2, axis=0) + 1e-12) if np.any(treble_mask) else np.zeros(stft.shape[1])
        peak_bass = float(np.max(bass_raw)) if len(bass_raw) else 1.0
        peak_treble = float(np.max(treble_raw)) if len(treble_raw) else 1.0
        sub_bass_curve = [round(float(np.mean(g) / max(peak_bass, 1e-6)), 3) for g in np.array_split(bass_raw, min(bins, max(1, len(bass_raw)))) if len(g)]
        treble_curve = [round(float(np.mean(g) / max(peak_treble, 1e-6)), 3) for g in np.array_split(treble_raw, min(bins, max(1, len(treble_raw)))) if len(g)]
        centroid = librosa.feature.spectral_centroid(S=stft, sr=sr)[0]
        spectral_centroid_mean = round(float(np.mean(centroid)) if len(centroid) else 0.0, 1)

        # Strong beats (every 4th downbeat OR high onset accent)
        strong_beats: List[float] = []
        if len(beat_frames) > 0:
            beat_onsets = onset_env[np.clip(beat_frames, 0, max(0, len(onset_env) - 1))]
            onset_thresh = float(np.percentile(beat_onsets, 70)) if len(beat_onsets) >= 4 else 0.0
            for idx_b, bt in enumerate(beat_times):
                if idx_b % 4 == 0 or (idx_b < len(beat_onsets) and float(beat_onsets[idx_b]) >= onset_thresh):
                    strong_beats.append(bt)

        # Natural Best-Part (Chorus / Hook / Drop) Completion Detector — NO rigid fixed duration!
        def _snap_to_beat(t_val: float, prefer_after: bool = False) -> float:
            pool = strong_beats if len(strong_beats) >= 3 else beat_times
            if not pool:
                return round(max(0.0, min(dur, t_val)), 2)
            if prefer_after:
                cands = [b for b in pool if b >= t_val - 0.15]
                return round(min(dur, cands[0] if cands else pool[-1]), 2)
            return round(min(pool, key=lambda b: abs(b - t_val)), 2)

        # Smooth RMS envelope (~1.5s moving average) to locate the true musical best-part phrase
        smooth_w = max(5, int(1.5 * sr / hop))
        smooth_rms = np.convolve(rms, np.ones(smooth_w) / smooth_w, mode="same") if len(rms) >= smooth_w else rms
        peak_i = int(np.argmax(smooth_rms)) if len(smooth_rms) else 0
        peak_val = float(smooth_rms[peak_i]) if len(smooth_rms) else 1.0
        low_thresh = peak_val * 0.54

        # Walk backward from peak to where the build-up / chorus naturally begins
        b_i = peak_i
        quiet_run = 0
        min_quiet = max(3, int(1.4 * sr / hop))
        while b_i > 0:
            if float(smooth_rms[b_i]) < low_thresh:
                quiet_run += 1
                if quiet_run >= min_quiet:
                    b_i = min(peak_i, b_i + quiet_run)
                    break
            else:
                quiet_run = 0
            b_i -= 1
        raw_best_start = float(times[min(b_i, len(times) - 1)]) if len(times) else 0.0
        # Include 3-6s of natural build-up before the chorus peak
        best_start = _snap_to_beat(max(0.0, raw_best_start - 3.5), prefer_after=False)

        # Walk forward from peak until the high-energy chorus/hook naturally finishes
        e_i = peak_i
        quiet_run = 0
        while e_i < len(smooth_rms) - 1:
            if float(smooth_rms[e_i]) < low_thresh:
                quiet_run += 1
                if quiet_run >= min_quiet:
                    e_i = max(peak_i, e_i - quiet_run + 2)
                    break
            else:
                quiet_run = 0
            e_i += 1
        raw_best_end = float(times[min(e_i, len(times) - 1)]) if len(times) else dur
        best_end = _snap_to_beat(min(dur, max(best_start + 12.0, raw_best_end + 1.2)), prefer_after=True)
        best_dur = round(max(4.0, min(dur - best_start, best_end - best_start)), 2)

        # Shorts-safe climax window: only cap at 58.5s if best part exceeds YouTube Shorts Audio Library limit,
        # and snap cleanly to the last completed musical bar before 58.5s (never mid-bar!)
        if best_dur <= 58.5:
            shorts_end = best_end
        else:
            max_end = min(dur, best_start + 58.2)
            bar_cands = [b for b in (strong_beats or beat_times) if best_start + 12.0 <= b <= max_end]
            shorts_end = round(bar_cands[-1] if bar_cands else max_end, 2)
        win_sec = round(max(4.0, min(dur - best_start, shorts_end - best_start)), 2)
        win_frames = max(1, int(win_sec * sr / hop))

        # Peak drop timestamp inside natural best-part window
        drop_time = best_start + min(win_sec * 0.35, 10.0)
        if len(onset_env) > 10:
            s_i = int(best_start * sr / hop)
            e_on = min(len(onset_env), s_i + win_frames)
            if e_on > s_i + 4:
                local_peak = s_i + int(np.argmax(onset_env[s_i:e_on]))
                drop_time = float(times[min(local_peak, len(times) - 1)])

        energy_peak_sec = round(float(times[min(int(np.argmax(rms)), len(times) - 1)]) if len(rms) else drop_time, 2)
        if bpm >= 130:
            recommended_pacing = "fast_velocity (0.25–0.55s beat cuts)"
        elif bpm >= 105:
            recommended_pacing = "dynamic_flow (0.75–1.60s rhythm cuts)"
        else:
            recommended_pacing = "cinematic_story (1.60–3.20s silky cuts)"

        # Build musical section_map (calm | build | drop | surge | outro)
        section_map: List[dict] = []
        n_sec_bins = max(1, min(6, int(round(dur / 5.0)) if dur >= 10.0 else 3))
        bin_dur = dur / n_sec_bins
        for sb in range(n_sec_bins):
            st = round(sb * bin_dur, 2)
            en = round(min(dur, (sb + 1) * bin_dur), 2)
            e_s = int((st / max(dur, 0.1)) * len(energy_curve))
            e_e = max(e_s + 1, int((en / max(dur, 0.1)) * len(energy_curve)))
            seg_energy = round(float(np.mean(energy_curve[e_s:e_e])) if energy_curve[e_s:e_e] else 0.5, 3)
            if sb == n_sec_bins - 1 and dur >= 6.0:
                phase = "outro"
            elif st <= drop_time <= en:
                phase = "drop"
            elif en <= drop_time and seg_energy >= 0.48:
                phase = "build"
            elif st > drop_time and seg_energy >= 0.62:
                phase = "surge"
            elif seg_energy < 0.42:
                phase = "calm"
            else:
                phase = "build" if st < drop_time else "surge"
            section_map.append({
                "phase": phase,
                "start_sec": st,
                "end_sec": en,
                "energy": seg_energy,
            })

        return {
            "duration_sec": round(dur, 2),
            "bpm": round(bpm, 1),
            "recommended_pacing": recommended_pacing,
            "energy_peak_sec": energy_peak_sec,
            "beats": beat_times[:240],
            "strong_beats": strong_beats[:80],
            "energy_curve": energy_curve,
            "sub_bass_curve": sub_bass_curve,
            "treble_curve": treble_curve,
            "spectral_centroid_mean": spectral_centroid_mean,
            "section_map": section_map,
            "full_song_duration_sec": round(dur, 2),
            "best_part_window": {
                "start_sec": round(best_start, 2),
                "end_sec": round(min(dur, best_end), 2),
                "duration_sec": round(best_dur, 2),
                "reason": "Natural chorus/best-part phrase completion",
            },
            "climax_window": {
                "start_sec": round(best_start, 2),
                "end_sec": round(min(dur, shorts_end), 2),
                "duration_sec": round(win_sec, 2),
                "reason": "Natural best-part completion (Shorts-safe <=58.5s)",
            },
            "drop_time_sec": round(drop_time, 2),
        }
    except Exception as e:
        return {
            "duration_sec": 30.0,
            "bpm": 120.0,
            "recommended_pacing": "dynamic_flow (0.75–1.60s rhythm cuts)",
            "energy_peak_sec": 12.0,
            "beats": [round(i * 0.5, 2) for i in range(60)],
            "strong_beats": [round(i * 2.0, 2) for i in range(15)],
            "energy_curve": [round(0.35 + 0.5 * abs(float(np.sin(i * 0.25))), 3) for i in range(60)],
            "sub_bass_curve": [round(0.3 + 0.55 * abs(float(np.cos(i * 0.2))), 3) for i in range(60)],
            "treble_curve": [round(0.25 + 0.45 * abs(float(np.sin(i * 0.35))), 3) for i in range(60)],
            "spectral_centroid_mean": 1850.0,
            "section_map": [
                {"phase": "calm", "start_sec": 0.0, "end_sec": 8.0, "energy": 0.38},
                {"phase": "build", "start_sec": 8.0, "end_sec": 12.0, "energy": 0.58},
                {"phase": "drop", "start_sec": 12.0, "end_sec": 18.0, "energy": 0.92},
                {"phase": "surge", "start_sec": 18.0, "end_sec": 25.0, "energy": 0.78},
                {"phase": "outro", "start_sec": 25.0, "end_sec": 30.0, "energy": 0.35},
            ],
            "climax_window": {"start_sec": 0.0, "end_sec": 30.0, "duration_sec": 30.0},
            "drop_time_sec": 12.0,
            "fallback": str(e),
        }


def try_whisper_word_sync(audio_path: str, language: Optional[str] = None) -> Tuple[List[dict], str]:
    """Run faster-whisper with word_timestamps=True if available, else return ([], reason)."""
    try:
        from faster_whisper import WhisperModel
        from app.config import WHISPER_MODEL, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE

        model = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE)
        kw: Dict[str, Any] = {"word_timestamps": True, "vad_filter": True, "initial_prompt": "Write all lyrics strictly in English Latin letters (Romanized Hinglish or English), never Devanagari or Kanji."}
        if language and language not in ("auto", "hi-roman"):
            kw["language"] = language
        segments, info = model.transcribe(audio_path, **kw)
        out = []
        for idx, seg in enumerate(segments):
            text = (seg.text or "").strip()
            if not text:
                continue
            words = []
            for w in seg.words or []:
                words.append({
                    "word": (w.word or "").strip(),
                    "start": round(float(w.start), 3),
                    "end": round(float(w.end), 3),
                })
            out.append({
                "id": f"wh_{idx+1}",
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": text,
                "main_word": _pick_main_word(text),
                "words": words,
                "is_dialogue": False,
            })
        return out, f"faster-whisper ({getattr(info, 'language', 'auto')})"
    except Exception as e:
        return [], f"whisper_unavailable:{type(e).__name__}"


async def sync_lyrics_pipeline(
    song_title: str = "",
    artist_name: str = "",
    audio_path: Optional[str] = None,
    language: str = "auto",
    nudge_ms: int = 0,
    manual_lyrics: str = "",
    duration_sec: float = 30.0,
) -> Dict[str, Any]:
    """Full multilingual sync: LRCLIB -> faster-whisper -> manual text -> smart fallback."""
    lines: List[dict] = []
    source = "none"
    detected_lang = language

    # 1. Manual lyrics supplied by user
    if manual_lyrics.strip():
        if "[" in manual_lyrics and "]" in manual_lyrics:
            lines = parse_lrc(manual_lyrics)
            source = "manual_lrc"
        else:
            raw_lines = [ln.strip() for ln in manual_lyrics.splitlines() if ln.strip()]
            step = max(1.2, duration_sec / max(1, len(raw_lines)))
            for i, txt in enumerate(raw_lines):
                s = round(i * step, 3)
                e = round(min(duration_sec, (i + 1) * step - 0.08), 3)
                lines.append({
                    "id": f"man_{i+1}",
                    "start": s,
                    "end": e,
                    "text": txt,
                    "main_word": _pick_main_word(txt),
                    "words": _build_weighted_words(txt, s, e),
                    "is_dialogue": False,
                })
            source = "manual_timed"

    # 2. LRCLIB synced lyrics API (clean YouTube title noise first)
    if not lines and song_title.strip():
        clean_title = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", song_title)
        clean_title = re.sub(r"(?i)\b(official\s*audio|official\s*video|lyrics|lyric\s*video|hd|4k|hq|full\s*song|audio|slowed\s*\+?\s*reverb)\b", " ", clean_title)
        clean_title = re.sub(r"[|•·]+.*$", "", clean_title).strip(" -–—")
        clean_artist = "" if (artist_name or "").lower() in ("youtube audio", "youtube full audio", "artist", "unknown") else artist_name
        lrc_hit = await search_lrclib_lyrics(clean_title or song_title, clean_artist)
        if not lrc_hit and " - " in clean_title:
            parts = [p.strip() for p in clean_title.split(" - ", 1)]
            lrc_hit = await search_lrclib_lyrics(parts[1], parts[0])
        if lrc_hit:
            if lrc_hit.get("syncedLyrics"):
                lines = parse_lrc(lrc_hit["syncedLyrics"])
                source = "lrclib_synced"
            elif lrc_hit.get("plainLyrics"):
                raw_lines = [ln.strip() for ln in lrc_hit["plainLyrics"].splitlines() if ln.strip()][:24]
                step = max(1.5, duration_sec / max(1, len(raw_lines)))
                for i, txt in enumerate(raw_lines):
                    s = round(i * step, 3)
                    e = round(s + step - 0.1, 3)
                    lines.append({
                        "id": f"lrcp_{i+1}",
                        "start": s,
                        "end": e,
                        "text": txt,
                        "main_word": _pick_main_word(txt),
                        "words": _build_weighted_words(txt, s, e),
                        "is_dialogue": False,
                    })
                source = "lrclib_plain"

    # 3. faster-whisper word-level sync on uploaded audio
    if not lines and audio_path and Path(audio_path).exists():
        wh_lines, wh_note = try_whisper_word_sync(audio_path, None if language == "auto" else language)
        if wh_lines:
            lines = wh_lines
            source = wh_note

    # Enforce strict English/Latin script across ALL synced lines & words (zero Devanagari/Kanji)
    en_lines: List[dict] = []
    for ln in lines:
        eng_txt = to_english_script(str(ln.get("text") or ""))
        if not eng_txt:
            continue
        eng_words = []
        for w in ln.get("words") or []:
            ew = to_english_script(str(w.get("word") or ""))
            if ew:
                eng_words.append({**w, "word": ew})
        if not eng_words:
            eng_words = _build_weighted_words(eng_txt, float(ln["start"]), float(ln["end"]))
        en_lines.append({
            **ln,
            "text": eng_txt,
            "main_word": _pick_main_word(eng_txt),
            "words": eng_words,
        })
    lines = en_lines

    # Apply global timing nudge (+/- 50ms steps)
    shift = float(nudge_ms) / 1000.0
    if shift != 0.0:
        for ln in lines:
            ln["start"] = round(max(0.0, ln["start"] + shift), 3)
            ln["end"] = round(max(ln["start"] + 0.25, ln["end"] + shift), 3)
            for w in ln.get("words", []):
                w["start"] = round(max(0.0, w["start"] + shift), 3)
                w["end"] = round(max(w["start"] + 0.05, w["end"] + shift), 3)

    # Auto-detect script/language across synced lines when language is auto
    sample_text = " ".join(str(ln.get("text") or "") for ln in lines[:12]).strip()
    detected_lang_auto = detect_script_and_language(sample_text) if sample_text else detected_lang
    final_lang = detected_lang_auto if (not detected_lang or detected_lang == "auto") else detected_lang

    ass_content = generate_ass_subtitles(lines, style="shinkai_comet", width=1920, height=1080)
    return {
        "source": source,
        "language": final_lang,
        "detected_language": detected_lang_auto,
        "nudge_ms": nudge_ms,
        "count": len(lines),
        "lines": lines,
        "ass_preview": ass_content[:2500],
    }


def _ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    cs = int(round((s - int(s)) * 100))
    return f"{h}:{m:02d}:{int(s):02d}.{min(99, cs):02d}"


def _sanitize_mystery_part_badge(badge: Optional[str]) -> Optional[str]:
    if not badge or not str(badge).strip():
        return None
    b = str(badge).strip()
    # Mystery Part-Number Lock: strip "OF 3" / "/ 3" so total part count is never revealed
    b = re.sub(r"(?i)\s*(?:of|/)\s*\d+", "", b).strip(" -—·")
    m = re.search(r"(?i)part\s*(\d+)", b)
    if m:
        return f"— PART {m.group(1)} —"
    return f"— {b.upper()} —"


def generate_ass_subtitles(
    lines: List[dict],
    style: str = "shinkai_comet",
    width: int = 3840,
    height: int = 2160,
    part_badge: Optional[str] = None,
    duration_sec: float = 0.0,
    mode: str = "",
    kinetic_hero: bool = False,
    related_video_cta: bool = False,
) -> str:
    """Generate native SubStation Alpha (.ass) subtitles following knowedge-channel-skill 6-mode locks:
      - Strict English/Latin script transliteration on every line (never Devanagari/Kanji).
      - Uniform Stationary Font Size Lock (zero size-jumping or shaking).
      - Main-word accent color highlighting across ALL 6 modes; contrasting display font on
        Shorts Option 1, Shorts Option 2, and Long Option 2.
      - Pure-white lower-lane dialogue with automatic song-lyric suppression during speech.
      - Mystery Part-Number Lock (— PART N —, never PART N OF M) + optional Related-Video CTA.
    """
    is_vertical = height > width
    is_opt3_dial = "dialogue" in (mode or "").lower()
    # Bigger mobile-readable sizing
    base_fs = int(round(height * (0.036 if is_vertical else 0.048)))
    dial_fs = int(round(height * (0.031 if is_vertical else 0.042)))
    badge_fs = int(round(height * 0.020))
    cta_fs = int(round(height * 0.022))
    margin_v_song = int(round(height * (0.215 if is_vertical else 0.105)))
    margin_v_dial = int(round(height * (0.135 if is_vertical else 0.050)))

    # Colors in &HAABBGGRR& format
    gold_bgr = "&H005BB8E5&"     # Electric / Champagne Gold (#e5b85b)
    cyan_bgr = "&H00E8D456&"     # Electric Cyan (#56d4e8)
    crimson_bgr = "&H005B5BE8&"  # Crimson Rose (#e85b5b)
    mint_bgr = "&H008BB238&"     # Mint Aurora (#38b28b)
    ivory_bgr = "&H00EEF4F7&"    # Starlight Ivory (#f7f4ee)
    white_bgr = "&H00FFFFFF&"    # Crisp Pure White
    glow_bgr = "&H702A1D12&"
    kinetic_cycle = [gold_bgr, cyan_bgr, crimson_bgr, mint_bgr]

    # Mixed main-word font allowed strictly on Shorts Opt 1, Shorts Opt 2, and Long Opt 2
    use_mixed_font = (
        style == "ae_kinetic"
        or kinetic_hero
        or mode in ("long_high_impact", "shorts_velocity_drop", "shorts_story_flow")
    ) and not is_opt3_dial

    song_font = "Playfair Display" if use_mixed_font else "Cormorant Garamond"
    accent_font = "Cinzel" if use_mixed_font else song_font

    header = f"""[Script Info]
Title: knowedge Studio Subtitles
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ShinkaiSong,{song_font},{base_fs},{ivory_bgr},{gold_bgr},{glow_bgr},&H80000000&,-1,-1,0,0,100,100,1.2,0,1,3,3,2,60,60,{margin_v_song},1
Style: DialogueWhite,Playfair Display,{dial_fs},{white_bgr},{white_bgr},&H90000000&,&H80000000&,-1,0,0,0,100,100,0.8,0,1,2,2,2,70,70,{margin_v_dial},1
Style: PartBadge,Cinzel,{badge_fs},{ivory_bgr},{gold_bgr},&H80000000&,&H00000000&,1,0,0,0,100,100,5.2,0,1,2,2,8,40,40,{int(height*0.075)},1
Style: RelatedCTA,Cinzel,{cta_fs},{gold_bgr},{ivory_bgr},&H90000000&,&H00000000&,1,0,0,0,100,100,3.2,0,1,2,2,2,40,40,{int(height*0.24 if is_vertical else height*0.14)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    clean_badge = _sanitize_mystery_part_badge(part_badge)
    if clean_badge and duration_sec > 0.5:
        events.append(
            f"Dialogue: 2,{_ass_time(0.0)},{_ass_time(duration_sec)},PartBadge,,0,0,0,,{{\\fad(350,450)}}{clean_badge}"
        )

    # Collect dialogue intervals to suppress competing song lyrics during speech
    dial_windows: List[Tuple[float, float]] = []
    for ln in lines:
        if bool(ln.get("is_dialogue", False)) or style == "clean_dialogue":
            dial_windows.append((float(ln.get("start", 0.0)), float(ln.get("end", 2.0))))

    k_idx = 0
    for ln in lines:
        raw_txt = (ln.get("text") or "").strip()
        if not raw_txt or style == "none":
            continue
        # Strict English/Latin script enforcement
        txt = to_english_script(raw_txt).replace("{", "(").replace("}", ")")
        if not txt:
            continue
        st_f = float(ln.get("start", 0.0))
        en_f = float(ln.get("end", 2.0))
        s = _ass_time(st_f)
        e = _ass_time(en_f)
        is_dial = bool(ln.get("is_dialogue", False)) or style == "clean_dialogue"

        # Suppress song lyrics while dialogue is speaking
        if not is_dial and dial_windows:
            if any(st_f < dw_e - 0.05 and en_f > dw_s + 0.05 for dw_s, dw_e in dial_windows):
                continue

        main_w = to_english_script((ln.get("main_word") or _pick_main_word(txt)).strip())

        if is_dial:
            rendered = f"{{\\fad(160,200)\\blur1.1}}{txt}"
            events.append(f"Dialogue: 1,{s},{e},DialogueWhite,,0,0,0,,{rendered}")
        else:
            highlight = kinetic_cycle[k_idx % len(kinetic_cycle)] if use_mixed_font else gold_bgr
            k_idx += 1
            if main_w and main_w in txt:
                if use_mixed_font:
                    txt_styled = txt.replace(
                        main_w,
                        f"{{\\fn{accent_font}\\c{highlight}}}{main_w}{{\\fn{song_font}\\c{ivory_bgr}}}",
                        1,
                    )
                else:
                    txt_styled = txt.replace(
                        main_w,
                        f"{{\\c{highlight}}}{main_w}{{\\c{ivory_bgr}}}",
                        1,
                    )
            else:
                txt_styled = txt
            rendered = f"{{\\fad(180,220)\\blur1.4}}{txt_styled}"
            events.append(f"Dialogue: 1,{s},{e},ShinkaiSong,,0,0,0,,{rendered}")

    # Optional minimalist Related-Video CTA on Shorts right before outro
    if related_video_cta and is_vertical and duration_sec >= 4.0:
        cta_s = max(0.0, duration_sec - 3.2)
        cta_e = max(cta_s + 1.0, duration_sec - 0.4)
        events.append(
            f"Dialogue: 2,{_ass_time(cta_s)},{_ass_time(cta_e)},RelatedCTA,,0,0,0,,"
            f"{{\\fad(280,320)}}4K · 60FPS\\N{{\\c{ivory_bgr}}}WATCH FULL VIDEO ON CHANNEL"
        )

    return header + "\n".join(events) + "\n"
