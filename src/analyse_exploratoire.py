"""Analyse exploratoire automatique de jeux de données hétérogènes."""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


class ErreurAnalyseExploratoire(ValueError):
    """Erreur de validation des données d'exploration."""


def _json_value(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    return value.item() if isinstance(value, np.generic) else value


def _date_columns(df: pd.DataFrame) -> list[str]:
    found = []
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            found.append(str(col))
        elif any(token in str(col).lower() for token in ("date", "time", "timestamp", "heure", "temps")):
            parsed = pd.to_datetime(s, errors="coerce", format="mixed")
            if len(s) and parsed.notna().mean() >= 0.8:
                found.append(str(col))
    return found


def analyser_jeu_donnees(df: pd.DataFrame, limite_categories: int = 12) -> dict[str, Any]:
    """Calcule profils, statistiques, distributions, corrélations et séries temporelles."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ErreurAnalyseExploratoire("Le jeu de données est vide ou invalide.")
    if len(df.columns) == 0:
        raise ErreurAnalyseExploratoire("Aucune colonne exploitable n'a été détectée.")

    travail = df.copy(deep=True)
    numeric_cols = [str(c) for c in travail.columns if pd.api.types.is_numeric_dtype(travail[c]) and not pd.api.types.is_bool_dtype(travail[c])]
    bool_cols = [str(c) for c in travail.columns if pd.api.types.is_bool_dtype(travail[c])]
    date_cols = _date_columns(travail)
    profiles, stats, distributions, categories = [], {}, {}, {}

    for col in travail.columns:
        s = travail[col]
        if str(col) in numeric_cols:
            n = pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan)
            stats[str(col)] = {
                "moyenne": _json_value(n.mean()), "mediane": _json_value(n.median()),
                "ecart_type": _json_value(n.std()), "minimum": _json_value(n.min()),
                "maximum": _json_value(n.max()), "manquants": int(n.isna().sum()),
                "uniques": int(n.nunique(dropna=True)),
            }
            vals = n.dropna()
            if len(vals):
                counts, edges = np.histogram(vals, bins=min(20, max(5, int(np.sqrt(len(vals))))))
                distributions[str(col)] = {"comptages": counts.astype(int).tolist(), "bornes": [float(x) for x in edges.tolist()]}
        elif str(col) in bool_cols:
            categories[str(col)] = [{"modalite": str(k), "effectif": int(v)} for k, v in s.astype("string").fillna("Manquant").value_counts().head(limite_categories).items()]
        elif str(col) not in date_cols:
            counts = s.astype("string").fillna("Manquant").value_counts().head(limite_categories)
            categories[str(col)] = [{"modalite": str(k), "effectif": int(v)} for k, v in counts.items()]
        dtype = "booléen" if str(col) in bool_cols else "numérique" if str(col) in numeric_cols else "temporel" if str(col) in date_cols else "catégoriel/texte"
        profiles.append({"variable": str(col), "type": dtype, "manquants": int(s.isna().sum()), "uniques": int(s.nunique(dropna=True))})

    corr = {}
    if len(numeric_cols) >= 2:
        matrix = travail[numeric_cols].apply(pd.to_numeric, errors="coerce").corr().replace([np.inf, -np.inf], np.nan)
        corr = {str(row): {str(col): _json_value(matrix.loc[row, col]) for col in numeric_cols} for row in numeric_cols}

    temporal = {}
    for col in date_cols:
        parsed = pd.to_datetime(travail[col], errors="coerce", format="mixed")
        temporal[col] = {"dates_valides": int(parsed.notna().sum()), "debut": _json_value(parsed.min()), "fin": _json_value(parsed.max())}

    preview = travail.head(1000).replace({np.nan: None}).to_dict(orient="records")
    safe_preview = [{str(k): _json_value(v) for k, v in row.items()} for row in preview]
    return {
        "nombre_observations": int(len(travail)), "nombre_variables": int(len(travail.columns)),
        "colonnes_numeriques": numeric_cols, "colonnes_booleennes": bool_cols,
        "colonnes_temporelles": date_cols, "profil": profiles, "statistiques": stats,
        "distributions": distributions, "categories": categories,
        "correlations": corr, "profil_temporel": temporal, "apercu": safe_preview,
    }
