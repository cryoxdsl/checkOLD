"""Serveur web Conformité OLD — vue drone nadir + analyse IA + annotation."""
import os
import base64
import tempfile
from io import BytesIO
from datetime import date

from flask import Flask, render_template, request, jsonify
from PIL import Image

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from old_checker import photo_meta, vision, annotate, rules, imagery, offline, report

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024  # 40 Mo


def _img_to_data_uri(image, fmt="PNG"):
    buf = BytesIO()
    image.save(buf, format=fmt)
    return "data:image/png;base64," + base64.standard_b64encode(buf.getvalue()).decode()


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/analyze")
def analyze():
    if "photo" not in request.files or request.files["photo"].filename == "":
        return jsonify({"error": "Aucune photo drone fournie."}), 400

    up = request.files["photo"]
    suffix = os.path.splitext(up.filename)[1] or ".jpg"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        up.save(tmp.name)
        tmp.close()

        meta = photo_meta.extract(tmp.name)
        image = Image.open(tmp.name).convert("RGB")

        # Détermination de l'échelle (GSD) : EXIF -> manuel altitude+focale -> manuel gsd
        gsd = meta.get("gsd_m_per_px")
        alt = request.form.get("altitude_m", type=float)
        f35 = request.form.get("focal35_mm", type=float) or meta.get("focal35_mm")
        manual_gsd = request.form.get("gsd_m_per_px", type=float)
        if manual_gsd:
            gsd = manual_gsd
            meta["notes"].append(f"GSD manuel: {gsd*100:.1f} cm/px")
        elif not gsd and alt and f35:
            gsd = photo_meta.gsd_from_altitude(alt, f35, meta["width"])
            meta["notes"].append(f"GSD calculé (saisie manuelle): {gsd*100:.1f} cm/px")

        # GPS : EXIF sinon saisie manuelle
        lat = request.form.get("lat", type=float) or meta.get("lat")
        lon = request.form.get("lon", type=float) or meta.get("lon")

        # Position du bâti dans l'image (clic front) — défaut : centre
        cx = request.form.get("cx", type=float)
        cy = request.form.get("cy", type=float)
        center = (cx if cx is not None else 0.5, cy if cy is not None else 0.5)

        # Analyse IA (si clé) + analyse d'image offline (toujours)
        ai = vision.analyze(image, gsd_m_per_px=gsd)
        findings = ai["findings"]
        offline_img, off_stats = offline.render(image, gsd, center_norm=center)
        # les cadres évitent les étiquettes déjà posées, puis le bandeau chiffré
        # est ajouté hors photo pour qu'il ne puisse rien recouvrir
        reserved = off_stats.pop("_label_rects", [])
        annotated = annotate.annotate(offline_img, findings, avoid=reserved)
        annotated = offline.indicator_band(annotated, off_stats)

        verdict = rules.verdict(findings) if findings else offline.offline_verdict(off_stats)

        # Rapport PDF (renvoyé en base64 pour téléchargement navigateur)
        img_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
        pdf_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        img_tmp.close(); pdf_tmp.close()
        annotated.save(img_tmp.name, quality=90)
        report.build_report(pdf_tmp.name, {
            "titre": "Rapport de conformite OLD",
            "date": "Analyse du " + date.today().strftime("%d/%m/%Y"),
            "gps": (f"{lat:.5f}, {lon:.5f}" if lat else None),
            "verdict": verdict,
            "image_path": img_tmp.name,
            "meta": {
                "gsd_m_per_px": gsd,
                "ground_w": (gsd * meta["width"]) if gsd else 0,
                "ground_h": (gsd * meta["height"]) if gsd else 0,
                "altitude": meta.get("rel_altitude_m"),
                "zone_m": off_stats.get("zone_m", 50),
            },
            "offline": off_stats,
            "findings": findings,
            "compte_rendu": report.auto_compte_rendu(findings, off_stats, verdict),
        })
        with open(pdf_tmp.name, "rb") as fh:
            pdf_b64 = base64.standard_b64encode(fh.read()).decode()
        for p in (img_tmp.name, pdf_tmp.name):
            try:
                os.unlink(p)
            except OSError:
                pass

        return jsonify({
            "verdict": verdict,
            "ia_disponible": ai["available"],
            "resume": ai["summary"],
            "constats": findings,
            "offline": off_stats,
            "meta": {
                "lat": lat, "lon": lon,
                "gsd_m_per_px": gsd,
                "width": meta["width"], "height": meta["height"],
                "notes": meta["notes"],
            },
            "image_annotee": _img_to_data_uri(annotated),
            "rapport_pdf": "data:application/pdf;base64," + pdf_b64,
        })
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


@app.get("/ortho")
def ortho():
    """Orthophoto IGN de contexte pour un point GPS (repérage parcelle)."""
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    if lat is None or lon is None:
        return jsonify({"error": "lat/lon requis"}), 400
    try:
        img, gsd = imagery.fetch_orthophoto(lon, lat, half_side_m=75, size_px=1024)
        return jsonify({"image": _img_to_data_uri(img), "gsd_m_per_px": gsd})
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 502


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
