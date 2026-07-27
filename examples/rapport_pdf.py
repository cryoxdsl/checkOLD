"""Génère un rapport de conformité OLD au format PDF A4 pour une photo drone.

Combine : métadonnées EXIF/GSD + analyse d'image offline (zone 50 m, végétation)
+ constats de vision + compte rendu -> PDF A4.

Usage:
    python examples/rapport_pdf.py <photo> [sortie.pdf] [cx cy]

Les constats et le compte rendu ci-dessous sont ceux de l'analyse vision de la
photo de démonstration. En production, ils proviennent de old_checker/vision.py.
"""
import os
import sys
from datetime import date

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from old_checker import offline, photo_meta, annotate, rules, report  # noqa: E402

FINDINGS = [
    {"rule_id": "R2/R6", "severity": "haute",
     "label": "Arbres au nord, le long du chemin, houppiers proches du bati (~8-12 m) et continus.",
     "box": [0.42, 0.12, 0.53, 0.30], "distance_estimee_m": 9,
     "recommandation": "Elaguer, espacer les cimes (2-3 m), retirer les broussailles sous les arbres."},
    {"rule_id": "Voie", "severity": "moyenne",
     "label": "Arbres bordant le chemin d'acces prive.",
     "box": [0.30, 0.46, 0.45, 0.74], "distance_estimee_m": None,
     "recommandation": "Debroussailler 10 m de part et d'autre de la voie d'acces."},
    {"rule_id": "R2", "severity": "moyenne",
     "label": "Bosquet a l'est / sud-est de la maison, dans la zone des 50 m.",
     "box": [0.60, 0.33, 0.76, 0.58], "distance_estimee_m": 22,
     "recommandation": "Verifier l'espacement des houppiers, retirer le bois mort eventuel."},
    {"rule_id": "R2/R6", "severity": "moyenne",
     "label": "Vegetation dense au sud, dans la zone des 50 m.",
     "box": [0.40, 0.56, 0.57, 0.80], "distance_estimee_m": 18,
     "recommandation": "Creer de la discontinuite horizontale et verticale entre les massifs."},
]

COMPTE_RENDU = (
    "La propriete se situe en zone soumise a l'Obligation Legale de Debroussaillement. "
    "Le pourtour immediat du batiment est correctement degage (sol en gravier et terre nue), "
    "ce qui constitue un point favorable. Les constats concernent principalement la peripherie "
    "de la zone des 50 m : un massif d'arbres au nord, le long du chemin d'acces, presente des "
    "houppiers proches du bati et un couvert continu ; il constitue le point le plus sensible et "
    "justifie un elagage et une mise en discontinuite prioritaires. Les vegetations a l'est, au sud "
    "et le long du chemin d'acces demandent un espacement des cimes et un debroussaillage de la "
    "strate basse. Le couvert boise dense observe a l'ouest se trouve majoritairement au-dela des "
    "50 m ; il deviendrait concerne si un arrete prefectoral portait la zone a 100 m. "
    "En synthese, la propriete n'est pas en situation critique mais necessite des travaux de "
    "debroussaillement cibles pour etre pleinement conforme."
)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "rapport_old.pdf"
    cx = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
    cy = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5

    meta = photo_meta.extract(src)
    gsd = meta.get("gsd_m_per_px")
    img = Image.open(src).convert("RGB")

    # 1) fond offline (cercle 50 m + vegetation) puis 2) cadres des constats
    offline_img, off_stats = offline.render(img, gsd, center_norm=(cx, cy))
    reserved = off_stats.pop("_label_rects", [])
    annotated = annotate.annotate(offline_img, FINDINGS, avoid=reserved)
    annotated = offline.indicator_band(annotated, off_stats)
    img_path = os.path.splitext(out)[0] + "_image.jpg"
    annotated.save(img_path, quality=90)

    verdict = rules.verdict(FINDINGS)
    ctx = {
        "titre": "Rapport de conformite OLD",
        "date": "Analyse du " + date.today().strftime("%d/%m/%Y"),
        "gps": (f"{meta['lat']:.5f}, {meta['lon']:.5f}" if meta.get("lat") else None),
        "verdict": verdict,
        "image_path": img_path,
        "meta": {
            "gsd_m_per_px": gsd,
            "ground_w": (gsd * meta["width"]) if gsd else 0,
            "ground_h": (gsd * meta["height"]) if gsd else 0,
            "altitude": meta.get("rel_altitude_m"),
            "zone_m": off_stats.get("zone_m", 50),
        },
        "offline": off_stats,
        "findings": FINDINGS,
        "compte_rendu": COMPTE_RENDU,
    }
    report.build_report(out, ctx)
    print("Verdict :", verdict)
    print("Image   :", img_path)
    print("PDF     :", out)


if __name__ == "__main__":
    main()
