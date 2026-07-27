"""Annotation visuelle : overlay des constats OLD sur la photo drone."""
from PIL import Image, ImageDraw, ImageFont

_COLORS = {
    "haute": (220, 38, 38),     # rouge
    "moyenne": (234, 179, 8),   # orange/jaune
    "basse": (59, 130, 246),    # bleu
}


def _font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def annotate(image, findings):
    """Renvoie une copie RGBA annotée : boîtes colorées + numéro + légende."""
    base = image.convert("RGBA")
    W, H = base.size
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    lw = max(2, W // 400)
    font = _font(max(14, W // 70))

    for i, f in enumerate(findings, 1):
        color = _COLORS.get(f.get("severity"), _COLORS["basse"])
        x0, y0, x1, y1 = f["box"]
        px = (x0 * W, y0 * H, x1 * W, y1 * H)
        px = (min(px[0], px[2]), min(px[1], px[3]), max(px[0], px[2]), max(px[1], px[3]))
        d.rectangle(px, outline=color + (255,), width=lw)
        d.rectangle((px[0], px[1] + (px[3] - px[1]) * 0, px[2], px[3]),
                    fill=color + (40,))
        # pastille numérotée
        tag = str(i)
        tx, ty = px[0] + 2, max(0, px[1] - font.size - 4)
        tb = d.textbbox((tx, ty), tag, font=font)
        d.rectangle((tb[0] - 3, tb[1] - 2, tb[2] + 3, tb[3] + 2), fill=color + (255,))
        d.text((tx, ty), tag, fill=(255, 255, 255, 255), font=font)

    return Image.alpha_composite(base, overlay).convert("RGB")
