"""Importation multi-format et profilage dynamique des jeux de données.

Le module ne suppose plus un schéma de capteurs fixe. Il conserve les colonnes
originales et décrit leur type afin que les étapes suivantes (imputation,
statistiques et modèles) puissent sélectionner les variables compatibles.
"""

from __future__ import annotations

import csv
import json
from io import StringIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

FORMATS_AUTORISES = {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}
VARIABLES_CAPTEURS_HISTORIQUES = (
    "temperature", "pression", "vibration", "humidite"
)


class ErreurImportation(Exception):
    """Erreur de lecture, de structure ou de validation d'un fichier."""


def _lire_json(chemin: Path) -> pd.DataFrame:
    """Lit un tableau JSON, un objet contenant `records` ou du JSONL."""
    try:
        texte = chemin.read_text(encoding="utf-8-sig")
        if chemin.suffix.lower() in {".jsonl", ".ndjson"}:
            lignes = [json.loads(ligne) for ligne in texte.splitlines() if ligne.strip()]
            contenu: Any = lignes
        else:
            contenu = json.loads(texte)

        if isinstance(contenu, dict):
            if isinstance(contenu.get("records"), list):
                contenu = contenu["records"]
            elif isinstance(contenu.get("data"), list):
                contenu = contenu["data"]
            else:
                # Un objet unique est traité comme une observation.
                contenu = [contenu]

        if not isinstance(contenu, list):
            raise ErreurImportation(
                "Le JSON doit contenir un tableau d'observations ou un objet records/data."
            )
        if not contenu:
            raise ErreurImportation("Le fichier JSON ne contient aucune observation.")

        # Les objets imbriqués sont aplatis ; les listes imbriquées restent des
        # valeurs structurées et ne sont pas supprimées silencieusement.
        return pd.json_normalize(contenu, sep=".")
    except ErreurImportation:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as erreur:
        raise ErreurImportation("Le fichier JSON est invalide ou illisible.") from erreur


def lire_fichier(chemin_fichier: str | Path) -> pd.DataFrame:
    """Lit CSV, XLSX, JSON ou JSONL sans imposer de noms de colonnes."""
    chemin = Path(chemin_fichier)
    if not chemin.exists() or not chemin.is_file():
        raise ErreurImportation("Le fichier indiqué n'existe pas ou n'est pas un fichier.")
    extension = chemin.suffix.lower()
    if extension not in FORMATS_AUTORISES:
        raise ErreurImportation(
            "Format non autorisé. Utilisez CSV, XLSX, JSON ou JSONL."
        )

    try:
        if extension == ".csv":
            # Détecte automatiquement les séparateurs CSV courants. Le mode
            # explicite évite de charger un fichier entier dans une seule colonne
            # lorsque son séparateur est un point-virgule ou une tabulation.
            try:
                contenu = chemin.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                contenu = chemin.read_text(encoding="latin-1")

            extrait = "\n".join(contenu.splitlines()[:20])
            separateurs = ",;\t|"
            try:
                dialecte = csv.Sniffer().sniff(extrait, delimiters=separateurs)
                separateur = dialecte.delimiter
            except csv.Error:
                # Repli déterministe : le séparateur le plus fréquent sur la
                # première ligne est retenu, sinon la virgule (CSV standard).
                premiere_ligne = next((l for l in contenu.splitlines() if l.strip()), "")
                comptes = {s: premiere_ligne.count(s) for s in separateurs}
                separateur = max(comptes, key=comptes.get) if max(comptes.values(), default=0) else ","

            donnees = pd.read_csv(StringIO(contenu), sep=separateur)
        elif extension == ".xlsx":
            donnees = pd.read_excel(chemin, engine="openpyxl")
        else:
            donnees = _lire_json(chemin)
    except ErreurImportation:
        raise
    except Exception as erreur:
        raise ErreurImportation(
            "Impossible de lire le fichier. Vérifiez son format et son contenu."
        ) from erreur

    if donnees.empty:
        raise ErreurImportation("Le fichier ne contient aucune observation.")
    if len(donnees.columns) == 0:
        raise ErreurImportation("Le fichier ne contient aucune colonne.")

    # Les noms sont normalisés pour détecter les collisions, mais les libellés
    # d'origine sont conservés dans le DataFrame.
    noms_normalises = [str(c).strip().casefold() for c in donnees.columns]
    if any(not nom for nom in noms_normalises):
        raise ErreurImportation("Le fichier contient au moins un nom de colonne vide.")
    if len(noms_normalises) != len(set(noms_normalises)):
        raise ErreurImportation(
            "Le fichier contient des noms de colonnes dupliqués (après normalisation)."
        )
    return donnees


def _type_colonne(serie: pd.Series) -> str:
    """Classe une colonne selon son contenu observé, sans modifier les valeurs."""
    non_vides = serie.dropna()
    if non_vides.empty:
        return "vide"
    if pd.api.types.is_bool_dtype(serie):
        return "booleen"
    if pd.api.types.is_numeric_dtype(serie):
        return "numerique"
    if pd.api.types.is_datetime64_any_dtype(serie):
        return "date_heure"

    # Détection prudente des dates : on évite de convertir arbitrairement du texte.
    nom = str(serie.name).casefold()
    if any(mot in nom for mot in ("date", "time", "timestamp", "heure")):
        dates = pd.to_datetime(non_vides, errors="coerce", utc=False)
        if dates.notna().mean() >= 0.8:
            return "date_heure"

    if non_vides.map(lambda valeur: isinstance(valeur, (dict, list))).any():
        return "structure"
    uniques = non_vides.nunique(dropna=True)
    if uniques <= min(30, max(2, int(len(non_vides) * 0.05))):
        return "categoriel"
    return "texte"


def profiler_colonnes(donnees: pd.DataFrame) -> list[dict[str, Any]]:
    """Retourne le type inféré et les indicateurs de qualité de chaque colonne."""
    profil = []
    for nom in donnees.columns:
        serie = donnees[nom]
        profil.append({
            "nom": str(nom),
            "type_detecte": _type_colonne(serie),
            "valeurs_manquantes": int(serie.isna().sum()),
            "valeurs_uniques": int(serie.nunique(dropna=True)),
            "taux_manquant": round(float(serie.isna().mean() * 100), 2),
        })
    return profil


def preparer_donnees(donnees: pd.DataFrame) -> dict[str, Any]:
    """Construit le profil qualité en conservant toutes les observations.

    `donnees_valides` est maintenu pour compatibilité avec le flux historique :
    si les quatre colonnes du modèle initial sont présentes, il contient les
    lignes complètes de ces quatre variables. Pour un schéma libre, il contient
    le jeu complet ; les valeurs manquantes sont signalées, pas supprimées.
    """
    if donnees.empty:
        raise ErreurImportation("Le jeu de données est vide.")

    donnees_brutes = donnees.copy().reset_index(drop=True)
    noms = {str(col).strip().casefold(): col for col in donnees_brutes.columns}
    capteurs = [noms.get(nom) for nom in VARIABLES_CAPTEURS_HISTORIQUES]
    schema_historique = all(col is not None for col in capteurs)

    if schema_historique:
        mesures = donnees_brutes[capteurs].copy()
        for colonne in mesures.columns:
            mesures[colonne] = pd.to_numeric(mesures[colonne], errors="coerce")
        masque_infini = pd.Series(
            np.isinf(mesures.select_dtypes(include=[np.number]).to_numpy()).any(axis=1),
            index=mesures.index,
        )
        masque_manquant = mesures.isna().any(axis=1)
        nombre_valeurs_manquantes = int(mesures.isna().sum().sum())
        masque_valide = ~(masque_manquant | masque_infini)
        donnees_valides = mesures.loc[masque_valide].copy()
        donnees_rejetees = mesures.loc[~masque_valide].copy()
    else:
        # Les jeux de données personnalisés sont importés intégralement.
        # Leur préparation spécifique (imputation/sélection) intervient ensuite.
        donnees_valides = donnees_brutes.copy()
        donnees_rejetees = donnees_brutes.iloc[0:0].copy()
        masque_manquant = donnees_brutes.isna().any(axis=1)
        nombre_valeurs_manquantes = int(donnees_brutes.isna().sum().sum())
        numeriques = donnees_brutes.select_dtypes(include=[np.number])
        masque_infini = (
            pd.Series(np.isinf(numeriques.to_numpy()).any(axis=1), index=numeriques.index)
            if not numeriques.empty else pd.Series(False, index=donnees_brutes.index)
        )

    rapport = {
        "nombre_total": int(len(donnees_brutes)),
        "nombre_valides": int(len(donnees_valides)),
        "nombre_rejetees": int(len(donnees_rejetees)),
        "valeurs_manquantes": nombre_valeurs_manquantes,
        "lignes_avec_valeurs_manquantes": int(masque_manquant.sum()),
        "valeurs_infinies": int(masque_infini.sum()),
        "doublons": int(donnees_brutes.duplicated().sum()),
        "nombre_colonnes": int(len(donnees_brutes.columns)),
        "taux_validite": round(
            float(len(donnees_valides) / len(donnees_brutes) * 100), 2
        ),
        "schema_historique_capteurs": schema_historique,
    }
    return {
        "donnees_brutes": donnees_brutes,
        "donnees_exploitables": donnees_brutes.copy(),
        "donnees_valides": donnees_valides,
        "donnees_rejetees": donnees_rejetees,
        "colonnes": [str(col) for col in donnees_brutes.columns],
        "profil_colonnes": profiler_colonnes(donnees_brutes),
        "rapport": rapport,
    }


def importer_donnees(chemin_fichier: str | Path) -> dict[str, Any]:
    """Importe un fichier et retourne les données ainsi que leur profil qualité."""
    chemin = Path(chemin_fichier)
    donnees_brutes = lire_fichier(chemin)
    resultat = preparer_donnees(donnees_brutes)
    resultat.update({
        "nom_fichier": chemin.name,
        "format": chemin.suffix.lower(),
    })
    return resultat


def _detecter_separateur_csv(chemin: Path) -> str:
    """Détecte l'encodage et le séparateur sans charger tout le fichier."""
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            with chemin.open("r", encoding=encoding, newline="", errors="strict") as flux:
                extrait = "".join([next(flux, "") for _ in range(20)])
            separateurs = ",;\t|"
            try:
                return csv.Sniffer().sniff(extrait, delimiters=separateurs).delimiter
            except csv.Error:
                premiere = next((l for l in extrait.splitlines() if l.strip()), "")
                comptes = {s: premiere.count(s) for s in separateurs}
                return max(comptes, key=comptes.get) if max(comptes.values(), default=0) else ","
        except UnicodeDecodeError:
            continue
    return ","


def _detecter_encodage_csv(chemin: Path) -> str:
    try:
        chemin.read_text(encoding="utf-8-sig")
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "latin-1"


def inspecter_fichier_progressif(
    chemin_fichier: str | Path,
    taille_bloc: int = 50_000,
    taille_echantillon: int = 100_000,
) -> dict[str, Any]:
    """Inspecte un CSV en blocs, avec peu de mémoire et un échantillon borné."""
    chemin = Path(chemin_fichier)
    if chemin.suffix.lower() != ".csv":
        return importer_donnees(chemin)
    if taille_bloc < 1 or taille_echantillon < 1:
        raise ErreurImportation("Les tailles de bloc et d'échantillon doivent être positives.")

    encoding = _detecter_encodage_csv(chemin)
    separator = _detecter_separateur_csv(chemin)
    total = 0
    doublons_chunk = 0
    nombres_manquants = {}
    nombres_infinis = {}
    nombres_uniques = {}
    colonnes: list[str] = []
    types_detectes: dict[str, str] = {}
    echantillons: list[pd.DataFrame] = []
    lignes_echantillon = 0

    try:
        reader = pd.read_csv(
            chemin,
            sep=separator,
            encoding=encoding,
            chunksize=taille_bloc,
            low_memory=False,
        )
        for chunk in reader:
            if not colonnes:
                colonnes = [str(c) for c in chunk.columns]
                nombres_manquants = {c: 0 for c in colonnes}
                nombres_infinis = {c: 0 for c in colonnes}
                nombres_uniques = {c: set() for c in colonnes}

            chunk = chunk.copy()
            total += len(chunk)
            doublons_chunk += int(chunk.duplicated().sum())

            for colonne in colonnes:
                serie = chunk[colonne]
                nombres_manquants[colonne] += int(serie.isna().sum())
                if pd.api.types.is_numeric_dtype(serie):
                    valeurs = pd.to_numeric(serie, errors="coerce").to_numpy(dtype=float)
                    nombres_infinis[colonne] += int((~np.isfinite(valeurs)).sum())
                elif pd.api.types.is_bool_dtype(serie):
                    nombres_infinis[colonne] += 0

                if len(nombres_uniques[colonne]) < 10_000:
                    nombres_uniques[colonne].update(
                        serie.dropna().astype(str).head(10_000).tolist()
                    )

            places = taille_echantillon - lignes_echantillon
            if places > 0:
                ech = chunk.head(places)
                echantillons.append(ech)
                lignes_echantillon += len(ech)
    except Exception as erreur:
        raise ErreurImportation(
            "Impossible d'inspecter le fichier CSV. Vérifiez l'encodage, le séparateur et la structure."
        ) from erreur

    if total == 0 or not colonnes:
        raise ErreurImportation("Le fichier CSV ne contient aucune observation.")

    echantillon = pd.concat(echantillons, ignore_index=True) if echantillons else pd.DataFrame()
    profil = []
    for colonne in colonnes:
        serie = echantillon[colonne] if colonne in echantillon.columns else pd.Series(dtype="object")
        type_detecte = _type_colonne(serie) if not serie.empty else "vide"
        if type_detecte == "numerique":
            manquants = nombres_manquants[colonne]
        else:
            manquants = nombres_manquants[colonne]
        profil.append({
            "nom": colonne,
            "type_detecte": type_detecte,
            "valeurs_manquantes": manquants,
            "valeurs_uniques": len(nombres_uniques[colonne]),
            "valeurs_uniques_estimees": len(nombres_uniques[colonne]) == 10_000,
            "taux_manquant": round(manquants / total * 100, 2) if total else 0.0,
        })

    rapport = {
        "nombre_total": int(total),
        "nombre_colonnes": int(len(colonnes)),
        "valeurs_manquantes": int(sum(nombres_manquants.values())),
        "lignes_avec_valeurs_manquantes": None,
        "valeurs_infinies": int(sum(nombres_infinis.values())),
        "doublons": int(doublons_chunk),
        "doublons_portee": "doublons intra-blocs uniquement",
        "nombre_valides": int(total),
        "nombre_rejetees": 0,
        "taux_validite": 100.0,
        "schema_historique_capteurs": all(
            nom in {str(c).strip().casefold() for c in colonnes}
            for nom in VARIABLES_CAPTEURS_HISTORIQUES
        ),
        "portee_statistiques": "volume complet pour compteurs et valeurs manquantes/infinies; échantillon limité pour les types",
        "taille_echantillon": int(lignes_echantillon),
        "taille_bloc": int(taille_bloc),
    }
    return {
        "nom_fichier": chemin.name,
        "format": ".csv",
        "colonnes": colonnes,
        "profil_colonnes": profil,
        "rapport": rapport,
        "echantillon": echantillon,
        "progressif": True,
    }
