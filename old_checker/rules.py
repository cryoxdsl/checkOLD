"""Chargement du référentiel OLD et seuils utilisés par le moteur d'analyse."""
import os

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_RULES_MD = os.path.join(_HERE, "knowledge", "old_rules.md")

# Seuils génériques (mètres) — un arrêté préfectoral peut les renforcer.
THRESHOLDS = {
    "zone_defrichement_m": 50,
    "zone_defrichement_max_m": 100,
    "voie_acces_m": 10,
    "houppier_bati_m": 3,
    "espacement_houppiers_m": 2.5,
    "elagage_hauteur_m": 2,
}

SEVERITY_ORDER = {"haute": 3, "moyenne": 2, "basse": 1}


def load_rules_text():
    with open(_RULES_MD, "r", encoding="utf-8") as fh:
        return fh.read()


def verdict(findings):
    """conforme / non conforme / à vérifier à partir des constats."""
    if not findings:
        return "conforme"
    sev = {f.get("severity") for f in findings}
    if "haute" in sev:
        return "non conforme"
    if "moyenne" in sev:
        return "à vérifier"
    return "à vérifier"
