"""Helpers géographiques : Web Mercator, bbox autour d'un point, échelle."""
import math

R = 6378137.0  # rayon terrestre Web Mercator (EPSG:3857), en mètres


def lonlat_to_mercator(lon, lat):
    x = R * math.radians(lon)
    y = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def bbox_around(lon, lat, half_side_m):
    """BBOX EPSG:3857 (minx, miny, maxx, maxy) d'un carré de côté 2*half_side_m
    mètres *au sol* centré sur (lon, lat). Corrige la distorsion Mercator."""
    x, y = lonlat_to_mercator(lon, lat)
    scale = 1.0 / math.cos(math.radians(lat))  # mètres Mercator par mètre au sol
    d = half_side_m * scale
    return (x - d, y - d, x + d, y + d)


def meters_per_pixel(half_side_m, img_px):
    """Échelle d'une image carrée couvrant 2*half_side_m mètres au sol."""
    return (2.0 * half_side_m) / float(img_px)
