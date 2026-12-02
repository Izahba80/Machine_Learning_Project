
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

    assert donnees["statut"] == "operationnel"
    assert donnees["modele_charge"] is True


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
