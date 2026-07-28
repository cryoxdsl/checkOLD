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
    lw = max(3, W // 250)
    fsize = max(20, W // 45)
    font = _font(fsize)
    pad = max(4, fsize // 4)

    boxes = []
    for f in findings:
        color = _COLORS.get(f.get("severity"), _COLORS["basse"])
        x0, y0, x1, y1 = f["box"]
        px = (x0 * W, y0 * H, x1 * W, y1 * H)
        px = (min(px[0], px[2]), min(px[1], px[3]), max(px[0], px[2]), max(px[1], px[3]))
        boxes.append((px, color))

    # Passe 1 : toutes les boîtes (contour + remplissage translucide).
    for px, color in boxes:
        d.rectangle(px, fill=color + (40,))
        d.rectangle(px, outline=color + (255,), width=lw)

    # Passe 2 : toutes les pastilles PAR-DESSUS, jamais recouvertes par une boîte,
    # décalées vers le bas si elles chevauchent une pastille déjà posée.
    def _overlaps(a, placed):
        for b in placed:
            if a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]:
                return b
        return None

    placed = []
    for i, (px, color) in enumerate(boxes, 1):
        tag = str(i)
        tw = d.textbbox((0, 0), tag, font=font)
        bw, bh = (tw[2] - tw[0]) + 2 * pad, (tw[3] - tw[1]) + 2 * pad
        bx = min(max(0, px[0]), W - bw)
        by = px[1] - bh                                 # au-dessus de la boîte par défaut
        if by < 0:                                      # pas de place au-dessus -> à l'intérieur
            by = min(px[1], H - bh)
        rect = (bx, by, bx + bw, by + bh)
        # décalage anti-chevauchement (descend d'une hauteur de pastille à chaque collision)
        for _ in range(len(placed)):
            hit = _overlaps(rect, placed)
            if not hit:
                break
            by = min(hit[3] + 2, H - bh)
            rect = (bx, by, bx + bw, by + bh)
        d.rectangle(rect, fill=color + (255,))
        d.rectangle(rect, outline=(255, 255, 255, 255), width=max(1, lw // 2))
        d.text((rect[0] + pad - tw[0], rect[1] + pad - tw[1]), tag, fill=(255, 255, 255, 255), font=font)
        placed.append(rect)

    return Image.alpha_composite(base, overlay).convert("RGB")
