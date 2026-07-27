"""Analyse OLD réelle d'une photo drone via Claude vision (nécessite ANTHROPIC_API_KEY).

Usage:
    python examples/analyse_reelle.py <chemin_photo> [sortie.jpg]
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except Exception:
    pass

from old_checker import annotate, rules, photo_meta, vision  # noqa: E402


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "annotated_ia.jpg"

    meta = photo_meta.extract(src)
    gsd = meta.get("gsd_m_per_px")
    img = Image.open(src).convert("RGB")

    print("Analyse IA en cours…")
    res = vision.analyze(img, gsd_m_per_px=gsd)
    if not res["available"]:
        print("!!", res["summary"])
        sys.exit(2)

    findings = res["findings"]
    annotate.annotate(img, findings).save(out, quality=88)

    print("\n=== RAPPORT OLD ===")
    print("Verdict :", rules.verdict(findings))
    if gsd:
        print(f"Échelle : {gsd*100:.1f} cm/px ({gsd*meta['width']:.0f} x {gsd*meta['height']:.0f} m)")
    print("Résumé  :", res["summary"])
    for i, f in enumerate(findings, 1):
        d = f.get("distance_estimee_m")
        d = f" (~{d} m)" if d is not None else ""
        print(f"  {i}. [{f['severity']}/{f['rule_id']}] {f['label']}{d}")
        print(f"     -> {f['recommandation']}")
    print("\nImage annotée ->", out)


if __name__ == "__main__":
    main()
