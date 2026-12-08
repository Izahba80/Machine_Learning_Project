"""Détection non supervisée d'anomalies avec Isolation Forest."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import uuid

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
import re

from src.config import MODELS_DIR, RANDOM_STATE


class ErreurDetection(ValueError):
    """Erreur de validation ou d'entraînement non supervisé."""


def _colonnes_numeriques(df: pd.DataFrame) -> list[str]:
    colonnes = []
    for col in df.columns:
        serie = df[col]
        if pd.api.types.is_bool_dtype(serie) or pd.api.types.is_numeric_dtype(serie):
            colonnes.append(str(col))
    return colonnes


def detecter_anomalies(
    donnees: pd.DataFrame,
    variables: list[str] | None = None,
    contamination: float = 0.05,
    n_estimators: int = 200,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Ajuste Isolation Forest sans cible et enregistre pipeline + métadonnées."""
    if not isinstance(donnees, pd.DataFrame) or donnees.empty:
        raise ErreurDetection("Le jeu de données est vide ou invalide.")
    if not 0.001 <= float(contamination) <= 0.5:
        raise ErreurDetection("La contamination doit être comprise entre 0,001 et 0,5.")
    if not 50 <= int(n_estimators) <= 1000:
        raise ErreurDetection("Le nombre d'arbres doit être compris entre 50 et 1000.")

    selection = list(variables) if variables is not None else _colonnes_numeriques(donnees)
    if not selection:
        raise ErreurDetection("Aucune variable numérique compatible n'a été détectée.")
    if len(set(selection)) != len(selection):
        raise ErreurDetection("La sélection contient des variables en double.")
    absentes = [c for c in selection if c not in donnees.columns]
    if absentes:
        raise ErreurDetection("Variables introuvables : " + ", ".join(absentes))

    X = donnees.loc[:, selection].copy()
    for col in selection:
        serie_originale = donnees[col]
        if not (
            pd.api.types.is_numeric_dtype(serie_originale)
            or pd.api.types.is_bool_dtype(serie_originale)
        ):
            raise ErreurDetection(
                f"La variable '{col}' est catégorielle ou temporelle. "
                "Seules les variables numériques ou booléennes sont compatibles."
            )
        X[col] = pd.to_numeric(X[col], errors="coerce")
        X[col] = X[col].replace([np.inf, -np.inf], np.nan)
        if not X[col].notna().any():
            raise ErreurDetection(f"La variable '{col}' ne contient aucune valeur numérique exploitable.")
        if int(X[col].nunique(dropna=True)) < 2:
            raise ErreurDetection(
                f"La variable '{col}' est constante ou ne contient qu'une seule valeur exploitable."
            )
    if len(X) < 10:
        raise ErreurDetection("Au moins 10 observations sont nécessaires.")

    pipeline = Pipeline([
        ("imputation", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("isolation_forest", IsolationForest(
            n_estimators=int(n_estimators),
            contamination=float(contamination),
            random_state=int(random_state),
            n_jobs=-1,
        )),
    ])
    try:
        pipeline.fit(X)
        etiquettes = pipeline.predict(X)  # -1 anomalie, +1 normal
        scores = pipeline.decision_function(X)
    except Exception as exc:
        raise ErreurDetection(f"Échec de la détection non supervisée : {exc}") from exc

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    version = f"isolation_forest-{horodatage}-{uuid.uuid4().hex[:6]}"
    dossier = MODELS_DIR / "versions" / version
    dossier.mkdir(parents=True, exist_ok=False)
    chemin_modele = dossier / "modele.joblib"
    joblib.dump(pipeline, chemin_modele)
    nombre_anomalies = int((etiquettes == -1).sum())
    metadata = {
        "version": version,
        "type_apprentissage": "non_supervise",
        "algorithme": "isolation_forest",
        "nom_algorithme": "Isolation Forest",
        "date_creation": datetime.now(timezone.utc).isoformat(),
        "variables": selection,
        "nombre_observations": int(len(X)),
        "nombre_anomalies": nombre_anomalies,
        "nombre_normales": int(len(X) - nombre_anomalies),
        "taux_anomalies_observe": float(nombre_anomalies / len(X)),
        "parametres": {"contamination": float(contamination), "n_estimators": int(n_estimators), "random_state": int(random_state)},
        "fichier_modele": str(chemin_modele.relative_to(MODELS_DIR)).replace("\\", "/"),
        "interpretation_score": "Score de décision Isolation Forest : plus il est faible, plus l'observation est atypique. Ce score n'est pas une probabilité.",
    }
    metadata_tmp = dossier / "metadata.tmp"
    metadata_tmp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    metadata_tmp.replace(dossier / "metadata.json")
    registre_path = MODELS_DIR / "registre_modeles_non_supervises.json"
    try:
        registre = json.loads(registre_path.read_text(encoding="utf-8")) if registre_path.exists() else []
        if not isinstance(registre, list):
            raise ErreurDetection(
                "Le registre des modèles non supervisés est illisible : "
                "la racine JSON doit être une liste."
            )
    except json.JSONDecodeError as exc:
        raise ErreurDetection(
            f"Le registre des modèles non supervisés est illisible : {exc}"
        ) from exc
    except OSError as exc:
        raise ErreurDetection(
            f"Impossible de lire le registre des modèles non supervisés : {exc}"
        ) from exc
    registre.append(metadata)
    tmp = registre_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(registre, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(registre_path)

    resultats = donnees.copy(deep=True)
    resultats["detection"] = np.where(etiquettes == -1, "anomalie", "normale")
    resultats["score_anomalie"] = scores.astype(float)
    return {"metadata": metadata, "resultats": resultats, "nombre_anomalies": nombre_anomalies}


def lister_modeles_non_supervises() -> list[dict[str, Any]]:
    chemin = MODELS_DIR / "registre_modeles_non_supervises.json"
    if not chemin.exists():
        return []
    try:
        data = json.loads(chemin.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ErreurDetection(
                "Le registre des modèles non supervisés est illisible : "
                "la racine JSON doit être une liste."
            )
        return sorted(data, key=lambda x: x.get("date_creation", ""), reverse=True)
    except json.JSONDecodeError as exc:
        raise ErreurDetection(
            f"Le registre des modèles non supervisés est illisible : {exc}"
        ) from exc
    except OSError as exc:
        raise ErreurDetection(
            f"Impossible de lire le registre des modèles non supervisés : {exc}"
        ) from exc


def predire_avec_modele_non_supervise(
    donnees: pd.DataFrame,
    version: str,
) -> dict[str, Any]:
    """Réutilise une version Isolation Forest sans réentraîner le modèle."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", version or ""):
        raise ErreurDetection("Identifiant de modèle non supervisé invalide.")
    if not isinstance(donnees, pd.DataFrame) or donnees.empty:
        raise ErreurDetection("Le jeu de données à analyser est vide ou invalide.")

    metadonnees = {item.get("version"): item for item in lister_modeles_non_supervises()}
    if version not in metadonnees:
        raise ErreurDetection("Version de modèle non supervisée introuvable.")

    metadata = metadonnees[version]
    variables = metadata.get("variables", [])
    if not isinstance(variables, list) or not variables:
        raise ErreurDetection("Les variables de la version enregistrée sont invalides.")

    absentes = [col for col in variables if col not in donnees.columns]
    if absentes:
        raise ErreurDetection("Variables requises absentes : " + ", ".join(absentes))

    chemin = (MODELS_DIR / metadata["fichier_modele"]).resolve()
    if MODELS_DIR.resolve() not in chemin.parents or not chemin.is_file():
        raise ErreurDetection("Fichier du modèle introuvable ou chemin invalide.")

    X = donnees.loc[:, variables].copy()
    for col in variables:
        if not (
            pd.api.types.is_numeric_dtype(donnees[col])
            or pd.api.types.is_bool_dtype(donnees[col])
        ):
            raise ErreurDetection(
                f"La variable '{col}' est catégorielle ou temporelle. "
                "Seules les variables numériques ou booléennes sont compatibles."
            )
        X[col] = pd.to_numeric(X[col], errors="coerce")
        X[col] = X[col].replace([np.inf, -np.inf], np.nan)
        if not X[col].notna().any():
            raise ErreurDetection(
                f"La variable '{col}' ne contient aucune valeur numérique exploitable."
            )

    try:
        pipeline = joblib.load(chemin)
        etiquettes = pipeline.predict(X)
        scores = pipeline.decision_function(X)
    except Exception as exc:
        raise ErreurDetection(
            f"La réutilisation du modèle a échoué : {exc}"
        ) from exc

    sortie = donnees.copy(deep=True)
    sortie["detection"] = np.where(etiquettes == -1, "anomalie", "normale")
    sortie["score_anomalie"] = scores.astype(float)
    return {
        "version": version,
        "algorithme": metadata.get("nom_algorithme", "Isolation Forest"),
        "nombre_observations": int(len(sortie)),
        "nombre_anomalies": int((etiquettes == -1).sum()),
        "metadata": metadata,
        "resultats": sortie,
    }


def detecter_anomalies_progressif(
    chemin_fichier: str | Path,
    variables: list[str] | None = None,
    contamination: float = 0.05,
    n_estimators: int = 200,
    random_state: int = RANDOM_STATE,
    taille_bloc: int = 50_000,
    taille_echantillon: int = 100_000,
    chemin_export: str | Path | None = None,
) -> dict[str, Any]:
    """Entraîne sur un échantillon reproductible puis applique Isolation Forest par blocs."""
    if not 0.001 <= float(contamination) <= 0.5:
        raise ErreurDetection("La contamination doit être comprise entre 0,001 et 0,5.")
    if not 50 <= int(n_estimators) <= 1000:
        raise ErreurDetection("Le nombre d'arbres doit être compris entre 50 et 1000.")
    if taille_bloc < 100 or taille_echantillon < 10:
        raise ErreurDetection("Les tailles de bloc et d'échantillon sont trop petites.")

    chemin = Path(chemin_fichier)
    if not chemin.is_file() or chemin.suffix.lower() != ".csv":
        raise ErreurDetection("Le fichier CSV progressif est introuvable ou invalide.")

    rng = np.random.default_rng(int(random_state))
    echantillon = None
    total = 0
    nombre_anomalies = 0
    top_atypiques: list[tuple[float, int, dict[str, Any]]] = []

    if chemin_export is None:
        horodatage = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        dossier_export = MODELS_DIR / "exports"
        dossier_export.mkdir(parents=True, exist_ok=True)
        chemin_export = dossier_export / f"{horodatage}-resultats-isolation-forest.csv"
    export = Path(chemin_export)
    export.parent.mkdir(parents=True, exist_ok=True)

    debut_entraînement = datetime.now(timezone.utc)
    try:
        lecteur = pd.read_csv(chemin, chunksize=taille_bloc, low_memory=False)
        premier = None
        for chunk in lecteur:
            if premier is None:
                premier = chunk
                selection = list(variables) if variables is not None else _colonnes_numeriques(chunk)
                if not selection:
                    raise ErreurDetection("Aucune variable numérique compatible n'a été détectée.")
                if len(set(selection)) != len(selection):
                    raise ErreurDetection("La sélection contient des variables en double.")
                absentes = [nom for nom in selection if nom not in chunk.columns]
                if absentes:
                    raise ErreurDetection("Variables introuvables : " + ", ".join(absentes))
            else:
                selection = list(variables) if variables is not None else selection

            Xchunk = chunk.loc[:, selection].copy()
            for colonne in selection:
                if not (
                    pd.api.types.is_numeric_dtype(chunk[colonne])
                    or pd.api.types.is_bool_dtype(chunk[colonne])
                ):
                    raise ErreurDetection(
                        f"La variable '{colonne}' est catégorielle ou temporelle."
                    )
                Xchunk[colonne] = pd.to_numeric(Xchunk[colonne], errors="coerce")
                Xchunk[colonne] = Xchunk[colonne].replace([np.inf, -np.inf], np.nan)

            for position in range(len(Xchunk)):
                ligne = Xchunk.iloc[position:position + 1]
                total += 1
                if echantillon is None:
                    echantillon = ligne.copy()
                elif len(echantillon) < taille_echantillon:
                    echantillon = pd.concat([echantillon, ligne], ignore_index=True)
                else:
                    position_aleatoire = int(rng.integers(0, total))
                    if position_aleatoire < taille_echantillon:
                        echantillon.iloc[position_aleatoire] = ligne.iloc[0].to_numpy()

    except ErreurDetection:
        raise
    except Exception as exc:
        raise ErreurDetection(f"Impossible de constituer l'échantillon d'entraînement : {exc}") from exc

    if echantillon is None or len(echantillon) < 10:
        raise ErreurDetection("Au moins 10 observations sont nécessaires.")
    if len(echantillon) < taille_echantillon:
        pass

    for colonne in selection:
        if not echantillon[colonne].notna().any():
            raise ErreurDetection(
                f"La variable '{colonne}' ne contient aucune valeur numérique exploitable."
            )
        if int(echantillon[colonne].nunique(dropna=True)) < 2:
            raise ErreurDetection(
                f"La variable '{colonne}' est constante ou ne contient qu'une seule valeur exploitable."
            )

    pipeline = Pipeline([
        ("imputation", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("isolation_forest", IsolationForest(
            n_estimators=int(n_estimators),
            contamination=float(contamination),
            random_state=int(random_state),
            n_jobs=-1,
        )),
    ])
    pipeline.fit(echantillon)
    duree_entraînement = (datetime.now(timezone.utc) - debut_entraînement).total_seconds()

    debut_analyse = datetime.now(timezone.utc)
    total = 0
    export.unlink(missing_ok=True)
    export_entete = True
    try:
        for chunk in pd.read_csv(chemin, chunksize=taille_bloc, low_memory=False):
            Xchunk = chunk.loc[:, selection].copy()
            for colonne in selection:
                Xchunk[colonne] = pd.to_numeric(Xchunk[colonne], errors="coerce")
                Xchunk[colonne] = Xchunk[colonne].replace([np.inf, -np.inf], np.nan)

            etiquettes = pipeline.predict(Xchunk)
            scores = pipeline.decision_function(Xchunk)
            nombre_chunk = int((etiquettes == -1).sum())
            nombre_anomalies += nombre_chunk

            sortie_chunk = chunk.copy(deep=True)
            sortie_chunk["detection"] = np.where(etiquettes == -1, "anomalie", "normale")
            sortie_chunk["score_anomalie"] = scores.astype(float)
            sortie_chunk.to_csv(export, index=False, mode="w" if export_entete else "a", header=export_entete)
            export_entete = False

            debut_ligne = total
            for index, score in enumerate(scores):
                total += 1
                element = (float(score), debut_ligne + index + 1, sortie_chunk.iloc[index].to_dict())
                if len(top_atypiques) < 1000:
                    top_atypiques.append(element)
                else:
                    indice_max = max(range(len(top_atypiques)), key=lambda i: top_atypiques[i][0])
                    if element[0] < top_atypiques[indice_max][0]:
                        top_atypiques[indice_max] = element
    except Exception as exc:
        raise ErreurDetection(f"Échec de l'analyse progressif par blocs : {exc}") from exc
    duree_analyse = (datetime.now(timezone.utc) - debut_analyse).total_seconds()

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    version = f"isolation_forest-{horodatage}-{uuid.uuid4().hex[:6]}"
    dossier = MODELS_DIR / "versions" / version
    dossier.mkdir(parents=True, exist_ok=False)
    chemin_modele = dossier / "modele.joblib"
    joblib.dump(pipeline, chemin_modele)

    metadata = {
        "version": version,
        "type_apprentissage": "non_supervise",
        "algorithme": "isolation_forest",
        "nom_algorithme": "Isolation Forest",
        "date_creation": datetime.now(timezone.utc).isoformat(),
        "variables": selection,
        "nombre_observations_entrainement": int(len(echantillon)),
        "nombre_observations_analysees": int(total),
        "nombre_observations": int(total),
        "nombre_anomalies": int(nombre_anomalies),
        "nombre_normales": int(total - nombre_anomalies),
        "taux_anomalies_observe": float(nombre_anomalies / total) if total else 0.0,
        "parametres": {
            "contamination": float(contamination),
            "n_estimators": int(n_estimators),
            "random_state": int(random_state),
            "taille_echantillon": int(taille_echantillon),
            "taille_bloc": int(taille_bloc),
        },
        "strategie_echantillonnage": "échantillonnage reservoir uniforme reproductible",
        "duree_entrainement_secondes": round(duree_entraînement, 3),
        "duree_analyse_secondes": round(duree_analyse, 3),
        "fichier_modele": str(chemin_modele.relative_to(MODELS_DIR)).replace("\\", "/"),
        "fichier_resultats": str(export),
        "interpretation_score": "Score de décision Isolation Forest : plus il est faible, plus l'observation est atypique. Ce score n'est pas une probabilité.",
    }
    (dossier / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    registre_path = MODELS_DIR / "registre_modeles_non_supervises.json"
    if registre_path.exists():
        registre = json.loads(registre_path.read_text(encoding="utf-8"))
        if not isinstance(registre, list):
            raise ErreurDetection("Le registre des modèles non supervisés est illisible.")
    else:
        registre = []
    registre.append(metadata)
    tmp = registre_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(registre, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(registre_path)

    atypiques = sorted(top_atypiques, key=lambda item: item[0])
    observations_atypiques = [
        {"numero_ligne": ligne, "score_anomalie": score, "observation": observation}
        for score, ligne, observation in atypiques
    ]
    return {
        "metadata": metadata,
        "nombre_anomalies": int(nombre_anomalies),
        "nombre_observations": int(total),
        "chemin_resultats": str(export),
        "observations_atypiques": observations_atypiques,
    }
