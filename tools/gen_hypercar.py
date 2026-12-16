#!/usr/bin/env python3
"""
Hypercar generator.  Builds HypercarModel.java + a hi-res texture + a textured preview from ONE spec.

The body is a lofted wedge: the car is cut into thin slices along its length; every slice gets its height
from a side-profile curve and its width from a plan-view curve.  The side/top "art" is painted once as a big
picture and each slice samples its own piece of it, so windows, doors, vents and creases line up perfectly.

Run from the project root:   python3 tools/gen_hypercar.py       (needs pillow + numpy)

Units: DESIGN units are 10 per metre, everything is multiplied by K=1.6 -> 16 units per block (real size
next to the player).  Front of the car = -Z.  Heights are above the ground.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# ------------------------------------------------------------------ settings
CANOPY = False       # True = closed glass canopy.  False = open cockpit (driver visible)
S = 4                # texture pixels per model unit (declared atlas 512 -> file 2048)
TW = TH = 512
K = 2.2
ART = 8              # art-canvas pixels per model unit
SS = 2               # supersampling for art canvases

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_OUT = os.path.join(ROOT, "src/main/resources/assets/carmod/textures/entity/car/hypercar.png")
JAVA_OUT = os.path.join(ROOT, "src/client/java/com/example/carmod/client/HypercarModel.java")
DOCS = os.path.join(ROOT, "docs")
os.makedirs(DOCS, exist_ok=True)

GRAPH = (66, 70, 78)
ORANGE = (238, 120, 22)
RED = (255, 32, 26)

# ------------------------------------------------------------------ design curves (design units)
Z0, Z1, T = -24.0, 24.0, 0.5
TOP = [(-24, 3.2), (-21, 4.4), (-15, 6.0), (-8, 6.6), (-6, 6.8), (0.5, 10.4), (9, 10.9),
       (14, 9.8), (19, 8.5), (24, 7.0)]
HW = [(-24, 9.6), (-19, 10.4), (-11, 10.6), (16, 10.6), (22, 9.8), (24, 9.0)]
BELT, BASE, CORE = 6.8, 1.2, 6.4
T1W, T2W, ROOFW = 9.2, 7.8, 5.8
WZ = [-15.0, 12.0]       # wheel centres (z)
WR_ = 3.6                # wheel radius
RA = 4.0                 # wheel-arch radius
FENDER_THICK, FLARE_X = 0.95, 11.6
HMAX = 12.0


def interp(pts, z):
    if z <= pts[0][0]:
        return pts[0][1]
    for (za, ha), (zb, hb) in zip(pts, pts[1:]):
        if z <= zb:
            return ha + (hb - ha) * (z - za) / (zb - za)
    return pts[-1][1]


def top_h(z):
    h = interp(TOP, z)
    if not CANOPY and 1.0 < z < 9.5:
        return min(h, BELT)
    return h


# ------------------------------------------------------------------ build slices -> merged boxes
def slice_boxes(z0, z1):
    zc = (z0 + z1) / 2
    top = top_h(zc)
    hw = interp(HW, zc)
    zone = None
    for zw in WZ:
        if abs(zc - zw) < RA:
            zone = zw
    tiers = top > BELT + 0.3
    body_top = min(top, BELT) if tiers else top
    out = [dict(kind="core", x0=-CORE, x1=CORE, b=BASE, t=body_top)]
    if zone is not None:
        b = WR_ + math.sqrt(RA ** 2 - (zc - zone) ** 2)
        xo = FLARE_X
        t = max(body_top, b + FENDER_THICK)
    else:
        b, xo, t = BASE, hw, body_top
    # flanks roll over in three steps (square shoulders are the biggest "blocky" giveaway)
    hgt = t - b
    c1 = min(0.9, 0.34 * hgt)
    c2 = min(0.45, 0.17 * hgt)
    for sgn, nm in ((1, "R"), (-1, "L")):
        def span(x):
            return (CORE, x) if sgn > 0 else (-x, -CORE)
        if hgt > 1.0:
            x0_, x1_ = span(xo)
            out.append(dict(kind="side" + nm, x0=x0_, x1=x1_, b=b, t=t - c1))
            x0_, x1_ = span(xo - 0.35)
            out.append(dict(kind="ch" + nm, x0=x0_, x1=x1_, b=t - c1, t=t - c2))
            x0_, x1_ = span(xo - 0.85)
            out.append(dict(kind="cu" + nm, x0=x0_, x1=x1_, b=t - c2, t=t))
        else:
            x0_, x1_ = span(xo)
            out.append(dict(kind="side" + nm, x0=x0_, x1=x1_, b=b, t=t))
    if tiers:
        # greenhouse with tumblehome: many thin tiers that narrow along an ellipse toward the roof
        hh = top - BELT
        n = max(1, int(math.ceil(hh / 0.6)))
        for i in range(n):
            sfrac = (i + 0.5) / n
            w = ROOFW + (T1W - ROOFW) * math.sqrt(max(0.0, 1 - sfrac ** 2))
            kind = "roof" if i == n - 1 else f"tier{i + 1}"
            out.append(dict(kind=kind, x0=-w, x1=w, b=BELT + hh * i / n, t=BELT + hh * (i + 1) / n))
    for o in out:
        o["z0"], o["z1"] = z0, z1
    return out


def r6(v):
    return round(v, 6)


latest = {}
boxes = []
n_sl = int(round((Z1 - Z0) / T))
for i in range(n_sl):
    z0 = Z0 + i * T
    z1 = z0 + T
    for bx in slice_boxes(z0, z1):
        key = (bx["kind"], r6(bx["x0"]), r6(bx["x1"]), r6(bx["b"]), r6(bx["t"]))
        prev = latest.get(key)
        if prev is not None and abs(prev["z1"] - z0) < 1e-6:
            prev["z1"] = z1
        else:
            latest[key] = bx
            boxes.append(bx)

parts = []
cnt = {}
for bx in boxes:
    cnt[bx["kind"]] = cnt.get(bx["kind"], 0) + 1
    name = f'{bx["kind"]}_{cnt[bx["kind"]]}'
    w, h, d = (bx["x1"] - bx["x0"]) * K, (bx["t"] - bx["b"]) * K, (bx["z1"] - bx["z0"]) * K
    parts.append(dict(name=name, c=((bx["x0"] + bx["x1"]) / 2 * K, (bx["b"] + bx["t"]) / 2 * K, (bx["z0"] + bx["z1"]) / 2 * K),
                      size=(w, h, d), box=bx))
for s_, n in ((-1, "l"), (1, "r")):
    parts.append(dict(name=f"mirror_{n}", c=(s_ * 9.9 * K, 7.4 * K, -0.5 * K), size=(1.5 * K, 0.9 * K, 2.2 * K),
                      box=dict(kind="mirror", z0=-1.6, z1=0.6, b=6.95, t=7.85, x0=0, x1=0)))

def add_part(name, kind, x0, x1, b, t, z0, z1):
    parts.append(dict(name=name, c=((x0 + x1) / 2 * K, (b + t) / 2 * K, (z0 + z1) / 2 * K),
                      size=((x1 - x0) * K, (t - b) * K, (z1 - z0) * K),
                      box=dict(kind=kind, x0=x0, x1=x1, b=b, t=t, z0=z0, z1=z1)))


add_part("splitter", "aero", -10.3, 10.3, 0.55, 1.2, -25.3, -22.4)   # front lip
add_part("diffuser", "aero", -8.8, 8.8, 0.5, 1.7, 22.2, 24.7)        # rear diffuser

# wheels ---------------------------------------------------------------------------------------
NPLATE = 24
WHEEL_R = WR_ * K
WHEEL_W = 3.4 * K
WHEELS = [("wheel_fl", -9.6 * K, WZ[0] * K), ("wheel_fr", 9.6 * K, WZ[0] * K),
          ("wheel_rl", -9.6 * K, WZ[1] * K), ("wheel_rr", 9.6 * K, WZ[1] * K)]
APOTHEM = WHEEL_R * math.cos(math.pi / NPLATE)
PLATE_L = 2 * WHEEL_R * math.sin(math.pi / NPLATE)
PLATE_T = 1.4
PLATE = (WHEEL_W, PLATE_T, PLATE_L)
DISC = (WHEEL_W, 2 * APOTHEM - 0.2, 2 * APOTHEM - 0.2)
RIM = (WHEEL_W + 0.5, 8.4, 8.4)
PLATE_ROTS = [i * 2 * math.pi / NPLATE for i in range(NPLATE)]

# ------------------------------------------------------------------ atlas packing
rects = {}
for p in parts:
    rects[p["name"]] = dict(w=p["size"][0], h=p["size"][1], d=p["size"][2])
rects["plate"] = dict(w=PLATE[0], h=PLATE[1], d=PLATE[2])
rects["disc"] = dict(w=DISC[0], h=DISC[1], d=DISC[2])
rects["rim"] = dict(w=RIM[0], h=RIM[1], d=RIM[2])

px_ = py_ = shelf_h = 0
for key, r in sorted(rects.items(), key=lambda kv: -math.ceil(kv[1]["d"] + kv[1]["h"])):
    rw = math.ceil(2 * (r["d"] + r["w"])) + 1
    rh = math.ceil(r["d"] + r["h"]) + 1
    if px_ + rw > TW:
        px_, py_ = 0, py_ + shelf_h
        shelf_h = 0
    r["u"], r["v"] = px_, py_
    px_ += rw
    shelf_h = max(shelf_h, rh)
assert py_ + shelf_h <= TH, f"atlas overflow: needs {py_ + shelf_h} rows of {TH}"


def face_rects(r):
    u, v, w, h, d = r["u"], r["v"], r["w"], r["h"], r["d"]
    return {"top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d), "wR": (u, v + d, d, h),
            "north": (u + d, v + d, w, h), "wL": (u + d + w, v + d, d, h), "south": (u + 2 * d + w, v + d, w, h)}


# ------------------------------------------------------------------ painting helpers
def gradient(w, h, top, bot):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a = np.zeros((h, w, 4), np.float32)
    a[..., :3] = np.array(top, np.float32) * (1 - t) + np.array(bot, np.float32) * t
    a[..., 3] = 255
    return a


def to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def glass_layer(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = xx / max(w, 1) + yy / max(h, 1)
    sheen = np.exp(-(((d - 0.70) / 0.07) ** 2)) * 75 + np.exp(-(((d - 1.15) / 0.04) ** 2)) * 38
    a = np.zeros((h, w, 4), np.float32)
    for i, c in enumerate((16, 26, 40)):
        a[..., i] = c + sheen * (0.85 + 0.1 * i) + 10 * (1 - yy / max(h, 1))
    a[..., 3] = 255
    return to_img(a)


def mask_poly(size, pts):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


# ---- side art (front at LEFT) -------------------------------------------------------------------
SW = int(round((Z1 - Z0) * K * ART)) * SS
SH = int(round(HMAX * K * ART)) * SS


def sa(z):
    return (z - Z0) * K * ART * SS


def sh(h):
    return (HMAX - h) * K * ART * SS


def build_side_art():
    base = gradient(SW, SH, tuple(v + 24 for v in GRAPH), tuple(v - 30 for v in GRAPH))
    yy = np.arange(SH, dtype=np.float32)[:, None]
    hh = HMAX - yy / (K * ART * SS)
    band = np.exp(-(((hh - 5.7) / 0.55) ** 2)) * 20
    base[..., :3] += band[..., None]
    rng = np.random.default_rng(7)
    base[..., :3] += rng.normal(0, 1.6, (SH, SW, 1))
    im = to_img(base)
    d = ImageDraw.Draw(im)
    lw = max(2, int(0.22 * K * ART * SS))
    for zw in WZ:  # wheel arches
        r = (RA + 0.1) * K * ART * SS
        cx, cy = sa(zw), sh(WR_)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(10, 10, 12, 255), outline=(26, 26, 30, 255), width=lw)
    for zz in (-3.0, 9.0):  # door shut-lines + handle
        d.line([(sa(zz), sh(BELT)), (sa(zz), sh(2.1))], fill=(14, 14, 16, 255), width=lw)
    d.line([(sa(-3.0), sh(2.1)), (sa(4.8), sh(2.1))], fill=(14, 14, 16, 255), width=lw)
    d.line([(sa(5.6), sh(5.3)), (sa(7.2), sh(5.3))], fill=(150, 154, 162, 255), width=lw)
    x0, x1, h0, h1 = -10.2, -5.6, 2.6, 4.9  # front side intake
    d.polygon([(sa(x0), sh(h0)), (sa(x1), sh(h0 + 0.5)), (sa(x1), sh(h1 - 0.1)), (sa(x0), sh(h1))],
              fill=(10, 10, 12, 255), outline=(*ORANGE, 255))
    for k in range(0, 10):
        zz = x0 + k * 0.5
        d.line([(sa(zz), sh(h0 + 0.1)), (sa(zz + 0.7), sh(h1 - 0.2))], fill=(54, 54, 60, 255), width=max(1, lw // 2))
    d.rectangle([sa(-10.5), sh(1.9), sa(9.0), sh(1.5)], fill=(*ORANGE, 255))  # rocker blade
    d.line([(sa(-20), sh(6.0)), (sa(-12.5), sh(7.2))], fill=(*ORANGE, 255), width=lw)
    zs = np.linspace(-4.4, 12.4, 40)  # side window
    upper = [(sa(z), sh(interp(TOP, z) - 0.95)) for z in zs]
    lower = [(sa(14.6), sh(BELT + 0.35)), (sa(-4.4), sh(BELT + 0.35))]
    poly = upper + lower
    im.paste(glass_layer(SW, SH), (0, 0), mask_poly((SW, SH), poly))
    d = ImageDraw.Draw(im)
    d.line(poly + [poly[0]], fill=(12, 12, 14, 255), width=lw)
    d.line([(sa(4.6), sh(BELT + 0.35)), (sa(4.6), sh(interp(TOP, 4.6) - 0.95))], fill=(14, 14, 16, 255), width=lw)
    for k in range(5):  # engine-bay louvers on the quarter
        zz = 15.2 + k * 1.1
        d.line([(sa(zz), sh(BELT + 0.5)), (sa(zz + 0.5), sh(BELT + 1.8))], fill=(10, 10, 12, 255), width=lw)
    d.rectangle([sa(22.6), sh(6.1), sa(24.0), sh(5.2)], fill=(*RED, 255))  # tail lamp wrap
    d.polygon([(sa(-24), sh(4.2)), (sa(-22), sh(4.7)), (sa(-22), sh(3.7)), (sa(-24), sh(3.6))], fill=(*RED, 255))
    return im.resize((SW // SS, SH // SS), Image.LANCZOS)


# ---- top art (front at TOP, x left->right = -X..+X) --------------------------------------------
XM = 12.0
TWID = int(round(2 * XM * K * ART))
THGT = int(round((Z1 - Z0) * K * ART))


def ta_x(x_):
    return (x_ + XM) * K * ART * SS


def ta_z(z):
    return (z - Z0) * K * ART * SS


def build_top_art():
    w, h = TWID * SS, THGT * SS
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xd = xx / (K * ART * SS) - XM
    k = 22 * np.exp(-((xd / 5.5) ** 2)) + 6
    a = np.zeros((h, w, 4), np.float32)
    for i in range(3):
        a[..., i] = GRAPH[i] + k
    a[..., :3] += np.random.default_rng(3).normal(0, 1.5, (h, w, 1))
    a[..., 3] = 255
    im = to_img(a)
    d = ImageDraw.Draw(im)
    lw = max(2, int(0.18 * K * ART * SS))
    dark = (22, 24, 28, 255)
    d.line([(ta_x(0), ta_z(-24)), (ta_x(0), ta_z(-7))], fill=dark, width=lw)
    for s_ in (-1, 1):
        d.line([(ta_x(s_ * 1.6), ta_z(-24)), (ta_x(s_ * 3.4), ta_z(-8))], fill=dark, width=lw)
        d.line([(ta_x(s_ * 6.2), ta_z(-22)), (ta_x(s_ * 7.0), ta_z(-8))], fill=dark, width=lw)
        pts = [(ta_x(s_ * 2.4), ta_z(-14.6)), (ta_x(s_ * 4.4), ta_z(-14.0)), (ta_x(s_ * 4.8), ta_z(-9.2)), (ta_x(s_ * 2.6), ta_z(-9.8))]
        d.polygon(pts, fill=(10, 10, 12, 255), outline=(*ORANGE, 255))
        for j in range(4):
            zz = -14.0 + j * 1.3
            d.line([(ta_x(s_ * 2.6), ta_z(zz)), (ta_x(s_ * 4.6), ta_z(zz + 0.4))], fill=(50, 50, 56, 255), width=max(1, lw // 2))
        d.line([(ta_x(s_ * 9.7), ta_z(-19)), (ta_x(s_ * 9.7), ta_z(21))], fill=(*ORANGE, 255), width=max(1, lw // 2))
    m = Image.new("L", (w, h), 0)  # windshield glass
    ImageDraw.Draw(m).rectangle([ta_x(-9.6), ta_z(-6.0), ta_x(9.6), ta_z(0.9)], fill=255)
    im.paste(glass_layer(w, h), (0, 0), m)
    d = ImageDraw.Draw(im)
    period = max(4, int(0.3 * K * ART * SS))  # roof carbon weave
    arr = np.array(im)
    ys0, ys1 = int(ta_z(0.9)), int(ta_z(9.5))
    xs0, xs1 = int(ta_x(-6.6)), int(ta_x(6.6))
    gy, gx = np.mgrid[ys0:ys1, xs0:xs1]
    c = np.where(((gx // period + gy // period) % 2) == 1, 8, 0)
    arr[ys0:ys1, xs0:xs1, 0] = 28 + c
    arr[ys0:ys1, xs0:xs1, 1] = 30 + c
    arr[ys0:ys1, xs0:xs1, 2] = 34 + c
    im = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(im)
    # rear engine cover: smooth carbon with a centre spine and two big vents (no stripes -> no "slab" look)
    d.rectangle([ta_x(-8.2), ta_z(9.5), ta_x(8.2), ta_z(24)], fill=(34, 36, 40, 255))
    d.line([(ta_x(0), ta_z(9.5)), (ta_x(0), ta_z(24))], fill=(14, 15, 18, 255), width=max(2, int(0.2 * K * ART * SS)))
    for s_ in (-1, 1):
        pts = [(ta_x(s_ * 2.0), ta_z(12.5)), (ta_x(s_ * 6.2), ta_z(12.0)), (ta_x(s_ * 6.4), ta_z(19.5)), (ta_x(s_ * 2.2), ta_z(20.2))]
        d.polygon(pts, fill=(8, 8, 10, 255), outline=(*ORANGE, 255))
    return im.resize((TWID, THGT), Image.LANCZOS)


SIDE_ART = build_side_art()
TOP_ART = build_top_art()
SIDE_ART.save(os.path.join(DOCS, "hypercar_side_art.png"))
TOP_ART.save(os.path.join(DOCS, "hypercar_top_art.png"))


def pxs(v):
    return max(1, int(round(v * S)))


def crop_side(z0, z1, b, t, w, h):
    x0, x1 = (z0 - Z0) * K * ART, (z1 - Z0) * K * ART
    y0, y1 = (HMAX - t) * K * ART, (HMAX - b) * K * ART
    ix0, iy0 = int(round(x0)), int(round(y0))
    c = SIDE_ART.crop((ix0, iy0, max(int(round(x1)), ix0 + 1), max(int(round(y1)), iy0 + 1)))
    return c.resize((w, h), Image.LANCZOS)


def crop_top(xa, xb, z0, z1, w, h):
    x0, x1 = (xa + XM) * K * ART, (xb + XM) * K * ART
    y0, y1 = (z0 - Z0) * K * ART, (z1 - Z0) * K * ART
    ix0, iy0 = int(round(x0)), int(round(y0))
    c = TOP_ART.crop((ix0, iy0, max(int(round(x1)), ix0 + 1), max(int(round(y1)), iy0 + 1)))
    return c.resize((w, h), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM)  # rect has front at the bottom


def riser_face(bx, w, h):
    im = crop_top(bx["x0"], bx["x1"], bx["z0"], bx["z1"], w, h)
    a = np.array(im, np.float32)
    a[..., :3] *= 1.25
    return to_img(a)


def body_face(w, h):
    return to_img(gradient(w, h, tuple(v + 14 for v in GRAPH), tuple(v - 22 for v in GRAPH)))


def aero_face(face, w, h):
    """Carbon splitter / diffuser: woven carbon with an orange edge on the leading side."""
    im = to_img(gradient(w, h, (24, 25, 29), (14, 14, 17)))
    arr = np.array(im)
    gy, gx = np.mgrid[0:h, 0:w]
    per = max(2, S // 2)
    c = np.where(((gx // per + gy // per) % 2) == 1, 9, 0)
    arr[..., 0] += c.astype(np.uint8)
    arr[..., 1] += c.astype(np.uint8)
    arr[..., 2] += c.astype(np.uint8)
    im = Image.fromarray(arr, "RGBA")
    if face in ("north", "south"):
        d = ImageDraw.Draw(im)
        for i in range(0, w, max(3, S * 2)):
            d.line([(i, 0), (i, h)], fill=(52, 54, 60, 255), width=1)
        d.rectangle([0, 0, w, max(1, S // 2)], fill=(*ORANGE, 255))
    return im


def nose_face(kind, w, h):
    if kind == "plain":
        return to_img(gradient(w, h, (30, 32, 37), (14, 14, 17)))
    if kind == "core":
        im = to_img(gradient(w, h, (12, 12, 14), (6, 6, 8)))
        d = ImageDraw.Draw(im)
        step = max(3, S * 2)
        for i in range(0, w + h, step):
            d.line([(i, 0), (i - h, h)], fill=(52, 52, 58, 255), width=1)
        d.rectangle([1, 1, w - 2, h - 2], outline=(*ORANGE, 255), width=max(1, S // 2))
        return im
    im = to_img(gradient(w, h, (10, 10, 12), (6, 6, 8)))
    lw = max(2, h // 6)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    my = h // 2
    gd.line([(int(w * .50), int(h * .92)), (int(w * .50), int(h * .50))], fill=(*RED, 255), width=lw)
    gd.line([(int(w * .50), int(h * .50)), (int(w * .14), int(h * .12))], fill=(*RED, 255), width=lw)
    gd.line([(int(w * .50), int(h * .50)), (int(w * .86), int(h * .12))], fill=(*RED, 255), width=lw)
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(lw)))
    im.alpha_composite(glow)
    return im


def tail_face(kind, w, h):
    if kind == "plain":
        return to_img(gradient(w, h, (30, 32, 37), (14, 14, 17)))
    if kind == "core":
        im = to_img(gradient(w, h, (14, 14, 16), (8, 8, 10)))
        d = ImageDraw.Draw(im)
        for i in range(0, w, max(3, S * 2)):
            d.line([(i, 0), (i, h)], fill=(64, 66, 72, 255), width=1)
        d.rectangle([0, 0, w, max(2, h // 6)], fill=(*RED, 255))
        return im
    im = body_face(w, h)
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(h * 0.12), w, int(h * 0.12) + max(2, int(h * 0.20))], fill=(*RED, 255))
    return im


def louver_face(w, h):
    im = to_img(gradient(w, h, (10, 10, 12), (6, 6, 8)))
    d = ImageDraw.Draw(im)
    for j in range(0, h, max(3, S)):
        d.line([(0, j), (w, j)], fill=(70, 72, 80, 255), width=1)
    return im


atlas = Image.new("RGBA", (TW * S, TH * S), (0, 0, 0, 0))


def put(im, fx, fy):
    atlas.alpha_composite(im, (int(round(fx * S)), int(round(fy * S))))


for p in parts:
    bx = p["box"]
    r = rects[p["name"]]
    kind = bx["kind"]
    for face, (fx, fy, fw, fh) in face_rects(r).items():
        w, h = pxs(fw), pxs(fh)
        if kind == "mirror":
            im = body_face(w, h)
        elif kind == "aero":
            im = aero_face(face, w, h)
        elif face in ("wR", "wL"):
            im = crop_side(bx["z0"], bx["z1"], bx["b"], bx["t"], w, h)
            if face == "wR":
                im = im.transpose(Image.FLIP_LEFT_RIGHT)
        elif face == "top":
            im = crop_top(bx["x0"], bx["x1"], bx["z0"], bx["z1"], w, h)
        elif face == "bottom":
            im = to_img(gradient(w, h, (14, 14, 16), (14, 14, 16)))
        elif face == "north":
            if bx["z0"] <= Z0 + 1e-6:
                im = nose_face("core" if kind == "core" else ("plain" if kind[:2] in ("ch", "cu") else "side"), w, h)
            else:
                im = riser_face(bx, w, h)
        else:  # south
            if bx["z1"] >= Z1 - 1e-6:
                im = tail_face("core" if kind == "core" else ("plain" if kind[:2] in ("ch", "cu") else "side"), w, h)
            else:
                im = riser_face(bx, w, h)
        put(im, fx, fy)


# ---- wheels
def circle_art(size_u, kind):
    n = pxs(size_u)
    big = n * 4
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R = big / 2 - 1
    if kind == "tire":
        d.ellipse([c - R, c - R, c + R, c + R], fill=(22, 22, 24, 255))
        for rr, col in ((0.90, (46, 46, 50)), (0.80, (30, 30, 33)), (0.74, (40, 40, 44))):
            r = R * rr
            d.ellipse([c - r, c - r, c + r, c + r], outline=col + (255,), width=max(1, big // 70))
    else:
        d.ellipse([c - R, c - R, c + R, c + R], fill=(26, 26, 29, 255))
        r = R * 0.74
        d.ellipse([c - r, c - r, c + r, c + r], fill=(118, 120, 126, 255))
        for i in range(24):  # drilled holes in the brake disc
            a = 2 * math.pi * i / 24
            rr = R * 0.60
            hx, hy, hr = c + math.cos(a) * rr, c + math.sin(a) * rr, max(1, R * 0.025)
            d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(44, 44, 48, 255))
        cal = [(c + math.cos(math.radians(t_)) * rr_, c + math.sin(math.radians(t_)) * rr_)
               for rr_ in (R * 0.50,) for t_ in range(-70, -8, 6)] + \
              [(c + math.cos(math.radians(t_)) * rr_, c + math.sin(math.radians(t_)) * rr_)
               for rr_ in (R * 0.73,) for t_ in range(-10, -72, -6)]
        d.polygon(cal, fill=(220, 40, 24, 255), outline=(120, 20, 12, 255))   # red brake caliper
        r = R * 0.42
        d.ellipse([c - r, c - r, c + r, c + r], fill=(38, 38, 42, 255))
        for i in range(10):
            a0 = 2 * math.pi * i / 10
            a1 = a0 + math.radians(20)
            r0, r1 = R * 0.22, R * 0.90
            w0, w1 = R * 0.07, R * 0.16
            pts = [
                (c + math.cos(a0) * r0 + math.cos(a0 + 1.57) * w0, c + math.sin(a0) * r0 + math.sin(a0 + 1.57) * w0),
                (c + math.cos(a1) * r1 + math.cos(a1 + 1.57) * w1, c + math.sin(a1) * r1 + math.sin(a1 + 1.57) * w1),
                (c + math.cos(a1) * r1 - math.cos(a1 + 1.57) * w1, c + math.sin(a1) * r1 - math.sin(a1 + 1.57) * w1),
                (c + math.cos(a0) * r0 - math.cos(a0 + 1.57) * w0, c + math.sin(a0) * r0 - math.sin(a0 + 1.57) * w0),
            ]
            d.polygon(pts, fill=(*ORANGE, 255))
        d.ellipse([c - R, c - R, c + R, c + R], outline=(*ORANGE, 255), width=max(2, big // 28))
        r = R * 0.20
        d.ellipse([c - r, c - r, c + r, c + r], fill=(22, 22, 24, 255), outline=(*ORANGE, 255), width=max(1, big // 80))
    return im.resize((n, n), Image.LANCZOS)


def tread(w, h):
    rng = np.random.default_rng(w * 31 + h)
    a = np.zeros((h, w, 4), np.float32)
    a[..., :3] = 20 + rng.normal(0, 2, (h, w, 1))
    a[..., 3] = 255
    im = to_img(a)
    d = ImageDraw.Draw(im)
    step = max(4, int(S * 1.4))
    for j in range(0, h, step):
        d.line([(0, j), (w, j)], fill=(44, 44, 48, 255), width=max(1, S // 3))
    for fx_ in (0.33, 0.66):
        d.line([(int(w * fx_), 0), (int(w * fx_), h)], fill=(8, 8, 9, 255), width=max(2, S // 2))
    return im


for face, (fx, fy, fw, fh) in face_rects(rects["plate"]).items():
    put(tread(pxs(fw), pxs(fh)), fx, fy)
for face, (fx, fy, fw, fh) in face_rects(rects["disc"]).items():
    if face in ("wR", "wL"):
        put(circle_art(fh, "tire"), fx, fy)
for face, (fx, fy, fw, fh) in face_rects(rects["rim"]).items():
    if face in ("wR", "wL"):
        art = circle_art(fh, "rim")
        if face == "wR":
            art = art.transpose(Image.FLIP_LEFT_RIGHT)
        put(art, fx, fy)

os.makedirs(os.path.dirname(TEX_OUT), exist_ok=True)
atlas.save(TEX_OUT, optimize=True)


# ------------------------------------------------------------------ Java generation
def f(v):
    return f"{v:.3f}F"


lines = []
for p in parts:
    r = rects[p["name"]]
    w, h, d = p["size"]
    cx, ch, cz = p["c"]
    lines.append(
        f'\t\troot.addOrReplaceChild("{p["name"]}", CubeListBuilder.create().texOffs({r["u"]}, {r["v"]})'
        f'.addBox({f(-w / 2)}, {f(-h / 2)}, {f(-d / 2)}, {f(w)}, {f(h)}, {f(d)}), '
        f'PartPose.offset({f(cx)}, {f(24 - ch)}, {f(cz)}));')
COCKPIT_Z = 5.25 * K / 16.0
CHUNK = 60  # parts per method: the JVM limits one method to 64 KB of bytecode ("code too large")
body_chunks = [lines[i:i + CHUNK] for i in range(0, len(lines), CHUNK)]
body_methods = "\n\n".join(
    "\tprivate static void body%d(PartDefinition root) {\n%s\n\t}" % (i, "\n".join(c)) for i, c in enumerate(body_chunks))
body_calls = "\n".join("\t\tbody%d(root);" % i for i in range(len(body_chunks)))

wl = []
pl, dc, rm = rects["plate"], rects["disc"], rects["rim"]
for name, wx, wz in WHEELS:
    wl.append(f'\t\tPartDefinition {name} = root.addOrReplaceChild("{name}", CubeListBuilder.create(), '
              f'PartPose.offset({f(wx)}, {f(24 - WHEEL_R)}, {f(wz)}));')
    for i, ang in enumerate(PLATE_ROTS):
        wl.append(f'\t\t{name}.addOrReplaceChild("tread{i}", CubeListBuilder.create().texOffs({pl["u"]}, {pl["v"]})'
                  f'.addBox({f(-PLATE[0] / 2)}, {f(-APOTHEM)}, {f(-PLATE[2] / 2)}, {f(PLATE[0])}, {f(PLATE[1])}, {f(PLATE[2])}), '
                  f'PartPose.rotation({f(ang)}, 0.0F, 0.0F));')
    wl.append(f'\t\t{name}.addOrReplaceChild("sidewall", CubeListBuilder.create().texOffs({dc["u"]}, {dc["v"]})'
              f'.addBox({f(-DISC[0] / 2)}, {f(-DISC[1] / 2)}, {f(-DISC[2] / 2)}, {f(DISC[0])}, {f(DISC[1])}, {f(DISC[2])}), PartPose.ZERO);')
    wl.append(f'\t\t{name}.addOrReplaceChild("rim", CubeListBuilder.create().texOffs({rm["u"]}, {rm["v"]})'
              f'.addBox({f(-RIM[0] / 2)}, {f(-RIM[1] / 2)}, {f(-RIM[2] / 2)}, {f(RIM[0])}, {f(RIM[1])}, {f(RIM[2])}), PartPose.ZERO);')
wheel_groups, cur = [], None
for ln in wl:
    if "PartDefinition " in ln:       # a new wheel starts here
        cur = []
        wheel_groups.append(cur)
    cur.append(ln)
wheel_methods = "\n\n".join(
    "\tprivate static void wheel%d(PartDefinition root) {\n%s\n\t}" % (i, "\n".join(g)) for i, g in enumerate(wheel_groups))
wheel_calls = "\n".join("\t\twheel%d(root);" % i for i in range(len(wheel_groups)))

java = f'''package com.example.carmod.client;

import com.example.carmod.CarMod;
import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelLayerLocation;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.util.Mth;

/**
 * GENERATED by tools/gen_hypercar.py - edit the script, not this file.
 * Lofted-wedge hypercar (profile slices) with painted side/top art. Texture declared {TW}x{TH}.
 * Parts are split across many small methods because the JVM limits one method to 64 KB.
 */
public class HypercarModel extends EntityModel<CarRenderState> {{
	/** How far (blocks) the renderer shifts the model forward so the cockpit sits on the entity origin. */
	public static final float COCKPIT_Z_BLOCKS = {COCKPIT_Z:.4f}F;

	public static final ModelLayerLocation LAYER = new ModelLayerLocation(CarMod.id("hypercar"), "main");

	private final ModelPart[] wheels;

	public HypercarModel(ModelPart root) {{
		super(root);
		this.wheels = new ModelPart[] {{
			root.getChild("wheel_fl"), root.getChild("wheel_fr"),
			root.getChild("wheel_rl"), root.getChild("wheel_rr")
		}};
	}}

	public static LayerDefinition createBodyLayer() {{
		MeshDefinition mesh = new MeshDefinition();
		PartDefinition root = mesh.getRoot();
{body_calls}
{wheel_calls}

		return LayerDefinition.create(mesh, {TW}, {TH});
	}}

{body_methods}

{wheel_methods}

	@Override
	public void setupAnim(CarRenderState state) {{
		super.setupAnim(state);
		float rot = state.wheelSpin * Mth.DEG_TO_RAD;
		for (ModelPart wheel : wheels) {{
			wheel.xRot = rot;
		}}
	}}
}}
'''
open(JAVA_OUT, "w").write(java)


# ------------------------------------------------------------------ textured preview (MC's exact face/UV layout)
def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


cubes = []
for p in parts:
    w, h, d = p["size"]
    cx, ch, cz = p["c"]
    cubes.append((np.eye(3), np.array([cx, 24 - ch, cz]), (-w / 2, -h / 2, -d / 2, w, h, d), rects[p["name"]]))
for name, wx, wz in WHEELS:
    piv = np.array([wx, 24 - WHEEL_R, wz])
    for ang in PLATE_ROTS:
        cubes.append((rot_x(ang), piv, (-PLATE[0] / 2, -APOTHEM, -PLATE[2] / 2, *PLATE), rects["plate"]))
    cubes.append((np.eye(3), piv, (-DISC[0] / 2, -DISC[1] / 2, -DISC[2] / 2, *DISC), rects["disc"]))
    cubes.append((np.eye(3), piv, (-RIM[0] / 2, -RIM[1] / 2, -RIM[2] / 2, *RIM), rects["rim"]))


def mc_faces(box, rc):
    x0, y0, z0, w, h, d = box
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    v1, v2, v3, v4 = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
    v5, v6, v7, v8 = (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
    u, v = rc["u"], rc["v"]
    f_, f1, f2, f3, f4, f5 = u, u + d, u + d + w, u + d + 2 * w, u + d + w + d, u + 2 * d + 2 * w
    g, g1, g2 = v, v + d, v + d + h
    return [
        ([v6, v5, v1, v2], (f1, g, f2, g1), (0, -1, 0)),   # visual top
        ([v3, v4, v8, v7], (f2, g1, f3, g), (0, 1, 0)),    # visual bottom
        ([v1, v5, v8, v4], (f_, g1, f1, g2), (-1, 0, 0)),  # west
        ([v2, v1, v4, v3], (f1, g1, f2, g2), (0, 0, -1)),  # north (front)
        ([v6, v2, v3, v7], (f2, g1, f4, g2), (1, 0, 0)),   # east
        ([v5, v6, v7, v8], (f4, g1, f5, g2), (0, 0, 1)),   # south (rear)
    ]


def render(yaw_deg, pitch_deg, size=(900, 520), scale=9.0, cy=0.58, cx=0.5, bg=(176, 184, 196, 255)):
    yaw, pit = math.radians(yaw_deg), math.radians(pitch_deg)
    cyw, syw, cpt, spt = math.cos(yaw), math.sin(yaw), math.cos(pit), math.sin(pit)
    light = np.array([-0.4, -0.8, -0.5])
    light /= np.linalg.norm(light)
    W, H = size
    polys = []
    for R, piv, box, rc in cubes:
        for verts, uv, n in mc_faces(box, rc):
            nw = R @ np.array(n, float)
            nX, nY, nZ = nw[0], -nw[1], nw[2]
            nz1 = -nX * syw + nZ * cyw
            if nY * -spt + nz1 * cpt > 0.0001:
                continue
            scr, dep = [], []
            for q in verts:
                pt = R @ np.array(q, float) + piv
                X, Y, Z = pt[0], 24 - pt[1], pt[2]
                x1 = X * cyw + Z * syw
                z1 = -X * syw + Z * cyw
                y2 = Y * cpt + z1 * spt
                z2 = z1 * cpt - Y * spt
                scr.append((W * cx + x1 * scale, H * cy - y2 * scale))
                dep.append(z2)
            lam = max(0.0, float(-np.dot(nw, light)))
            l1 = abs(nw[0]) + abs(nw[1]) + abs(nw[2])
            mc = (0.6 * abs(nw[0]) + (1.0 if nw[1] < 0 else 0.5) * abs(nw[1]) + 0.8 * abs(nw[2])) / max(l1, 1e-6)  # Minecraft entity face shading
            polys.append((sum(dep) / 4, scr, uv, mc))
    polys.sort(key=lambda t: -t[0])
    out = Image.new("RGBA", (W, H), bg)
    for _, scr, uv, k in polys:
        xs, ys = [q[0] for q in scr], [q[1] for q in scr]
        bx0, by0 = int(max(0, math.floor(min(xs)))), int(max(0, math.floor(min(ys))))
        bx1, by1 = int(min(W, math.ceil(max(xs)) + 1)), int(min(H, math.ceil(max(ys)) + 1))
        if bx1 <= bx0 or by1 <= by0:
            continue
        u1, v1, u2, v2 = uv
        A = np.array([[scr[1][0] - bx0, scr[1][1] - by0, 1], [scr[0][0] - bx0, scr[0][1] - by0, 1], [scr[2][0] - bx0, scr[2][1] - by0, 1]])
        if abs(np.linalg.det(A)) < 1e-6:
            continue
        cu = np.linalg.solve(A, np.array([u1, u2, u1]) * S)
        cv = np.linalg.solve(A, np.array([v1, v1, v2]) * S)
        tile = atlas.transform((bx1 - bx0, by1 - by0), Image.AFFINE, (*cu, *cv), resample=Image.NEAREST)
        m = Image.new("L", (bx1 - bx0, by1 - by0), 0)
        ImageDraw.Draw(m).polygon([(q[0] - bx0, q[1] - by0) for q in scr], fill=255)
        r_, g_, b_, a_ = tile.split()
        a_ = Image.fromarray((np.array(a_, np.float32) * np.array(m, np.float32) / 255).astype(np.uint8))
        rgb = Image.merge("RGB", (r_, g_, b_)).point(lambda v: int(min(255, v * k * 1.15 + 4)))
        out.paste(rgb, (bx0, by0), a_)
    return out if bg[3] == 0 else out.convert("RGB")


views = [render(-35, 20), render(90, 3, scale=10.5), render(-125, 18), render(0, 3, scale=14.0)]
sheet = Image.new("RGB", (1800, 1040))
for i, v in enumerate(views):
    sheet.paste(v, ((i % 2) * 900, (i // 2) * 520))
sheet.save(os.path.join(DOCS, "hypercar_preview.png"))


def hero(name, yaw, pitch, scale=21.0, size=(1600, 900), cy=0.60, cx=0.5, ss=2):
    """Larger preview, rendered at 2x and scaled down for smooth edges."""
    big = render(yaw, pitch, size=(size[0] * ss, size[1] * ss), scale=scale * ss, cy=cy, cx=cx)
    big.resize(size, Image.LANCZOS).save(os.path.join(DOCS, name))


def make_icon():
    """128x128 item icon: the car at a 3/4 angle on a transparent background."""
    big = render(-38, 16, size=(1024, 1024), scale=11.0, cy=0.58, bg=(0, 0, 0, 0))
    box = big.getbbox()
    car = big.crop(box)
    car.thumbnail((120, 120), Image.LANCZOS)
    icon = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    icon.alpha_composite(car, ((128 - car.width) // 2, (128 - car.height) // 2 + 4))
    icon.save(os.path.join(ROOT, "src/main/resources/assets/carmod/textures/item/hypercar.png"))


make_icon()

if os.environ.get("HERO", "1") == "1":
    hero("hypercar_front34.png", -35, 14)
    hero("hypercar_rear34.png", -145, 16)
    hero("hypercar_side.png", 90, 2, scale=19.0, cy=0.64)

print("parts:", len(parts), " atlas rows used:", py_ + shelf_h, "/", TH, " texture KB:", os.path.getsize(TEX_OUT) // 1024)
