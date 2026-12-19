"""Membuat GIF animasi profil GitHub:
4 strip Polaroid diagonal menyilang (warna asli, tanpa teks, 25 FPS subpixel smooth)
mengelilingi panel tengah Manga Reveal (src/skirk7.png).

Cara pakai:
    pip install pillow
    python make_skirk_gif.py   (atau di Windows: py make_skirk_gif.py)

Struktur folder yang diharapkan:
    ├── make_skirk_gif.py
    ├── README.md
    └── src/
        ├── skirk2.jpg   (Strip 1: Kiri-Atas  ↗)
        ├── skirk3.png   (Strip 2: Kanan-Atas ↖)
        ├── skirk4.jpg   (Strip 3: Kiri-Bawah ↖)
        ├── skirk8.jpg   (Strip 4: Kanan-Bawah ↙)
        └── skirk7.png   (Panel tengah Manga Reveal)

Hasil:
    src/skirk-polaroid-manga.gif (< 5 MB, aman untuk GitHub README)
"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BASE_DIR, "src")

POLAROID_PATHS = [
    os.path.join(SRC_DIR, "skirk2.jpg"),  # Strip 1: Top-Left     ↗
    os.path.join(SRC_DIR, "skirk3.png"),  # Strip 2: Top-Right    ↖
    os.path.join(SRC_DIR, "skirk4.jpg"),  # Strip 3: Bottom-Left  ↖
    os.path.join(SRC_DIR, "skirk8.jpg"),  # Strip 4: Bottom-Right ↙
]
HERO_PATH = os.path.join(SRC_DIR, "skirk7.png")
OUT_GIF = os.path.join(SRC_DIR, "skirk-polaroid-manga.gif")

W, H = 420, 420
BG_RGB = (13, 17, 23)  # #0d1117 GitHub dark
N_FRAMES = 72
DURATION_MS = 40  # 25 FPS, 2.88 s seamless loop

# 2x supersampled Polaroid strip specs (logical destination px)
SS = 2
CW, CH = 90, 104
PHOTO_SIZE = 78
PAD_SHADOW = 16
STEP = 100  # jarak antar kartu sepanjang strip diagonal
STRIP_CARDS = 10

# Definisi strip: (anchor_x, anchor_y, angle_deg, direction, img_idx)
# angle_deg di koordinat layar (+x kanan, +y bawah)
# direction +1 bergerak searah (+cos(a), +sin(a)), -1 berlawanan
STRIPS = [
    (105, 105, -42, +1, 0),  # Top-Left:     ↗ (+0.74, -0.67)
    (315, 105, +42, -1, 1),  # Top-Right:    ↖ (-0.74, -0.67)
    (105, 315, +42, -1, 2),  # Bottom-Left:  ↖ (-0.74, -0.67)
    (315, 315, -42, -1, 3),  # Bottom-Right: ↙ (-0.74, +0.67)
]

# Panel tengah Manga Reveal
PW, PH = 144, 222
BORDER_OUTER = 4  # bingkai putih luar
BORDER_INNER = 2  # garis tinta hitam dalam
TOTAL_PAD = BORDER_OUTER + BORDER_INNER  # 6 px per sisi
INNER_W = PW - 2 * TOTAL_PAD
INNER_H = PH - 2 * TOTAL_PAD
PANEL_SHADOW_PAD = 20


def ease_out_back(t: float, c: float = 1.8) -> float:
    t = min(1.0, max(0.0, t))
    return 1.0 + (c + 1.0) * (t - 1.0) ** 3 + c * (t - 1.0) ** 2


def ease_in_out_cos(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def composite_centered(canvas: Image.Image, overlay: Image.Image, cx: float, cy: float) -> None:
    """Alpha-composite overlay di titik tengah (cx, cy) dengan clipping tepi aman."""
    ow, oh = overlay.size
    dx = round(cx - ow / 2.0)
    dy = round(cy - oh / 2.0)

    sx0 = max(0, -dx)
    sy0 = max(0, -dy)
    sx1 = min(ow, canvas.width - dx)
    sy1 = min(oh, canvas.height - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return

    dest_x = max(0, dx)
    dest_y = max(0, dy)
    crop = overlay if (sx0 == 0 and sy0 == 0 and sx1 == ow and sy1 == oh) else overlay.crop((sx0, sy0, sx1, sy1))
    canvas.alpha_composite(crop, (dest_x, dest_y))


def scale_alpha(img: Image.Image, factor: float) -> Image.Image:
    if factor >= 0.999:
        return img
    out = img.copy()
    a = out.getchannel("A").point(lambda v: int(v * factor))
    out.putalpha(a)
    return out


def build_polaroid_strip(img_path: str) -> Image.Image:
    """Membuat pita Polaroid horizontal 2x supersampled lengkap dengan drop shadow."""
    rgba = Image.open(img_path).convert("RGBA")
    # Ratakan PNG transparan ke latar putih supaya tidak berubah menjadi hitam
    white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    white_bg.alpha_composite(rgba)
    src = white_bg.convert("RGB")

    sw, sh = src.size
    side = min(sw, sh)
    if sw != sh:
        left = (sw - side) // 2
        top = (sh - side) // 2
        src = src.crop((left, top, left + side, top + side))

    cw_s = CW * SS
    ch_s = CH * SS
    ps_s = PHOTO_SIZE * SS
    pad_s = PAD_SHADOW * SS
    step_s = STEP * SS
    margin_s = 6 * SS  # 6 px atas/kiri/kanan -> 20 px dagu Polaroid bawah

    photo = src.resize((ps_s, ps_s), Image.Resampling.LANCZOS)

    card = Image.new("RGBA", (cw_s, ch_s), (0, 0, 0, 0))
    mask = Image.new("L", (cw_s, ch_s), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, cw_s - 1, ch_s - 1), radius=8, fill=255)

    body = Image.new("RGBA", (cw_s, ch_s), (255, 255, 255, 255))
    body.paste(photo, (margin_s, margin_s))
    bd = ImageDraw.Draw(body)
    bd.rectangle(
        (margin_s - 1, margin_s - 1, margin_s + ps_s, margin_s + ps_s),
        outline=(208, 215, 222, 255),
        width=2,
    )
    card.paste(body, (0, 0), mask)

    # Kartu tunggal dengan soft drop shadow
    full_w = cw_s + 2 * pad_s
    full_h = ch_s + 2 * pad_s
    card_shadowed = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
    s_mask = Image.new("L", (full_w, full_h), 0)
    s_mask.paste(mask, (pad_s + 5, pad_s + 8))
    shadow = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (full_w, full_h), (0, 0, 0, 140)), (0, 0), s_mask)
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    card_shadowed.alpha_composite(shadow, (0, 0))
    card_shadowed.alpha_composite(card, (pad_s, pad_s))

    # Susun STRIP_CARDS secara merata sepanjang pita horizontal
    strip_w = STRIP_CARDS * step_s
    strip_h = full_h
    strip = Image.new("RGBA", (strip_w, strip_h), (0, 0, 0, 0))
    strip_cx = strip_w / 2.0
    strip_cy = strip_h / 2.0
    for k in range(STRIP_CARDS):
        cx = strip_cx + (k - (STRIP_CARDS - 1) / 2.0) * step_s
        composite_centered(strip, card_shadowed, cx, strip_cy)
    return strip


def build_panel_backdrop(w: int, h: int) -> Image.Image:
    """Gradasi radial cosmic-indigo (#1a274d tengah -> #0a0f1f tepi)."""
    gw, gh = max(1, w // 2), max(1, h // 2)
    grad = Image.new("RGBA", (gw, gh))
    px = grad.load()
    cx, cy = gw * 0.5, gh * 0.45
    max_r = math.hypot(gw * 0.62, gh * 0.62)
    c_in = (26, 39, 77)
    c_out = (10, 15, 31)
    for y in range(gh):
        for x in range(gw):
            t = min(1.0, math.hypot(x - cx, y - cy) / max_r)
            t = t * t * (3.0 - 2.0 * t)
            r = int(c_in[0] + (c_out[0] - c_in[0]) * t)
            g = int(c_in[1] + (c_out[1] - c_in[1]) * t)
            b = int(c_in[2] + (c_out[2] - c_in[2]) * t)
            px[x, y] = (r, g, b, 255)
    return grad.resize((w, h), Image.Resampling.BILINEAR)


def build_speedlines_canvas(size: int = 360, n_rays: int = 36) -> Image.Image:
    """Speedlines radial komik untuk animasi putar halus di belakang karakter."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = size / 2.0, size / 2.0
    outer_r = size * 0.72
    for i in range(n_rays):
        ang = (i / n_rays) * 2.0 * math.pi
        half_w = 0.018 if i % 2 == 0 else 0.010
        inner_r = 46 if i % 3 == 0 else 66
        alpha = 48 if i % 2 == 0 else 30
        p1 = (cx + math.cos(ang - half_w) * outer_r, cy + math.sin(ang - half_w) * outer_r)
        p2 = (cx + math.cos(ang + half_w) * outer_r, cy + math.sin(ang + half_w) * outer_r)
        p3 = (cx + math.cos(ang) * inner_r, cy + math.sin(ang) * inner_r)
        draw.polygon([p1, p2, p3], fill=(186, 230, 253, alpha))
    return img


def make_slash_overlay(w: int, h: int, progress: float, intensity: float = 1.0) -> Image.Image:
    """Kilatan slash diagonal putih/ice-cyan melintasi bagian dalam panel."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if progress <= 0.0 or progress >= 1.0:
        return ov
    d = ImageDraw.Draw(ov)
    cx = -w * 0.55 + progress * w * 2.10
    cy = h * 0.50
    ang = -0.58
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux

    def strip(offset_n: float, half_thick: float, color: tuple):
        half_len = h * 1.15
        ox = cx + nx * offset_n
        oy = cy + ny * offset_n
        pts = [
            (ox - ux * half_len - nx * half_thick, oy - uy * half_len - ny * half_thick),
            (ox + ux * half_len - nx * half_thick, oy + uy * half_len - ny * half_thick),
            (ox + ux * half_len + nx * half_thick, oy + uy * half_len + ny * half_thick),
            (ox - ux * half_len + nx * half_thick, oy - uy * half_len + ny * half_thick),
        ]
        d.polygon(pts, fill=color)

    fade = math.sin(math.pi * progress) * intensity
    strip(-8, 22, (125, 211, 252, int(115 * fade)))
    strip(+18, 9, (56, 189, 248, int(90 * fade)))
    strip(0, 11, (255, 255, 255, int(225 * fade)))
    return ov


def build_panel_shell() -> tuple[Image.Image, Image.Image]:
    """Mengembalikan (shadow_layer, comic_border_layer)."""
    fw = PW + 2 * PANEL_SHADOW_PAD
    fh = PH + 2 * PANEL_SHADOW_PAD
    shadow = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rectangle(
        (PANEL_SHADOW_PAD + 4, PANEL_SHADOW_PAD + 7, PANEL_SHADOW_PAD + PW + 3, PANEL_SHADOW_PAD + PH + 6),
        fill=(0, 0, 0, 185),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))

    border = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border)
    x0, y0 = PANEL_SHADOW_PAD, PANEL_SHADOW_PAD
    x1, y1 = x0 + PW - 1, y0 + PH - 1
    bd.rectangle((x0, y0, x1, y1), outline=(255, 255, 255, 255), width=BORDER_OUTER)
    bx0, by0 = x0 + BORDER_OUTER, y0 + BORDER_OUTER
    bx1, by1 = x1 - BORDER_OUTER, y1 - BORDER_OUTER
    bd.rectangle((bx0, by0, bx1, by1), outline=(13, 17, 23, 255), width=BORDER_INNER)
    return shadow, border


def build_hybrid_palette(sample_img: Image.Image, face_img: Image.Image, total_colors: int) -> Image.Image:
    """Palet gabungan: FASTOCTREE global + 16 slot MEDIANCUT khusus warna wajah/mata."""
    n_main = total_colors - 16
    p1 = sample_img.quantize(colors=n_main, method=Image.Quantize.FASTOCTREE)
    p2 = face_img.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
    pal1 = (p1.getpalette() or [])[: n_main * 3]
    pal2 = (p2.getpalette() or [])[: 16 * 3]
    pal = pal1 + pal2
    if len(pal) < 768:
        pal += [0] * (768 - len(pal))
    pal_img = Image.new("P", (1, 1))
    pal_img.putpalette(pal[:768])
    return pal_img


def main() -> None:
    missing = [p for p in (*POLAROID_PATHS, HERO_PATH) if not os.path.exists(p)]
    if missing:
        raise FileNotFoundError(f"File gambar tidak ditemukan:\n  - " + "\n  - ".join(missing))

    # 1. Siapkan 4 pita Polaroid 2x supersampled
    strips_imgs = [build_polaroid_strip(POLAROID_PATHS[img_idx]) for (_, _, _, _, img_idx) in STRIPS]

    # 2. Siapkan aset panel tengah Manga Reveal
    backdrop = build_panel_backdrop(INNER_W, INNER_H)
    speedlines_big = build_speedlines_canvas(360, 36)
    panel_shadow, panel_border = build_panel_shell()

    hero_raw = Image.open(HERO_PATH).convert("RGBA")
    hw, hh = hero_raw.size
    base_hero_h = INNER_H
    base_hero_w = round(hw * (base_hero_h / hh))
    hero_base = hero_raw.resize((base_hero_w, base_hero_h), Image.Resampling.LANCZOS)

    fw = PW + 2 * PANEL_SHADOW_PAD
    fh = PH + 2 * PANEL_SHADOW_PAD

    raw_frames: list[Image.Image] = []

    for f in range(N_FRAMES):
        canvas = Image.new("RGBA", (W, H), (*BG_RGB, 255))

        # 4 strip Polaroid diagonal dengan transformasi affine subpixel (tanpa jitter)
        for s_idx, (ax, ay, angle_deg, direction, _img_idx) in enumerate(STRIPS):
            strip_img = strips_imgs[s_idx]
            strip_cx = strip_img.width / 2.0
            strip_cy = strip_img.height / 2.0
            offset = (f / N_FRAMES) * STEP * direction
            rad = math.radians(angle_deg)
            ux, uy = math.cos(rad), math.sin(rad)
            nx, ny = -uy, ux

            a = ux * SS
            b = uy * SS
            c = strip_cx - (ax * ux + ay * uy + offset) * SS
            d = nx * SS
            e = ny * SS
            f_mat = strip_cy - (ax * nx + ay * ny) * SS

            layer = strip_img.transform(
                (W, H),
                Image.Transform.AFFINE,
                (a, b, c, d, e, f_mat),
                resample=Image.Resampling.BICUBIC,
                fillcolor=(0, 0, 0, 0),
            )
            canvas.alpha_composite(layer)

        # Animasi panel tengah Manga Reveal
        panel_visible = False
        panel_scale = 1.0
        panel_alpha = 1.0
        hero_zoom = 1.0
        slash_p = -1.0
        slash_intensity = 1.0

        if f <= 11:
            panel_visible = True
            p = f / 11.0
            panel_scale = 0.08 + 0.92 * ease_out_back(p, c=1.8)
            panel_alpha = min(1.0, (f + 1) / 3.0)
            hero_zoom = 1.06 - 0.06 * ease_in_out_cos(p)
            if 3 <= f <= 11:
                slash_p = (f - 3) / 12.0
                slash_intensity = 1.0
        elif f <= 58:
            panel_visible = True
            panel_scale = 1.0
            panel_alpha = 1.0
            hero_zoom = 1.0 + 0.045 * math.sin(math.pi * (f - 11) / 47.0)
            if f <= 15:
                slash_p = (f - 3) / 12.0
                slash_intensity = 1.0
            elif 32 <= f <= 40:
                slash_p = (f - 32) / 8.0
                slash_intensity = 0.52
        elif f <= 68:
            panel_visible = True
            p = (f - 59) / 9.0
            e = ease_in_out_cos(p)
            panel_scale = 1.0 - 0.92 * e
            panel_alpha = max(0.0, 1.0 - p * 1.12)
            hero_zoom = 1.0 + 0.05 * e
            slash_p = p
            slash_intensity = 0.95
        else:
            panel_visible = False

        if panel_visible and panel_alpha > 0.01:
            inner = backdrop.copy()

            sl_angle = (f / N_FRAMES) * 30.0
            sl_rot = speedlines_big.rotate(sl_angle, resample=Image.Resampling.BILINEAR)
            lx = (sl_rot.width - INNER_W) // 2
            ly = (sl_rot.height - INNER_H) // 2
            inner.alpha_composite(sl_rot.crop((lx, ly, lx + INNER_W, ly + INNER_H)), (0, 0))

            # Breathing zoom subpixel rata kanan-bawah (menutup tepi potong kanan/bawah PNG)
            inv_z = 1.0 / hero_zoom
            hw_b, hh_b = float(hero_base.width), float(hero_base.height)
            hero_layer = hero_base.transform(
                (INNER_W, INNER_H),
                Image.Transform.AFFINE,
                (inv_z, 0.0, hw_b - INNER_W * inv_z, 0.0, inv_z, hh_b - INNER_H * inv_z),
                resample=Image.Resampling.BICUBIC,
                fillcolor=(0, 0, 0, 0),
            )
            inner.alpha_composite(hero_layer, (0, 0))

            if 0.0 < slash_p < 1.0:
                inner.alpha_composite(make_slash_overlay(INNER_W, INNER_H, slash_p, slash_intensity), (0, 0))

            panel_full = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            panel_full.alpha_composite(panel_shadow, (0, 0))
            panel_full.paste(inner, (PANEL_SHADOW_PAD + TOTAL_PAD, PANEL_SHADOW_PAD + TOTAL_PAD))
            panel_full.alpha_composite(panel_border, (0, 0))

            if abs(panel_scale - 1.0) > 0.002:
                sw = max(4, round(fw * panel_scale))
                sh = max(4, round(fh * panel_scale))
                panel_draw = panel_full.resize((sw, sh), Image.Resampling.BICUBIC)
            else:
                panel_draw = panel_full

            panel_draw = scale_alpha(panel_draw, panel_alpha)
            composite_centered(canvas, panel_draw, W / 2.0, H / 2.0)

        raw_frames.append(canvas.convert("RGB"))

    # 3. Kuantisasi palet hybrid dan simpan GIF (< 4.8 MB untuk GitHub README)
    face_crop = hero_raw.crop((int(hw * 0.22), int(hh * 0.08), int(hw * 0.65), int(hh * 0.30)))
    face_bg = Image.new("RGBA", face_crop.size, (26, 39, 77, 255))
    face_bg.alpha_composite(face_crop)
    face_rgb = face_bg.convert("RGB")

    sample_sheet = Image.new("RGB", (W * 2, H), BG_RGB)
    sample_sheet.paste(raw_frames[24], (0, 0))
    sample_sheet.paste(raw_frames[6], (W, 0))

    attempts = [
        (128, Image.Dither.NONE),
        (96, Image.Dither.NONE),
        (80, Image.Dither.NONE),
        (64, Image.Dither.NONE),
    ]
    for colors, dither in attempts:
        palette_img = build_hybrid_palette(sample_sheet, face_rgb, colors)
        q_frames = [fr.quantize(palette=palette_img, dither=dither) for fr in raw_frames]
        q_frames[0].save(
            OUT_GIF,
            save_all=True,
            append_images=q_frames[1:],
            duration=DURATION_MS,
            loop=0,
            optimize=True,
            disposal=1,
        )
        size_mb = os.path.getsize(OUT_GIF) / (1024 * 1024)
        print(f"Saved {OUT_GIF}: {len(q_frames)} frames, {W}x{H}, colors={colors}, dither={dither.name}, size={size_mb:.2f} MB")
        if size_mb < 4.8:
            break


if __name__ == "__main__":
    main()
