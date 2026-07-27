"""Récupération d'une orthophoto de contexte via le WMS IGN Géoplateforme.

Sert de référence de localisation (repérage parcelle) à côté de la photo drone.
Gratuit, sans clé. L'image renvoyée est géoréférencée : l'échelle mètres/pixel
est connue via geo.meters_per_pixel.
"""
import requests
from io import BytesIO
from PIL import Image

from .geo import bbox_around, meters_per_pixel

IGN_WMS = "https://data.geopf.fr/wms-r/wms"
DEFAULT_LAYER = "HR.ORTHOIMAGERY.ORTHOPHOTOS"


def fetch_orthophoto(lon, lat, half_side_m=75, size_px=1024, layer=DEFAULT_LAYER, timeout=30):
    """Renvoie (PIL.Image RGB, gsd_m_per_px) pour un carré au sol centré sur le point."""
    minx, miny, maxx, maxy = bbox_around(lon, lat, half_side_m)
    params = {
        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
        "LAYERS": layer, "STYLES": "", "CRS": "EPSG:3857",
        "BBOX": f"{minx},{miny},{maxx},{maxy}",
        "WIDTH": size_px, "HEIGHT": size_px, "FORMAT": "image/png",
    }
    r = requests.get(IGN_WMS, params=params, timeout=timeout)
    r.raise_for_status()
    ctype = r.headers.get("Content-Type", "")
    if "image" not in ctype:
        raise RuntimeError(f"Réponse WMS inattendue ({ctype}): {r.text[:300]}")
    img = Image.open(BytesIO(r.content)).convert("RGB")
    return img, meters_per_pixel(half_side_m, size_px)
