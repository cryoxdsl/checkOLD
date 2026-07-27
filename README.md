# 🌲 Conformité OLD — analyse de débroussaillement par vue drone

Petite application web qui évalue la conformité d'une propriété à l'**Obligation
Légale de Débroussaillement** (OLD, prévention des incendies de forêt) à partir
d'une **photo drone en vue du dessus (nadir)** et d'une **position GPS**.

L'IA de vision détecte les éléments de végétation/bâti **gênants** (cimes trop
proches du toit, couvert continu, broussailles sous les arbres, végétation sèche,
tas de bois…), les **annote visuellement** sur l'image et rend un **verdict**
(_conforme_ / _non conforme_ / _à vérifier_) avec recommandations.

## Fonctionnement

1. **GPS** — clic sur la carte, ou lu automatiquement dans l'EXIF de la photo.
2. **Photo drone nadir** — uploadée par l'utilisateur.
3. **Échelle (GSD)** — calculée depuis l'EXIF/XMP (altitude relative DJI + focale
   35 mm équiv.), ou saisie manuellement. Indispensable pour raisonner en mètres
   (3 m entre houppier et bâti, zone de 50 m…).
4. **Analyse IA** — Claude vision applique le référentiel OLD
   (`knowledge/old_rules.md`) et renvoie des constats structurés.
5. **Annotation** — overlay coloré (rouge = haute, orange = moyenne, bleu = basse).

Une orthophoto **IGN Géoplateforme** (gratuite, sans clé) est disponible en
contexte pour repérer la parcelle (`GET /ortho?lat=..&lon=..`).

## Installation

```bash
python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env          # puis renseigner ANTHROPIC_API_KEY
```

L'analyse IA nécessite une clé Anthropic (`ANTHROPIC_API_KEY`). Sans clé,
l'app démarre en **mode imagerie seule** (photo affichée, sans annotation IA).

## Lancement

```bash
python app.py
# → http://127.0.0.1:5000
```

## Architecture

```
old-conformite/
├── app.py                 # serveur Flask (/, /analyze, /ortho)
├── templates/index.html   # front (carte Leaflet + upload + résultat annoté)
├── old_checker/
│   ├── geo.py             # Web Mercator, bbox, échelle
│   ├── photo_meta.py      # EXIF/XMP → GPS, altitude, focale, GSD
│   ├── imagery.py         # orthophoto IGN de contexte
│   ├── rules.py           # seuils OLD + verdict
│   ├── vision.py          # analyse Claude vision → constats structurés
│   └── annotate.py        # overlay des constats sur l'image
└── knowledge/old_rules.md # référentiel OLD (base légale + heuristiques)
```

## Limites (v1)

- Les distances estimées dépendent de la qualité du GSD ; en l'absence d'échelle
  fiable le verdict reste _à vérifier_.
- Les seuils sont **génériques** ; un arrêté préfectoral local peut porter la
  zone à 100 m ou renforcer les règles.
- Outil d'aide à la décision, **ne se substitue pas** à un contrôle réglementaire.

## Licence

MIT (voir `LICENSE`).
