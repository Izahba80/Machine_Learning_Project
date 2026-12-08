import numpy as np
import pandas as pd
import pytest

from src.gestion_modeles import entrainer_modeles_personnalises, predire_avec_version, ErreurEntrainement


def test_prediction_avec_pipeline_versionne(tmp_path, monkeypatch):
    import src.gestion_modeles as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(7)
    df = pd.DataFrame({"temperature": rng.normal(25, 4, 100), "vibration": rng.normal(2, .5, 100)})
    df["anomalie"] = (df["temperature"] > 27).astype(int)
    resultat = entrainer_modeles_personnalises(df, "anomalie", algorithmes=["random_forest"], n_estimators=50)
    version = resultat["resultats"][0]["version"]
    nouveau = df.drop(columns="anomalie").head(5)
    prediction = predire_avec_version(nouveau, version)
    assert len(prediction["resultats"]) == 5
    assert "prediction" in prediction["resultats"]
    assert "probabilite_maximale" in prediction["resultats"]


def test_prediction_refuse_colonne_manquante(tmp_path, monkeypatch):
    import src.gestion_modeles as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(8)
    df = pd.DataFrame({"x": rng.normal(size=60), "anomalie": [0, 1] * 30})
    result = entrainer_modeles_personnalises(df, "anomalie", algorithmes=["random_forest"], n_estimators=50)
    with pytest.raises(ErreurEntrainement):
        predire_avec_version(pd.DataFrame({"autre": [1, 2]}), result["resultats"][0]["version"])


def test_api_prediction_avec_version(tmp_path, monkeypatch):
    import io
    from fastapi.testclient import TestClient
    from api.app import app
    import src.gestion_modeles as module
    monkeypatch.setattr(module, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(19)
    df = pd.DataFrame({"capteur": rng.normal(size=100), "anomalie": [0, 1] * 50})
    trained = entrainer_modeles_personnalises(df, "anomalie", algorithmes=["random_forest"], n_estimators=50)
    version = trained["resultats"][0]["version"]
    nouveau = pd.DataFrame({"capteur": [0.1, 2.0]})
    client = TestClient(app)
    response = client.post(f"/predire-modele/{version}", files={"fichier": ("nouveau.csv", nouveau.to_csv(index=False).encode(), "text/csv")})
    assert response.status_code == 200, response.text
    assert response.json()["statut"] == "prediction_reussie"
    assert len(response.json()["resultats"]) == 2
