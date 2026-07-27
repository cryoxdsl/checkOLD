"""Analyse OLD hors-ligne (sans IA) : indice de végétation + zone des 50 m.

Usage:
    python examples/analyse_offline.py <photo> [sortie.jpg] [cx cy]

cx, cy : position normalisée (0..1) du bâti dans l'image (défaut 0.5 0.5).
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from old_checker import offline, photo_meta  # noqa: E402


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "offline.jpg"
    cx = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
    cy = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5

    meta = photo_meta.extract(src)
    gsd = meta.get("gsd_m_per_px")
    img = Image.open(src).convert("RGB")

    annotated, stats = offline.render(img, gsd, center_norm=(cx, cy))
    stats.pop("_label_rects", None)
    offline.indicator_band(annotated, stats).save(out, quality=88)

    print("=== ANALYSE OLD HORS-LIGNE (sans IA) ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print("Image annotée ->", out)


if __name__ == "__main__":
    main()
