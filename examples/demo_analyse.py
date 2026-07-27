"""Exemple hors-ligne : lit les métadonnées d'une photo drone, applique une liste
de constats OLD de démonstration et produit une image annotée.

Usage:
    python examples/demo_analyse.py <chemin_photo> [sortie.jpg]

En production, la liste `findings` est produite par l'analyse Claude vision
(voir old_checker/vision.py) au lieu d'être codée en dur ici.
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from old_checker import annotate, rules, photo_meta  # noqa: E402

# Constats de démonstration (boxes normalisées 0..1, origine coin haut-gauche).
DEMO_FINDINGS = [
    {"rule_id": "R2/R6", "severity": "haute",
     "label": "Couvert boisé dense et continu dans la zone des 50 m",
     "box": [0.03, 0.30, 0.32, 0.93], "distance_estimee_m": 24,
     "recommandation": "Éclaircir : 2-3 m entre houppiers, supprimer la strate arbustive sous les arbres."},
    {"rule_id": "Voie", "severity": "moyenne",
     "label": "Végétation arborée bordant le chemin d'accès",
     "box": [0.28, 0.42, 0.46, 0.96], "distance_estimee_m": None,
     "recommandation": "Débroussailler 10 m de part et d'autre de la voie d'accès."},
    {"rule_id": "R8", "severity": "basse",
     "label": "Végétation herbacée sèche non entretenue",
     "box": [0.63, 0.55, 0.97, 0.97], "distance_estimee_m": None,
     "recommandation": "Faucher la strate herbacée avant la saison à risque."},
]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "annotated.jpg"

    meta = photo_meta.extract(src)
    gsd = meta.get("gsd_m_per_px")

    img = Image.open(src).convert("RGB")
    annotate.annotate(img, DEMO_FINDINGS).save(out, quality=88)

    print("Verdict     :", rules.verdict(DEMO_FINDINGS))
    if gsd:
        print(f"Échelle     : {gsd*100:.1f} cm/px "
              f"({gsd*meta['width']:.0f} x {gsd*meta['height']:.0f} m au sol)")
    else:
        print("Échelle     : inconnue (EXIF/altitude manquants)")
    for note in meta.get("notes", []):
        print("  -", note)
    print("Image annotée ->", out)


if __name__ == "__main__":
    main()
