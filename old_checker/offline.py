"""Analyse OLD SANS IA — traitement d'image classique.

Détecte la végétation par indice de verdure (Excess Green), délimite la zone
réglementaire des 50 m autour du bâti (à l'échelle réelle via le GSD) et met en
évidence la végétation présente dans cette zone. Fournit des indicateurs :
couverture végétale dans la zone et distance de la végétation la plus proche.

Limites : ne détecte que la végétation VERTE (les herbes sèches brunes ne sont
pas captées par la verdure) et ne juge pas l'espacement des houppiers ni la
continuité des strates — cela reste du ressort de l'analyse IA / du terrain.
"""
import numpy as np
from PIL import Image, ImageDraw

from .rules import THRESHOLDS
from .annotate import _font  # police proportionnelle à la largeur d'image


def _label(d, xy, text, font, bg=(17, 24, 39, 195), fg=(255, 255, 255, 255)):
    """Texte sur pastille sombre translucide — lisible sur n'importe quelle imagerie.
    Renvoie le rectangle occupé (x0, y0, x1, y1), à réserver pour que les
    pastilles des constats ne viennent pas se poser dessus."""
    pad = max(3, font.size // 4)
    b = d.textbbox(xy, text, font=font)
    rect = (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
    d.rectangle(rect, fill=bg)
    d.text(xy, text, fill=fg, font=font)
    return rect


def vegetation_mask(image, exg_threshold=30):
    """Masque booléen de la végétation verte (Excess Green = 2G - R - B)."""
    arr = np.asarray(image.convert("RGB"), dtype=np.int16)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    exg = 2 * g - r - b
    return exg > exg_threshold


def analyze(image, gsd_m_per_px, center_norm=(0.5, 0.5), zone_m=None,
            exg_threshold=30):
    """Analyse hors-ligne.

    image        : PIL.Image (photo drone nadir)
    gsd_m_per_px : échelle (mètres/pixel) — requis pour raisonner en mètres
    center_norm  : (x, y) normalisés 0..1 du bâti (défaut: centre image)
    zone_m       : rayon de la zone OLD (défaut: seuil réglementaire 50 m)

    Retourne un dict d'indicateurs (les distances sont None si gsd inconnu).
    """
    zone_m = zone_m or THRESHOLDS["zone_defrichement_m"]
    W, H = image.size
    veg = vegetation_mask(image, exg_threshold)

    veg_ratio_total = float(veg.mean())

    result = {
        "gsd_m_per_px": gsd_m_per_px,
        "zone_m": zone_m,
        "couverture_vegetale_globale_pct": round(veg_ratio_total * 100, 1),
        "couverture_vegetale_zone_pct": None,
        "vegetation_proche_m": None,
        "center_px": (center_norm[0] * W, center_norm[1] * H),
        "zone_px": None,
        "nearest_px": None,
    }

    if not gsd_m_per_px:
        result["note"] = ("Échelle inconnue : zone des 50 m non calculable. "
                          "Couverture végétale globale seulement.")
        return result, veg

    cx, cy = center_norm[0] * W, center_norm[1] * H
    radius_px = zone_m / gsd_m_per_px
    result["zone_px"] = radius_px

    yy, xx = np.ogrid[:H, :W]
    dist_px = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    zone = dist_px <= radius_px

    veg_in_zone = veg & zone
    zone_count = int(zone.sum())
    if zone_count:
        result["couverture_vegetale_zone_pct"] = round(
            100.0 * veg_in_zone.sum() / zone_count, 1)

    if veg_in_zone.any():
        # position du pixel de végétation le plus proche, pour pouvoir la coter
        # sur l'image (et pas seulement la chiffrer dans le rapport)
        flat = np.argmin(np.where(veg_in_zone, dist_px, np.inf))
        ny, nx = np.unravel_index(flat, dist_px.shape)
        result["vegetation_proche_m"] = round(float(dist_px[ny, nx]) * gsd_m_per_px, 1)
        result["nearest_px"] = (int(nx), int(ny))

    return result, veg


def offline_verdict(stats):
    """Verdict indicatif à partir des seuls indicateurs d'image (sans IA)."""
    prox = stats.get("vegetation_proche_m")
    if prox is not None and prox < THRESHOLDS["houppier_bati_m"]:
        return "non conforme"
    return "à vérifier"


def render(image, gsd_m_per_px, center_norm=(0.5, 0.5), zone_m=None,
           exg_threshold=30):
    """Produit (image annotée, indicateurs) : végétation dans la zone en rouge,
    cercle des 50 m, marqueur bâti, barre d'échelle."""
    zone_m = zone_m or THRESHOLDS["zone_defrichement_m"]
    stats, veg = analyze(image, gsd_m_per_px, center_norm, zone_m, exg_threshold)
    W, H = image.size
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    cx, cy = center_norm[0] * W, center_norm[1] * H

    if gsd_m_per_px:
        radius_px = zone_m / gsd_m_per_px
        yy, xx = np.ogrid[:H, :W]
        zone = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) <= radius_px
        highlight = veg & zone
    else:
        highlight = veg  # sans échelle: on surligne toute la végétation

    # Teinte rouge translucide sur la végétation ciblée
    tint = np.zeros((H, W, 4), dtype=np.uint8)
    tint[highlight] = (220, 38, 38, 90)
    overlay = Image.alpha_composite(overlay, Image.fromarray(tint, "RGBA"))

    d = ImageDraw.Draw(overlay)
    lw = max(2, W // 400)
    font = _font(max(15, W // 55))
    small = _font(max(13, W // 75))
    margin = max(14, W // 90)
    reserved = []  # zones d'étiquettes, transmises à annotate() via les stats

    if gsd_m_per_px:
        radius_px = zone_m / gsd_m_per_px
        d.ellipse((cx - radius_px, cy - radius_px, cx + radius_px, cy + radius_px),
                  outline=(250, 204, 21, 255), width=lw)
        # cote de la zone réglementaire, posée sur l'arc supérieur
        ly = min(max(cy - radius_px + lw, margin), H - 2 * font.size)
        lx = min(max(cx + lw * 2, margin), W - font.size * 7)
        reserved.append(_label(d, (lx, ly), "zone %d m" % zone_m, font,
                               bg=(146, 64, 14, 205)))

    # cotation de la végétation la plus proche : trait bâti -> pixel le plus proche
    near = stats.get("nearest_px")
    if near and stats.get("vegetation_proche_m") is not None:
        nx, ny = near
        d.line((cx, cy, nx, ny), fill=(255, 255, 255, 235), width=lw)
        cr = max(4, W // 260)
        for a, b_ in (((nx - cr, ny - cr), (nx + cr, ny + cr)),
                      ((nx - cr, ny + cr), (nx + cr, ny - cr))):
            d.line((a, b_), fill=(255, 255, 255, 255), width=lw)
        reserved.append(_label(d, ((cx + nx) / 2, (cy + ny) / 2),
                              "~%s m" % stats["vegetation_proche_m"], small,
                              bg=(220, 38, 38, 215)))

    # marqueur bâti
    r = max(5, W // 200)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(37, 99, 235, 255),
              outline=(255, 255, 255, 255), width=2)

    if gsd_m_per_px:
        # barre d'échelle 10 m en bas à gauche, épaisseur et texte à l'échelle
        bar = 10.0 / gsd_m_per_px
        bh = max(6, H // 180)
        y0 = H - max(38, H // 20)
        d.rectangle((margin, y0, margin + bar, y0 + bh),
                    fill=(255, 255, 255, 235), outline=(17, 24, 39, 255),
                    width=max(1, W // 1400))
        reserved.append(
            _label(d, (margin, y0 - font.size - max(7, H // 150)), "10 m", font))

    # Les indicateurs chiffrés ne sont PAS incrustés ici : ils sont posés par
    # indicator_band(), après l'annotation des constats, dans un bandeau hors
    # photo — seul moyen d'exclure tout chevauchement avec les cadres.
    stats["_label_rects"] = reserved

    out = Image.alpha_composite(base, overlay).convert("RGB")
    return out, stats


def indicator_band(image, stats, zone_m=None):
    """Ajoute sous l'image un bandeau contenant les indicateurs chiffrés.

    À appeler APRÈS annotate() : le bandeau ne peut donc chevaucher ni les
    cadres ni leurs pastilles. Comme il s'ajoute sous la photo, il n'altère pas
    non plus les coordonnées normalisées 0..1 utilisées pour placer les cadres.
    """
    zone_m = zone_m or stats.get("zone_m") or THRESHOLDS["zone_defrichement_m"]
    W, H = image.size
    font = _font(max(14, W // 68))
    pad = max(8, W // 130)
    gap = max(2 * pad, W // 45)

    items = []
    if stats.get("couverture_vegetale_zone_pct") is not None:
        items.append("Végétation zone %d m : %s %%"
                     % (zone_m, stats["couverture_vegetale_zone_pct"]))
    if stats.get("couverture_vegetale_globale_pct") is not None:
        items.append("Végétation image : %s %%"
                     % stats["couverture_vegetale_globale_pct"])
    if stats.get("vegetation_proche_m") is not None:
        items.append("Plus proche du bâti : ~%s m" % stats["vegetation_proche_m"])
    if stats.get("gsd_m_per_px"):
        items.append("Échelle : %.1f cm/px" % (stats["gsd_m_per_px"] * 100))
    else:
        items.append("Échelle inconnue — distances non calculables")
    if not items:
        return image

    # répartition sur autant de lignes que la largeur l'exige
    probe = ImageDraw.Draw(image)
    lines, cur, cur_w = [], [], 0.0
    for text in items:
        w = probe.textlength(text, font=font)
        add = w if not cur else w + gap
        if cur and cur_w + add > W - 2 * pad:
            lines.append(cur)
            cur, cur_w = [text], w
        else:
            cur.append(text)
            cur_w += add
    if cur:
        lines.append(cur)

    line_h = font.size + pad
    out = Image.new("RGB", (W, H + line_h * len(lines) + pad), (17, 24, 39))
    out.paste(image, (0, 0))
    d = ImageDraw.Draw(out)
    y = H + pad // 2
    for line in lines:
        x = pad
        for text in line:
            d.text((x, y), text, fill=(255, 255, 255), font=font)
            x += probe.textlength(text, font=font) + gap
        y += line_h
    return out
