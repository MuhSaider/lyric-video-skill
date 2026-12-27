#!/usr/bin/env python3
"""Build aligned lyric timing from Whisper word timestamps + lyric lines."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TR = Path("/tmp/opencode/lagu/transcript.json")

SECTIONS = {
    "V1": ["Pagi datang menyapa wajahku", "Kubuka jendela, nikmati waktu",
           "Tak perlu memikirkan semuanya", "Hari ini biarkan mengalir saja"],
    "V2": ["Kadang hidup memang melelahkan", "Banyak harapan tak sesuai kenyataan",
           "Tapi aku tak ingin menyerah", "Masih banyak indah yang menanti di depan"],
    "C1": ["Pelan-pelan tak apa", "Tak harus selalu jadi sempurna",
           "Nikmati hari, nikmati cerita", "Jangan biarkan sedih menguasai jiwa",
           "Tersenyumlah, dunia masih indah", "Walau langkah terkadang tak mudah",
           "Buang semua rasa gelisah", "Kita berhak hidup dengan bahagia"],
    "V3": ["Secangkir kopi menemani pagi", "Lagu kesukaan mulai berbunyi",
           "Kubiarkan pikiran beristirahat", "Tak semua masalah harus cepat dijawab"],
    "V4": ["Jika hari ini belum berhasil", "Bukan berarti semuanya berakhir",
           "Masih ada waktu untuk mencoba", "Masih ada harapan yang terbuka"],
    "C2": ["Pelan-pelan tak apa", "Tak harus selalu jadi sempurna",
           "Nikmati hari, nikmati cerita", "Jangan biarkan sedih menguasai jiwa",
           "Tersenyumlah, dunia masih indah", "Walau langkah terkadang tak mudah",
           "Buang semua rasa gelisah", "Kita berhak hidup dengan bahagia"],
    "BR": ["Aku tak perlu menjadi siapa-siapa", "Cukup jadi diriku apa adanya",
           "Selama hati masih punya harapan", "Aku akan terus berjalan"],
    "C3": ["Pelan-pelan tak apa", "Hidup bukan tentang siapa tercepat",
           "Selama masih bisa tertawa", "Aku tahu semuanya akan baik-baik saja"],
}

TRAVEL = {"V1": .56, "V2": .56, "C1": .48, "V3": .56, "V4": .56, "C2": .48, "BR": .72, "C3": .46}
SPECIAL = {9: "sheet", 25: "marker", 33: "ink", 37: "sheet2"}   # page index (1-based line number) -> wipe type
DURATION = 196.30


def main():
    d = json.load(open(TR))
    segs = d["segments"]
    lines = []
    i = 0
    for sec, texts in SECTIONS.items():
        for txt in texts:
            s = segs[i]
            ws = s["words"]
            # first word start; collect word timings mapped by proportion to lyric words
            wtimes = [(w["s"], w["e"]) for w in ws]
            lines.append({
                "n": len(lines) + 1, "section": sec, "text": txt,
                "t0": round(ws[0]["s"], 2), "t_end": round(s["end"], 2),
                "words": [{"s": round(a, 2), "e": round(b, 2)} for a, b in wtimes],
                "wtext": [w["w"].strip() for w in ws],
            })
            i += 1
    if i < len(segs):   # Whisper split the last line in two segments: merge the remainder
        last = lines[-1]
        for extra in segs[i:]:
            last["t_end"] = round(extra["end"], 2)
            last["words"] += [{"s": round(w["s"], 2), "e": round(w["e"], 2)} for w in extra["words"]]
            last["wtext"] += [w["w"].strip() for w in extra["words"]]
        i = len(segs)
    assert i == len(segs), (i, len(segs))
    # end times: if whisper segment end hugs next start, trim it
    for k, ln in enumerate(lines):
        nxt = lines[k + 1]["t0"] if k + 1 < len(lines) else None
        if nxt is not None and abs(ln["t_end"] - nxt) < 0.03:
            ln["t_end"] = round(nxt - 0.16, 2)
    # pages: 0 intro, 1..40 lines, 41 outro
    pages = []
    pages.append({"id": 0, "kind": "intro", "section": "INTRO", "t0": 0.0, "A": 0.0, "D": 0.0})
    for k, ln in enumerate(lines):
        idx = k + 1
        sec = ln["section"]
        D = 0.64 if idx in SPECIAL else TRAVEL[sec]
        A = round(ln["t0"] - 0.12, 2)
        pages.append({"id": idx, "kind": "line", "section": sec, "t0": ln["t0"],
                      "A": A, "D": D, "special": SPECIAL.get(idx)})
    OUTRO_A = 186.10
    pages.append({"id": 41, "kind": "outro", "section": "OUTRO", "t0": OUTRO_A, "A": OUTRO_A, "D": 0.70})
    # departure time S for each page (when camera starts leaving toward next page)
    for k, p in enumerate(pages):
        if k + 1 < len(pages):
            nxt = pages[k + 1]
            p["S"] = round(nxt["A"] - nxt["D"], 2)
        else:
            p["S"] = DURATION
    out = {"duration": DURATION, "lines": lines, "pages": pages}
    json.dump(out, open(ROOT / "build/timing.json", "w"), ensure_ascii=False, indent=1)
    for p in pages:
        if p["kind"] == "line":
            ln = lines[p["id"] - 1]
            print(f"{p['id']:2d} {p['section']:3s} A={p['A']:6.2f} S={p['S']:6.2f} T={p['t0']:6.2f}-{ln['t_end']:6.2f} {p.get('special') or '':6s} {ln['text']}")
        else:
            print(f"{p['id']:2d} {p['kind']:5s} A={p['A']:6.2f} S={p['S']:6.2f}")


if __name__ == "__main__":
    main()
