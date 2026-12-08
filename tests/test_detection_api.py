import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

import src.detection_non_supervisee as detection
from api.app import app

client = TestClient(app)


def test_api_detection_sans_cible(tmp_path, monkeypatch):
    monkeypatch.setattr(detection, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(10)
    df = pd.DataFrame({"capteur_a": rng.normal(0, 1, 80), "capteur_b": rng.normal(5, 1, 80)})
    fichier = tmp_path / "non_etiquete.csv"
    df.to_csv(fichier, index=False)
    with fichier.open("rb") as stream:
        response = client.post("/detecter-anomalies", files={"fichier": ("non_etiquete.csv", stream, "text/csv")}, data={"contamination": "0.05", "n_estimators": "100"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["statut"] == "detection_reussie"
    assert body["metadata"]["type_apprentissage"] == "non_supervise"
    assert len(body["apercu"]) == 80


def test_api_liste_registre_non_supervise(tmp_path, monkeypatch):
    monkeypatch.setattr(detection, "MODELS_DIR", tmp_path / "models")
    response = client.get("/modeles-non-supervises")
    assert response.status_code == 200
    assert "modeles" in response.json()


def test_api_reutilise_modele_non_supervise(tmp_path, monkeypatch):
    monkeypatch.setattr(detection, "MODELS_DIR", tmp_path / "models")
    rng = np.random.default_rng(12)
    df = pd.DataFrame({
        "capteur_a": rng.normal(0, 1, 60),
        "capteur_b": rng.normal(5, 1, 60),
    })
    fichier = tmp_path / "entrainement.csv"
    df.to_csv(fichier, index=False)
    with fichier.open("rb") as stream:
        entrainement = client.post(
            "/detecter-anomalies",
            files={"fichier": ("entrainement.csv", stream, "text/csv")},
            data={"variables": '["capteur_a", "capteur_b"]', "n_estimators": "100"},
        )
    assert entrainement.status_code == 200, entrainement.text
    version = entrainement.json()["metadata"]["version"]

    nouveau = pd.DataFrame({"capteur_a": [0.0, 20.0], "capteur_b": [5.0, 10.0]})
    response = client.post(
        f"/predire-modele-non-supervise/{version}",
        files={"fichier": ("nouveau.csv", nouveau.to_csv(index=False).encode(), "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["statut"] == "prediction_non_supervisee_reussie"


def test_api_detection_csv_depasse_10mo_avec_chemin_progressif(tmp_path, monkeypatch):
    rng = np.random.default_rng(123)
    fichier = tmp_path / "metropt-like.csv"
    padding = "X" * 220
    with fichier.open("w", encoding="utf-8", newline="") as flux:
        flux.write("capteur_a,capteur_b,station\n")
        for index in range(50_000):
            flux.write(
                f"{rng.normal():.6f},{rng.normal():.6f},{padding}\n"
            )

    assert fichier.stat().st_size > 10 * 1024 * 1024
    with fichier.open("rb") as stream:
        response = client.post(
            "/detecter-anomalies",
            files={"fichier": ("metropt-like.csv", stream, "text/csv")},
            data={
                "variables": '["capteur_a", "capteur_b"]',
                "contamination": "0.05",
                "n_estimators": "50",
                "random_state": "42",
                "taille_echantillon": "5000",
                "taille_bloc": "5000",
            },
        )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["metadata"]["nombre_observations_analysees"] == 50_000
    assert body["metadata"]["nombre_observations_entrainement"] == 5000
