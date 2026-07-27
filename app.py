"""Serveur web Conformité OLD — vue drone nadir + analyse IA + annotation."""
import os
import base64
import tempfile
from io import BytesIO

from flask import Flask, render_template, request, jsonify
from PIL import Image

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from old_checker import photo_meta, vision, annotate, rules, imagery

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

        result = vision.analyze(image, gsd_m_per_px=gsd)
        findings = result["findings"]
        annotated = annotate.annotate(image, findings)

        return jsonify({
            "verdict": rules.verdict(findings),
            "ia_disponible": result["available"],
            "resume": result["summary"],
            "constats": findings,
            "meta": {
                "lat": lat, "lon": lon,
                "gsd_m_per_px": gsd,
                "width": meta["width"], "height": meta["height"],
                "notes": meta["notes"],
            },
            "image_annotee": _img_to_data_uri(annotated),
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
