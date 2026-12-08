"""Préparation traçable des jeux de données (copie dérivée, sans mutation source)."""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler

METHODES_IMPUTATION = {"auto", "moyenne", "mediane", "mode", "constante", "interpolation"}
METHODES_NORMALISATION = {"aucune", "standard", "minmax", "robuste"}


class ErreurPreparation(ValueError):
    """Erreur de configuration ou de préparation des données."""


def _statistiques(df: pd.DataFrame) -> dict[str, Any]:
    resultat = {}
    for col in df.columns:
        s = df[col]
        numerique = pd.to_numeric(s, errors="coerce")
        if pd.api.types.is_numeric_dtype(s) or numerique.notna().sum() > 0:
            vals = numerique.replace([np.inf, -np.inf], np.nan).dropna()
            resultat[str(col)] = {
                "type": "numerique",
                "non_manquantes": int(vals.size),
                "manquantes": int(s.isna().sum()),
                "moyenne": None if vals.empty else float(vals.mean()),
                "mediane": None if vals.empty else float(vals.median()),
                "ecart_type": None if vals.size < 2 else float(vals.std()),
                "minimum": None if vals.empty else float(vals.min()),
                "maximum": None if vals.empty else float(vals.max()),
            }
        else:
            non_vides = s.dropna()
            # Les objets imbriqués (dict/list) ne sont pas nécessairement hashables.
            valeurs = non_vides.map(lambda valeur: repr(valeur) if isinstance(valeur, (dict, list, set)) else str(valeur))
            frequences = valeurs.value_counts()
            resultat[str(col)] = {
                "type": "structure" if non_vides.map(lambda v: isinstance(v, (dict, list, set))).any()
                        else ("categoriel" if valeurs.nunique() <= 30 else "texte"),
                "non_manquantes": int(non_vides.size),
                "manquantes": int(s.isna().sum()),
                "modalite_dominante": None if frequences.empty else str(frequences.index[0]),
                "modalites_uniques": int(valeurs.nunique()),
            }
    return resultat


def preparer_jeu_donnees(
    donnees: pd.DataFrame,
    methode_numerique: str = "auto",
    methode_categorielle: str = "mode",
    methode_temporelle: str = "interpolation",
    normalisation: str = "aucune",
    constantes: dict[str, Any] | None = None,
    colonnes_a_normaliser: list[str] | None = None,
) -> dict[str, Any]:
    """Impute et normalise une copie. Les colonnes texte/structurées restent intactes.

    Cette préparation exploratoire ajuste les paramètres sur le jeu fourni entier.
    Pour une évaluation ML, les imputers/scalers doivent être ajustés sur le train
    uniquement (Pipeline sklearn), puis appliqués à validation/test.
    """
    if not isinstance(donnees, pd.DataFrame) or donnees.empty:
        raise ErreurPreparation("Le jeu de données est vide ou invalide.")
    if methode_numerique not in METHODES_IMPUTATION - {"mode"}:
        raise ErreurPreparation("Méthode d'imputation numérique non autorisée.")
    if methode_categorielle not in {"mode", "constante"}:
        raise ErreurPreparation("Méthode catégorielle : utilisez mode ou constante.")
    if methode_temporelle not in {"interpolation", "ffill", "bfill", "constante"}:
        raise ErreurPreparation("Méthode temporelle non autorisée.")
    if normalisation not in METHODES_NORMALISATION:
        raise ErreurPreparation("Méthode de normalisation non autorisée.")

    original = donnees.copy(deep=True)
    traite = donnees.copy(deep=True)
    constantes = constantes or {}
    profil = []
    colonnes_numeriques = []
    colonnes_categorielles = []
    colonnes_temporelles = []
    colonnes_non_traitees = []

    for col in traite.columns:
        serie = traite[col]
        # Les valeurs +/-infini sont considérées comme manquantes pour les colonnes numériques.
        numerique = pd.to_numeric(serie, errors="coerce")
        est_numerique = pd.api.types.is_numeric_dtype(serie) or (
            serie.notna().sum() > 0 and numerique.notna().sum() >= serie.notna().sum() * 0.9
        )
        if est_numerique:
            traite[col] = numerique.replace([np.inf, -np.inf], np.nan)
            s = traite[col]
            manquants_avant = int(s.isna().sum())
            if manquants_avant:
                methode = methode_numerique
                if methode == "auto":
                    methode = "mediane"
                if not s.notna().any():
                    # Évite le calcul d'une moyenne/médiane sur une colonne vide.
                    valeur = constantes.get(str(col), 0)
                elif methode == "moyenne":
                    valeur = s.mean()
                elif methode == "mediane":
                    valeur = s.median()
                elif methode == "constante":
                    valeur = constantes.get(str(col), 0)
                elif methode == "interpolation":
                    valeur = None
                    traite[col] = s.interpolate(limit_direction="both")
                else:
                    raise ErreurPreparation("Méthode numérique incompatible.")
                if valeur is not None:
                    traite[col] = traite[col].fillna(valeur)
                # Une colonne totalement vide ne peut être imputée par moyenne/médiane.
                if traite[col].isna().any():
                    valeur_secours = constantes.get(str(col), 0)
                    traite[col] = traite[col].fillna(valeur_secours)
            colonnes_numeriques.append(col)
            profil.append({"colonne": str(col), "type": "numerique",
                           "manquants_avant": manquants_avant,
                           "manquants_apres": int(traite[col].isna().sum()),
                           "methode": methode_numerique})
            continue

        # Reconnaissance temporelle prudente par dtype ou nom de colonne.
        nom = str(col).casefold()
        est_temporel = pd.api.types.is_datetime64_any_dtype(serie) or any(
            token in nom for token in ("date", "time", "timestamp", "heure")
        )
        if est_temporel:
            dates = pd.to_datetime(serie, errors="coerce")
            if dates.notna().any():
                traite[col] = dates
                manquants_avant = int(dates.isna().sum())
                if manquants_avant:
                    if methode_temporelle == "interpolation":
                        # Forcer la précision nanoseconde avant la conversion numérique.
                        # Cela évite que Pandas interprète les entiers dans une autre unité.
                        dates_ns = dates.astype("datetime64[ns]")
                        valeurs = dates_ns.astype("int64").astype("float64")
                        valeurs = valeurs.where(dates_ns.notna(), np.nan)
                        interp = valeurs.interpolate(limit_direction="both")
                        traite[col] = pd.to_datetime(
                            interp.round().astype("int64"), unit="ns"
                        )
                    elif methode_temporelle == "ffill":
                        traite[col] = dates.ffill().bfill()
                    elif methode_temporelle == "bfill":
                        traite[col] = dates.bfill().ffill()
                    else:
                        valeur = constantes.get(str(col))
                        if valeur is None:
                            raise ErreurPreparation(f"Une constante est requise pour {col}.")
                        traite[col] = dates.fillna(pd.to_datetime(valeur))
                colonnes_temporelles.append(col)
                profil.append({"colonne": str(col), "type": "date_heure",
                               "manquants_avant": manquants_avant,
                               "manquants_apres": int(traite[col].isna().sum()),
                               "methode": methode_temporelle})
                continue

        if serie.map(lambda valeur: isinstance(valeur, (dict, list, set))).any():
            colonnes_non_traitees.append(col)
            profil.append({"colonne": str(col), "type": "structure",
                           "manquants_avant": int(serie.isna().sum()),
                           "manquants_apres": int(serie.isna().sum()),
                           "methode": "conservation"})
            continue

        if pd.api.types.is_bool_dtype(serie) or serie.dtype == object or pd.api.types.is_string_dtype(serie):
            manquants_avant = int(serie.isna().sum())
            if manquants_avant:
                if methode_categorielle == "mode" and not serie.dropna().empty:
                    valeur = serie.mode(dropna=True).iloc[0]
                else:
                    valeur = constantes.get(str(col), "Non renseigné")
                traite[col] = serie.fillna(valeur)
            colonnes_categorielles.append(col)
            profil.append({"colonne": str(col), "type": "categoriel",
                           "manquants_avant": manquants_avant,
                           "manquants_apres": int(traite[col].isna().sum()),
                           "methode": methode_categorielle})
        else:
            # Listes/dictionnaires et types non interprétables : conservation explicite.
            colonnes_non_traitees.append(col)
            profil.append({"colonne": str(col), "type": "non_traite",
                           "manquants_avant": int(serie.isna().sum()),
                           "manquants_apres": int(serie.isna().sum()),
                           "methode": "conservation"})

    colonnes_scale = [c for c in colonnes_numeriques if
                      colonnes_a_normaliser is None or str(c) in colonnes_a_normaliser]
    if normalisation != "aucune" and colonnes_scale:
        scaler_cls = {"standard": StandardScaler, "minmax": MinMaxScaler,
                      "robuste": RobustScaler}[normalisation]
        scaler = scaler_cls()
        traite.loc[:, colonnes_scale] = scaler.fit_transform(traite[colonnes_scale])
    else:
        scaler = None

    return {
        "donnees_originales": original,
        "donnees_preparees": traite,
        "statistiques_avant": _statistiques(original),
        "statistiques_apres": _statistiques(traite),
        "profil_preparation": profil,
        "colonnes_numeriques": [str(c) for c in colonnes_numeriques],
        "colonnes_categorielles": [str(c) for c in colonnes_categorielles],
        "colonnes_temporelles": [str(c) for c in colonnes_temporelles],
        "colonnes_non_traitees": [str(c) for c in colonnes_non_traitees],
        "normalisation": normalisation,
        "colonnes_normalisees": [str(c) for c in colonnes_scale] if scaler else [],
        "avertissement_ml": (
            "Préparation exploratoire ajustée sur l'ensemble du jeu. Pour entraîner "
            "ou évaluer un modèle, ajuster imputation et normalisation sur le train "
            "uniquement et appliquer ces paramètres à validation/test."
        ),
    }
