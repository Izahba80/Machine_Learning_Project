
from io import BytesIO

import pandas as pd
from fastapi.testclient import TestClient

from api.app import app


client = TestClient(app)


def obtenir_donnees_csv():
    donnees = pd.DataFrame({
        "temperature": [25.5, 32.0, 28.5],
        "pression": [5.2, 6.0, 4.8],
        "vibration": [2.1, 3.0, 1.5],
        "humidite": [48.0, 55.0, 60.0]
    })

    return donnees.to_csv(index=False).encode("utf-8")


def test_importation_csv_reussie():
    contenu = obtenir_donnees_csv()

    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "capteurs.csv",
                contenu,
                "text/csv"
            )
        }
    )

    assert reponse.status_code == 200

    resultat = reponse.json()

    assert resultat["statut"] == "importation_reussie"
    assert resultat["nombre_observations"] == 3
    assert resultat["nombre_valides"] == 3
    assert resultat["nombre_rejetees"] == 0


def test_importation_excel_reussie():
    donnees = pd.DataFrame({
        "temperature": [25.5, 32.0],
        "pression": [5.2, 6.0],
        "vibration": [2.1, 3.0],
        "humidite": [48.0, 55.0]
    })

    fichier = BytesIO()
    donnees.to_excel(fichier, index=False)

    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "capteurs.xlsx",
                fichier.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        }
    )

    assert reponse.status_code == 200
    assert reponse.json()["nombre_valides"] == 2


def test_rejet_extension_non_autorisee():
    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "capteurs.txt",
                b"donnees de test",
                "text/plain"
            )
        }
    )

    assert reponse.status_code == 400


def test_rejet_fichier_vide():
    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "vide.csv",
                b"",
                "text/csv"
            )
        }
    )

    assert reponse.status_code == 400


def test_rejet_fichier_excel_invalide():
    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "faux.xlsx",
                b"ceci n'est pas un fichier Excel",
                "application/octet-stream"
            )
        }
    )

    assert reponse.status_code == 400


def test_rejet_fichier_trop_volumineux(monkeypatch):
    import api.app as module
    monkeypatch.setattr(module, "TAILLE_MAX_FICHIER", 10 * 1024 * 1024)
    contenu = b"A" * (10 * 1024 * 1024 + 1)

    reponse = client.post(
        "/importer",
        files={
            "fichier": (
                "volumineux.csv",
                contenu,
                "text/csv"
            )
        }
    )

    assert reponse.status_code == 413


def test_importation_depasse_limite_historique():
    contenu = b"mesure\n" + (b"1\n" * (11 * 1024 * 1024 // 2))
    reponse = client.post(
        "/importer",
        files={"fichier": ("volumineux.csv", contenu, "text/csv")},
    )
    assert reponse.status_code == 200


def test_importation_json_avec_colonnes_personnalisees():
    contenu = b'{"records": [{"temperature_air": 24.5, "station": "A"}, {"temperature_air": 25.1, "station": "B"}]}'
    reponse = client.post(
        "/importer",
        files={"fichier": ("mesures.json", contenu, "application/json")},
    )
    assert reponse.status_code == 200
    resultat = reponse.json()
    assert resultat["colonnes"] == ["temperature_air", "station"]
    assert resultat["nombre_observations"] == 2
    assert resultat["profil_colonnes"][0]["type_detecte"] == "numerique"
