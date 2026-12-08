import numpy as np
import pandas as pd
import pytest

from src.detection_non_supervisee import (
    detecter_anomalies,
    detecter_anomalies_progressif,
    predire_avec_modele_non_supervise,
    ErreurDetection,
    lister_modeles_non_supervises,
)


def test_isolation_forest_detecte_anomalies_sans_cible(tmp_path, monkeypatch):
    import src.detection_non_supervisee as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(42)
    df = pd.DataFrame({"temperature": rng.normal(25, 1, 100), "pression": rng.normal(5, .2, 100)})
    df.loc[99, "temperature"] = 100
    resultat = detecter_anomalies(df, contamination=0.05, n_estimators=100)
    assert resultat["nombre_anomalies"] >= 1
    assert set(resultat["resultats"]["detection"]) <= {"normale", "anomalie"}
    assert "score_anomalie" in resultat["resultats"]
    assert resultat["metadata"]["type_apprentissage"] == "non_supervise"
    assert len(lister_modeles_non_supervises()) == 1


def test_detection_refuse_absence_de_variables_numeriques():
    with pytest.raises(ErreurDetection):
        detecter_anomalies(pd.DataFrame({"nom": ["a"] * 12}))


def test_detection_refuse_contamination_invalide():
    df = pd.DataFrame({"mesure": np.arange(20, dtype=float)})
    with pytest.raises(ErreurDetection):
        detecter_anomalies(df, contamination=0.9)


def test_detection_multivariee_utilise_toutes_les_variables(tmp_path, monkeypatch):
    import src.detection_non_supervisee as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(33)
    df = pd.DataFrame({
        "temperature": rng.normal(20, 1, 80),
        "vibration": rng.normal(2, .2, 80),
        "pression": rng.normal(5, .3, 80),
    })
    df.loc[79, ["temperature", "vibration", "pression"]] = [60, 8, 15]
    resultat = detecter_anomalies(
        df,
        variables=["temperature", "vibration", "pression"],
        n_estimators=100,
    )
    assert resultat["metadata"]["variables"] == ["temperature", "vibration", "pression"]
    assert set(resultat["resultats"]["detection"]) <= {"normale", "anomalie"}


@pytest.mark.parametrize(
    "df,variables,message",
    [
        (pd.DataFrame({"categorie": ["a"] * 20, "mesure": np.arange(20)}),
         ["categorie"], "catégorielle"),
        (pd.DataFrame({"mesure": [1.0] * 20}), ["mesure"], "constante"),
        (pd.DataFrame({"mesure": [np.nan] * 20}), ["mesure"], "aucune valeur"),
        (pd.DataFrame({"mesure": np.arange(20, dtype=float)}),
         ["mesure", "mesure"], "double"),
    ],
)
def test_detection_refuse_selections_invalides(df, variables, message):
    with pytest.raises(ErreurDetection, match=message):
        detecter_anomalies(df, variables=variables, n_estimators=100)


def test_detection_impute_manquantes_et_refuse_infinies(tmp_path, monkeypatch):
    import src.detection_non_supervisee as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    df = pd.DataFrame({
        "mesure_a": np.linspace(1, 20, 20),
        "mesure_b": np.linspace(10, 30, 20),
    })
    df.loc[0, "mesure_a"] = np.nan
    resultat = detecter_anomalies(df, n_estimators=100)
    assert len(resultat["resultats"]) == 20

    df_inf = df.copy()
    df_inf.loc[1, "mesure_b"] = np.inf
    resultat = detecter_anomalies(df_inf, n_estimators=100)
    assert len(resultat["resultats"]) == 20


def test_reutilisation_version_non_supervisee(tmp_path, monkeypatch):
    import src.detection_non_supervisee as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(44)
    df = pd.DataFrame({
        "temperature": rng.normal(20, 1, 60),
        "vibration": rng.normal(2, .2, 60),
    })
    resultat = detecter_anomalies(df, variables=["temperature", "vibration"], n_estimators=100)
    nouvelles = pd.DataFrame({
        "temperature": [20.0, 21.0],
        "vibration": [2.0, np.nan],
    })
    reutilisation = predire_avec_modele_non_supervise(
        nouvelles,
        resultat["metadata"]["version"],
    )
    assert reutilisation["nombre_observations"] == 2
    assert set(reutilisation["resultats"]["detection"]) <= {"normale", "anomalie"}


def test_detection_progressive_reproductible(tmp_path, monkeypatch):
    import src.detection_non_supervisee as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")

    rng = np.random.default_rng(91)
    fichier = tmp_path / "grand.csv"
    pd.DataFrame({
        "temperature": rng.normal(25, 1, 25_000),
        "vibration": rng.normal(2, .2, 25_000),
    }).to_csv(fichier, index=False)

    export = tmp_path / "resultats.csv"
    premier = detecter_anomalies_progressif(
        fichier,
        variables=["temperature", "vibration"],
        n_estimators=50,
        random_state=42,
        taille_bloc=5000,
        taille_echantillon=5000,
        chemin_export=export,
    )
    second_export = tmp_path / "resultats-2.csv"
    second = detecter_anomalies_progressif(
        fichier,
        variables=["temperature", "vibration"],
        n_estimators=50,
        random_state=42,
        taille_bloc=5000,
        taille_echantillon=5000,
        chemin_export=second_export,
    )

    assert premier["nombre_observations"] == 25_000
    assert second["nombre_observations"] == 25_000
    assert premier["nombre_anomalies"] == second["nombre_anomalies"]
    assert export.is_file()
    assert second_export.is_file()
