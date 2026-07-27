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
        result["vegetation_proche_m"] = round(
            float(dist_px[veg_in_zone].min()) * gsd_m_per_px, 1)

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
    if gsd_m_per_px:
        radius_px = zone_m / gsd_m_per_px
        d.ellipse((cx - radius_px, cy - radius_px, cx + radius_px, cy + radius_px),
                  outline=(250, 204, 21, 255), width=max(2, W // 400))
        # barre d'échelle 10 m en bas à gauche
        bar = 10.0 / gsd_m_per_px
        y0 = H - 40
        d.rectangle((20, y0, 20 + bar, y0 + 8), fill=(255, 255, 255, 230))
        d.text((20, y0 - 18), "10 m", fill=(255, 255, 255, 255))

    # marqueur bâti
    r = max(5, W // 200)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(37, 99, 235, 255),
              outline=(255, 255, 255, 255), width=2)

    out = Image.alpha_composite(base, overlay).convert("RGB")
    return out, stats
