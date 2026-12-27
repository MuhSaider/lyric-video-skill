#!/usr/bin/env python3
"""align_lyrics.py — lyrics + audio -> timing.json (+ lyrics.srt) for the lyric-video pipeline.

Examples:
  python3 align_lyrics.py --audio song.wav --lyrics lyrics.txt --outdir build/ --language en
  python3 align_lyrics.py --audio song.wav --lyrics lyrics.txt --outdir build/ --transcript transcript.json   # reuse an existing Whisper transcript

Output:
  <outdir>/timing.json   -> {duration, lines:[{n,section,text,t0,t_end}], pages:[{id,kind,section,t0,A,D,S}]}
  <outdir>/lyrics.srt    -> one subtitle cue per lyric line
  <outdir>/transcript.json (when --transcript is not used)
"""
import argparse, difflib, json, re, subprocess, sys
from pathlib import Path

TRAVEL = {"verse": 0.56, "chorus": 0.48, "bridge": 0.72}
SECNAME = {"verse": "V", "chorus": "C", "bridge": "BR"}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def parse_lyrics(text):
    """Return a list of {section, text, kind}. Section tags like [Verse], [Chorus], [Bridge] are optional and set the pacing class."""
    lines, section = [], "Verse"
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^\[(.*?)\]$", s)
        if m:
            name = m.group(1).strip()
            low = name.lower()
            if "bridge" in low:
                section, kind = name, "bridge"
            elif any(k in low for k in ("chorus", "reff", "chorus")):
                section, kind = name, "chorus"
            elif any(k in low for k in ("intro", "outro", "interlude")):
                section, kind = None, None
            else:
                section, kind = name, "verse"
            continue
        if section is None:
            continue
        lines.append({"section": section, "kind": kind, "text": s})
    return lines


def transcribe(audio, model_name="small", language=None):
    from faster_whisper import WhisperModel
    import numpy as np
    # decode via ffmpeg to 16k mono float32 (avoids the PyAV decode_audio bug in faster-whisper)
    cmd = ["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segs, info = model.transcribe(a, beam_size=5, word_timestamps=True, vad_filter=False, language=language)
    out = []
    for s in segs:
        out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
                    "words": [{"s": round(w.start, 2), "e": round(w.end, 2), "w": w.word} for w in (s.words or [])]})
    return {"info": {"language": info.language, "prob": info.language_probability, "duration": info.duration}, "segments": out}


def flatten_words(transcript):
    ws = []
    for seg in transcript["segments"]:
        for w in seg.get("words", []):
            t = norm(w["w"])
            if t:
                ws.append({"n": t, "s": w["s"], "e": w["e"], "raw": w["w"]})
    return ws


def align(lines, words):
    """Match each lyric line to a span of Whisper words (monotonic, sliding similarity window)."""
    out, prev_end = [], 0
    for i, ln in enumerate(lines):
        target = norm(ln["text"])
        nt = max(1, len(ln["text"].split()))
        best = (0.0, prev_end, prev_end)
        lo_start = max(0, prev_end - 1)
        hi_start = min(len(words) - 1, prev_end + 8)
        remaining_lines = len(lines) - i
        for st in range(lo_start, hi_start + 1):
            for n in range(max(1, nt - 2), nt + 6):
                en = min(len(words), st + n)
                if en <= st:
                    continue
                cand = "".join(w["n"] for w in words[st:en])
                r = difflib.SequenceMatcher(None, target, cand).ratio()
                # penalty if this leaves too few words for the following lines
                leftover = len(words) - en
                if leftover < (remaining_lines - 1) * max(1, nt - 3) and r < 0.9:
                    r -= 0.15
                if r > best[0]:
                    best = (r, st, en)
        r, st, en = best
        if en <= st:  # fallback: take the next few words
            st, en = min(prev_end, len(words) - 1), min(prev_end + max(1, nt), len(words))
            r = 0.0
        t0 = words[st]["s"]; t_end = words[en - 1]["e"]
        out.append({"t0": round(float(t0), 2), "t_end": round(float(t_end), 2), "score": round(r, 3)})
        prev_end = en
    return out


def build_timing(lines, aligned, duration, lead=0.12, outro_gap=1.6):
    for i, (ln, al) in enumerate(zip(lines, aligned)):
        ln.update({"n": i + 1, "t0": al["t0"], "t_end": al["t_end"], "score": al["score"]})
    pages = [{"id": 0, "kind": "intro", "section": "INTRO", "t0": 0.0, "A": 0.0, "D": 0.0}]
    for i, ln in enumerate(lines):
        D = TRAVEL[ln["kind"]]
        A = round(ln["t0"] - lead, 2)
        pages.append({"id": i + 1, "kind": "line", "section": ln["section"], "kindOf": ln["kind"], "t0": ln["t0"], "A": A, "D": D})
    A_out = round(lines[-1]["t_end"] + outro_gap, 2)
    pages.append({"id": len(lines) + 1, "kind": "outro", "section": "OUTRO", "t0": A_out, "A": A_out, "D": 0.70})
    for k, p in enumerate(pages):
        p["S"] = round(pages[k + 1]["A"] - pages[k + 1]["D"], 2) if k + 1 < len(pages) else round(duration, 2)
    return {"duration": round(duration, 2), "lines": lines, "pages": pages}


def srt_ts(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--lyrics", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--transcript", default=None, help="existing transcript.json (skip Whisper)")
    ap.add_argument("--model", default="small")
    ap.add_argument("--language", default=None)
    ap.add_argument("--duration", type=float, default=None, help="audio duration in seconds (default: from ffprobe/transcript)")
    ap.add_argument("--lead", type=float, default=0.12)
    ap.add_argument("--outro-gap", type=float, default=1.6)
    a = ap.parse_args()
    outdir = Path(a.outdir); outdir.mkdir(parents=True, exist_ok=True)
    lines = parse_lyrics(Path(a.lyrics).read_text(encoding="utf-8"))
    if not lines:
        sys.exit("lyrics file is empty or unreadable")
    if a.transcript:
        tr = json.load(open(a.transcript))
    else:
        print("Transcribing with Whisper (%s)..." % a.model, file=sys.stderr)
        tr = transcribe(a.audio, a.model, a.language)
        json.dump(tr, open(outdir / "transcript.json", "w"), ensure_ascii=False, indent=1)
    duration = a.duration
    if duration is None:
        try:
            pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.audio], check=True, capture_output=True, text=True).stdout.strip()
            duration = float(pr)
        except Exception:
            duration = tr.get("info", {}).get("duration") or (tr["segments"][-1]["end"] if tr["segments"] else 0.0)
    words = flatten_words(tr)
    aligned = align(lines, words)
    timing = build_timing(lines, aligned, duration, a.lead, a.outro_gap)
    json.dump(timing, open(outdir / "timing.json", "w"), ensure_ascii=False, indent=1)
    # SRT
    srt = []
    for i, ln in enumerate(timing["lines"]):
        st = ln["t0"]; en = ln["t_end"]
        if i + 1 < len(timing["lines"]) and en > timing["lines"][i + 1]["t0"] - 0.05:
            en = timing["lines"][i + 1]["t0"] - 0.06
        srt.append(f"{ln['n']}\n{srt_ts(st)} --> {srt_ts(en)}\n{ln['text']}\n")
    (outdir / "lyrics.srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"{'#':>2} {'sec':<8} {'t0':>7} {'t_end':>7} {'match':>6}  text")
    for ln in timing["lines"]:
        print(f"{ln['n']:>2} {ln['section'][:8]:<8} {ln['t0']:>7.2f} {ln['t_end']:>7.2f} {ln['score']:>6.2f}  {ln['text']}")
    bad = [l for l in timing["lines"] if l["score"] < 0.62]
    if bad:
        print("\nWARNING: low match score (<0.62) — review these lines manually:", ", ".join(str(b['n']) for b in bad), file=sys.stderr)
    print(f"\nOK -> {outdir/'timing.json'}, {outdir/'lyrics.srt'} (duration {timing['duration']} s, {len(lines)} lines)")


if __name__ == "__main__":
    main()
