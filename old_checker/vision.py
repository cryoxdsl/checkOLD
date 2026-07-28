"""Analyse de la photo drone (vue nadir) par Claude vision -> constats OLD structurés."""
import os
import base64
from io import BytesIO

from .rules import load_rules_text, THRESHOLDS

_TOOL = {
    "name": "rapport_old",
    "description": "Renvoie l'analyse de conformité OLD structurée.",
    "input_schema": {
        "type": "object",
        "properties": {
            "resume": {"type": "string", "description": "Synthèse en 1-2 phrases."},
            "constats": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "rule_id": {"type": "string", "description": "Ex: R1, R6..."},
                        "label": {"type": "string", "description": "Description courte de l'élément gênant."},
                        "severity": {"type": "string", "enum": ["haute", "moyenne", "basse"]},
                        "box": {
                            "type": "array",
                            "items": {"type": "number"},
                            "description": "[x0,y0,x1,y1] normalisés 0..1, origine coin haut-gauche.",
                        },
                        "distance_estimee_m": {"type": ["number", "null"]},
                        "recommandation": {"type": "string"},
                    },
                    "required": ["rule_id", "label", "severity", "box", "recommandation"],
                },
            },
        },
        "required": ["resume", "constats"],
    },
}


def _b64_for_api(image, max_edge=1568):
    """Réduit l'image (bord max ~1568 px, cf. redimensionnement interne Anthropic)
    et l'encode en JPEG base64 pour limiter la taille de la requête. Les boîtes
    renvoyées étant normalisées 0..1, l'annotation reste faite en pleine résolution."""
    img = image.convert("RGB")
    w, h = img.size
    scale = min(1.0, max_edge / float(max(w, h)))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.standard_b64encode(buf.getvalue()).decode("ascii")


def analyze(image, gsd_m_per_px=None, api_key=None, model=None, source="drone"):
    """image: PIL.Image de la vue nadir. Renvoie dict {available, summary, findings}.

    source : "drone" (photo drone haute résolution) ou "satellite"
             (orthophoto IGN, résolution ~20 cm/px, à interpréter avec prudence).
    """
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    model = model or os.environ.get("OLD_VISION_MODEL", "claude-sonnet-4-6")

    if not api_key:
        return {
            "available": False,
            "summary": "Clé ANTHROPIC_API_KEY absente — analyse IA désactivée "
                       "(imagerie affichée sans annotation IA).",
            "findings": [],
        }

    from anthropic import Anthropic

    scale_txt = (
        f"L'échelle de l'image est connue : {gsd_m_per_px:.3f} m/pixel. "
        f"Estime les distances en mètres à partir de la taille des objets en pixels "
        f"et renseigne distance_estimee_m quand pertinent."
        if gsd_m_per_px else
        "L'échelle n'est PAS connue : raisonne en proportions relatives, laisse "
        "distance_estimee_m à null et signale que les distances doivent être vérifiées."
    )

    if source == "satellite":
        source_txt = (
            "On te fournit une ORTHOPHOTO AÉRIENNE (imagerie IGN, vue du dessus, "
            "orthorectifiée). Sa résolution est modérée (~20 cm/pixel) : les gros "
            "arbres, couverts continus et bâtiments sont fiables, mais les détails "
            "fins (broussailles basses, tas de bois, élagage) peuvent être invisibles. "
            "Reste prudent et signale au verdict que le terrain doit confirmer."
        )
    else:
        source_txt = (
            "On te fournit une PHOTO AÉRIENNE NADIR (vue du dessus, prise par drone) "
            "d'une propriété."
        )

    system = (
        "Tu es expert en prévention des incendies de forêt et en Obligation Légale "
        "de Débroussaillement (OLD) en France. " + source_txt + " Identifie les "
        "éléments de végétation et de bâti qui NE respectent PAS les règles OLD, et "
        "localise-les précisément par une boîte englobante normalisée. Applique le "
        "référentiel :\n\n"
        + load_rules_text()
        + f"\n\nSeuils numériques: {THRESHOLDS}\n\n{scale_txt}\n"
        "N'invente pas de constats : ne signale que ce qui est visible. Si la propriété "
        "paraît conforme, renvoie une liste de constats vide."
    )

    client = Anthropic(api_key=api_key)
    try:
        resp = client.messages.create(
            model=model,
            max_tokens=2000,
            system=system,
            tools=[_TOOL],
            tool_choice={"type": "tool", "name": "rapport_old"},
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {
                        "type": "base64", "media_type": "image/jpeg", "data": _b64_for_api(image)}},
                    {"type": "text", "text": "Analyse cette vue nadir pour la conformité OLD."},
                ],
            }],
        )
    except Exception as e:
        # Erreur API (clé invalide, crédits épuisés, réseau…) : on retombe
        # proprement en laissant l'analyse d'image (offline) prendre le relais.
        return {
            "available": False,
            "summary": f"Analyse IA indisponible ({type(e).__name__}) — bascule sur l'analyse d'image.",
            "findings": [],
        }

    payload = None
    for block in resp.content:
        if getattr(block, "type", None) == "tool_use":
            payload = block.input
            break
    if not payload:
        return {"available": True, "summary": "Réponse IA vide.", "findings": []}

    findings = payload.get("constats", []) or []
    # Normalise les boxes hors bornes
    for f in findings:
        b = f.get("box") or [0, 0, 0, 0]
        f["box"] = [max(0.0, min(1.0, float(v))) for v in (list(b) + [0, 0, 0, 0])[:4]]
    return {"available": True, "summary": payload.get("resume", ""), "findings": findings}
