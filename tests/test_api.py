
from fastapi.testclient import TestClient

from api.app import app


# --------------------------------------------------
# 1. INITIALISATION DU CLIENT DE TEST
# --------------------------------------------------

client = TestClient(app)


# --------------------------------------------------
# 2. TEST DE LA ROUTE D'ACCUEIL
# --------------------------------------------------

def test_accueil():

    response = client.get("/")

    assert response.status_code == 200

    donnees = response.json()

    assert donnees["modele"] == "Random Forest"
    assert donnees["version"] == "1.0.0"


# --------------------------------------------------
# 3. TEST DE LA ROUTE DE VERIFICATION
# --------------------------------------------------

def test_health():

    response = client.get("/health")

    assert response.status_code == 200

    donnees = response.json()

    assert donnees["statut"] in {"operationnel", "degrade"}
    assert isinstance(donnees["modele_charge"], bool)
    assert isinstance(donnees["base_donnees_disponible"], bool)


# --------------------------------------------------
# 4. TEST D'UNE PREDICTION NORMALE
# --------------------------------------------------

def test_prediction_normale():

    mesures = {
        "temperature": 32.5,
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }

    response = client.post("/predire", json=mesures)

    assert response.status_code == 200

    resultat = response.json()

    assert resultat["prediction"] == 0
    assert resultat["diagnostic"] == "Fonctionnement normal"


# --------------------------------------------------
# 5. TEST D'UNE ANOMALIE DE TEMPERATURE
# --------------------------------------------------

def test_prediction_anomalie_temperature():

    mesures = {
        "temperature": 85.0,
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }

    response = client.post("/predire", json=mesures)

    assert response.status_code == 200

    resultat = response.json()

    assert resultat["prediction"] == 1
    assert resultat["diagnostic"] == "Anomalie détectée"


# --------------------------------------------------
# 6. TEST DE VALIDATION DES DONNEES
# --------------------------------------------------

def test_validation_donnee_invalide():

    mesures = {
        "temperature": "chaud",
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }

    response = client.post("/predire", json=mesures)

    assert response.status_code == 422

def test_preparation_donnees_api(tmp_path):
    fichier = tmp_path / "personnalise.csv"
    fichier.write_text("temperature_air,station\n10,A\n,A\n30,B\n", encoding="utf-8")
    with open(fichier, "rb") as contenu:
        response = client.post(
            "/preparer",
            files={"fichier": ("personnalise.csv", contenu, "text/csv")},
            data={"methode_numerique": "mediane", "methode_categorielle": "mode",
                  "normalisation": "standard"},
        )
    assert response.status_code == 200
    resultat = response.json()
    assert resultat["statut"] == "preparation_reussie"
    assert resultat["nombre_observations"] == 3
    assert resultat["colonnes_normalisees"] == ["temperature_air"]
    assert resultat["statistiques_apres"]["temperature_air"]["manquantes"] == 0
    assert len(resultat["apercu_prepare"]) == 3


def test_preparation_refuse_methode_invalide(tmp_path):
    fichier = tmp_path / "donnees.csv"
    fichier.write_text("x\n1\n2\n", encoding="utf-8")
    with open(fichier, "rb") as contenu:
        response = client.post(
            "/preparer",
            files={"fichier": ("donnees.csv", contenu, "text/csv")},
            data={"normalisation": "inconnue"},
        )
    assert response.status_code == 400
