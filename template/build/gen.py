#!/usr/bin/env python3
"""Generate assets/data.js (page specs + timings) and the .srt captions.

REFERENCE EXAMPLE: the PAGE sections below are a complete 42-page design written for one
specific song (Indonesian lyrics). Keep the helpers (Page, txt/lbl/ph/dd, dedupe, SRT)
and rewrite the page definitions + THEME_OF for your own song and language.
"""
import json, math, random
from pathlib import Path
from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
TIMING = json.load(open(ROOT / "build/timing.json"))
LINES = TIMING["lines"]
PAGES_T = {p["id"]: p for p in TIMING["pages"]}

FONT_FILES = {
    "disp": ("build/fonts/bigshoulders.ttf", True),
    "hand": ("build/fonts/caveat.ttf", True),
    "type": ("build/fonts/specialelite.ttf", False),
    "mark": ("build/fonts/permanentmarker.ttf", False),
}
_font_cache = {}


def get_font(f, w, size):
    key = (f, w, size)
    if key not in _font_cache:
        path, var = FONT_FILES[f]
        ft = ImageFont.truetype(str(ROOT / path), size)
        if var:
            ft.set_variation_by_axes([w])
        _font_cache[key] = ft
    return _font_cache[key]


def measure(text, f, w, size, ls=0.0):
    ft = get_font(f, w, max(1, int(round(size))))
    base = ft.getlength(text)
    return base + ls * size * max(0, len(text) - 1)


PH = {  # aspect w/h
    "ph_window": 698 / 691, "ph_pane": 505 / 779, "ph_tree": 587 / 724, "ph_curtain": 369 / 836,
    "ph_cup": 799 / 610, "ph_sill": 1004 / 572, "ph_pane2": 498 / 796, "ph_cover": 1469 / 882,
}

WARN = []


class Page:
    def __init__(self, n, mood="light", rot=None, ring=None, label=None, no="tr"):
        self.n = n
        self.mood = mood
        self.theme = None
        rnd = random.Random(1000 + n * 37)
        self.rot = round(rnd.uniform(-1.1, 1.1), 2) if rot is None else rot
        self.ring = (rnd.random() < 0.42) if ring is None else ring
        self.ring_pos = rnd.choice(["l", "r"]) if self.ring else None
        self.els = []
        self.zc = 5
        self.label = label
        self.no = no
        self.cam = None
        self.tape_seed = n
        if 1 <= n <= 40 and label:
            self.lbl(label, 104, 46, 27, ls=0.12, a="type", d=0.05, z=9, id="sec")
        if 1 <= n <= 40 and no:
            txt = f"HAL. {n:02d} / 40"
            if no == "tr":
                self.lbl(txt, 1846, 46, 27, ls=0.12, a="type", d=0.12, z=9, align="r", id="no")
            elif no == "br":
                self.lbl(txt, 1846, 1002, 27, ls=0.12, a="type", d=0.12, z=9, align="r", id="no")
            elif no == "bl":
                self.lbl(txt, 104, 1002, 27, ls=0.12, a="type", d=0.12, z=9, id="no")
            elif no == "tl2":
                self.lbl(txt, 1846, 46, 27, ls=0.12, a="type", d=0.12, z=9, align="r", id="no")

    def _add(self, e):
        e["z"] = e.get("z", self.zc)
        self.els.append(e)
        return e

    def txt(self, s, x, y, size, f="disp", w=900, col="ink", rot=0, a="slam", d=0.0, u=None,
            fit=0, ls=0.0, z=5, align="l", upper=None, box=None, id=None):
        if upper is None:
            upper = (f == "disp")
        text = s.upper() if upper else s
        fs = size
        tw = measure(text, f, w, fs, ls)
        if fit and tw > fit:
            fs = fs * fit / tw
            tw = measure(text, f, w, fs, ls)
        if align == "r":
            x = x - tw
        elif align == "c":
            x = x - tw / 2
        if box:
            padx, pady = 26, 12
            if align == "r":
                x -= 2 * padx
            elif align == "c":
                x -= padx
            tw += 2 * padx
        if x < -180 or x + tw > 2100:
            WARN.append(f"p{self.n}: text '{text}' spans x={x:.0f}..{x+tw:.0f} (w={tw:.0f})")
        if y < -40 or y + fs * 0.9 > 1140:
            WARN.append(f"p{self.n}: text '{text}' y={y:.1f} size={fs:.0f}")
        return self._add({"k": "t", "s": text, "x": round(x, 1), "y": round(y, 1), "f": f, "w": w,
                          "sz": round(fs, 1), "c": col, "r": rot, "a": a, "d": d, "u": u,
                          "ls": ls, "z": z, "box": box, "id": id or ""})

    def lbl(self, s, x, y, size=28, col="ink", rot=0, a="type", d=0.5, z=8, align="l", ls=0.1,
            box=None, upper=False, w=400, f="type", id=None, u=None):
        return self.txt(s, x, y, size, f=f, w=w, col=col, rot=rot, a=a, d=d, z=z, align=align,
                        ls=ls, upper=upper, box=box, id=id, u=u)

    def ph(self, name, x, y, w, rot=0, a="drop", d=0.18, z=3, tape="both", fl=3.0):
        h = w / PH[name]
        if x < -60 or x + w > 1990:
            WARN.append(f"p{self.n}: photo {name} x={x}..{x+w}")
        if y < -40 or y + h > 1100:
            WARN.append(f"p{self.n}: photo {name} y={y}..{y+h:.0f}")
        return self._add({"k": "p", "src": name + ".png", "x": x, "y": y, "w": w, "h": round(h),
                          "r": rot, "a": a, "d": d, "z": z, "tape": tape, "fl": fl})

    def dd(self, name, x, y, w, h, rot=0, col="red", sw=13, d=0.8, u=0.6, z=7):
        return self._add({"k": "d", "n": name, "x": x, "y": y, "w": w, "h": h, "r": rot,
                          "c": col, "sw": sw, "d": d, "u": u, "z": z})

    def setcam(self, **kw):
        self.cam = kw
        return self

    def data(self):
        t = PAGES_T[self.n]
        keep = [e for e in self.els if not (e.get("k") == "t" and e.get("s", "").startswith("HAL. "))]
        hal = [e for e in self.els if e.get("k") == "t" and e.get("s", "").startswith("HAL. ")]
        if hal: keep.append(hal[-1])
        order = {id(e): i for i, e in enumerate(self.els)}
        keep.sort(key=lambda e: order[id(e)])
        p = dict(t)
        p.update({"mood": self.mood, "theme": self.theme or ("ink" if self.mood == "dark" else "cream"),
                  "rot": self.rot, "ring": self.ring_pos, "els": keep,
                  "cam": self.cam or {}, "tapeSeed": self.tape_seed})
        return p


PAGES = []


def add(pg):
    PAGES.append(pg)
    return pg


# =====================================================================
# PAGE 0 — INTRO / TITLE
# =====================================================================
p = Page(0, "light", rot=-0.4, ring=False)
p.ph("ph_cover", 1030, 150, 760, rot=3.2, a="drop", d=0.25, z=3, tape="both", fl=4)
p.ph("ph_cup", 1420, 600, 400, rot=-6, a="drop", d=0.95, z=4, tape="tl", fl=3)
p.txt("PELAN-PELAN", 108, 186, 236, f="disp", w=900, rot=-2, a="slam", d=0.55, fit=900)
p.txt("TAK APA", 120, 392, 342, f="disp", w=900, rot=-1.5, a="slam", d=0.85, fit=900)
p.dd("circle", 82, 368, 910, 396, rot=-2, sw=14, d=1.35, u=0.8)
p.lbl("elevatedsecond68", 114, 98, 44, ls=0.14, a="type", d=0.3)
p.lbl("2026 // 3:16 // 73 BPM", 1850, 58, 25, ls=0.14, a="type", d=0.55, align="r")
p.lbl("HAL. 000 — PEMBUKA", 114, 56, 25, ls=0.14, a="type", d=0.1)
p.lbl("OFFICIAL LYRIC VIDEO", 128, 800, 46, ls=0.1, a="stamp", d=1.8, rot=-2, box="red", col="paper")
p.txt("pelan-pelan saja…", 790, 856, 106, f="hand", w=700, col="red", rot=-3, a="script", d=2.15, upper=False)
p.dd("sun", 1742, 66, 122, 122, rot=10, sw=9, d=1.5, u=0.7)
p.dd("steam", 1400, 520, 110, 130, rot=0, sw=9, d=1.35, u=0.7)
p.setcam(z0=1.0, z1=1.035)
add(p)

# =====================================================================
# V1 — PAGI (1-4)
# =====================================================================
p = Page(1, label="BAB 01 // PAGI")
p.ph("ph_pane", 1480, 88, 344, rot=4, d=0.16)
p.txt("PAGI", 94, 92, 412, w=900, rot=-2, a="slam", d=-0.06, fit=1060)
p.txt("datang", 112, 552, 166, w=800, rot=0, a="rise", d=0.3)
p.txt("menyapa", 486, 618, 186, f="hand", w=700, col="red", rot=-4, a="script", d=0.62, upper=False)
p.txt("wajahku", 1056, 612, 232, w=900, rot=0, a="slam", d=0.95, fit=760)
p.dd("sun", 1040, 92, 124, 124, rot=8, sw=9, d=0.45)
p.lbl("07.00", 1846, 1004, 28, ls=0.14, align="r", d=0.3)
add(p)

p = Page(2, label="BAB 01 // PAGI")
p.ph("ph_window", 1322, 86, 470, rot=4, d=0.15)
p.txt("KUBUKA", 94, 106, 252, w=900, rot=-1, a="slam", d=-0.06, fit=780)
p.txt("JENDELA,", 150, 308, 322, w=900, rot=-1.5, a="slam", d=0.28, fit=1020)
p.dd("underline", 140, 652, 1020, 66, sw=14, d=0.78)
p.txt("nikmati", 600, 712, 214, f="hand", w=700, col="red", rot=-3, a="script", d=1.02, upper=False)
p.txt("waktu", 1130, 730, 250, w=900, rot=0, a="slam", d=1.42, fit=520)
p.dd("arrowc", 1070, 420, 230, 200, sw=13, d=0.95)
p.lbl("BUKA JENDELA // BIARKAN UDARA MASUK", 112, 986, 25, ls=0.12, d=0.6)
add(p)

p = Page(3, label="BAB 01 // PAGI")
p.ph("ph_cup", 1400, 86, 410, rot=5, d=0.25)
p.lbl("TAK PERLU", 110, 108, 78, ls=0.07, a="type", d=-0.05)
p.txt("MEMIKIRKAN", 92, 196, 300, w=900, rot=-1, a="slam", d=0.16, fit=1270)
p.txt("SEMUANYA", 228, 560, 302, w=900, rot=0, a="slam", d=0.56, fit=1150)
p.dd("underline", 214, 880, 1180, 78, sw=15, d=1.02)
p.txt("tarik napas", 1392, 640, 108, f="hand", w=700, col="red", rot=-4, a="script", d=1.3, upper=False)
p.lbl("TIDAK SEMUA HARUS SELESAI HARI INI", 112, 986, 25, ls=0.12, d=0.5)
p.lbl("HAL. 03 / 40", 1846, 1002, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(4, label="BAB 01 // PAGI")
p.ph("ph_curtain", 1524, 82, 300, rot=5, d=0.2, fl=4)
p.txt("HARI INI", 96, 92, 302, w=900, rot=-2, a="slam", d=-0.06, fit=900)
p.txt("BIARKAN", 112, 430, 152, w=800, rot=0, a="rise", d=0.36, ls=0.01)
p.txt("mengalir", 128, 560, 304, f="hand", w=700, col="red", rot=-4, a="script", d=0.66, upper=False)
p.txt("saja", 1090, 720, 238, w=900, rot=3, a="slam", d=1.18, fit=400)
p.dd("wavy", 124, 892, 900, 92, sw=14, d=1.1)
p.lbl("ALIR SAJA", 1846, 1004, 28, ls=0.16, d=0.4, align="r")
add(p)

# =====================================================================
# V2 — JALANI (5-8)
# =====================================================================
p = Page(5, label="BAB 02 // JALANI", no=None)
p.ph("ph_sill", 1138, 78, 640, rot=-4, d=0.2)
p.lbl("KADANG", 114, 96, 68, ls=0.09, a="type", d=-0.05)
p.txt("HIDUP", 94, 158, 304, w=900, rot=-1.5, a="slam", d=0.16, fit=740)
p.txt("MEMANG", 112, 508, 166, w=800, rot=0, a="rise", d=0.5)
p.txt("MELELAHKAN", 118, 668, 256, w=900, rot=0, a="slam", d=0.82, fit=1560)
p.dd("wavy", 112, 922, 920, 74, sw=13, d=1.25)
p.txt("rehat dulu", 1352, 500, 126, f="hand", w=700, col="red", rot=-4, a="script", d=1.25, upper=False)
p.lbl("HAL. 05 / 40", 1846, 1002, 27, ls=0.12, d=0.12, align="r")
p.lbl("PELAN SAJA, TIDAK HARUS SELESAI HARI INI", 112, 1000, 24, ls=0.12, d=0.7)
add(p)

p = Page(6, label="BAB 02 // JALANI")
p.txt("BANYAK", 94, 92, 202, w=800, rot=-2, a="slam", d=-0.06)
p.txt("HARAPAN", 118, 282, 332, w=900, rot=-1, a="slam", d=0.25, fit=930)
p.txt("tak sesuai", 1130, 300, 72, f="type", w=400, rot=0, a="type", d=0.62, upper=False, ls=0.06)
p.dd("arrowc", 1010, 400, 170, 140, sw=13, d=0.95)
p.txt("KENYATAAN", 94, 632, 272, w=900, rot=0, a="slam", d=0.85, fit=1270)
p.dd("underline", 86, 884, 1300, 70, sw=15, d=1.22)
p.ph("ph_tree", 1470, 512, 340, rot=4, d=0.3)
p.lbl("HARAPAN ≠ KENYATAAN", 112, 986, 25, ls=0.12, d=0.8)
p.lbl("HAL. 06 / 40", 1846, 48, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(7, label="BAB 02 // JALANI", no="tr")
p.ph("ph_pane2", 1484, 112, 330, rot=5, d=0.2)
p.txt("TAPI AKU", 94, 104, 252, w=900, rot=-1.5, a="slam", d=-0.06, fit=1000)
p.lbl("TAK INGIN", 112, 430, 74, ls=0.08, a="type", d=0.3)
p.txt("MENYERAH", 92, 520, 330, w=900, rot=-1, a="slam", d=0.56, fit=1330)
p.dd("strike", 70, 682, 1380, 96, sw=16, d=1.02, u=0.5)
p.dd("strike", 96, 706, 1300, 80, sw=13, d=1.16, u=0.45)
p.txt("bangkit lagi", 1372, 722, 126, f="hand", w=700, col="red", rot=-4, a="script", d=1.5, upper=False)
add(p)

p = Page(8, label="BAB 02 // JALANI")
p.ph("ph_window", 1326, 74, 470, rot=4, d=0.2)
p.lbl("MASIH", 106, 94, 76, ls=0.14, a="type", d=-0.05)
p.txt("BANYAK", 96, 152, 190, w=800, rot=-1, a="slam", d=0.18, fit=620)
p.txt("INDAH", 92, 322, 402, w=900, rot=-2, a="slam", d=0.34, fit=980)
p.dd("underline", 84, 716, 980, 72, sw=15, d=1.04)
p.txt("yang menanti", 116, 768, 204, f="hand", w=700, rot=-2, a="script", d=1.06, upper=False)
p.txt("di depan", 1216, 664, 236, w=900, rot=0, a="slam", d=1.42, fit=560)
p.dd("arrowr", 792, 836, 290, 100, sw=13, d=1.55, u=0.5)
p.lbl("HAL. 08 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

# =====================================================================
# C1 — CHORUS 1 (9-16)
# =====================================================================
p = Page(9, label="CHORUS // 01", no=None)
p.ph("ph_cup", 1408, 648, 420, rot=4, d=0.25)
p.txt("PELAN-PELAN", 90, 122, 332, w=900, rot=-2, a="slam", d=-0.02, fit=1500)
p.txt("TAK APA", 168, 476, 424, w=900, rot=-1, a="slam", d=0.34, fit=1150)
p.dd("circle", 124, 444, 1210, 494, rot=-2, sw=17, d=0.8, u=0.78)
p.txt("napas dulu…", 1000, 938, 128, f="hand", w=700, col="red", rot=-3, a="script", d=1.35, upper=False)
p.lbl("HAL. 09 / 40", 1846, 46, 27, ls=0.12, d=0.12, align="r")
add(p)

p = Page(10, label="CHORUS // 01", no=None)
p.ph("ph_pane", 1556, 88, 288, rot=6, d=0.25)
p.lbl("TAK HARUS", 106, 102, 76, ls=0.09, a="type", d=-0.05)
p.txt("SELALU JADI", 94, 172, 192, w=800, rot=-1, a="rise", d=0.26, fit=1150)
p.txt("SEMPURNA", 94, 406, 352, w=900, rot=-1, a="slam", d=0.6, fit=1370)
p.dd("underline", 86, 752, 1350, 72, sw=16, d=1.12)
p.txt("sudah cukup", 1244, 806, 138, f="hand", w=700, col="red", rot=-4, a="script", d=1.42, upper=False)
p.lbl("HAL. 10 / 40", 1846, 40, 27, ls=0.12, d=0.12, align="r")
add(p)

p = Page(11, label="CHORUS // 01", no="tr")
p.ph("ph_tree", 1492, 596, 296, rot=4, d=0.22)
p.txt("NIKMATI", 94, 96, 332, w=900, rot=-2, a="slam", d=-0.06, fit=900)
p.txt("HARI,", 1010, 96, 332, w=900, rot=1.5, a="slam", d=0.3, fit=730)
p.txt("nikmati", 128, 470, 216, f="hand", w=700, col="red", rot=-4, a="script", d=0.68, upper=False)
p.txt("CERITA", 692, 586, 342, w=900, rot=-1, a="slam", d=1.04, fit=750)
p.dd("underline", 684, 912, 760, 64, sw=15, d=1.5)
p.lbl("HARI INI, BUKAN HARI LAIN", 112, 988, 25, ls=0.12, d=0.6)
add(p)

p = Page(12, label="CHORUS // 01", no=None)
p.ph("ph_sill", 1340, 88, 490, rot=4, d=0.2)
p.txt("JANGAN", 94, 96, 262, w=900, rot=-2, a="slam", d=-0.06, fit=700)
p.txt("BIARKAN", 82, 362, 190, w=800, rot=0, a="rise", d=0.26)
p.txt("SEDIH", 652, 340, 370, w=900, rot=-3, a="slam", d=0.56, fit=710)
p.dd("underline", 640, 682, 740, 68, sw=15, d=1.04)
p.txt("MENGUASAI", 96, 722, 188, w=800, rot=0, a="rise", d=0.96, fit=1100)
p.txt("JIWA", 1262, 730, 250, w=900, rot=2, a="slam", d=1.32, fit=470)
p.txt("jangan, ya…", 1382, 418, 104, f="hand", w=700, col="red", rot=-4, a="script", d=1.25, upper=False)
p.lbl("HAL. 12 / 40", 1846, 40, 27, ls=0.12, d=0.12, align="r")
add(p)

p = Page(13, label="CHORUS // 01", no=None)
p.ph("ph_window", 1440, 80, 430, rot=5, d=0.25)
p.txt("TERSENYUMLAH,", 94, 104, 252, w=900, rot=-2, a="slam", d=-0.06, fit=1300)
p.dd("smile", 140, 356, 520, 250, sw=16, d=0.82, u=0.7)
p.txt("DUNIA", 94, 556, 332, w=900, rot=-1, a="slam", d=0.55, fit=790)
p.lbl("MASIH", 1008, 560, 82, ls=0.1, a="type", d=0.92)
p.txt("INDAH", 1000, 664, 332, w=900, rot=0, a="slam", d=1.16, fit=790)
p.dd("spark", 868, 110, 140, 140, sw=12, d=1.32, u=0.5)
p.lbl("HAL. 13 / 40", 104, 1004, 27, ls=0.12, d=0.12)
add(p)

p = Page(14, label="CHORUS // 01", no="tr")
p.txt("WALAU", 104, 100, 78, f="type", w=400, ls=0.1, a="type", d=-0.05)
p.txt("LANGKAH", 94, 158, 342, w=900, rot=-2, a="slam", d=0.2, fit=1140)
p.dd("steps", 1150, 100, 420, 370, sw=15, d=0.9, u=0.75)
p.txt("TERKADANG", 104, 522, 192, w=800, rot=0, a="rise", d=0.72, fit=900)
p.txt("tak mudah", 1010, 700, 236, f="hand", w=700, col="red", rot=-4, a="script", d=1.22, upper=False)
p.ph("ph_cup", 1466, 404, 360, rot=5, d=0.3)
add(p)

p = Page(15, label="CHORUS // 01", no="br")
p.ph("ph_curtain", 1492, 88, 300, rot=5, d=0.25, fl=4)
p.txt("BUANG", 94, 118, 362, w=900, rot=-2, a="slam", d=-0.06, fit=1000)
p.dd("arrowc", 1046, 150, 270, 215, sw=15, d=0.9, u=0.6)
p.lbl("SEMUA RASA", 110, 530, 86, ls=0.07, a="type", d=0.42)
p.txt("GELISAH", 104, 640, 332, w=900, rot=-1, a="slam", d=0.8, fit=1270)
p.dd("zigzag", 88, 884, 1290, 86, sw=14, d=1.38, u=0.55)
p.txt("lepaskan", 1432, 812, 152, f="hand", w=700, col="red", rot=-4, a="script", d=1.55, upper=False)
add(p)

p = Page(16, label="CHORUS // 01", no="tr")
p.ph("ph_tree", 1548, 600, 280, rot=4, d=0.25)
p.dd("sun", 1552, 86, 200, 200, sw=13, d=1.15, u=0.7)
p.txt("KITA BERHAK", 94, 98, 232, w=900, rot=-2, a="slam", d=-0.06, fit=1000)
p.txt("HIDUP", 104, 356, 172, w=800, rot=0, a="rise", d=0.45)
p.lbl("DENGAN", 648, 428, 72, ls=0.1, a="type", d=0.62)
p.txt("BAHAGIA", 94, 514, 402, w=900, rot=-1, a="slam", d=0.78, fit=1470)
p.dd("underline", 84, 902, 1470, 72, sw=16, d=1.28)
add(p)

# =====================================================================
# V3 — KOPI & LAGU (17-20)
# =====================================================================
p = Page(17, label="BAB 03 // KOPI & LAGU", no="tr")
p.ph("ph_cup", 968, 128, 790, rot=4, d=0.16, fl=3)
p.txt("SECANGKIR", 94, 96, 252, w=900, rot=-2, a="slam", d=-0.06, fit=830)
p.txt("KOPI", 94, 302, 424, w=900, rot=-1, a="slam", d=0.3, fit=800)
p.txt("menemani pagi", 104, 762, 204, f="hand", w=700, col="red", rot=-3, a="script", d=0.82, upper=False)
p.lbl("KOPI DULU", 1488, 786, 50, ls=0.1, a="stamp", d=1.32, rot=-4, box="red", col="paper")
p.lbl("HAL. 17 / 40", 1846, 1002, 27, ls=0.12, d=0.12, align="r")
p.lbl("PAGI SELALU PUNYA CARA", 110, 990, 25, ls=0.12, d=0.65)
p.no = None
p.els = [e for e in p.els if e.get("id") != "no"]  # keep manual bottom-right HAL
add(p)

p = Page(18, label="BAB 03 // KOPI & LAGU")
p.ph("ph_sill", 1256, 86, 510, rot=4, d=0.2)
p.txt("LAGU", 94, 94, 332, w=900, rot=-2, a="slam", d=-0.06, fit=740)
p.txt("KESUKAAN", 94, 400, 302, w=900, rot=-1, a="slam", d=0.32, fit=1130)
p.lbl("MULAI", 104, 676, 74, ls=0.12, a="type", d=0.66)
p.txt("BERBUNYI", 430, 722, 244, w=900, rot=0, a="slam", d=0.86, fit=1040)
p.dd("note", 1188, 428, 170, 170, rot=8, sw=12, d=1.05, u=0.55)
p.dd("note", 1392, 520, 122, 122, rot=-8, sw=11, d=1.25, u=0.5)
p.txt("putar lagi", 1410, 696, 130, f="hand", w=700, col="red", rot=-4, a="script", d=1.42, upper=False)
p.lbl("HAL. 18 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(19, label="BAB 03 // KOPI & LAGU", no="bl")
p.ph("ph_curtain", 1604, 88, 248, rot=5, d=0.22, fl=4)
p.txt("KUBIARKAN", 94, 98, 262, w=900, rot=-2, a="slam", d=-0.06, fit=1150)
p.txt("PIKIRAN", 118, 358, 204, w=800, rot=0, a="rise", d=0.4)
p.txt("BERISTIRAHAT", 94, 552, 304, w=900, rot=-1, a="slam", d=0.8, fit=1440)
p.dd("pause", 1528, 94, 150, 190, sw=16, d=1.15, u=0.5)
p.txt("rehat sejenak", 1076, 876, 152, f="hand", w=700, col="red", rot=-3, a="script", d=1.42, upper=False)
add(p)

p = Page(20, label="BAB 03 // KOPI & LAGU")
p.ph("ph_tree", 1566, 58, 276, rot=5, d=0.2)
p.lbl("TAK SEMUA", 104, 100, 78, ls=0.07, a="type", d=-0.05)
p.txt("MASALAH", 94, 166, 302, w=900, rot=-2, a="slam", d=0.2, fit=1150)
p.txt("HARUS CEPAT", 988, 420, 152, w=800, rot=2.5, a="rise", d=0.78, fit=760)
p.txt("DIJAWAB", 94, 540, 382, w=900, rot=-1, a="slam", d=0.96, fit=1400)
p.dd("underline", 86, 884, 1410, 72, sw=16, d=1.52)
p.lbl("HAL. 20 / 40", 1846, 1002, 27, ls=0.12, d=0.12, align="r")
p.no = "br"
# remove auto top-right if any: no was None at init so add manual
add(p)

# =====================================================================
# V4 — BELUM SELESAI (21-24)
# =====================================================================
p = Page(21, label="BAB 04 // BELUM SELESAI")
p.ph("ph_window", 1358, 78, 424, rot=4, d=0.2)
p.lbl("JIKA HARI INI", 104, 100, 76, ls=0.08, a="type", d=-0.05)
p.txt("BELUM", 94, 166, 392, w=900, rot=-2, a="slam", d=0.25, fit=1140)
p.txt("BERHASIL", 136, 560, 302, w=900, rot=-1, a="slam", d=0.65, fit=1290)
p.dd("underline", 128, 852, 1310, 72, sw=15, d=1.18)
p.txt("besok lagi", 1410, 644, 128, f="hand", w=700, col="red", rot=-4, a="script", d=1.4, upper=False)
p.lbl("HAL. 21 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(22, label="BAB 04 // BELUM SELESAI")
p.ph("ph_pane", 1502, 88, 298, rot=5, d=0.2)
p.lbl("BUKAN BERARTI", 104, 100, 76, ls=0.08, a="type", d=-0.05)
p.txt("SEMUANYA", 94, 170, 302, w=900, rot=-2, a="slam", d=0.25, fit=1180)
p.txt("BERAKHIR", 94, 520, 352, w=900, rot=-1, a="slam", d=0.65, fit=1350)
p.dd("arrowc", 1392, 566, 300, 220, sw=16, d=1.22, u=0.6)
p.txt("lanjut terus", 1336, 826, 126, f="hand", w=700, col="red", rot=-4, a="script", d=1.5, upper=False)
p.lbl("HAL. 22 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(23, label="BAB 04 // BELUM SELESAI")
p.ph("ph_cup", 1418, 78, 404, rot=4, d=0.25)
p.txt("MASIH ADA", 94, 98, 262, w=900, rot=-2, a="slam", d=-0.06, fit=1000)
p.txt("waktu", 98, 342, 324, f="hand", w=700, col="red", rot=-3, a="script", d=0.42, upper=False)
p.lbl("UNTUK", 1264, 394, 74, ls=0.1, a="type", d=0.62)
p.txt("MENCOBA", 700, 590, 362, w=900, rot=-1, a="slam", d=0.86, fit=1100)
p.dd("underline", 690, 898, 1100, 68, sw=15, d=1.42)
p.lbl("HAL. 23 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(24, label="BAB 04 // BELUM SELESAI")
p.ph("ph_pane2", 1500, 88, 300, rot=5, d=0.25)
p.lbl("MASIH ADA", 104, 100, 76, ls=0.08, a="type", d=-0.05)
p.txt("HARAPAN", 94, 168, 362, w=900, rot=-2, a="slam", d=0.25, fit=1350)
p.dd("underline", 88, 528, 1360, 66, sw=15, d=0.9)
p.lbl("YANG", 108, 620, 72, ls=0.1, a="type", d=0.7)
p.txt("TERBUKA", 326, 646, 332, w=900, rot=-1, a="slam", d=1.05, fit=1060)
p.txt("pintunya masih ada", 1100, 930, 100, f="hand", w=700, col="red", rot=-3, a="script", d=1.45, upper=False)
p.lbl("HAL. 24 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

# =====================================================================
# C2 — CHORUS 2 (25-32)  louder, redder, different compositions
# =====================================================================
p = Page(25, label="CHORUS // 02", no=None)
p.ph("ph_pane", 1500, 96, 300, rot=5, d=0.2)
p.txt("PELAN", 90, 84, 332, w=900, rot=-2, a="slam", d=-0.04, fit=860)
p.txt("PELAN", 330, 360, 332, w=900, col="red", rot=1.5, a="slam", d=0.3, fit=860)
p.txt("TAK APA", 728, 646, 332, w=900, rot=-1, a="slam", d=0.66, fit=1000)
p.dd("underline", 84, 356, 770, 64, sw=15, d=0.85, u=0.5)
p.txt("tidak apa-apa…", 1246, 936, 118, f="hand", w=700, col="red", rot=-4, a="script", d=1.12, upper=False)
p.lbl("HAL. 25 / 40", 104, 1002, 27, ls=0.12, d=0.12)
add(p)

p = Page(26, label="CHORUS // 02", no="br")
p.ph("ph_cup", 1388, 88, 420, rot=4, d=0.25)
p.lbl("TAK HARUS", 104, 100, 76, ls=0.09, a="type", d=-0.05)
p.txt("SELALU JADI", 94, 170, 232, w=900, rot=-1, a="slam", d=0.2, fit=1150)
p.txt("SEMPURNA", 94, 488, 302, w=900, rot=-2, a="slam", d=0.6, fit=1180)
p.dd("underline", 86, 798, 1180, 70, sw=15, d=1.1)
p.txt("manusiawi", 1284, 570, 150, f="hand", w=700, col="red", rot=-4, a="script", d=1.32, upper=False)
add(p)

p = Page(27, label="CHORUS // 02", no="br")
p.ph("ph_window", 1456, 66, 404, rot=4, d=0.2)
p.txt("nikmati", 94, 96, 332, f="hand", w=700, col="red", rot=-3, a="script", d=-0.03, upper=False)
p.txt("HARI,", 108, 398, 382, w=900, rot=-1, a="slam", d=0.35, fit=880)
p.lbl("NIKMATI", 1104, 388, 62, ls=0.1, a="type", d=0.86)
p.txt("CERITA", 994, 552, 352, w=900, rot=0, a="slam", d=1.1, fit=850)
p.dd("underline", 984, 864, 860, 68, sw=15, d=1.5)
add(p)

p = Page(28, label="CHORUS // 02", no="bl")
p.ph("ph_curtain", 1532, 78, 262, rot=5, d=0.22, fl=4)
p.lbl("JANGAN BIARKAN", 104, 100, 76, ls=0.07, a="type", d=-0.05)
p.txt("SEDIH", 94, 168, 422, w=900, col="red", rot=-2, a="slam", d=0.25, fit=990)
p.dd("strike", 76, 322, 1010, 100, sw=16, col="ink", d=0.92, u=0.5)
p.txt("MENGUASAI", 94, 560, 252, w=900, rot=-1, a="slam", d=0.76, fit=1070)
p.txt("JIWA", 1182, 700, 304, w=900, rot=2, a="slam", d=1.16, fit=560)
add(p)

p = Page(29, label="CHORUS // 02", no="br")
p.ph("ph_sill", 1300, 108, 484, rot=4, d=0.2)
p.txt("TERSENYUMLAH,", 94, 98, 272, w=900, rot=-2, a="slam", d=-0.06, fit=1176)
p.dd("smile", 1300, 424, 420, 224, sw=16, d=1.02, u=0.7)
p.txt("DUNIA", 94, 456, 362, w=900, rot=-1, a="slam", d=0.5, fit=790)
p.txt("masih indah", 900, 724, 204, f="hand", w=700, col="red", rot=-3, a="script", d=1.02, upper=False)
p.dd("spark", 1092, 104, 132, 132, sw=12, d=1.32, u=0.5)
add(p)

p = Page(30, label="CHORUS // 02", no="br")
p.ph("ph_cup", 1480, 596, 350, rot=5, d=0.3)
p.txt("WALAU", 94, 94, 202, w=800, rot=-2, a="slam", d=-0.06)
p.txt("LANGKAH", 94, 268, 382, w=900, rot=-1, a="slam", d=0.25, fit=1130)
p.dd("steps", 1246, 88, 364, 300, sw=15, d=0.9, u=0.75)
p.lbl("TERKADANG", 104, 606, 82, ls=0.07, a="type", d=0.86)
p.txt("TAK MUDAH", 102, 698, 302, w=900, rot=0, a="slam", d=1.14, fit=1200)
add(p)

p = Page(31, label="CHORUS // 02", no="tr")
p.ph("ph_tree", 1500, 88, 300, rot=5, d=0.22)
p.lbl("BUANG", 104, 100, 84, ls=0.12, a="type", d=-0.05)
p.txt("SEMUA RASA", 94, 160, 302, w=900, rot=-2, a="slam", d=0.2, fit=1230)
p.txt("GELISAH", 94, 472, 392, w=900, rot=-2, a="slam", d=0.68, fit=1300)
p.dd("zigzag", 78, 694, 1350, 140, sw=16, d=1.18, u=0.6)
p.txt("buang jauh-jauh", 1176, 884, 118, f="hand", w=700, col="red", rot=-4, a="script", d=1.55, upper=False)
add(p)

p = Page(32, label="CHORUS // 02", no="bl")
p.ph("ph_pane", 1546, 70, 258, rot=5, d=0.22)
p.lbl("KITA BERHAK", 104, 100, 78, ls=0.09, a="type", d=-0.05)
p.txt("HIDUP", 94, 170, 332, w=900, rot=-2, a="slam", d=0.25, fit=840)
p.txt("DENGAN", 100, 522, 202, w=800, rot=0, a="rise", d=0.7)
p.txt("bahagia", 676, 516, 382, f="hand", w=700, col="red", rot=-3, a="script", d=0.96, upper=False)
p.dd("spark", 108, 866, 130, 130, sw=12, d=1.4, u=0.5)
add(p)

# =====================================================================
# BRIDGE (33-36) — dark sheets
# =====================================================================
p = Page(33, mood="dark", label=None, no=None, ring=False)
p.ph("ph_pane2", 1560, 92, 260, rot=5, d=0.25)
p.lbl("BRIDGE // JEDA", 104, 46, 27, col="paper", ls=0.14, d=0.08)
p.lbl("HAL. 33 / 40", 1846, 46, 27, col="paper", ls=0.12, d=0.14, align="r")
p.lbl("AKU TAK PERLU", 104, 100, 72, col="paper", ls=0.07, a="type", d=-0.05)
p.txt("MENJADI", 94, 176, 302, w=900, col="paper", rot=-2, a="slam", d=0.2, fit=1080)
p.txt("SIAPA-SIAPA", 94, 482, 332, w=900, col="paper", rot=-1, a="slam", d=0.66, fit=1350)
p.dd("strike", 80, 650, 1340, 92, sw=17, col="red", d=1.26, u=0.55)
p.txt("cukup diriku", 1250, 838, 142, f="hand", w=700, col="red", rot=-4, a="script", d=1.52, upper=False)
add(p)

p = Page(34, mood="dark", no=None, ring=False)
p.lbl("BRIDGE // JEDA", 104, 46, 27, col="paper", ls=0.14, d=0.08)
p.lbl("HAL. 34 / 40", 1846, 46, 27, col="paper", ls=0.12, d=0.14, align="r")
p.ph("ph_window", 1368, 88, 452, rot=4, d=0.2)
p.txt("CUKUP JADI", 94, 98, 282, w=900, col="paper", rot=-2, a="slam", d=-0.06, fit=1150)
p.txt("DIRIKU", 98, 382, 334, f="hand", w=700, col="red", rot=-3, a="script", d=0.36, upper=False)
p.txt("APA ADANYA", 94, 622, 332, w=900, col="paper", rot=-1, a="slam", d=0.8, fit=1500)
p.dd("underline", 86, 918, 1510, 68, sw=16, col="red", d=1.36)
add(p)

p = Page(35, mood="dark", no=None, ring=False)
p.lbl("BRIDGE // JEDA", 104, 46, 27, col="paper", ls=0.14, d=0.08)
p.lbl("HAL. 35 / 40", 1846, 46, 27, col="paper", ls=0.12, d=0.14, align="r")
p.ph("ph_cup", 1500, 88, 340, rot=5, d=0.25)
p.lbl("SELAMA", 104, 100, 78, col="paper", ls=0.1, a="type", d=-0.05)
p.txt("HATI", 94, 170, 332, w=900, col="paper", rot=-2, a="slam", d=0.2, fit=680)
p.txt("MASIH PUNYA", 726, 232, 164, w=800, col="paper", rot=0, a="rise", d=0.56, fit=700)
p.txt("HARAPAN", 94, 486, 402, w=900, col="paper", rot=-1, a="slam", d=0.86, fit=1480)
p.dd("circle", 66, 452, 1550, 462, rot=-2, sw=17, col="red", d=1.38, u=0.8)
add(p)

p = Page(36, mood="dark", no=None, ring=False)
p.lbl("BRIDGE // JEDA", 104, 46, 27, col="paper", ls=0.14, d=0.08)
p.lbl("HAL. 36 / 40", 1846, 46, 27, col="paper", ls=0.12, d=0.14, align="r")
p.ph("ph_pane", 1540, 78, 270, rot=5, d=0.2)
p.lbl("AKU AKAN", 104, 100, 78, col="paper", ls=0.1, a="type", d=-0.05)
p.txt("TERUS", 94, 176, 302, w=900, col="paper", rot=-2, a="slam", d=0.2, fit=760)
p.txt("BERJALAN", 94, 452, 402, w=900, col="paper", rot=-1, a="slam", d=0.6, fit=1340)
p.dd("steps", 900, 812, 880, 206, sw=15, col="red", d=1.26, u=0.8)
p.txt("pelan-pelan", 108, 824, 172, f="hand", w=700, col="red", rot=-3, a="script", d=1.1, upper=False)
add(p)

# =====================================================================
# C3 — CHORUS 3 / PENUTUP (37-40)
# =====================================================================
p = Page(37, label="CHORUS // 03", no=None)
p.ph("ph_cup", 1466, 108, 370, rot=5, d=0.2)
p.txt("PELAN-PELAN", 94, 142, 382, w=900, rot=-2, a="slam", d=-0.04, fit=1332)
p.txt("TAK APA", 186, 512, 462, w=900, rot=-1, a="slam", d=0.34, fit=1120)
p.dd("circle", 142, 482, 1210, 536, rot=-2, sw=18, d=0.84, u=0.8)
p.txt("akhirnya…", 1348, 790, 144, f="hand", w=700, col="red", rot=-4, a="script", d=1.34, upper=False)
p.lbl("HAL. 37 / 40", 104, 1002, 27, ls=0.12, d=0.12)
add(p)

p = Page(38, label="CHORUS // 03", no=None)
p.ph("ph_pane", 1520, 78, 280, rot=5, d=0.2)
p.lbl("HIDUP BUKAN", 104, 100, 78, ls=0.08, a="type", d=-0.05)
p.txt("TENTANG", 108, 172, 192, w=800, rot=-1, a="rise", d=0.34)
p.txt("SIAPA", 94, 350, 332, w=900, rot=-2, a="slam", d=0.6, fit=800)
p.txt("TERCEPAT", 94, 640, 382, w=900, rot=-1, a="slam", d=1.0, fit=1300)
p.dd("underline", 86, 934, 1300, 56, sw=15, d=1.56, u=0.5)
p.txt("bukan lomba", 1416, 820, 96, f="hand", w=700, col="red", rot=-4, a="script", d=1.62, upper=False)
p.lbl("HAL. 38 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(39, label="CHORUS // 03", no=None)
p.ph("ph_tree", 1522, 78, 300, rot=5, d=0.2)
p.lbl("SELAMA", 104, 100, 82, ls=0.1, a="type", d=-0.05)
p.txt("MASIH BISA", 98, 162, 232, w=800, rot=-1, a="rise", d=0.34, fit=1150)
p.txt("TERTAWA", 94, 418, 422, w=900, rot=-2, a="slam", d=0.7, fit=1360)
p.dd("smile", 380, 782, 520, 214, sw=17, d=1.26, u=0.7)
p.txt("ha ha ha", 1096, 826, 138, f="hand", w=700, col="red", rot=-4, a="script", d=1.52, upper=False)
p.lbl("HAL. 39 / 40", 1846, 36, 27, ls=0.12, d=0.12, align="r")
p.no = None
add(p)

p = Page(40, label="CHORUS // 03 — PENUTUP", no=None, ring=False)
p.ph("ph_cover", 1404, 88, 420, rot=4, d=0.25, tape="both", fl=3)
p.lbl("AKU TAHU", 104, 100, 80, ls=0.1, a="type", d=-0.05)
p.txt("SEMUANYA", 92, 168, 292, w=900, rot=-2, a="slam", d=0.25, fit=1220)
p.lbl("AKAN", 1344, 396, 78, ls=0.1, a="type", d=0.72)
p.txt("BAIK-BAIK", 92, 478, 402, w=900, rot=-1, a="slam", d=0.86, fit=1640)
p.txt("SAJA", 1304, 804, 294, w=900, col="red", rot=0, a="slam", d=1.36, fit=540)
p.dd("circle", 1272, 776, 628, 314, rot=-3, sw=16, d=1.82, u=0.75)
p.txt("pelan-pelan, ya…", 104, 884, 152, f="hand", w=700, col="red", rot=-3, a="script", d=6.7, upper=False)
p.dd("spark", 870, 924, 110, 110, sw=12, d=7.0, u=0.5)
p.lbl("HAL. 40 / 40", 1846, 40, 27, ls=0.12, d=0.12, align="r")
add(p)

# =====================================================================
# PAGE 41 — OUTRO / CREDITS
# =====================================================================
p = Page(41, "light", rot=0.4, ring=True, label=None, no=None)
p.ph("ph_cover", 118, 168, 640, rot=-3, d=0.06, tape="both", fl=3)
p.ph("ph_cup", 1548, 636, 300, rot=6, d=0.7, tape="tl", fl=2.5)
p.txt("PELAN-PELAN", 884, 176, 222, w=900, rot=-2, a="slam", d=0.16, fit=880)
p.txt("TAK APA", 892, 368, 302, w=900, rot=-1, a="slam", d=0.42, fit=820)
p.dd("circle", 862, 346, 900, 352, rot=-2, sw=15, d=0.86, u=0.75)
p.lbl("elevatedsecond68", 896, 732, 52, ls=0.14, a="type", d=0.95)
p.lbl("Musik dibuat dengan Google AI", 896, 826, 30, ls=0.06, a="type", d=1.25)
p.lbl("Lirik & video oleh elevatedsecond68", 896, 872, 30, ls=0.06, a="type", d=1.5)
p.lbl("Lirik tersedia sebagai subtitle (CC) berbahasa Indonesia", 896, 918, 30, ls=0.05, a="type", d=1.75)
p.lbl("2026", 896, 976, 30, ls=0.2, a="type", d=1.95)
p.lbl("TERIMA KASIH SUDAH MENDENGARKAN", 120, 640, 32, ls=0.1, a="stamp", d=0.5, rot=-1.5, box="red", col="paper")
p.txt("sampai jumpa.", 120, 726, 152, f="hand", w=700, col="red", rot=-3, a="script", d=1.15, upper=False)
p.lbl("HAL. 41 / 41 — SELESAI", 1846, 1008, 25, ls=0.12, d=0.14, align="r")
p.setcam(z0=1.03, z1=1.0)
add(p)

# =====================================================================
# assemble
# =====================================================================
THEME_OF = {}
for n in range(42):
    if n == 0 or n == 41 or n == 40: th = "cream"
    elif 1 <= n <= 4: th = "sunrise"
    elif 5 <= n <= 8: th = "sage"
    elif 9 <= n <= 16: th = "sun"
    elif 17 <= n <= 20: th = "rose"
    elif 21 <= n <= 24: th = "sky"
    elif 25 <= n <= 32: th = "tomato"
    elif 33 <= n <= 36: th = "ink"
    elif 37 <= n <= 39: th = "sun"
    else: th = "cream"
    THEME_OF[n] = th
for pg in PAGES:
    pg.theme = THEME_OF[pg.n]
    if pg.n == 9:
        pg.cam = {"z0": 1.06, "z1": 1.0}
    elif pg.n == 25:
        pg.cam = {"z0": 1.06, "z1": 1.0}
    elif pg.n == 33:
        pg.cam = {"z0": 1.07, "z1": 1.0, "r0": -1.0, "r1": 0}
    elif pg.n == 37:
        pg.cam = {"z0": 1.07, "z1": 1.0}

DATA = {"duration": TIMING["duration"], "lines": LINES,
        "pages": [pg.data() for pg in PAGES]}
out = ROOT / "assets/data.js"
out.write_text("window.LIRIK=" + json.dumps(DATA, ensure_ascii=False) + ";\n")
print("pages", len(PAGES), "->", out, out.stat().st_size, "bytes")
for w in WARN:
    print("WARN", w)

# ---------------- SRT ----------------
def ts(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"

srt = []
for k, ln in enumerate(LINES):
    st = ln["t0"]
    en = ln["t_end"]
    if k + 1 < len(LINES) and en > LINES[k + 1]["t0"] - 0.05:
        en = LINES[k + 1]["t0"] - 0.06
    srt.append(f"{k + 1}\n{ts(st)} --> {ts(en)}\n{ln['text']}\n")
(ROOT / "out/lyrics.srt").write_text("\n".join(srt), encoding="utf-8")
print("srt cues", len(srt))
