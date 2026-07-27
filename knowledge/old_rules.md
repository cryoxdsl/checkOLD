# Référentiel OLD — Obligation Légale de Débroussaillement

Base : Code forestier (art. L131-10 et suivants, L134-6), arrêtés préfectoraux
départementaux (DFCI). Les valeurs ci-dessous sont les **règles génériques** ;
un arrêté préfectoral local peut renforcer les distances (notamment porter la
zone de 50 m à 100 m). L'app applique les valeurs génériques et le signale.

## 1. Périmètre concerné (où débroussailler)

- **50 m** autour de toute construction, installation ou chantier
  (extensible à **100 m** par arrêté préfectoral).
- **10 m** de part et d'autre des voies privées d'accès (chemins, allées).
- Obligation à la charge du **propriétaire de la construction**, y compris si
  la zone déborde sur le terrain voisin.

## 2. Règles sur les arbres (strate arborée)

| id | Règle | Seuil | Sévérité si non respecté |
|----|-------|-------|--------------------------|
| R1 | Distance houppier ↔ construction (toiture/façade) | ≥ **3 m** | haute |
| R2 | Espacement entre houppiers d'arbres (masses de feuillage) | ≥ **2 à 3 m** | moyenne |
| R3 | Élagage : branches basses supprimées sur une hauteur | **2 m** (ou 1/3 pour jeunes sujets) | moyenne |
| R4 | Branches surplombant la toiture | **aucune** à < 3 m du toit | haute |
| R5 | Arbres morts / dépérissants | **supprimés** | haute |

## 3. Strate arbustive et basse

| id | Règle | Attendu | Sévérité |
|----|-------|---------|----------|
| R6 | Discontinuité verticale (pas d'« échelle de combustible ») | pas de broussailles/arbustes SOUS les houppiers | haute |
| R7 | Débroussaillage de la strate arbustive | arbustes isolés ou espacés, sol dégagé | moyenne |
| R8 | Végétation herbacée sèche | fauchée / maîtrisée | basse |
| R9 | Bois mort, rémanents de coupe, aiguilles/feuilles au sol | évacués | moyenne |

## 4. Éléments bâtis et stockages

| id | Règle | Attendu | Sévérité |
|----|-------|---------|----------|
| R10 | Stockage de matériaux combustibles (bois, gaz) contre la façade | éloigné, non accolé au bâti / à la végétation | haute |
| R11 | Haies denses continues jouxtant le bâti | fragmentées, discontinues | moyenne |

## 5. Ce que l'analyse visuelle (vue nadir drone) doit repérer

Éléments **gênants** typiques, visibles du dessus :
- Couronnes d'arbres qui **touchent ou surplombent le toit** (R1, R4).
- Cimes d'arbres **jointives** formant un couvert continu (R2, R6).
- **Massifs d'arbustes / broussailles denses** collés au bâti ou sous les arbres (R6, R7).
- **Zones de végétation sèche continue** non fauchée (R8).
- **Tas de bois / rémanents** proches du bâti (R9, R10).
- **Haies continues** le long des façades (R11).

## 6. Convention de restitution

Chaque constat renvoyé = { rule_id, label, severity (haute|moyenne|basse),
box [x0,y0,x1,y1] en coordonnées normalisées 0..1 (origine coin haut-gauche),
distance_estimee_m (si l'échelle est connue), recommandation }.

Verdict global : **conforme** (aucun constat de sévérité haute/moyenne) /
**non conforme** (au moins un constat haute) / **à vérifier** (constats moyens/bas
ou échelle inconnue).
