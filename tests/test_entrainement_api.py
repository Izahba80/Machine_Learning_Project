import pandas as pd
from fastapi.testclient import TestClient

import src.gestion_modeles as gestion
from api.app import app

client = TestClient(app)


def creer_csv(path):
    donnees = pd.DataFrame({
        "temperature": [20 + (i % 15) for i in range(100)],
        "vibration": [1 + (i % 7) * 0.5 for i in range(100)],
        "station": ["A" if i % 2 == 0 else "B" for i in range(100)],
        "anomalie": [1 if i % 4 == 0 else 0 for i in range(100)],
    })
    donnees.to_csv(path, index=False)


def test_api_entrainement_et_historique_versions(tmp_path, monkeypatch):
    monkeypatch.setattr(gestion, "MODELS_DIR", tmp_path / "models")
    fichier = tmp_path / "mesures.csv"
    creer_csv(fichier)
    with fichier.open("rb") as contenu:
        response = client.post(
            "/entrainer",
            files={"fichier": ("mesures.csv", contenu, "text/csv")},
            data={
                "cible": "anomalie",
                "variables": '["temperature", "vibration", "station"]',
                "algorithmes": '["logistique"]',
                "taille_test": "0.2",
            },
        )
    assert response.status_code == 200, response.text
    resultat = response.json()
    assert resultat["statut"] == "entrainement_reussi"
    assert len(resultat["resultats"]) == 1

    liste = client.get("/modeles")
    assert liste.status_code == 200
    assert liste.json()["nombre_modeles"] == 1

    version = resultat["resultats"][0]["version"]
    detail = client.get(f"/modeles/{version}")
    assert detail.status_code == 200
    assert detail.json()["version"] == version


def test_api_entrainement_refuse_cible_inconnue(tmp_path):
    fichier = tmp_path / "mesures.csv"
    creer_csv(fichier)
    with fichier.open("rb") as contenu:
        response = client.post(
            "/entrainer",
            files={"fichier": ("mesures.csv", contenu, "text/csv")},
            data={"cible": "classe_absente", "algorithmes": '["logistique"]'},
        )
    assert response.status_code == 400
    assert "introuvable" in response.json()["detail"]
