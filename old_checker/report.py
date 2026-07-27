"""Génération d'un rapport de conformité OLD au format PDF A4 (fpdf2)."""
from fpdf import FPDF
from fpdf.fonts import FontFace

SEV_COLOR = {"haute": (220, 38, 38), "moyenne": (234, 179, 8), "basse": (59, 130, 246)}
SEV_LABEL = {"haute": "HAUTE", "moyenne": "MOYENNE", "basse": "BASSE"}
VERDICT_COLOR = {
    "conforme": (22, 163, 74),
    "non conforme": (220, 38, 38),
    "à vérifier": (202, 138, 4),
    "à surveiller": (202, 138, 4),
}

# Remplacements pour rester compatible avec les polices coeur (latin-1)
_SUBST = {
    "→": "->", "≥": ">=", "≤": "<=", "≈": "~",
    "²": "2", "–": "-", "—": "-", "•": "-",
    "…": "...", "·": "-", "€": "EUR", "œ": "oe",
    "’": "'", "“": '"', "”": '"',
}


def _clean(text):
    if text is None:
        return ""
    s = str(text)
    for k, v in _SUBST.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def auto_compte_rendu(findings, offline_stats, verdict):
    """Compte rendu synthétique généré depuis les constats et les indicateurs."""
    n = len(findings)
    hautes = sum(1 for f in findings if f.get("severity") == "haute")
    off = offline_stats or {}
    parts = [
        "La propriete se situe en zone soumise a l'Obligation Legale de "
        "Debroussaillement. Verdict : %s." % verdict,
    ]
    cov = off.get("couverture_vegetale_zone_pct")
    prox = off.get("vegetation_proche_m")
    if cov is not None:
        parts.append("La couverture vegetale mesuree dans la zone des %d m est de %s %%."
                     % (off.get("zone_m", 50), cov))
    if prox is not None:
        parts.append("La vegetation verte la plus proche du bati se situe a environ %s m." % prox)
    if n:
        parts.append("L'analyse identifie %d constat(s)%s a traiter par debroussaillement "
                     "(elagage, espacement des houppiers, mise en discontinuite des strates)."
                     % (n, (" dont %d prioritaire(s)" % hautes) if hautes else ""))
    else:
        parts.append("Aucun element bloquant n'a ete identifie automatiquement ; "
                     "une verification de terrain reste recommandee.")
    return " ".join(parts)


class _PDF(FPDF):
    footer_text = ""

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130)
        self.cell(0, 8, _clean(self.footer_text), align="L")
        self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="R")


def build_report(out_path, ctx):
    """ctx: {titre, date, gps, commune, verdict, image_path, meta{...},
            findings[...], offline{...}, disclaimer}."""
    pdf = _PDF(orientation="P", unit="mm", format="A4")
    pdf.footer_text = "Rapport OLD - aide a la decision, ne se substitue pas a un controle reglementaire."
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.alias_nb_pages()
    pdf.add_page()
    W = pdf.w - 2 * pdf.l_margin

    # --- En-tête -------------------------------------------------------------
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(20, 83, 45)
    pdf.cell(0, 10, _clean(ctx.get("titre", "Rapport de conformite OLD")), ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90)
    pdf.cell(0, 6, _clean("Obligation Legale de Debroussaillement - " + ctx.get("date", "")), ln=1)
    pdf.ln(1)

    # --- Bandeau verdict -----------------------------------------------------
    verdict = ctx.get("verdict", "à vérifier")
    r, g, b = VERDICT_COLOR.get(verdict, (202, 138, 4))
    pdf.set_fill_color(r, g, b)
    pdf.set_text_color(255)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 11, _clean("  VERDICT : " + verdict.upper()), ln=1, fill=True)
    pdf.ln(3)

    # --- Métadonnées ---------------------------------------------------------
    m = ctx.get("meta", {})
    pdf.set_text_color(40)
    pdf.set_font("Helvetica", "", 10)
    lines = []
    if ctx.get("gps"):
        lines.append("Position GPS : " + ctx["gps"] + ("  (" + ctx["commune"] + ")" if ctx.get("commune") else ""))
    if m.get("gsd_m_per_px"):
        lines.append("Echelle : %.1f cm/px  -  emprise au sol %.0f x %.0f m"
                     % (m["gsd_m_per_px"] * 100, m.get("ground_w", 0), m.get("ground_h", 0)))
    if m.get("altitude"):
        lines.append("Altitude de prise de vue : %.0f m  -  zone reglementaire : %d m" % (m["altitude"], m.get("zone_m", 50)))
    for ln in lines:
        pdf.cell(0, 6, _clean(ln), ln=1)
    pdf.ln(2)

    # --- Image annotée -------------------------------------------------------
    if ctx.get("image_path"):
        from PIL import Image
        iw, ih = Image.open(ctx["image_path"]).size
        disp_w = W
        disp_h = disp_w * ih / iw
        pdf.image(ctx["image_path"], x=pdf.l_margin, w=disp_w, h=disp_h)
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(120)
        pdf.ln(1)
        pdf.cell(0, 5, _clean("Vue drone annotee : cercle jaune = zone des 50 m, teinte = vegetation detectee, "
                              "cadres = elements a traiter, trait blanc cote = vegetation la plus proche du bati."), ln=1)
        pdf.ln(2)

    # --- Indicateurs mesurés (offline) --------------------------------------
    off = ctx.get("offline") or {}
    if off:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(20, 83, 45)
        pdf.cell(0, 7, "Indicateurs mesures (analyse d'image)", ln=1)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(40)
        if off.get("couverture_vegetale_zone_pct") is not None:
            pdf.cell(0, 6, _clean("- Couverture vegetale dans la zone des %d m : %s %%"
                                  % (off.get("zone_m", 50), off["couverture_vegetale_zone_pct"])), ln=1)
        if off.get("vegetation_proche_m") is not None:
            pdf.cell(0, 6, _clean("- Vegetation verte la plus proche du bati : ~%s m"
                                  % off["vegetation_proche_m"]), ln=1)
        if off.get("couverture_vegetale_globale_pct") is not None:
            pdf.cell(0, 6, _clean("- Couverture vegetale globale de l'image : %s %%"
                                  % off["couverture_vegetale_globale_pct"]), ln=1)
        pdf.ln(3)

    # --- Tableau des constats ------------------------------------------------
    findings = ctx.get("findings", [])
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(20, 83, 45)
    pdf.cell(0, 7, _clean("Constats (%d)" % len(findings)), ln=1)

    pdf.set_text_color(30)
    pdf.set_font("Helvetica", "", 9)
    heading_style = FontFace(emphasis="BOLD", fill_color=(230, 230, 230))
    with pdf.table(
        col_widths=(6, 15, 12, 55, 12),
        text_align=("CENTER", "CENTER", "CENTER", "LEFT", "CENTER"),
        headings_style=heading_style,
        line_height=5.5,
    ) as table:
        table.row(("#", "Severite", "Regle", "Element / recommandation", "Dist."))
        for i, f in enumerate(findings, 1):
            sev = f.get("severity", "moyenne")
            label = _clean(f.get("label", ""))
            reco = _clean(f.get("recommandation", ""))
            elem = label + (("\nReco : " + reco) if reco else "")
            dist = f.get("distance_estimee_m")
            dist = ("~%s m" % dist) if dist is not None else "-"
            row = table.row()
            row.cell(str(i))
            row.cell(SEV_LABEL.get(sev, sev.upper()),
                     style=FontFace(color=SEV_COLOR.get(sev, (120, 120, 120)), emphasis="BOLD"))
            row.cell(_clean(f.get("rule_id", "")))
            row.cell(elem)
            row.cell(dist)
    pdf.ln(3)

    # --- Compte rendu --------------------------------------------------------
    if ctx.get("compte_rendu"):
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(20, 83, 45)
        pdf.cell(0, 7, "Compte rendu", ln=1)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(40)
        pdf.multi_cell(W, 6, _clean(ctx["compte_rendu"]))
        pdf.ln(2)

    # --- Avertissement -------------------------------------------------------
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(120)
    pdf.multi_cell(W, 4.5, _clean(ctx.get("disclaimer",
        "Seuils generiques (Code forestier). Un arrete prefectoral local peut porter la "
        "zone a 100 m ou renforcer les regles. Les distances sont estimees a partir de "
        "l'echelle de l'image et doivent etre confirmees sur le terrain.")))

    pdf.output(out_path)
    return out_path
