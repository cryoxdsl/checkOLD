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


def _overlaps(rect, taken):
    x0, y0, x1, y1 = rect
    return any(x0 < t[2] and t[0] < x1 and y0 < t[3] and t[1] < y1 for t in taken)


def _place(rect, taken, W, H, step):
    """Décale la pastille tant qu'elle recouvre une zone déjà occupée.

    Descente verticale d'abord ; si on sort de l'image, on repart en haut de la
    boîte décalé d'une largeur vers la droite. Après quoi on abandonne et on
    laisse le chevauchement plutôt que de poser l'étiquette hors sujet.
    """
    x0, y0, x1, y1 = rect
    for _ in range(40):
        if not _overlaps((x0, y0, x1, y1), taken):
            break
        y0 += step
        y1 += step
        if y1 > H:
            shift = (x1 - x0) + step
            x0, x1 = x0 + shift, x1 + shift
            y0, y1 = rect[1], rect[3]
            if x1 > W:
                return rect
    return (x0, y0, x1, y1)


def annotate(image, findings, avoid=None):
    """Renvoie une copie RGBA annotée : boîtes colorées + numéro + légende.

    avoid : rectangles (x0, y0, x1, y1) déjà occupés par d'autres étiquettes
    (typiquement celles posées par offline.render), que les pastilles
    numérotées doivent contourner.
    """
    base = image.convert("RGBA")
    W, H = base.size
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    lw = max(2, W // 400)
    font = _font(max(14, W // 70))
    taken = [tuple(r) for r in (avoid or [])]

    # Deux passes obligatoires : ImageDraw écrit les pixels au lieu de les
    # fusionner, donc un remplissage translucide (alpha 40) posé ensuite EFFACE
    # une pastille déjà dessinée. On trace tous les cadres, puis les pastilles.
    boxes = []
    for f in findings:
        color = _COLORS.get(f.get("severity"), _COLORS["basse"])
        x0, y0, x1, y1 = f["box"]
        px = (x0 * W, y0 * H, x1 * W, y1 * H)
        px = (min(px[0], px[2]), min(px[1], px[3]), max(px[0], px[2]), max(px[1], px[3]))
        d.rectangle(px, fill=color + (40,))
        d.rectangle(px, outline=color + (255,), width=lw)
        boxes.append((px, color))

    pad = max(3, font.size // 5)
    for i, (px, color) in enumerate(boxes, 1):
        tag = str(i)
        tb = d.textbbox((px[0] + 2, max(0, px[1] - font.size - 4)), tag, font=font)
        pill = (tb[0] - pad, tb[1] - pad, tb[2] + pad, tb[3] + pad)
        # une boîte collée au bord haut/gauche placerait la pastille hors cadre,
        # où elle serait rognée : on la rapatrie avant de chercher une place libre
        dx, dy = max(0, -pill[0]), max(0, -pill[1])
        pill = (pill[0] + dx, pill[1] + dy, pill[2] + dx, pill[3] + dy)
        pill = _place(pill, taken, W, H, font.size + 2 * pad)
        taken.append(pill)
        d.rectangle(pill, fill=color + (255,))
        d.text((pill[0] + pad, pill[1] + pad), tag, fill=(255, 255, 255, 255), font=font)

    return Image.alpha_composite(base, overlay).convert("RGB")
