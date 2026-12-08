from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
    Image,
    KeepTogether,
    HRFlowable,
)


VERSION_GENERATEUR = "1.0.0"

POLICE_NORMALE = "ArialUnicode"
POLICE_GRASSE = "ArialUnicode-Bold"

pdfmetrics.registerFont(TTFont(
    POLICE_NORMALE,
    r"C:\Windows\Fonts\Arial.ttf",
))
pdfmetrics.registerFont(TTFont(
    POLICE_GRASSE,
    r"C:\Windows\Fonts\Arialbd.ttf",
))

BLEU_MARINE = colors.HexColor("#16324F")
BLEU = colors.HexColor("#2563EB")
BLEU_CLAIR = colors.HexColor("#EAF2FB")
GRIS = colors.HexColor("#64748B")
GRIS_CLAIR = colors.HexColor("#F1F5F9")
TEXTE = colors.HexColor("#1E293B")
VERT = colors.HexColor("#15803D")
ROUGE = colors.HexColor("#B91C1C")

COULEUR_MPL = "#16324F"


# ============================================================
# OUTILS GENERAUX
# ============================================================

def _est_nombre(valeur: Any) -> bool:
    return (
        isinstance(valeur, (int, float, np.integer, np.floating))
        and not isinstance(valeur, bool)
        and math.isfinite(float(valeur))
    )


def _nombre(valeur: Any, defaut: float = 0.0) -> float:
    if _est_nombre(valeur):
        return float(valeur)
    return defaut


def _texte(valeur: Any, limite: int = 500) -> str:
    if valeur is None:
        return "Non renseigné"

    if isinstance(valeur, (dict, list, tuple)):
        try:
            resultat = json.dumps(
                valeur,
                ensure_ascii=False,
                default=str,
            )
        except (TypeError, ValueError):
            resultat = str(valeur)
    else:
        resultat = str(valeur)

    resultat = resultat.strip()
    if len(resultat) > limite:
        resultat = resultat[:limite] + "…"

    return resultat or "Non renseigné"


def _paragraph(
    valeur: Any,
    style: ParagraphStyle,
    limite: int = 3000,
) -> Paragraph:
    contenu = _texte(valeur, limite)
    contenu = escape(contenu).replace("\n", "<br/>")
    return Paragraph(contenu, style)


def _nettoyer_nom(nom: str) -> str:
    nom = re.sub(r"[^a-zA-Z0-9_-]+", "_", nom)
    return nom.strip("_") or "figure"


def _formater_nombre(valeur: Any, decimales: int = 3) -> str:
    if not _est_nombre(valeur):
        return _texte(valeur, 100)

    nombre = float(valeur)
    if nombre.is_integer():
        return str(int(nombre))

    return f"{nombre:.{decimales}f}"


def _creer_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()

    return {
        "titre_couverture": ParagraphStyle(
            "SensorIQCover",
            parent=base["Title"],
            fontName=POLICE_GRASSE,
            fontSize=25,
            leading=31,
            textColor=BLEU_MARINE,
            alignment=TA_CENTER,
            spaceAfter=18,
        ),
        "sous_titre": ParagraphStyle(
            "SensorIQSubtitle",
            parent=base["Normal"],
            fontName=POLICE_NORMALE,
            fontSize=12,
            leading=18,
            textColor=GRIS,
            alignment=TA_CENTER,
        ),
        "section": ParagraphStyle(
            "SensorIQSection",
            parent=base["Heading1"],
            fontName=POLICE_GRASSE,
            fontSize=15,
            leading=19,
            textColor=BLEU_MARINE,
            spaceBefore=12,
            spaceAfter=9,
            keepWithNext=True,
        ),
        "sous_section": ParagraphStyle(
            "SensorIQSubsection",
            parent=base["Heading2"],
            fontName=POLICE_GRASSE,
            fontSize=11,
            leading=14,
            textColor=BLEU,
            spaceBefore=9,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "normal": ParagraphStyle(
            "SensorIQNormal",
            parent=base["BodyText"],
            fontName=POLICE_NORMALE,
            fontSize=9,
            leading=13,
            textColor=TEXTE,
            alignment=TA_LEFT,
            spaceAfter=5,
        ),
        "petit": ParagraphStyle(
            "SensorIQSmall",
            parent=base["BodyText"],
            fontName=POLICE_NORMALE,
            fontSize=7.5,
            leading=10,
            textColor=GRIS,
        ),
        "tableau": ParagraphStyle(
            "SensorIQTable",
            parent=base["BodyText"],
            fontName=POLICE_NORMALE,
            fontSize=7.5,
            leading=10,
            textColor=TEXTE,
        ),
        "tableau_entete": ParagraphStyle(
            "SensorIQTableHeader",
            parent=base["BodyText"],
            fontName=POLICE_GRASSE,
            fontSize=7.5,
            leading=10,
            textColor=colors.white,
        ),
        "centre": ParagraphStyle(
            "SensorIQCenter",
            parent=base["BodyText"],
            fontName=POLICE_NORMALE,
            fontSize=9,
            leading=13,
            alignment=TA_CENTER,
            textColor=TEXTE,
        ),
    }


def _tableau(
    donnees: list[list[Any]],
    largeurs: list[float] | None = None,
    repetition: int = 1,
) -> Table:
    if not donnees:
        donnees = [["Information", "Aucune donnée disponible"]]

    table = Table(
        donnees,
        colWidths=largeurs,
        repeatRows=repetition,
        hAlign="LEFT",
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU_MARINE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            GRIS_CLAIR,
        ]),
    ]))

    return table


def _tableau_paires(
    dictionnaire: dict,
    styles: dict,
) -> Table:
    lignes = [[
        _paragraph("Indicateur", styles["tableau_entete"]),
        _paragraph("Valeur", styles["tableau_entete"]),
    ]]

    for cle, valeur in dictionnaire.items():
        lignes.append([
            _paragraph(cle, styles["tableau"]),
            _paragraph(valeur, styles["tableau"], 1000),
        ])

    return _tableau(lignes, [6 * cm, 10 * cm])


def _ajouter_section(
    elements: list,
    titre: str,
    styles: dict,
) -> None:
    elements.append(Paragraph(escape(titre), styles["section"]))


def _ajouter_texte(
    elements: list,
    valeur: Any,
    styles: dict,
) -> None:
    if valeur is None:
        return

    if isinstance(valeur, list):
        for item in valeur:
            elements.append(
                Paragraph(
                    "• " + escape(_texte(item, 2000)),
                    styles["normal"],
                )
            )
    else:
        elements.append(_paragraph(valeur, styles["normal"], 3000))



def _ajouter_figure(
    elements: list,
    figures: list[dict],
    dossier_figures: Path,
    nom: str,
    titre: str,
    legende: str,
    configuration: dict,
    createur,
) -> None:
    chemin = dossier_figures / f"{_nettoyer_nom(nom)}.png"

    try:
        figure = createur()
        if figure is None:
            return

        figure.tight_layout()
        figure.savefig(
            chemin,
            dpi=180,
            bbox_inches="tight",
            facecolor="white",
        )
        plt.close(figure)

        if not chemin.exists() or chemin.stat().st_size == 0:
            return

        # Regrouper le titre, le graphique et sa légende
        bloc_figure = [
            Paragraph(escape(titre), _STYLES["sous_section"]),
            Image(
                str(chemin),
                width=16 * cm,
                height=8.5 * cm,
                kind="proportional",
            ),
        ]

        if legende:
            bloc_figure.append(
                Paragraph(escape(legende), _STYLES["petit"])
            )

        bloc_figure.append(Spacer(1, 0.25 * cm))

        elements.append(KeepTogether(bloc_figure))

        figures.append({
            "type_figure": nom,
            "titre": titre,
            "legende": legende or None,
            "chemin_fichier": str(chemin.resolve()),
            "configuration": configuration,
            "ordre": len(figures),
        })

    except Exception:
        plt.close("all")
        raise



# Styles utilisés par les fonctions de génération de graphiques.
_STYLES = _creer_styles()


# ============================================================
# GRAPHIQUES : ANALYSE EXPLORATOIRE
# ============================================================

def _graphique_distribution(comptages, bornes, titre):
    comptages = list(comptages or [])
    bornes = list(bornes or [])

    if not comptages or len(bornes) != len(comptages) + 1:
        return None

    valeurs = [_nombre(v) for v in comptages]
    centres = [
        (_nombre(bornes[i]) + _nombre(bornes[i + 1])) / 2
        for i in range(len(comptages))
    ]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(
        range(len(valeurs)),
        valeurs,
        color=COULEUR_MPL,
        edgecolor="white",
    )
    ax.set_xticks(range(len(centres)))
    ax.set_xticklabels(
        [f"{v:.3g}" for v in centres],
        rotation=30,
        ha="right",
    )
    ax.set_title(titre)
    ax.set_xlabel("Centre de classe")
    ax.set_ylabel("Effectif")
    ax.grid(axis="y", alpha=0.2)

    return fig


def _graphique_correlations(correlations):
    if not isinstance(correlations, dict) or not correlations:
        return None

    variables = list(correlations.keys())
    matrice = []

    for variable in variables:
        ligne = correlations.get(variable, {})
        if not isinstance(ligne, dict):
            return None

        matrice.append([
            _nombre(ligne.get(v), float("nan"))
            for v in variables
        ])

    matrice = np.array(matrice, dtype=float)

    if matrice.size == 0 or not np.isfinite(matrice).any():
        return None

    fig, ax = plt.subplots(
        figsize=(max(6, len(variables) * 1.1), max(5, len(variables) * 0.9))
    )
    image = ax.imshow(matrice, cmap="coolwarm", vmin=-1, vmax=1)

    ax.set_xticks(range(len(variables)))
    ax.set_yticks(range(len(variables)))
    ax.set_xticklabels(variables, rotation=45, ha="right")
    ax.set_yticklabels(variables)

    for i in range(len(variables)):
        for j in range(len(variables)):
            valeur = matrice[i, j]
            if np.isfinite(valeur):
                ax.text(
                    j,
                    i,
                    f"{valeur:.2f}",
                    ha="center",
                    va="center",
                    fontsize=8,
                )

    ax.set_title("Matrice de corrélation")
    fig.colorbar(image, ax=ax, label="Coefficient")
    return fig


# ============================================================
# GRAPHIQUES : AUTRES ANALYSES
# ============================================================

def _graphique_barres(valeurs, titre, etiquette_x, etiquette_y):
    if not valeurs:
        return None

    etiquettes = [str(k) for k in valeurs.keys()]
    nombres = [_nombre(v) for v in valeurs.values()]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(etiquettes, nombres, color=COULEUR_MPL)
    ax.set_title(titre)
    ax.set_xlabel(etiquette_x)
    ax.set_ylabel(etiquette_y)
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", alpha=0.2)

    return fig


def _graphique_scores(scores):
    valeurs = [
        _nombre(obs.get("donnees_derivees", {}).get("score_anomalie"))
        for obs in scores
        if _est_nombre(
            (obs.get("donnees_derivees") or {}).get("score_anomalie")
        )
    ]

    if len(valeurs) < 2:
        return None

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(
        valeurs,
        bins=min(20, max(5, int(math.sqrt(len(valeurs))))),
        color=COULEUR_MPL,
        edgecolor="white",
    )
    ax.set_title("Distribution des scores d'atypicité")
    ax.set_xlabel("Score d'anomalie")
    ax.set_ylabel("Nombre d'observations")
    ax.grid(axis="y", alpha=0.2)

    return fig


def _graphique_probabilites(observations):
    valeurs = []

    for obs in observations:
        derivees = obs.get("donnees_derivees") or {}
        valeur = derivees.get("probabilite_maximale")

        if _est_nombre(valeur):
            valeurs.append(float(valeur))

    if not valeurs:
        return None

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(
        valeurs,
        bins=min(10, max(3, len(set(valeurs)))),
        range=(0, 1),
        color=COULEUR_MPL,
        edgecolor="white",
    )
    ax.set_title("Distribution des probabilités maximales")
    ax.set_xlabel("Probabilité maximale")
    ax.set_ylabel("Nombre d'observations")
    ax.grid(axis="y", alpha=0.2)

    return fig


def _graphique_matrice_confusion(matrice):
    try:
        tableau = np.asarray(matrice, dtype=float)
    except (TypeError, ValueError):
        return None

    if (
        tableau.ndim != 2
        or tableau.shape[0] == 0
        or tableau.shape[1] == 0
        or not np.isfinite(tableau).all()
    ):
        return None

    fig, ax = plt.subplots(figsize=(6, 5))
    image = ax.imshow(tableau, cmap="Blues")

    ax.set_title("Matrice de confusion")
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Classe réelle")

    for i in range(tableau.shape[0]):
        for j in range(tableau.shape[1]):
            ax.text(
                j,
                i,
                str(int(tableau[i, j])),
                ha="center",
                va="center",
            )

    fig.colorbar(image, ax=ax)
    return fig


def _graphique_avant_apres(qualite):
    avant = qualite.get("valeurs_manquantes_avant")
    apres = qualite.get("valeurs_manquantes_apres")

    if not (_est_nombre(avant) and _est_nombre(apres)):
        return None

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(
        ["Avant préparation", "Après préparation"],
        [avant, apres],
        color=[GRIS_MPL, COULEUR_MPL],
    )
    ax.set_title("Valeurs manquantes avant et après préparation")
    ax.set_ylabel("Nombre de valeurs manquantes")
    ax.grid(axis="y", alpha=0.2)

    return fig


GRIS_MPL = "#94A3B8"


# ============================================================
# SECTIONS DU RAPPORT
# ============================================================

def _section_identification(execution, styles):
    elements = []
    _ajouter_section(elements, "Identification de l'exécution", styles)

    champs = [
        ("Identifiant", execution.get("id")),
        ("Type d'analyse", execution.get("type_analyse")),
        ("Fichier source", execution.get("nom_fichier")),
        ("Statut", execution.get("statut")),
        ("Date de début", execution.get("date_debut")),
        ("Date de fin", execution.get("date_fin")),
        ("Durée (secondes)", execution.get("duree_secondes")),
        ("Nombre d'observations", execution.get("nombre_observations")),
        ("Empreinte source", execution.get("empreinte_source")),
    ]

    lignes = [[
        _paragraph("Champ", styles["tableau_entete"]),
        _paragraph("Valeur", styles["tableau_entete"]),
    ]]

    for cle, valeur in champs:
        if valeur is not None:
            lignes.append([
                _paragraph(cle, styles["tableau"]),
                _paragraph(valeur, styles["tableau"]),
            ])

    elements.append(_tableau(lignes, [5 * cm, 11 * cm]))
    return elements


def _section_variables(execution, styles):
    variables = execution.get("variables") or []
    elements = []
    _ajouter_section(elements, "Variables enregistrées", styles)

    if not variables:
        _ajouter_texte(elements, "Aucune variable n'a été enregistrée.", styles)
        return elements

    entetes = [
        "Variable", "Type", "Num.", "Temp.",
        "Manq.", "Uniques", "Retenue"
    ]
    lignes = [[_paragraph(v, styles["tableau_entete"]) for v in entetes]]

    for variable in variables:
        lignes.append([
            _paragraph(variable.get("nom_variable", "Non renseigné"), styles["tableau"]),
            _paragraph(variable.get("type_detecte", "Non renseigné"), styles["tableau"]),
            _paragraph("Oui" if variable.get("est_numerique") else "Non", styles["tableau"]),
            _paragraph("Oui" if variable.get("est_temporelle") else "Non", styles["tableau"]),
            _paragraph(variable.get("nombre_manquants", 0), styles["tableau"]),
            _paragraph(variable.get("nombre_valeurs_uniques", "Non renseigné"), styles["tableau"]),
            _paragraph("Oui" if variable.get("est_selectionnee") else "Non", styles["tableau"]),
        ])

    largeurs = [
        3.4 * cm, 2.4 * cm, 1.5 * cm, 1.5 * cm,
        1.5 * cm, 2.0 * cm, 1.7 * cm
    ]
    elements.append(_tableau(lignes, largeurs))
    return elements

def _section_modeles(execution, styles):
    elements = []
    modeles = execution.get("modeles") or []

    _ajouter_section(elements, "Modèles et performances", styles)

    if not modeles:
        _ajouter_texte(
            elements,
            "Aucun modèle n'est associé à cette exécution.",
            styles,
        )
        return elements

    for index, modele in enumerate(modeles, start=1):
        elements.append(Paragraph(
            f"Modèle {index} : {escape(_texte(modele.get('algorithme')))}",
            styles["sous_section"],
        ))

        informations = {
            "Algorithme": modele.get("algorithme"),
            "Version": modele.get("version_modele"),
            "Type d'apprentissage": modele.get("type_apprentissage"),
            "Rôle": modele.get("role_modele"),
        }

        elements.append(_tableau_paires(
            {k: v for k, v in informations.items() if v is not None},
            styles,
        ))

        metriques = modele.get("metriques") or {}
        if metriques:
            elements.append(Spacer(1, 0.15 * cm))
            elements.append(Paragraph("Métriques enregistrées", styles["sous_section"]))
            elements.append(_tableau_paires(metriques, styles))

        metadonnees = modele.get("metadonnees") or {}
        matrice = metadonnees.get("matrice_confusion")

        if matrice is not None:
            elements.append(Spacer(1, 0.2 * cm))
            elements.append(Paragraph(
                "Matrice de confusion : les valeurs sont présentées telles qu'enregistrées.",
                styles["petit"],
            ))

        rapport = metadonnees.get("rapport_classification")
        if rapport:
            elements.append(Paragraph(
                "Rapport de classification",
                styles["sous_section"],
            ))
            elements.append(_paragraph(rapport, styles["petit"], 5000))

    return elements


def _section_qualite(execution, styles):
    elements = []
    _ajouter_section(elements, "Qualité des données", styles)

    qualite = execution.get("qualite") or {}

    if not qualite:
        _ajouter_texte(
            elements,
            "Aucune mesure de qualité enregistrée.",
            styles,
        )
        return elements

    qualite_formatee = {}

    for cle, valeur in qualite.items():
        if cle.startswith("taux_") and isinstance(
            valeur, (int, float, np.number)
        ):
            if np.isfinite(float(valeur)):
                valeur = f"{float(valeur):.2f} %".replace(".", ",")
            else:
                valeur = "Non disponible"

        elif isinstance(valeur, (float, np.floating)):
            if np.isfinite(float(valeur)):
                valeur = f"{float(valeur):.4f}".rstrip("0").rstrip(".")
                valeur = valeur.replace(".", ",")
            else:
                valeur = "Non disponible"

        qualite_formatee[cle] = valeur

    elements.append(_tableau_paires(qualite_formatee, styles))

    return elements


def _section_parametres(execution, styles):
    elements = []
    _ajouter_section(elements, "Paramètres de l'analyse", styles)

    parametres = execution.get("parametres") or {}

    if parametres:
        elements.append(_tableau_paires(parametres, styles))
    else:
        _ajouter_texte(elements, "Aucun paramètre détaillé enregistré.", styles)

    return elements



def _section_observations(execution, styles, limite=30):
    elements = []
    observations = execution.get("observations") or []

    _ajouter_section(elements, "Observations d\u00e9taill\u00e9es", styles)

    if not observations:
        _ajouter_texte(
            elements,
            "Aucune observation d\u00e9taill\u00e9e n'a \u00e9t\u00e9 enregistr\u00e9e.",
            styles,
        )
        return elements

    cles_source = set()
    cles_derivees = set()

    for obs in observations:
        cles_source.update(
            (obs.get("donnees_source") or {}).keys()
        )
        cles_derivees.update(
            (obs.get("donnees_derivees") or {}).keys()
        )

    variables = sorted(
        cles_source | cles_derivees,
        key=lambda cle: str(cle).casefold(),
    )

    def formater_cellule(valeur):
        if valeur is None:
            return "?"

        if isinstance(valeur, (bool, np.bool_)):
            return "Oui" if valeur else "Non"

        if isinstance(valeur, (int, float, np.number)):
            nombre = float(valeur)

            if not np.isfinite(nombre):
                return "?"

            return f"{nombre:.4f}".rstrip("0").rstrip(".")

        return _texte(valeur, 32)

    observations_affichees = observations[:limite]

    if not variables:
        _ajouter_texte(
            elements,
            "Aucune variable d\u00e9taill\u00e9e n'est disponible pour ces observations.",
            styles,
        )

    else:
        taille_groupe = 2
        largeur_totale = 16 * cm
        largeur_fixes = [1.2 * cm, 4.0 * cm]

        for debut in range(0, len(variables), taille_groupe):
            groupe_variables = variables[
                debut:debut + taille_groupe
            ]

            colonnes_groupe = []
            plages_variables = []

            for cle in groupe_variables:
                debut_colonne = len(colonnes_groupe) + 2

                colonnes_groupe.append(("Source", cle))
                colonnes_groupe.append(
                    ("Apr\u00e8s pr\u00e9paration", cle)
                )

                fin_colonne = len(colonnes_groupe) + 1

                plages_variables.append(
                    (cle, debut_colonne, fin_colonne)
                )

            titre_groupe = None

            if len(variables) > taille_groupe:
                fin = debut + len(groupe_variables)

                titre_groupe = _paragraph(
                    (
                        f"Variables {debut + 1} \u00e0 {fin} "
                        f"sur {len(variables)}"
                    ),
                    styles["normal"],
                    3000,
                )

            entete_variables = [
                _paragraph("N\u00b0", styles["tableau_entete"]),
                _paragraph("Partition", styles["tableau_entete"]),
            ]

            entete_origines = ["", ""]

            for cle, debut_colonne, fin_colonne in plages_variables:
                libelle = str(cle).replace("_", " ").strip()

                entete_variables.append(
                    _paragraph(
                        libelle,
                        styles["tableau_entete"],
                        150,
                    )
                )

                nombre_colonnes = fin_colonne - debut_colonne + 1

                for _ in range(nombre_colonnes - 1):
                    entete_variables.append("")

                for origine, cle_colonne in colonnes_groupe:
                    if cle_colonne == cle:
                        entete_origines.append(
                            _paragraph(
                             origine,
                            styles["tableau_entete"],
                            150,
                            )
                        )

            lignes = [
                entete_variables,
                entete_origines,
            ]

            style_partition = ParagraphStyle(
                "observations_partition",
                parent=styles["tableau"],
                splitLongWords=0,
            )

            for obs in observations_affichees:
                source = obs.get("donnees_source") or {}
                derivees = obs.get("donnees_derivees") or {}

                ligne = [
                    formater_cellule(
                        obs.get("numero_ligne", "")
                    ),
                    formater_cellule(
                        obs.get("partition_donnees", "")
                    ),
                ]

                for origine, cle in colonnes_groupe:
                    donnees = (
                        source
                        if origine == "Source"
                        else derivees
                    )

                    if cle in donnees:
                        valeur = formater_cellule(donnees[cle])
                    else:
                        valeur = "\u2014"

                    ligne.append(valeur)

                lignes.append([
                    _paragraph(
                        valeur,
                        (
                            style_partition
                            if index == 1
                            else styles["tableau"]
                        ),
                    )
                    for index, valeur in enumerate(ligne)
                ])

            largeur_disponible = largeur_totale - sum(largeur_fixes)

            if len(colonnes_groupe) == 1:
                largeur_variable = min(6 * cm, largeur_disponible)
            else:
                largeur_variable = (
                    largeur_disponible / len(colonnes_groupe)
                )

            largeurs = (
                largeur_fixes
                + [largeur_variable] * len(colonnes_groupe)
            )

            regles = [
                ("BACKGROUND", (0, 0), (-1, 1), BLEU_MARINE),
                ("TEXTCOLOR", (0, 0), (-1, 1), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35,
                 colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 2), (-1, -1), [
                    colors.white,
                    GRIS_CLAIR,
                ]),
                ("SPAN", (0, 0), (0, 1)),
                ("SPAN", (1, 0), (1, 1)),
            ]

            for cle, debut_colonne, fin_colonne in plages_variables:
                regles.append(
                    (
                        "SPAN",
                        (debut_colonne, 0),
                        (fin_colonne, 0),
                    )
                )

            table = Table(
                lignes,
                colWidths=largeurs,
                repeatRows=2,
                hAlign="LEFT",
            )

            table.setStyle(TableStyle(regles))

            if titre_groupe is not None:
                elements.append(
                    KeepTogether([titre_groupe, table])
                )
            else:
                elements.append(table)

    if len(observations) > limite:
        _ajouter_texte(
            elements,
            (
                f"Affichage limit\u00e9 aux {limite} premi\u00e8res observations "
                f"sur {len(observations)} enregistr\u00e9es."
            ),
            styles,
        )

    return elements


def _section_synthese(execution, styles):
    elements = []
    synthese = execution.get("synthese") or {}

    _ajouter_section(elements, "Synthèse et interprétation", styles)

    champs = [
        ("Résumé exécutif", "resume_executif"),
        ("Méthodologie", "methodologie"),
        ("Interprétation", "interpretation"),
        ("Limites", "limites"),
        ("Recommandations", "recommandations"),
        ("Conclusion", "conclusion"),
    ]

    for titre, cle in champs:
        valeur = synthese.get(cle)

        if valeur:
            elements.append(Paragraph(escape(titre), styles["sous_section"]))
            _ajouter_texte(elements, valeur, styles)

    return elements


def _section_annexes(execution, styles):
    elements = []
    synthese = execution.get("synthese") or {}
    annexes = synthese.get("annexes") or []
    qualite = execution.get("qualite") or {}
    type_analyse = execution.get("type_analyse")

    _ajouter_section(elements, "Annexes", styles)

    libelles = {
        "algorithme": "Algorithme",
        "cible": "Variable cible",
        "classes": "Classes d\u00e9tect\u00e9es",
        "nombre_observations_persistantes": "Observations enregistr\u00e9es",
        "nombre_observations_total": "Observations au total",
        "observations_non_persistees": "Observations non persist\u00e9es",
        "probabilites_disponibles": "Probabilit\u00e9s disponibles",
        "repartition_predictions": "R\u00e9partition des pr\u00e9dictions",
        "variables_selectionnees": "Variables s\u00e9lectionn\u00e9es",
        "variables_utilisees": "Variables utilis\u00e9es",
        "version_modele": "Version du mod\u00e8le",
        "versions_modeles": "Versions des mod\u00e8les",
    }

    marqueurs_pretraitement = {
        "Statistiques descriptives avant et apr\u00e8s pr\u00e9paration.",
        "Profil d\u00e9taill\u00e9 des transformations par variable.",
        "Observations sources et pr\u00e9par\u00e9es conserv\u00e9es dans le r\u00e9f\u00e9rentiel.",
    }

    annexe_ajoutee = False

    for index, annexe in enumerate(annexes, start=1):
        if (
            type_analyse == "pretraitement"
            and isinstance(annexe, str)
            and annexe in marqueurs_pretraitement
        ):
            continue

        if isinstance(annexe, dict):
            _ajouter_section(
                elements,
                f"Informations compl\u00e9mentaires \u2014 Annexe {index}",
                styles
            )

            lignes = [[
                _paragraph("Information", styles["tableau_entete"]),
                _paragraph("Valeur", styles["tableau_entete"])
            ]]

            for cle, valeur in annexe.items():
                libelle = libelles.get(
                    cle,
                    cle.replace("_", " ").capitalize()
                )

                if isinstance(valeur, (list, tuple)):
                    valeur_affichee = ", ".join(str(v) for v in valeur)
                elif isinstance(valeur, dict):
                    valeur_affichee = "; ".join(
                        f"{k} : {v}" for k, v in valeur.items()
                    )
                elif valeur is None:
                    valeur_affichee = "Non renseign\u00e9"
                else:
                    valeur_affichee = str(valeur)

                lignes.append([
                    _paragraph(libelle, styles["tableau"]),
                    _paragraph(
                        _texte(valeur_affichee, 500),
                        styles["tableau"]
                    )
                ])

            elements.append(
                _tableau(lignes, [5 * cm, 11 * cm])
            )
            annexe_ajoutee = True

        else:
            _ajouter_texte(elements, _texte(annexe, 500), styles)
            annexe_ajoutee = True

    if type_analyse == "pretraitement":
        cles_tracabilite = (
            "nombre_observations",
            "observations_persistees",
            "limite_persistance",
        )

        if any(cle in qualite for cle in cles_tracabilite):
            total = qualite.get("nombre_observations")
            persistees = qualite.get("observations_persistees")
            limite = qualite.get("limite_persistance")

            def formater_compte(valeur):
                if valeur is None:
                    return "Non disponible"
                if isinstance(valeur, bool):
                    return "Non disponible"
                if not isinstance(valeur, (int, float)):
                    return "Non disponible"
                return str(valeur)

            if (
                isinstance(total, (int, float))
                and not isinstance(total, bool)
                and isinstance(persistees, (int, float))
                and not isinstance(persistees, bool)
            ):
                non_persistees = max(0, total - persistees)
                valeur_non_persistees = formater_compte(non_persistees)
            else:
                valeur_non_persistees = "Non disponible"

            _ajouter_section(
                elements,
                "Tra\u00e7abilit\u00e9 et persistance des donn\u00e9es",
                styles
            )

            lignes = [[
                _paragraph("Indicateur", styles["tableau_entete"]),
                _paragraph("Valeur", styles["tableau_entete"])
            ]]

            indicateurs = [
                ("Observations trait\u00e9es", formater_compte(total)),
                ("Observations persist\u00e9es", formater_compte(persistees)),
                ("Limite de persistance", formater_compte(limite)),
                ("Observations non persist\u00e9es", valeur_non_persistees),
            ]

            for libelle, valeur in indicateurs:
                lignes.append([
                    _paragraph(libelle, styles["tableau"]),
                    _paragraph(valeur, styles["tableau"])
                ])

            elements.append(
                _tableau(lignes, [5 * cm, 11 * cm])
            )
            annexe_ajoutee = True

    if not annexe_ajoutee:
        _ajouter_texte(
            elements,
            "Aucune annexe suppl\u00e9mentaire n'a \u00e9t\u00e9 enregistr\u00e9e.",
            styles
        )

    return elements

def _ajouter_resultats_complementaires_eda(
    execution, statistiques, elements, styles
):
    """Ajoute les distributions, les corrélations et leur interprétation."""

    # 1. Distributions : intervalles et effectifs
    distributions = statistiques.get("distributions") or {}

    if distributions:
        _ajouter_section(
            elements,
            "Distributions et effectifs par intervalle",
            styles,
        )

        for variable, distribution in distributions.items():
            comptages = distribution.get("comptages") or []
            bornes = distribution.get("bornes") or []

            if not comptages or len(bornes) != len(comptages) + 1:
                continue

            elements.append(
                Paragraph(
                    escape(f"Distribution de {variable}"),
                    styles["sous_section"],
                )
            )

            lignes = [[
                _paragraph("Intervalle", styles["tableau_entete"]),
                _paragraph("Effectif", styles["tableau_entete"]),
            ]]

            for index, effectif in enumerate(comptages):
                intervalle = (
                    f"{_formater_nombre(bornes[index])} à "
                    f"{_formater_nombre(bornes[index + 1])}"
                )

                lignes.append([
                    _paragraph(intervalle, styles["tableau"]),
                    _paragraph(str(effectif), styles["tableau"]),
                ])

            elements.append(_tableau(lignes))

    # 2. Corrélations : tableau des coefficients par paire
    correlations = statistiques.get("correlations") or {}
    variables = [
        variable
        for variable, valeurs in correlations.items()
        if isinstance(valeurs, dict)
    ]

    associations_fortes = []
    lignes_correlations = [[
        _paragraph("Variable 1", styles["tableau_entete"]),
        _paragraph("Variable 2", styles["tableau_entete"]),
        _paragraph("Coefficient r", styles["tableau_entete"]),
    ]]

    for i, variable_1 in enumerate(variables):
        for variable_2 in variables[i + 1:]:
            valeur = correlations[variable_1].get(variable_2)

            if not _est_nombre(valeur):
                continue

            coefficient = _nombre(valeur)

            lignes_correlations.append([
                _paragraph(variable_1, styles["tableau"]),
                _paragraph(variable_2, styles["tableau"]),
                _paragraph(
                    _formater_nombre(coefficient),
                    styles["tableau"],
                ),
            ])

            if abs(coefficient) >= 0.70:
                associations_fortes.append(
                    (variable_1, variable_2, coefficient)
                )

    if len(lignes_correlations) > 1:
        _ajouter_section(
            elements,
            "Matrice de corrélation : valeurs numériques",
            styles,
        )
        elements.append(_tableau(lignes_correlations))

        # 3. Interprétation descriptive prudente
        elements.append(
            Paragraph(
                "Lecture descriptive des corrélations",
                styles["sous_section"],
            )
        )

        nombre_observations = (
            execution.get("nombre_observations")
            or statistiques.get("nombre_observations")
        )

        if associations_fortes:
            for variable_1, variable_2, coefficient in associations_fortes:
                if coefficient < 0:
                    sens = "négative"
                else:
                    sens = "positive"

                phrase = (
                    f"Une association linéaire {sens} forte est observée "
                    f"entre {variable_1} et {variable_2} "
                    f"(r = {_formater_nombre(coefficient)})."
                )
                _ajouter_texte(elements, phrase, styles)
        else:
            _ajouter_texte(
                elements,
                "Aucune association linéaire forte "
                "(seuil descriptif |r| >= 0,70) n'a été relevée "
                "dans les coefficients disponibles.",
                styles,
            )

        if nombre_observations is not None:
            reserve = (
                f"Cette analyse repose sur {nombre_observations} "
                "observation(s). "
            )
        else:
            reserve = "La taille de l'échantillon n'est pas renseignée. "

        reserve += (
            "Ces coefficients décrivent uniquement les données analysées. "
            "Ils ne démontrent pas une relation de causalité et leur "
            "interprétation doit tenir compte de la taille et de la "
            "représentativité de l'échantillon."
        )

        _ajouter_texte(elements, reserve, styles)



def _generer_graphiques_eda(execution, elements, figures, dossier):
    statistiques = execution.get("statistiques") or {}

    distributions = statistiques.get("distributions") or {}

    for variable, distribution in distributions.items():
        if not isinstance(distribution, dict):
            continue

        comptages = distribution.get("comptages")
        bornes = distribution.get("bornes")

        _ajouter_figure(
            elements,
            figures,
            dossier,
            f"distribution_{variable}",
            f"Distribution de {variable}",
            "Effectifs par intervalle, calculés lors de l'analyse exploratoire.",
            {"variable": variable, "comptages": comptages, "bornes": bornes},
            lambda c=comptages, b=bornes, v=variable: _graphique_distribution(
                c, b, f"Distribution de {v}"
            ),
        )

    correlations = statistiques.get("correlations")

    if correlations:
        _ajouter_figure(
            elements,
            figures,
            dossier,
            "matrice_correlations",
            "Matrice de corrélation",
            "Coefficients de corrélation enregistrés dans l'analyse exploratoire.",
            {"variables": list(correlations.keys())},
            lambda: _graphique_correlations(correlations),
        )

def _section_statistiques_pretraitement(statistiques, styles):
    elements = []

    statistiques_avant = statistiques.get("statistiques_avant") or {}
    statistiques_apres = statistiques.get("statistiques_apres") or {}

    variables = list(dict.fromkeys(
        list(statistiques_avant.keys()) +
        list(statistiques_apres.keys())
    ))

    if not variables:
        return elements

    _ajouter_section(
        elements,
        "Évolution des statistiques avant et après préparation",
        styles,
    )

    for variable in variables:
        avant = statistiques_avant.get(variable) or {}
        apres = statistiques_apres.get(variable) or {}

        elements.append(
            Paragraph(
                escape(f"Variable : {variable}"),
                styles["sous_section"],
            )
        )

        type_variable = avant.get("type") or apres.get("type") or ""

        if type_variable == "numerique":
            indicateurs = [
                ("Observations non manquantes", "non_manquantes"),
                ("Valeurs manquantes", "manquantes"),
                ("Moyenne", "moyenne"),
                ("Médiane", "mediane"),
                ("Écart-type", "ecart_type"),
                ("Minimum", "minimum"),
                ("Maximum", "maximum"),
            ]
        else:
            indicateurs = [
                ("Observations non manquantes", "non_manquantes"),
                ("Valeurs manquantes", "manquantes"),
                ("Modalité dominante", "modalite_dominante"),
                ("Modalités uniques", "modalites_uniques"),
            ]

        lignes = [[
            _paragraph("Indicateur", styles["tableau_entete"]),
            _paragraph("Avant", styles["tableau_entete"]),
            _paragraph("Après", styles["tableau_entete"]),
        ]]

        for libelle, cle in indicateurs:
            valeur_avant = avant.get(cle)
            valeur_apres = apres.get(cle)

            if cle in ("moyenne", "mediane", "ecart_type", "minimum", "maximum"):
                valeur_avant = (
                    _formater_nombre(valeur_avant)
                    if _est_nombre(valeur_avant) else "—"
                )
                valeur_apres = (
                    _formater_nombre(valeur_apres)
                    if _est_nombre(valeur_apres) else "—"
                )
            else:
                valeur_avant = _texte(valeur_avant) if valeur_avant is not None else "—"
                valeur_apres = _texte(valeur_apres) if valeur_apres is not None else "—"

            lignes.append([
                _paragraph(libelle, styles["tableau"]),
                _paragraph(valeur_avant, styles["tableau"]),
                _paragraph(valeur_apres, styles["tableau"]),
            ])

        elements.append(_tableau(
            lignes,
            [7 * cm, 4.5 * cm, 4.5 * cm],
        ))

    normalisation = statistiques.get("normalisation")
    colonnes_normalisees = statistiques.get("colonnes_normalisees") or []

    if normalisation and colonnes_normalisees:
        _ajouter_texte(
            elements,
            (
                f"Normalisation appliquée : {normalisation}. "
                f"Variables concernées : {', '.join(colonnes_normalisees)}."
            ),
            styles,
        )

    return elements



def _generer_graphiques_pretraitement(execution, elements, figures, dossier):
    qualite = execution.get("qualite") or {}

    if (
        _est_nombre(qualite.get("valeurs_manquantes_avant"))
        and _est_nombre(qualite.get("valeurs_manquantes_apres"))
    ):
        _ajouter_figure(
            elements,
            figures,
            dossier,
            "valeurs_manquantes_avant_apres",
            "Évolution des valeurs manquantes",
            "Comparaison des effectifs de valeurs manquantes avant et après préparation.",
            {
                "avant": qualite.get("valeurs_manquantes_avant"),
                "apres": qualite.get("valeurs_manquantes_apres"),
            },
            lambda: _graphique_avant_apres(qualite),
        )


def _generer_graphiques_supervise(execution, elements, figures, dossier):
    for index, modele in enumerate(execution.get("modeles") or []):
        metriques = modele.get("metriques") or {}
        metriques_graphiques = {
            cle: valeur
            for cle, valeur in metriques.items()
            if cle in ("accuracy", "precision", "recall", "f1")
            and _est_nombre(valeur)
        }

        if metriques_graphiques:
            _ajouter_figure(
                elements,
                figures,
                dossier,
                f"metriques_modele_{index + 1}",
                f"Métriques du modèle {modele.get('algorithme', index + 1)}",
                "Valeurs des métriques enregistrées. Échelle conservée telle quelle.",
                metriques_graphiques,
                lambda m=metriques_graphiques: _graphique_barres(
                    m, "Métriques de classification", "Métrique", "Valeur"
                ),
            )

        metadonnees = modele.get("metadonnees") or {}
        matrice = metadonnees.get("matrice_confusion")

        if matrice is not None:
            _ajouter_figure(
                elements,
                figures,
                dossier,
                f"matrice_confusion_{index + 1}",
                f"Matrice de confusion - {modele.get('algorithme', '')}",
                "Matrice de confusion issue des métadonnées du modèle.",
                {"matrice_confusion": matrice},
                lambda m=matrice: _graphique_matrice_confusion(m),
            )


def _generer_graphiques_non_supervise(execution, elements, figures, dossier):
    observations = execution.get("observations") or []

    comptages = {"Normales": 0, "Anomalies": 0}

    for obs in observations:
        detection = (obs.get("donnees_derivees") or {}).get("detection")

        if detection is None:
            continue

        valeur = str(detection).strip().lower()

        if valeur in ("1", "true", "anomalie", "anormal", "outlier"):
            comptages["Anomalies"] += 1
        elif valeur in ("0", "false", "normal", "normale", "inlier"):
            comptages["Normales"] += 1

    if sum(comptages.values()) > 0:
        _ajouter_figure(
            elements,
            figures,
            dossier,
            "repartition_detections",
            "Répartition des observations détectées",
            "Classification enregistrée par le détecteur non supervisé.",
            comptages,
            lambda: _graphique_barres(
                comptages,
                "Répartition des détections",
                "Classe",
                "Nombre d'observations",
            ),
        )

    _ajouter_figure(
        elements,
        figures,
        dossier,
        "distribution_scores_anomalie",
        "Distribution des scores d'anomalie",
        "Un score plus faible indique une observation plus atypique. Ces scores ne sont pas des probabilités.",
        {"nombre_scores": len(observations)},
        lambda: _graphique_scores(observations),
    )


def _generer_graphiques_prediction(execution, elements, figures, dossier):
    observations = execution.get("observations") or []

    repartition = (
        execution.get("statistiques") or {}
    ).get("repartition_predictions")

    if isinstance(repartition, dict) and repartition:
        _ajouter_figure(
            elements,
            figures,
            dossier,
            "repartition_predictions",
            "Répartition des classes prédites",
            "Effectifs des classes prédites enregistrés.",
            repartition,
            lambda: _graphique_barres(
                repartition,
                "Répartition des classes prédites",
                "Classe",
                "Nombre d'observations",
            ),
        )

    _ajouter_figure(
        elements,
        figures,
        dossier,
        "distribution_probabilites_maximales",
        "Distribution des probabilités maximales",
        "Probabilités présentées uniquement lorsqu'elles sont disponibles dans les observations.",
        {"nombre_observations": len(observations)},
        lambda: _graphique_probabilites(observations),
    )


# ============================================================
# COUVERTURE ET PAGINATION
# ============================================================

def _construire_couverture(execution, styles):
    elements = [
        Spacer(1, 3.2 * cm),
        Paragraph("SensorIQ", styles["titre_couverture"]),
        HRFlowable(
            width="65%",
            thickness=2,
            color=BLEU,
            hAlign="CENTER",
        ),
        Spacer(1, 1.2 * cm),
        Paragraph(
            "RAPPORT TECHNIQUE D'ANALYSE",
            styles["sous_titre"],
        ),
        Spacer(1, 0.7 * cm),
        Paragraph(
            escape(_texte(execution.get("type_analyse"), 200)),
            styles["titre_couverture"],
        ),
        Spacer(1, 1.2 * cm),
    ]

    informations = [
        ["Identifiant", _texte(execution.get("id"))],
        ["Fichier", _texte(execution.get("nom_fichier"))],
        ["Statut", _texte(execution.get("statut"))],
        ["Observations", _texte(execution.get("nombre_observations"))],
        ["Date de génération", datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")],
        ["Version du générateur", VERSION_GENERATEUR],
    ]

    lignes = [
        [
            _paragraph(cle, styles["tableau"]),
            _paragraph(valeur, styles["tableau"]),
        ]
        for cle, valeur in informations
    ]

    elements.append(_tableau(lignes, [5 * cm, 9 * cm]))
    elements.append(Spacer(1, 2 * cm))
    elements.append(Paragraph(
        "Document technique généré automatiquement à partir des données "
        "persistées dans le référentiel central SensorIQ.",
        styles["sous_titre"],
    ))

    return elements


def _dessiner_entete_pied(canvas, document):
    canvas.saveState()

    largeur, hauteur = A4

    if document.page > 1:
        canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
        canvas.setLineWidth(0.5)
        canvas.line(2 * cm, hauteur - 1.45 * cm, largeur - 2 * cm, hauteur - 1.45 * cm)

        canvas.setFont(POLICE_GRASSE, 8)
        canvas.setFillColor(BLEU_MARINE)
        canvas.drawString(2 * cm, hauteur - 1.1 * cm, "SensorIQ")

        canvas.setFont(POLICE_NORMALE, 7)
        canvas.setFillColor(GRIS)
        canvas.drawRightString(
            largeur - 2 * cm,
            hauteur - 1.1 * cm,
            "Rapport d'exécution",
        )

    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.line(2 * cm, 1.35 * cm, largeur - 2 * cm, 1.35 * cm)

    canvas.setFont(POLICE_NORMALE, 7)
    canvas.setFillColor(GRIS)
    canvas.drawString(2 * cm, 0.95 * cm, "SensorIQ - Rapport technique")
    canvas.drawRightString(
        largeur - 2 * cm,
        0.95 * cm,
        f"Page {document.page}",
    )

    canvas.restoreState()


# ============================================================
# FONCTION PRINCIPALE
# ============================================================

def generer_rapport_execution(
    execution: dict,
    dossier_sortie: str | Path,
) -> dict:
    """
    Génère un rapport PDF à partir d'une exécution centrale terminée.

    Cette fonction ne modifie pas SQLite.
    Elle retourne le PDF et les métadonnées des graphiques générés.
    """

    if not isinstance(execution, dict):
        raise ValueError("Les données de l'exécution doivent être un dictionnaire.")

    execution_id = execution.get("id")

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    if execution.get("statut") != "terminee":
        raise ValueError(
            "Un rapport PDF ne peut être généré que pour une exécution terminée."
        )

    type_analyse = execution.get("type_analyse")

    if not isinstance(type_analyse, str) or not type_analyse.strip():
        raise ValueError("Le type d'analyse de l'exécution est manquant.")

    dossier = Path(dossier_sortie).expanduser().resolve()
    dossier.mkdir(parents=True, exist_ok=True)

    dossier_figures = dossier / "figures"
    dossier_figures.mkdir(parents=True, exist_ok=True)

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    nom_fichier = f"SensorIQ_execution_{execution_id}_{horodatage}.pdf"
    chemin_pdf = dossier / nom_fichier

    styles = _creer_styles()
    elements = []
    figures = []

    elements.extend(_construire_couverture(execution, styles))
    elements.append(PageBreak())

    _ajouter_section(elements, "Résumé exécutif", styles)
    synthese = execution.get("synthese") or {}
    _ajouter_texte(
        elements,
        synthese.get("resume_executif") or
        "Aucun résumé exécutif n'a été enregistré.",
        styles,
    )

    elements.extend(_section_identification(execution, styles))
    elements.extend(_section_parametres(execution, styles))
    elements.extend(_section_qualite(execution, styles))
    elements.extend(_section_variables(execution, styles))

    if type_analyse == "analyse_exploratoire":
        _ajouter_section(elements, "Résultats de l'analyse exploratoire", styles)

        statistiques = execution.get("statistiques") or {}
        descriptives = statistiques.get("statistiques") or {}

        if descriptives:
            elements.append(Paragraph(
                "Statistiques descriptives",
                styles["sous_section"],
            ))

            lignes = [[
                _paragraph("Variable", styles["tableau_entete"]),
                _paragraph("Moyenne", styles["tableau_entete"]),
                _paragraph("Médiane", styles["tableau_entete"]),
                _paragraph("Écart-type", styles["tableau_entete"]),
                _paragraph("Minimum", styles["tableau_entete"]),
                _paragraph("Maximum", styles["tableau_entete"]),
                _paragraph("Manquants", styles["tableau_entete"]),
            ]]

            for variable, valeurs in descriptives.items():
                lignes.append([
                    _paragraph(variable, styles["tableau"]),
                    _paragraph(_formater_nombre(valeurs.get("moyenne")), styles["tableau"]),
                    _paragraph(_formater_nombre(valeurs.get("mediane")), styles["tableau"]),
                    _paragraph(_formater_nombre(valeurs.get("ecart_type")), styles["tableau"]),
                    _paragraph(_formater_nombre(valeurs.get("minimum")), styles["tableau"]),
                    _paragraph(_formater_nombre(valeurs.get("maximum")), styles["tableau"]),
                    _paragraph(valeurs.get("manquants", ""), styles["tableau"]),
                ])

            elements.append(_tableau(lignes))

            _ajouter_resultats_complementaires_eda(
          execution,
          statistiques,
          elements,
         styles,
         )

        _generer_graphiques_eda(
            execution,
            elements,
            figures,
            dossier_figures,
        )

    elif type_analyse == "pretraitement":
        _ajouter_section(elements, "Résultats du prétraitement", styles)

        statistiques = execution.get("statistiques") or {}
        profil = statistiques.get("profil_preparation") or []

        if profil:
            elements.append(Paragraph(
                "Transformations appliquées",
                styles["sous_section"],
            ))

            lignes = [[
                _paragraph("Variable", styles["tableau_entete"]),
                _paragraph("Type", styles["tableau_entete"]),
                _paragraph("Manquants avant", styles["tableau_entete"]),
                _paragraph("Manquants après", styles["tableau_entete"]),
                _paragraph("Méthode", styles["tableau_entete"]),
            ]]

            for item in profil:
                lignes.append([
                    _paragraph(item.get("colonne", ""), styles["tableau"]),
                    _paragraph(item.get("type", ""), styles["tableau"]),
                    _paragraph(item.get("manquants_avant", ""), styles["tableau"]),
                    _paragraph(item.get("manquants_apres", ""), styles["tableau"]),
                    _paragraph(item.get("methode", ""), styles["tableau"]),
                ])

            elements.append(_tableau(lignes))

            elements.extend(
         _section_statistiques_pretraitement(statistiques, styles)
)
        _generer_graphiques_pretraitement(
            execution, elements, figures, dossier_figures
        )

    elif type_analyse == "entrainement_supervise":
        _ajouter_section(elements, "Résultats de l'entraînement supervisé", styles)

        _section_modeles(execution, styles)
        elements.extend(_section_modeles(execution, styles)[1:])

        _generer_graphiques_supervise(
            execution, elements, figures, dossier_figures
        )

        elements.append(Paragraph(
            "Les métriques présentées correspondent aux valeurs enregistrées "
            "lors de l'évaluation. La répartition exacte des observations "
            "entre entraînement et test n'est pas disponible dans les "
            "observations persistées.",
            styles["petit"],
        ))

    elif type_analyse == "detection_non_supervisee":
        _ajouter_section(elements, "Résultats de la détection non supervisée", styles)

        statistiques = execution.get("statistiques") or {}

        indicateurs = {
            "Observations analysées": statistiques.get("nombre_observations"),
            "Anomalies détectées": statistiques.get("nombre_anomalies"),
            "Observations normales": statistiques.get("nombre_normales"),
            "Taux d'anomalies observé": (
                f"{_nombre(statistiques.get('taux_anomalies_observe')) * 100:.2f}%"
                if _est_nombre(statistiques.get("taux_anomalies_observe"))
                else None
            ),
        }

        elements.append(_tableau_paires(
            {k: v for k, v in indicateurs.items() if v is not None},
            styles,
        ))

        elements.append(Paragraph(
            "Important : les scores Isolation Forest sont des indicateurs "
            "d'atypicité. Un score plus faible indique une observation plus "
            "atypique. Ces scores ne sont pas des probabilités.",
            styles["normal"],
        ))

        _generer_graphiques_non_supervise(
            execution, elements, figures, dossier_figures
        )

    elif type_analyse == "prediction_versionnee":
        _ajouter_section(elements, "Résultats des prédictions", styles)

        statistiques = execution.get("statistiques") or {}
        repartition = statistiques.get("repartition_predictions")

        if repartition:
            elements.append(_tableau_paires(repartition, styles))

        elements.append(Paragraph(
            "Les probabilités sont présentées uniquement lorsque le modèle "
            "les a effectivement fournies et qu'elles ont été enregistrées.",
            styles["normal"],
        ))

        _generer_graphiques_prediction(
            execution, elements, figures, dossier_figures
        )

    else:
        _ajouter_section(elements, "Résultats de l'analyse", styles)
        _ajouter_texte(
            elements,
            f"Le type d'analyse '{type_analyse}' ne possède pas encore "
            "de section spécialisée. Les informations générales et la "
            "synthèse disponibles sont présentées dans ce rapport.",
            styles,
        )

    elements.extend(_section_synthese(execution, styles))
    elements.extend(_section_observations(execution, styles))
    elements.extend(_section_annexes(execution, styles))

    document = SimpleDocTemplate(
        str(chemin_pdf),
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"SensorIQ - Exécution {execution_id}",
        author="SensorIQ",
        subject=f"Rapport technique : {type_analyse}",
    )

    document.build(
        elements,
        onFirstPage=_dessiner_entete_pied,
        onLaterPages=_dessiner_entete_pied,
    )

    if not chemin_pdf.exists() or chemin_pdf.stat().st_size == 0:
        raise RuntimeError("Le fichier PDF n'a pas été correctement généré.")

    return {
        "chemin_pdf": str(chemin_pdf.resolve()),
        "nom_fichier": nom_fichier,
        "figures": figures,
        "version_generateur": VERSION_GENERATEUR,
        "taille_octets": chemin_pdf.stat().st_size,
    }
