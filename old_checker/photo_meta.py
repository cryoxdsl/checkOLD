"""Extraction des métadonnées d'une photo drone (EXIF + XMP) et calcul du GSD.

GSD = Ground Sampling Distance = taille au sol d'un pixel (mètres/pixel).
Pour une prise de vue nadir :
    largeur_au_sol = altitude * 36 / focale35    (36 mm = largeur capteur 24x36)
    GSD = largeur_au_sol / largeur_image_px
Cette formule n'utilise que la focale équivalente 35 mm (souvent présente en EXIF)
et l'altitude relative (XMP DJI: RelativeAltitude).
"""
import re
from PIL import Image, ExifTags

_GPS_TAGS = {v: k for k, v in ExifTags.GPSTAGS.items()} if hasattr(ExifTags, "GPSTAGS") else {}


def _ratio(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        try:
            return x[0] / x[1]
        except Exception:
            return None


def _dms_to_deg(dms, ref):
    if not dms:
        return None
    d = _ratio(dms[0]) or 0
    m = _ratio(dms[1]) or 0
    s = _ratio(dms[2]) or 0
    val = d + m / 60.0 + s / 3600.0
    if ref in ("S", "W"):
        val = -val
    return val


def _read_xmp_relative_altitude(raw_bytes):
    """Cherche drone-dji:RelativeAltitude dans le bloc XMP (texte brut)."""
    try:
        txt = raw_bytes.decode("latin-1", errors="ignore")
    except Exception:
        return None
    m = re.search(r'RelativeAltitude="?\+?(-?\d+(?:\.\d+)?)"?', txt)
    if m:
        return float(m.group(1))
    return None


def extract(path):
    """Retourne un dict: lat, lon, rel_altitude_m, focal35_mm, width, height,
    gsd_m_per_px (si calculable), source ('exif'|'partial'|'none')."""
    out = {
        "lat": None, "lon": None, "rel_altitude_m": None,
        "focal35_mm": None, "width": None, "height": None,
        "gsd_m_per_px": None, "notes": [],
    }
    img = Image.open(path)
    out["width"], out["height"] = img.size

    exif = None
    try:
        exif = img.getexif()
    except Exception:
        exif = None

    if exif:
        tagmap = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
        # La focale 35 mm équiv. vit souvent dans le sous-IFD Exif, pas l'IFD racine
        try:
            sub = exif.get_ifd(ExifTags.IFD.Exif)
            tagmap.update({ExifTags.TAGS.get(k, k): v for k, v in sub.items()})
        except Exception:
            pass
        f35 = tagmap.get("FocalLengthIn35mmFilm")
        if f35:
            out["focal35_mm"] = float(f35)
        # GPS
        try:
            gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        except Exception:
            gps_ifd = None
        if gps_ifd:
            g = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
            out["lat"] = _dms_to_deg(g.get("GPSLatitude"), g.get("GPSLatitudeRef"))
            out["lon"] = _dms_to_deg(g.get("GPSLongitude"), g.get("GPSLongitudeRef"))
            alt = _ratio(g.get("GPSAltitude"))
            if alt is not None:
                out["notes"].append(f"Altitude GPS (MSL) EXIF: {alt:.1f} m")

    # XMP (altitude relative DJI) — on relit les octets bruts du fichier
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        ralt = _read_xmp_relative_altitude(raw)
        if ralt is not None:
            out["rel_altitude_m"] = ralt
    except Exception:
        pass

    # Calcul GSD
    if out["focal35_mm"] and out["rel_altitude_m"] and out["width"]:
        ground_w = out["rel_altitude_m"] * 36.0 / out["focal35_mm"]
        out["gsd_m_per_px"] = ground_w / out["width"]
        out["source"] = "exif"
        out["notes"].append(
            f"GSD auto ≈ {out['gsd_m_per_px']*100:.1f} cm/px "
            f"(alt {out['rel_altitude_m']:.0f} m, focale35 {out['focal35_mm']:.0f} mm)"
        )
    elif out["gsd_m_per_px"] is None:
        out["source"] = "partial" if (out["lat"] or out["focal35_mm"]) else "none"
        out["notes"].append(
            "GSD non calculable depuis l'EXIF — fournir l'altitude de vol "
            "ou une échelle manuelle (m/px)."
        )
    return out


def gsd_from_altitude(altitude_m, focal35_mm, width_px):
    """Calcul manuel du GSD à partir de l'altitude et de la focale 35 mm."""
    if not (altitude_m and focal35_mm and width_px):
        return None
    return (altitude_m * 36.0 / focal35_mm) / width_px
