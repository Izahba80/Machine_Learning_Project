"""Entraînement supervisé, évaluation et versionnement des modèles SensorIQ.

Les préprocesseurs sont intégrés aux pipelines scikit-learn : ils sont ajustés
uniquement sur l'ensemble d'entraînement, puis réutilisés sans réajustement sur
l'ensemble de test et lors des futures prédictions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import re
import uuid

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier

from src.config import MODELS_DIR, RANDOM_STATE

ALGORITHMES_AUTORISES = {"logistique", "random_forest"}
MOTS_CLES_CIBLE = ("target", "label", "classe", "anomalie", "diagnostic")
MOTS_CLES_TEMPORELS = ("date", "time", "timestamp", "heure", "datetime")


class ErreurEntrainement(ValueError):
    """Erreur de validation ou d'entraînement d'un modèle."""


def _nettoyer_valeurs_non_finies(df: pd.DataFrame) -> pd.DataFrame:
    resultat = df.copy()
    for colonne in resultat.select_dtypes(include=["number"]).columns:
        resultat[colonne] = resultat[colonne].replace([np.inf, -np.inf], np.nan)
    return resultat


def _est_temporelle(colonne: str, serie: pd.Series) -> bool:
    """Repère les dates/heures pour éviter leur encodage comme catégories."""
    nom = str(colonne).casefold()
    if pd.api.types.is_datetime64_any_dtype(serie) or any(mot in nom for mot in MOTS_CLES_TEMPORELS):
        return True
    valeurs = serie.dropna()
    if valeurs.empty or not (pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie)):
        return False
    echantillon = valeurs.astype(str).head(100)
    motifs_date = (
        r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T].*)?$",
        r"^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}(?:[ T].*)?$",
    )
    correspondances = echantillon.map(
        lambda valeur: any(re.match(motif, valeur.strip()) for motif in motifs_date)
    )
    return bool(len(echantillon) >= 5 and correspondances.mean() >= 0.8)


def _colonnes_compatibles_par_defaut(donnees: pd.DataFrame, cible: str) -> list[str]:
    """Sélectionne les variables numériques/catégorielles sans date ni cible dérivée."""
    selection = []
    for colonne in donnees.columns:
        nom = str(colonne)
        if nom == cible or any(mot in nom.casefold() for mot in MOTS_CLES_CIBLE):
            continue
        serie = donnees[colonne]
        if _est_temporelle(nom, serie):
            continue
        if pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie):
            selection.append(nom)
        elif pd.api.types.is_bool_dtype(serie):
            selection.append(nom)
        elif (pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie)
              or isinstance(serie.dtype, pd.CategoricalDtype)):
            limite = min(100, max(30, int(len(donnees) * 0.2)))
            if serie.nunique(dropna=True) <= limite:
                selection.append(nom)
    return selection


def _construire_pipeline(
    algorithme: str,
    colonnes_numeriques: list[str],
    colonnes_categorielles: list[str],
    random_state: int,
    max_iter: int,
    n_estimators: int,
    max_depth: int | None,
) -> Pipeline:
    transformations = []
    if colonnes_numeriques:
        etapes_numeriques: list[tuple[str, Any]] = [
            ("imputation", SimpleImputer(strategy="median", keep_empty_features=True))
        ]
        if algorithme == "logistique":
            etapes_numeriques.append(("standardisation", StandardScaler()))
        transformations.append(("numerique", Pipeline(etapes_numeriques), colonnes_numeriques))

    if colonnes_categorielles:
        pipeline_categoriel = Pipeline([
            ("imputation", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
            ("encodage", OneHotEncoder(handle_unknown="ignore")),
        ])
        transformations.append(("categoriel", pipeline_categoriel, colonnes_categorielles))

    if not transformations:
        raise ErreurEntrainement("Aucune variable explicative numérique ou catégorielle compatible n'a été sélectionnée.")

    preprocesseur = ColumnTransformer(transformations, remainder="drop")
    if algorithme == "logistique":
        classifieur = LogisticRegression(
            max_iter=max_iter,
            random_state=random_state,
            class_weight=None,
        )
    elif algorithme == "random_forest":
        classifieur = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=random_state,
            n_jobs=-1,
            class_weight=None,
        )
    else:
        raise ErreurEntrainement(f"Algorithme non pris en charge : {algorithme}.")

    return Pipeline([
        ("pretraitement", preprocesseur),
        ("classification", classifieur),
    ])


def _charger_registre() -> list[dict[str, Any]]:
    chemin = MODELS_DIR / "registre_modeles.json"
    if not chemin.exists():
        return []
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
        return contenu if isinstance(contenu, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def lister_modeles() -> list[dict[str, Any]]:
    """Retourne les métadonnées de toutes les versions enregistrées."""
    return sorted(_charger_registre(), key=lambda item: item.get("date_creation", ""), reverse=True)


def entrainer_modeles_personnalises(
    donnees: pd.DataFrame,
    cible: str,
    variables: list[str] | None = None,
    algorithmes: list[str] | None = None,
    taille_test: float = 0.2,
    random_state: int = RANDOM_STATE,
    max_iter: int = 1000,
    n_estimators: int = 200,
    max_depth: int | None = None,
) -> dict[str, Any]:
    """Entraîne un ou plusieurs classifieurs et enregistre chaque version.

    Les lignes dont la cible est manquante sont exclues. Les valeurs manquantes
    des variables explicatives sont imputées dans le pipeline, après le split.
    """
    if not isinstance(donnees, pd.DataFrame) or donnees.empty:
        raise ErreurEntrainement("Le jeu de données est vide ou invalide.")
    if cible not in donnees.columns:
        raise ErreurEntrainement(f"La colonne cible '{cible}' est introuvable.")
    if not 0.1 <= float(taille_test) <= 0.4:
        raise ErreurEntrainement("La proportion de test doit être comprise entre 0,10 et 0,40.")
    if int(max_iter) < 100 or int(max_iter) > 10000:
        raise ErreurEntrainement("max_iter doit être compris entre 100 et 10000.")
    if int(n_estimators) < 50 or int(n_estimators) > 1000:
        raise ErreurEntrainement("n_estimators doit être compris entre 50 et 1000.")

    algorithmes = algorithmes or ["logistique", "random_forest"]
    if not algorithmes or len(set(algorithmes)) != len(algorithmes):
        raise ErreurEntrainement("Sélectionnez au moins un algorithme, sans doublon.")
    inconnus = set(algorithmes) - ALGORITHMES_AUTORISES
    if inconnus:
        raise ErreurEntrainement(f"Algorithmes inconnus : {', '.join(sorted(inconnus))}.")

    variables = list(variables) if variables else _colonnes_compatibles_par_defaut(donnees, cible)
    if cible in variables:
        raise ErreurEntrainement("La variable cible ne doit pas figurer parmi les variables explicatives.")
    if not variables:
        raise ErreurEntrainement("Sélectionnez au moins une variable explicative.")
    colonnes_absentes = [col for col in variables if col not in donnees.columns]
    if colonnes_absentes:
        raise ErreurEntrainement(f"Variables introuvables : {', '.join(colonnes_absentes)}.")

    jeu = donnees.loc[:, variables + [cible]].copy()
    jeu = _nettoyer_valeurs_non_finies(jeu)
    jeu = jeu.loc[jeu[cible].notna()].reset_index(drop=True)
    if len(jeu) < 10:
        raise ErreurEntrainement("Au moins 10 observations avec une cible renseignée sont nécessaires.")

    y = jeu[cible]
    classes = y.dropna().unique().tolist()
    if len(classes) < 2:
        raise ErreurEntrainement("La cible doit contenir au moins deux classes distinctes.")
    effectifs = y.value_counts()
    if effectifs.min() < 2:
        raise ErreurEntrainement("Chaque classe doit contenir au moins deux observations pour réaliser le découpage entraînement/test.")

    X = jeu[variables]
    colonnes_numeriques = [
        col for col in variables
        if pd.api.types.is_numeric_dtype(X[col]) and not pd.api.types.is_bool_dtype(X[col])
    ]
    colonnes_categorielles = [
        col for col in variables
        if col not in colonnes_numeriques
        and (pd.api.types.is_bool_dtype(X[col]) or pd.api.types.is_object_dtype(X[col])
             or pd.api.types.is_string_dtype(X[col]) or isinstance(X[col].dtype, pd.CategoricalDtype))
        and not _est_temporelle(col, X[col])
        and X[col].nunique(dropna=True) <= min(100, max(30, int(len(X) * 0.2)))
    ]
    incompatibles = [col for col in variables if col not in colonnes_numeriques + colonnes_categorielles]
    if incompatibles:
        raise ErreurEntrainement(
            "Variables non compatibles avec la classification : " + ", ".join(incompatibles)
            + ". Excluez les dates, structures et colonnes non interprétables."
        )

    # La stratification préserve la distribution des classes dans les deux partitions.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=float(taille_test),
        random_state=int(random_state),
        stratify=y,
    )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    registre = _charger_registre()
    resultats = []
    date_creation = datetime.now(timezone.utc).isoformat()

    for algorithme in algorithmes:
        pipeline = _construire_pipeline(
            algorithme=algorithme,
            colonnes_numeriques=colonnes_numeriques,
            colonnes_categorielles=colonnes_categorielles,
            random_state=int(random_state),
            max_iter=int(max_iter),
            n_estimators=int(n_estimators),
            max_depth=max_depth,
        )
        try:
            pipeline.fit(X_train, y_train)
            predictions = pipeline.predict(X_test)
        except Exception as erreur:
            raise ErreurEntrainement(f"Échec de l'entraînement ({algorithme}) : {erreur}") from erreur

        # Le mode binaire cible explicitement la classe anomalie=1.
        # Pour d'autres étiquettes (texte ou multiclasses), les métriques sont pondérées.
        moyenne = "binary" if len(classes) == 2 and set(classes) == {0, 1} else "weighted"
        metriques = {
            "accuracy": float(accuracy_score(y_test, predictions)),
            "precision": float(precision_score(y_test, predictions, average=moyenne, zero_division=0)),
            "recall": float(recall_score(y_test, predictions, average=moyenne, zero_division=0)),
            "f1": float(f1_score(y_test, predictions, average=moyenne, zero_division=0)),
        }
        matrice = confusion_matrix(y_test, predictions, labels=pipeline.classes_).tolist()
        rapport = classification_report(
            y_test, predictions, labels=pipeline.classes_,
            output_dict=True, zero_division=0,
        )

        horodatage = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        version = f"{algorithme}-{horodatage}-{uuid.uuid4().hex[:6]}"
        dossier_version = MODELS_DIR / "versions" / version
        dossier_version.mkdir(parents=True, exist_ok=False)
        chemin_modele = dossier_version / "modele.joblib"
        joblib.dump(pipeline, chemin_modele)

        metadata = {
            "version": version,
            "algorithme": algorithme,
            "nom_algorithme": "Régression logistique" if algorithme == "logistique" else "Random Forest",
            "date_creation": date_creation,
            "cible": str(cible),
            "variables": [str(col) for col in variables],
            "variables_numeriques": [str(col) for col in colonnes_numeriques],
            "variables_categorielles": [str(col) for col in colonnes_categorielles],
            "nombre_observations": int(len(jeu)),
            "observations_entraînement": int(len(X_train)),
            "observations_test": int(len(X_test)),
            "observations_exclues_cible_manquante": int(len(donnees) - len(jeu)),
            "classes": [str(classe) for classe in pipeline.classes_],
            "parametres": {
                "taille_test": float(taille_test),
                "random_state": int(random_state),
                "max_iter": int(max_iter) if algorithme == "logistique" else None,
                "n_estimators": int(n_estimators) if algorithme == "random_forest" else None,
                "max_depth": max_depth if algorithme == "random_forest" else None,
            },
            "metriques": metriques,
            "matrice_confusion": matrice,
            "rapport_classification": rapport,
            "fichier_modele": str(chemin_modele.relative_to(MODELS_DIR)).replace("\\", "/"),
        }
        (dossier_version / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        registre.append(metadata)
        resultats.append(metadata)

    chemin_registre = MODELS_DIR / "registre_modeles.json"
    chemin_temp = MODELS_DIR / "registre_modeles.tmp"
    chemin_temp.write_text(json.dumps(registre, ensure_ascii=False, indent=2), encoding="utf-8")
    chemin_temp.replace(chemin_registre)

    return {
        "statut": "entrainement_reussi",
        "cible": str(cible),
        "variables": [str(col) for col in variables],
        "observations_utilisees": int(len(jeu)),
        "observations_exclues_cible_manquante": int(len(donnees) - len(jeu)),
        "observations_entrainement": int(len(X_train)),
        "observations_test": int(len(X_test)),
        "resultats": resultats,
    }


def predire_avec_version(donnees: pd.DataFrame, version: str) -> dict[str, Any]:
    """Applique une version supervisée enregistrée avec son préprocesseur intégré."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", version or ""):
        raise ErreurEntrainement("Identifiant de version invalide.")
    metadonnees = {item.get("version"): item for item in lister_modeles()}
    if version not in metadonnees:
        raise ErreurEntrainement("Version supervisée introuvable.")
    if not isinstance(donnees, pd.DataFrame) or donnees.empty:
        raise ErreurEntrainement("Le jeu de données à prédire est vide ou invalide.")
    metadata = metadonnees[version]
    variables = metadata.get("variables", [])
    absentes = [col for col in variables if col not in donnees.columns]
    if absentes:
        raise ErreurEntrainement("Variables requises absentes : " + ", ".join(absentes))
    chemin = (MODELS_DIR / metadata["fichier_modele"]).resolve()
    if MODELS_DIR.resolve() not in chemin.parents or not chemin.is_file():
        raise ErreurEntrainement("Fichier du modèle introuvable ou chemin invalide.")
    pipeline = joblib.load(chemin)
    X = donnees.loc[:, variables].copy()
    try:
        predictions = pipeline.predict(X)
        probabilites = pipeline.predict_proba(X) if hasattr(pipeline, "predict_proba") else None
    except Exception as exc:
        raise ErreurEntrainement(f"La prédiction a échoué : {exc}") from exc
    sortie = donnees.copy(deep=True)
    sortie["prediction"] = [v.item() if hasattr(v, "item") else v for v in predictions]
    if probabilites is not None:
        classes = [v.item() if hasattr(v, "item") else v for v in pipeline.classes_]
        sortie["probabilite_maximale"] = np.max(probabilites, axis=1).astype(float)
        for index, classe in enumerate(classes):
            sortie[f"probabilite_classe_{classe}"] = probabilites[:, index].astype(float)
    return {"version": version, "algorithme": metadata.get("nom_algorithme"), "nombre_observations": int(len(sortie)), "resultats": sortie}
