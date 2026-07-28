# 🌲 Conformité OLD — analyse de débroussaillement par vue drone

Petite application web qui évalue la conformité d'une propriété à l'**Obligation
Légale de Débroussaillement** (OLD, prévention des incendies de forêt) à partir
d'une **photo drone en vue du dessus (nadir)** et d'une **position GPS**.

L'IA de vision détecte les éléments de végétation/bâti **gênants** (cimes trop
proches du toit, couvert continu, broussailles sous les arbres, végétation sèche,
tas de bois…), les **annote visuellement** sur l'image et rend un **verdict**
(_conforme_ / _non conforme_ / _à vérifier_) avec recommandations.

## Deux modes d'analyse

- **📷 Photo drone** — vous chargez votre propre vue nadir haute résolution (le
  mode historique, détails fins visibles).
- **🛰️ Imagerie satellite (IGN)** — *aucune photo à fournir* : cliquez la maison
  sur la carte, l'app récupère l'**orthophoto IGN Géoplateforme** (open data,
  sans clé) centrée sur ce point et l'analyse directement. L'image étant
  géoréférencée, l'**échelle est connue** et les distances sont fiables. Couverture
  **France** uniquement, résolution ~20 cm/px (idéal pour un repérage rapide ; le
  drone reste préférable pour les détails fins).

## Fonctionnement (mode photo drone)

1. **GPS** — clic sur la carte, ou lu automatiquement dans l'EXIF de la photo.
2. **Photo drone nadir** — uploadée par l'utilisateur.
3. **Échelle (GSD)** — calculée depuis l'EXIF/XMP (altitude relative DJI + focale
   35 mm équiv.), ou saisie manuellement. Indispensable pour raisonner en mètres
   (3 m entre houppier et bâti, zone de 50 m…).
4. **Analyse IA** — Claude vision applique le référentiel OLD
   (`knowledge/old_rules.md`) et renvoie des constats structurés.
5. **Annotation** — overlay coloré (rouge = haute, orange = moyenne, bleu = basse).

Une orthophoto **IGN Géoplateforme** (gratuite, sans clé) est disponible en
contexte pour repérer la parcelle (`GET /ortho?lat=..&lon=..`), et sert aussi de
**source d'analyse** en mode satellite (`POST /analyze_satellite` : `lat`, `lon`,
`zone_m`).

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
├── app.py                 # serveur Flask (/, /analyze, /analyze_satellite, /ortho)
├── templates/index.html   # front (carte Leaflet + upload + résultat annoté)
├── old_checker/
│   ├── geo.py             # Web Mercator, bbox, échelle
│   ├── photo_meta.py      # EXIF/XMP → GPS, altitude, focale, GSD
│   ├── imagery.py         # orthophoto IGN de contexte
│   ├── rules.py           # seuils OLD + verdict
│   ├── vision.py          # analyse Claude vision → constats structurés
│   ├── offline.py         # analyse SANS IA (indice de végétation + zone 50 m)
│   ├── annotate.py        # overlay des constats sur l'image
│   └── report.py          # rapport PDF A4 (fpdf2)
├── examples/
│   ├── analyse_offline.py # analyse locale sans clé API
│   ├── analyse_reelle.py  # analyse Claude vision (nécessite la clé)
│   └── rapport_pdf.py     # génère le rapport A4
└── knowledge/old_rules.md # référentiel OLD (base légale + heuristiques)
```

## Analyse hors-ligne (sans clé API)

Une analyse par **traitement d'image** est disponible sans IA : détection de la
végétation verte (Excess Green), tracé de la **zone des 50 m** à l'échelle réelle
et surlignage de la végétation à traiter, avec indicateurs (couverture végétale,
distance de la végétation la plus proche du bâti).

```bash
# cx cy = position normalisée (0..1) du bâti dans la photo
python examples/analyse_offline.py photo.jpg out/offline.jpg 0.5 0.4
```

## Rapport PDF A4

```bash
python examples/rapport_pdf.py photo.jpg out/rapport_old.pdf 0.5 0.4
```

Produit un rapport A4 : bandeau verdict, vue drone annotée, indicateurs mesurés,
tableau des constats (sévérité, règle, distance, recommandation) et compte rendu.

## Limites (v1)

- Les distances estimées dépendent de la qualité du GSD ; en l'absence d'échelle
  fiable le verdict reste _à vérifier_.
- Les seuils sont **génériques** ; un arrêté préfectoral local peut porter la
  zone à 100 m ou renforcer les règles.
- Outil d'aide à la décision, **ne se substitue pas** à un contrôle réglementaire.

## Licence

MIT (voir `LICENSE`).
