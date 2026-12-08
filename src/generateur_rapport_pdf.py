
from io import BytesIO
from datetime import datetime
from pathlib import Path
import math

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    LongTable,
    KeepTogether
)
# ============================================================
# CONFIGURATION VISUELLE DU RAPPORT SENSORIQ
# ============================================================

COULEUR_PRINCIPALE = colors.HexColor("#1E3A8A")
COULEUR_SECONDAIRE = colors.HexColor("#2563EB")
COULEUR_TEXTE = colors.HexColor("#1F2937")
COULEUR_GRIS = colors.HexColor("#64748B")
COULEUR_FOND = colors.HexColor("#EFF6FF")
COULEUR_BORDURE = colors.HexColor("#CBD5E1")

NOM_APPLICATION = "SensorIQ"
TITRE_RAPPORT = "RAPPORT TECHNIQUE D'ANALYSE INSTRUMENTALE"

CAPTEURS = {
    "temperature": {
        "nom": "Température",
        "unite": "°C"
    },
    "pression": {
        "nom": "Pression",
        "unite": ""
    },
    "vibration": {
        "nom": "Vibration",
        "unite": ""
    },
    "humidite": {
        "nom": "Humidité",
        "unite": "%"
    }
}

FORMAT_PAGE = A4
MARGE_GAUCHE = 1.7 * cm
MARGE_DROITE = 1.7 * cm
MARGE_HAUTE = 2 * cm
MARGE_BASSE = 1.8 * cm


# ============================================================
# STYLES TYPOGRAPHIQUES DU RAPPORT
# ============================================================

def creer_styles_rapport():

    styles_base = getSampleStyleSheet()

    styles = {}

    styles["titre_couverture"] = ParagraphStyle(
        "TitreCouverture",
        parent=styles_base["Title"],
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=30,
        textColor=COULEUR_PRINCIPALE,
        alignment=TA_CENTER,
        spaceAfter=18
    )

    styles["sous_titre"] = ParagraphStyle(
        "SousTitre",
        parent=styles_base["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=18,
        textColor=COULEUR_GRIS,
        alignment=TA_CENTER
    )

    styles["titre_section"] = ParagraphStyle(
        "TitreSection",
        parent=styles_base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=20,
        textColor=COULEUR_PRINCIPALE,
        spaceBefore=12,
        spaceAfter=10
    )

    styles["titre_sous_section"] = ParagraphStyle(
        "TitreSousSection",
        parent=styles_base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=COULEUR_SECONDAIRE,
        spaceBefore=8,
        spaceAfter=6
    )

    styles["texte"] = ParagraphStyle(
        "TexteRapport",
        parent=styles_base["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=14,
        textColor=COULEUR_TEXTE,
        alignment=TA_LEFT,
        spaceAfter=7
    )

    styles["petit_texte"] = ParagraphStyle(
        "PetitTexte",
        parent=styles_base["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=COULEUR_GRIS
    )

    return styles



# ============================================================
# OUTILS DE FORMATAGE DES DONNÉES
# ============================================================

def formater_valeur(valeur, decimales=2):

    if valeur is None:
        return "Non disponible"

    try:
        nombre = float(valeur)

        if not math.isfinite(nombre):
            return "Non disponible"

        return f"{nombre:.{decimales}f}"

    except (TypeError, ValueError):
        return "Non disponible"


def formater_date(date_valeur):

    if not date_valeur:
        return "Non disponible"

    try:
        date = datetime.fromisoformat(
            str(date_valeur).replace("Z", "+00:00")
        )

        return date.strftime("%d/%m/%Y à %H:%M")

    except (TypeError, ValueError):
        return str(date_valeur)



# ============================================================
# PRÉPARATION DES DONNÉES DU LOT
# ============================================================

def preparer_donnees_lot(donnees_lot):

    if not isinstance(donnees_lot, dict):
        raise ValueError("Les données du lot sont invalides.")

    lot = donnees_lot.get("lot") or {}
    qualite = donnees_lot.get("qualite") or {}
    resultats = donnees_lot.get("resultats") or []

    if not lot:
        raise ValueError("Les informations du lot sont absentes.")

    if not resultats:
        raise ValueError("Ce lot ne contient aucun résultat exploitable.")

    colonnes = [
        "numero_ligne",
        "temperature",
        "pression",
        "vibration",
        "humidite",
        "prediction",
        "diagnostic",
        "probabilite_anomalie"
    ]

    df = pd.DataFrame(resultats)

    for colonne in colonnes:
        if colonne not in df.columns:
            df[colonne] = None

    df = df[colonnes].copy()

    colonnes_numeriques = [
        "numero_ligne",
        "temperature",
        "pression",
        "vibration",
        "humidite",
        "probabilite_anomalie"
    ]

    for colonne in colonnes_numeriques:
        df[colonne] = pd.to_numeric(
            df[colonne],
            errors="coerce"
        )

    df = df.sort_values(
        by="numero_ligne",
        na_position="last"
    ).reset_index(drop=True)

    return lot, qualite, df



# ============================================================
# STATISTIQUES DESCRIPTIVES DES CAPTEURS
# ============================================================

def calculer_statistiques_capteurs(df):

    statistiques = {}

    for colonne, configuration in CAPTEURS.items():

        valeurs = pd.to_numeric(
            df[colonne],
            errors="coerce"
        ).dropna()

        valeurs = valeurs[
            valeurs.apply(math.isfinite)
        ]

        if valeurs.empty:

            statistiques[colonne] = {
                "minimum": None,
                "maximum": None,
                "moyenne": None,
                "ecart_type": None,
                "nombre": 0
            }

            continue

        statistiques[colonne] = {
            "minimum": valeurs.min(),
            "maximum": valeurs.max(),
            "moyenne": valeurs.mean(),
            "ecart_type": valeurs.std(),
            "nombre": len(valeurs)
        }

    return statistiques



# ============================================================
# GRAPHIQUE DE RÉPARTITION DES DIAGNOSTICS
# ============================================================

def generer_graphique_diagnostics(df):

    predictions = pd.to_numeric(
        df["prediction"],
        errors="coerce"
    )

    nombre_normales = predictions.eq(0).sum()

    nombre_anomalies = predictions.eq(1).sum()

    valeurs = [
        nombre_normales,
        nombre_anomalies
    ]

    etiquettes = [
        "Normales",
        "Anomalies"
    ]

    figure, axe = plt.subplots(figsize=(7, 4.5))

    if sum(valeurs) == 0:

        axe.text(
            0.5,
            0.5,
            "Aucun diagnostic disponible",
            ha="center",
            va="center"
        )

        axe.axis("off")

    else:

        axe.pie(
            valeurs,
            labels=etiquettes,
            autopct="%1.1f%%",
            startangle=90,
            wedgeprops={
                "width": 0.38,
                "edgecolor": "white"
            }
        )

        axe.set_title(
            "Répartition des diagnostics",
            fontsize=13,
            fontweight="bold"
        )

        axe.axis("equal")

    figure.tight_layout()

    image = BytesIO()

    figure.savefig(
        image,
        format="png",
        dpi=160,
        bbox_inches="tight"
    )

    plt.close(figure)

    image.seek(0)

    return image



# ============================================================
# GRAPHIQUES INDIVIDUELS DES CAPTEURS
# ============================================================

def generer_graphique_capteur(df, colonne):

    configuration = CAPTEURS[colonne]

    donnees = df.dropna(
        subset=["numero_ligne", colonne]
    )

    donnees = donnees[
        donnees[colonne].apply(math.isfinite)
        & donnees["numero_ligne"].apply(math.isfinite)
    ]

    figure, axe = plt.subplots(figsize=(8, 3.8))

    if donnees.empty:

        axe.text(
            0.5,
            0.5,
            "Aucune donnée disponible",
            ha="center",
            va="center"
        )

        axe.axis("off")

    else:

        axe.plot(
            donnees["numero_ligne"],
            donnees[colonne],
            marker="o",
            markersize=3,
            linewidth=1.5
        )

        axe.set_title(
            f"Évolution de la {configuration['nom'].lower()}",
            fontsize=12,
            fontweight="bold"
        )

        axe.set_xlabel("Numéro de ligne")
        axe.set_ylabel(
            f"{configuration['nom']} ({configuration['unite']})"
            if configuration["unite"]
            else configuration["nom"]
        )

        axe.grid(
            True,
            linestyle="--",
            alpha=0.35
        )

    figure.tight_layout()

    image = BytesIO()

    figure.savefig(
        image,
        format="png",
        dpi=160,
        bbox_inches="tight"
    )

    plt.close(figure)

    image.seek(0)

    return image



# ============================================================
# GRAPHIQUE DES PROBABILITÉS D'ANOMALIE
# ============================================================

def generer_graphique_probabilites(df):

    donnees = df.dropna(
        subset=["numero_ligne", "probabilite_anomalie"]
    )

    donnees = donnees[
        donnees["numero_ligne"].apply(math.isfinite)
        & donnees["probabilite_anomalie"].apply(math.isfinite)
    ]

    figure, axe = plt.subplots(figsize=(8, 4))

    if donnees.empty:

        axe.text(
            0.5,
            0.5,
            "Aucune probabilité disponible",
            ha="center",
            va="center"
        )

        axe.axis("off")

    else:

        probabilites = (
            donnees["probabilite_anomalie"] * 100
        )

        axe.bar(
            donnees["numero_ligne"],
            probabilites,
            width=0.7
        )

        axe.set_title(
            "Probabilité d'anomalie par observation",
            fontsize=12,
            fontweight="bold"
        )

        axe.set_xlabel("Numéro de ligne")
        axe.set_ylabel("Probabilité d'anomalie (%)")

        axe.grid(
            axis="y",
            linestyle="--",
            alpha=0.35
        )

    figure.tight_layout()

    image = BytesIO()

    figure.savefig(
        image,
        format="png",
        dpi=160,
        bbox_inches="tight"
    )

    plt.close(figure)

    image.seek(0)

    return image



# ============================================================
# TABLEAU DES STATISTIQUES DESCRIPTIVES
# ============================================================

def construire_tableau_statistiques(statistiques, styles):

    donnees = [
        [
            "Paramètre",
            "Mesures",
            "Minimum",
            "Maximum",
            "Moyenne",
            "Écart-type"
        ]
    ]

    for colonne, configuration in CAPTEURS.items():

        valeurs = statistiques[colonne]
        unite = configuration["unite"]

        def valeur_avec_unite(valeur):

            resultat = formater_valeur(valeur)

            if resultat == "Non disponible":
                return resultat

            return f"{resultat} {unite}".strip()

        donnees.append([
            configuration["nom"],
            str(valeurs["nombre"]),
            valeur_avec_unite(valeurs["minimum"]),
            valeur_avec_unite(valeurs["maximum"]),
            valeur_avec_unite(valeurs["moyenne"]),
            valeur_avec_unite(valeurs["ecart_type"])
        ])

    tableau = Table(
        donnees,
        repeatRows=1,
        colWidths=[
            3.2 * cm,
            1.7 * cm,
            2.5 * cm,
            2.5 * cm,
            2.5 * cm,
            2.5 * cm
        ]
    )

    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COULEUR_PRINCIPALE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, COULEUR_BORDURE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            COULEUR_FOND
        ]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    return tableau



# ============================================================
# TABLEAU DE QUALITÉ DES DONNÉES
# ============================================================

def construire_tableau_qualite(lot, qualite):

    taux_validite = qualite.get("taux_validite")

    if taux_validite is not None:
        taux_validite = f"{formater_valeur(taux_validite)} %"
    else:
        taux_validite = "Non disponible"

    donnees = [
        ["Indicateur", "Valeur"],
        ["Nombre total d'observations",
         formater_valeur(lot.get("nombre_total"), 0)],
        ["Observations valides",
         formater_valeur(lot.get("nombre_valides"), 0)],
        ["Observations rejetées",
         formater_valeur(lot.get("nombre_rejetees"), 0)],
        ["Valeurs manquantes",
         formater_valeur(qualite.get("valeurs_manquantes"), 0)],
        ["Valeurs infinies",
         formater_valeur(qualite.get("valeurs_infinies"), 0)],
        ["Doublons détectés",
         formater_valeur(qualite.get("doublons"), 0)],
        ["Taux de validité",
         taux_validite]
    ]

    tableau = Table(
        donnees,
        colWidths=[9 * cm, 7 * cm],
        repeatRows=1
    )

    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COULEUR_PRINCIPALE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, COULEUR_BORDURE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            COULEUR_FOND
        ]),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))

    return tableau



# ============================================================
# TABLEAU DÉTAILLÉ DES OBSERVATIONS
# ============================================================

def construire_tableau_observations(df):

    donnees = [[
        "Ligne",
        "Temp. (°C)",
        "Pression",
        "Vibration",
        "Humidité (%)",
        "Diagnostic",
        "Prob. (%)"
    ]]

    for _, ligne in df.iterrows():

        probabilite = ligne["probabilite_anomalie"]

        if pd.notna(probabilite):
            probabilite = formater_valeur(
                probabilite * 100
            )
        else:
            probabilite = "N/D"

        donnees.append([
            formater_valeur(ligne["numero_ligne"], 0),
            formater_valeur(ligne["temperature"]),
            formater_valeur(ligne["pression"]),
            formater_valeur(ligne["vibration"]),
            formater_valeur(ligne["humidite"]),
            str(ligne["diagnostic"] or "N/D"),
            probabilite
        ])

    tableau = LongTable(
        donnees,
        repeatRows=1,
        colWidths=[
            1.2 * cm,
            1.7 * cm,
            1.7 * cm,
            1.7 * cm,
            1.8 * cm,
            2.5 * cm,
            1.7 * cm
        ],
        splitByRow=1
    )

    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COULEUR_PRINCIPALE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, COULEUR_BORDURE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            COULEUR_FOND
        ]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    return tableau




# ============================================================
# PAGE DE COUVERTURE
# ============================================================

def construire_page_couverture(lot, styles):

    elements = []

    elements.append(Spacer(1, 3 * cm))

    elements.append(
        Paragraph(
            NOM_APPLICATION,
            ParagraphStyle(
                "LogoSensorIQ",
                parent=styles["titre_couverture"],
                fontSize=30,
                textColor=COULEUR_SECONDAIRE
            )
        )
    )

    elements.append(Spacer(1, 1.5 * cm))

    elements.append(
        Paragraph(
            TITRE_RAPPORT,
            styles["titre_couverture"]
        )
    )

    elements.append(Spacer(1, 0.5 * cm))

    elements.append(
        Paragraph(
            "Surveillance instrumentale et détection "
            "d'anomalies par Machine Learning",
            styles["sous_titre"]
        )
    )

    elements.append(Spacer(1, 2.5 * cm))

    informations = [
        ["Identifiant du lot", str(lot.get("id", "N/D"))],
        ["Fichier analysé", str(lot.get("nom_fichier", "N/D"))],
        [
            "Date d'analyse",
            formater_date(lot.get("date_analyse"))
        ],
        [
            "Nombre d'observations",
            formater_valeur(lot.get("nombre_total"), 0)
        ]
    ]

    tableau = Table(
        informations,
        colWidths=[5 * cm, 9 * cm]
    )

    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), COULEUR_FOND),
        ("TEXTCOLOR", (0, 0), (0, -1), COULEUR_PRINCIPALE),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.6, COULEUR_BORDURE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    elements.append(tableau)

    elements.append(Spacer(1, 3 * cm))

    elements.append(
        Paragraph(
            "Document technique généré automatiquement par SensorIQ",
            styles["petit_texte"]
        )
    )

    return elements



# ============================================================
# EN-TÊTE ET PIED DE PAGE
# ============================================================

def ajouter_entete_pied_page(canvas, document):

    numero_page = canvas.getPageNumber()

    if numero_page == 1:
        return

    canvas.saveState()

    largeur, hauteur = A4

    # EN-TÊTE
    canvas.setFont("Helvetica-Bold", 10)
    canvas.setFillColor(COULEUR_PRINCIPALE)

    canvas.drawString(
        MARGE_GAUCHE,
        hauteur - 1.2 * cm,
        NOM_APPLICATION
    )

    canvas.setStrokeColor(COULEUR_SECONDAIRE)
    canvas.setLineWidth(1)

    canvas.line(
        MARGE_GAUCHE,
        hauteur - 1.45 * cm,
        largeur - MARGE_DROITE,
        hauteur - 1.45 * cm
    )

    # PIED DE PAGE
    canvas.setStrokeColor(COULEUR_BORDURE)

    canvas.line(
        MARGE_GAUCHE,
        1.3 * cm,
        largeur - MARGE_DROITE,
        1.3 * cm
    )

    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(COULEUR_GRIS)

    canvas.drawString(
        MARGE_GAUCHE,
        0.9 * cm,
        "SensorIQ - Rapport technique d'analyse instrumentale"
    )

    canvas.drawRightString(
        largeur - MARGE_DROITE,
        0.9 * cm,
        f"Page {numero_page}"
    )

    canvas.restoreState()



# ============================================================
# SECTION 1 : IDENTIFICATION ET SYNTHÈSE DU LOT
# ============================================================

def construire_section_identification(lot, df, styles):

    elements = []

    elements.append(
        Paragraph(
            "1. Identification et synthèse du lot",
            styles["titre_section"]
        )
    )

    nombre_total = len(df)

    predictions = pd.to_numeric(
        df["prediction"],
        errors="coerce"
    )

    nombre_normales = predictions.eq(0).sum()

    nombre_anomalies = predictions.eq(1).sum()

    informations = [
        ["Indicateur", "Valeur"],
        ["Identifiant du lot", str(lot.get("id", "N/D"))],
        ["Fichier source", str(lot.get("nom_fichier", "N/D"))],
        [
            "Date d'analyse",
            formater_date(lot.get("date_analyse"))
        ],
        ["Observations enregistrées", str(nombre_total)],
        ["Diagnostics normaux", str(nombre_normales)],
        ["Diagnostics anormaux", str(nombre_anomalies)]
    ]

    tableau = Table(
        informations,
        colWidths=[7 * cm, 9 * cm]
    )

    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), COULEUR_PRINCIPALE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, COULEUR_BORDURE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            COULEUR_FOND
        ]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8)
    ]))

    elements.append(tableau)

    elements.append(Spacer(1, 0.5 * cm))

    elements.append(
        Paragraph(
            "Cette synthèse présente les résultats enregistrés "
            "pour le lot sélectionné. Les diagnostics correspondent "
            "aux prédictions conservées lors de l'analyse initiale.",
            styles["texte"]
        )
    )

    return elements




# ============================================================
# SECTION 2 : OBJECTIFS ET MÉTHODOLOGIE
# ============================================================

def construire_section_methodologie(styles):

    elements = []

    elements.append(
        Paragraph(
            "2. Objectifs et méthodologie",
            styles["titre_section"]
        )
    )

    elements.append(
        Paragraph(
            "2.1 Objectif de l'analyse",
            styles["titre_sous_section"]
        )
    )

    elements.append(
        Paragraph(
            "L'analyse a pour objectif d'examiner les mesures "
            "instrumentales contenues dans le fichier importé, "
            "d'identifier les observations présentant des "
            "caractéristiques anormales et de produire une "
            "synthèse exploitable des résultats.",
            styles["texte"]
        )
    )

    elements.append(
        Paragraph(
            "2.2 Paramètres instrumentaux étudiés",
            styles["titre_sous_section"]
        )
    )

    elements.append(
        Paragraph(
            "Quatre paramètres sont étudiés : la température, "
            "la pression, la vibration et l'humidité. "
            "Ces variables constituent les entrées du modèle "
            "de détection d'anomalies.",
            styles["texte"]
        )
    )

    elements.append(
        Paragraph(
            "2.3 Chaîne de traitement",
            styles["titre_sous_section"]
        )
    )

    etapes = [
        "Importation du fichier de mesures.",
        "Contrôle de la qualité et identification des données non exploitables.",
        "Constitution du jeu de données valide.",
        "Application du modèle Random Forest entraîné.",
        "Enregistrement des diagnostics et des probabilités associées.",
        "Production des statistiques et des graphiques du rapport."
    ]

    for numero, etape in enumerate(etapes, start=1):

        elements.append(
            Paragraph(
                f"{numero}. {etape}",
                styles["texte"]
            )
        )

    elements.append(
        Paragraph(
            "2.4 Nature des résultats",
            styles["titre_sous_section"]
        )
    )

    elements.append(
        Paragraph(
            "Les diagnostics présentés correspondent aux "
            "prédictions enregistrées lors de l'analyse du lot. "
            "Les probabilités représentent les scores calculés "
            "par le modèle pour la classe anomalie. Elles ne "
            "constituent pas, à elles seules, une confirmation "
            "expérimentale de l'état réel des capteurs.",
            styles["texte"]
        )
    )

    return elements




# ============================================================
# SECTION 3 : INTERPRÉTATION DES RÉSULTATS
# ============================================================

def construire_section_interpretation(
    lot,
    df,
    statistiques,
    styles
):

    elements = []

    elements.append(
        Paragraph(
            "5. Interprétation des résultats",
            styles["titre_section"]
        )
    )

    nombre_total = len(df)

    predictions = pd.to_numeric(
        df["prediction"],
        errors="coerce"
    )

    nombre_anomalies = predictions.eq(1).sum()

    taux_anomalies = (
        (nombre_anomalies / nombre_total) * 100
        if nombre_total > 0
        else 0
    )

    elements.append(
        Paragraph(
            "5.1 Résultats de détection",
            styles["titre_sous_section"]
        )
    )

    elements.append(
        Paragraph(
            f"Sur les {nombre_total} observations enregistrées, "
            f"{nombre_anomalies} ont été classées comme anormales, "
            f"soit un taux de {formater_valeur(taux_anomalies)} %. "
            "Cette proportion décrit les résultats du modèle "
            "sur le lot étudié.",
            styles["texte"]
        )
    )

    elements.append(
        Paragraph(
            "5.2 Comportement des paramètres instrumentaux",
            styles["titre_sous_section"]
        )
    )

    for colonne, configuration in CAPTEURS.items():

        valeurs = statistiques[colonne]

        if valeurs["nombre"] == 0:
            description = (
                f"Aucune mesure exploitable n'est disponible "
                f"pour le paramètre {configuration['nom']}."
            )

        else:

            description = (
                f"Pour le paramètre {configuration['nom'].lower()}, "
                f"la moyenne observée est de "
                f"{formater_valeur(valeurs['moyenne'])}, "
                f"avec un minimum de "
                f"{formater_valeur(valeurs['minimum'])} "
                f"et un maximum de "
                f"{formater_valeur(valeurs['maximum'])}."
            )

            if configuration["unite"]:
                description += (
                    f" Les valeurs sont exprimées en "
                    f"{configuration['unite']}."
                )

        elements.append(
            Paragraph(
                description,
                styles["texte"]
            )
        )

    elements.append(
        Paragraph(
            "5.3 Limites d'interprétation",
            styles["titre_sous_section"]
        )
    )

    elements.append(
        Paragraph(
            "Une observation classée comme anormale constitue "
            "un résultat de détection algorithmique. Elle ne "
            "prouve pas nécessairement une panne instrumentale. "
            "Une vérification complémentaire des mesures, du "
            "capteur et de son environnement peut être nécessaire. "
            "Les résultats dépendent également des caractéristiques "
            "des données utilisées pour entraîner le modèle.",
            styles["texte"]
        )
    )

    return elements



# ============================================================
# SECTION 4 : RECOMMANDATIONS TECHNIQUES
# ============================================================

def construire_section_recommandations(
    lot,
    qualite,
    df,
    styles
):

    elements = []

    elements.append(
        Paragraph(
            "8. Recommandations techniques",
            styles["titre_section"]
        )
    )

    recommandations = []

    predictions = pd.to_numeric(
        df["prediction"],
        errors="coerce"
    )

    nombre_anomalies = predictions.eq(1).sum()

    nombre_manquantes = qualite.get(
        "valeurs_manquantes",
        0
    )

    nombre_infinies = qualite.get(
        "valeurs_infinies",
        0
    )

    nombre_doublons = qualite.get(
        "doublons",
        0
    )

    if nombre_anomalies > 0:

        recommandations.append(
            "Examiner les observations classées comme anormales "
            "et vérifier leur cohérence avec les conditions "
            "réelles de fonctionnement des capteurs."
        )

    if nombre_manquantes and nombre_manquantes > 0:

        recommandations.append(
            "Examiner les sources de valeurs manquantes afin "
            "d'identifier d'éventuelles interruptions de mesure "
            "ou difficultés d'acquisition."
        )

    if nombre_infinies and nombre_infinies > 0:

        recommandations.append(
            "Vérifier les traitements numériques et les sources "
            "de mesures ayant produit des valeurs infinies."
        )

    if nombre_doublons and nombre_doublons > 0:

        recommandations.append(
            "Examiner les doublons détectés pour déterminer "
            "s'ils correspondent à des répétitions légitimes "
            "ou à des erreurs de collecte."
        )

    recommandations.append(
        "Comparer les observations suspectes avec les relevés "
        "historiques et, lorsque cela est possible, avec une "
        "mesure de référence indépendante."
    )

    recommandations.append(
        "Maintenir une surveillance régulière des paramètres "
        "instrumentaux et documenter les interventions "
        "effectuées sur les équipements."
    )

    for numero, recommandation in enumerate(
        recommandations,
        start=1
    ):

        elements.append(
            Paragraph(
                f"{numero}. {recommandation}",
                styles["texte"]
            )
        )

    return elements




# ============================================================
# SECTION 5 : CONCLUSION
# ============================================================

def construire_section_conclusion(lot, df, styles):

    elements = []

    elements.append(
        Paragraph(
            "9. Conclusion",
            styles["titre_section"]
        )
    )

    nombre_total = len(df)

    predictions = pd.to_numeric(
        df["prediction"],
        errors="coerce"
    )

    nombre_normales = predictions.eq(0).sum()

    nombre_anomalies = predictions.eq(1).sum()

    taux_anomalies = (
        (nombre_anomalies / nombre_total) * 100
        if nombre_total > 0
        else 0
    )

    conclusion = (
        f"L'analyse du lot de données "
        f"<b>{lot.get('nom_fichier', 'Non renseigné')}</b> "
        f"a porté sur {nombre_total} observations exploitables. "
        f"Le système a identifié {nombre_normales} observations "
        f"classées comme normales et {nombre_anomalies} "
        f"classées comme anormales, soit un taux d'anomalies "
        f"de {taux_anomalies:.2f} %."
    )

    elements.append(
        Paragraph(
            conclusion,
            styles["texte"]
        )
    )

    elements.append(
        Spacer(1, 0.3 * cm)
    )

    elements.append(
        Paragraph(
            "Les résultats présentés dans ce document constituent "
            "une aide à l'analyse instrumentale. Toute décision "
            "technique doit tenir compte du contexte de mesure, "
            "des caractéristiques des capteurs et d'une "
            "vérification complémentaire lorsque nécessaire.",
            styles["texte"]
        )
    )

    return elements




# ============================================================
# SECTION 6 : GRAPHIQUES DU LOT
# ============================================================

def construire_section_graphiques(df, styles):

    elements = []

    elements.append(
        Paragraph(
            "6. Représentation graphique des résultats",
            styles["titre_section"]
        )
    )

    elements.append(
        Paragraph(
            "Les graphiques suivants présentent la répartition "
            "des diagnostics, l'évolution des paramètres "
            "instrumentaux et les probabilités d'anomalie.",
            styles["texte"]
        )
    )

    elements.append(Spacer(1, 0.3 * cm))

    graphiques = [
        (
            "Répartition des diagnostics",
            generer_graphique_diagnostics(df)
        ),
        (
            "Évolution de la température",
            generer_graphique_capteur(df, "temperature")
        ),
        (
            "Évolution de la pression",
            generer_graphique_capteur(df, "pression")
        ),
        (
            "Évolution des vibrations",
            generer_graphique_capteur(df, "vibration")
        ),
        (
            "Évolution de l'humidité",
            generer_graphique_capteur(df, "humidite")
        ),
        (
            "Probabilité d'anomalie par observation",
            generer_graphique_probabilites(df)
        )
    ]

    for titre, graphique in graphiques:

        image = Image(
            graphique,
            width=16 * cm,
            height=8 * cm,
            kind="proportional"
        )

        bloc_graphique = [
            Paragraph(
                titre,
                styles["titre_sous_section"]
            ),
            image,
            Spacer(1, 0.4 * cm)
        ]

        elements.append(
            KeepTogether(bloc_graphique)
        )

    return elements




# ============================================================
# FONCTION PRINCIPALE : GÉNÉRATION DU RAPPORT PDF
# ============================================================

def generer_rapport_pdf(donnees_lot):

    donnees_pdf = BytesIO()

    lot, qualite, df = preparer_donnees_lot(
        donnees_lot
    )

    statistiques = calculer_statistiques_capteurs(
        df
    )

    styles = creer_styles_rapport()

    document = SimpleDocTemplate(
        donnees_pdf,
        pagesize=FORMAT_PAGE,
        rightMargin=MARGE_DROITE,
        leftMargin=MARGE_GAUCHE,
        topMargin=MARGE_HAUTE,
        bottomMargin=MARGE_BASSE,
        title=TITRE_RAPPORT,
        author=NOM_APPLICATION
    )

    elements = []

    # 1. Page de couverture
    elements.extend(
        construire_page_couverture(
            lot,
            styles
        )
    )

    elements.append(PageBreak())

    # 2. Identification du lot
    elements.extend(
        construire_section_identification(
            lot,
            df,
            styles
        )
    )

    # 3. Méthodologie
    elements.extend(
        construire_section_methodologie(
            styles
        )
    )

    # 3. Statistiques descriptives
    elements.append(
        KeepTogether([
            Paragraph(
                "3. Statistiques descriptives",
                styles["titre_section"]
            ),
            construire_tableau_statistiques(
                statistiques,
                styles
            )
        ])
    )

        # 4. Évaluation de la qualité des données
    elements.append(
        KeepTogether([
            Paragraph(
                "4. Évaluation de la qualité des données",
                styles["titre_section"]
            ),
            construire_tableau_qualite(
                lot,
                qualite
            )
        ])
    )

    # 6. Interprétation
    elements.extend(
        construire_section_interpretation(
            lot,
            df,
            statistiques,
            styles
        )
    )

    # 7. Graphiques
    elements.extend(
        construire_section_graphiques(
            df,
            styles
        )
    )

    # 7. Observations détaillées
    elements.append(
        Paragraph(
            "7. Tableau détaillé des observations",
            styles["titre_section"]
        )
    )

    elements.append(
        construire_tableau_observations(
            df
        )
    )

    # 9. Recommandations
    elements.extend(
        construire_section_recommandations(
            lot,
            qualite,
            df,
            styles
        )
    )

        # 9. Conclusion
    elements.append(
        KeepTogether(
            construire_section_conclusion(
                lot,
                df,
                styles
            )
        )
    )

    document.build(
        elements,
        onFirstPage=ajouter_entete_pied_page,
        onLaterPages=ajouter_entete_pied_page
    )

    donnees_pdf.seek(0)

    return donnees_pdf
