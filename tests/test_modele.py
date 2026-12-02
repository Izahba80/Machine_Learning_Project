
from pathlib import Path

import joblib
import pandas as pd
import numpy as np

from src.config import MODELS_DIR


# --------------------------------------------------
# 1. CONFIGURATION DU MODELE
# --------------------------------------------------

MODEL_PATH = MODELS_DIR / "modele_random_forest.pkl"


# --------------------------------------------------
# 2. TEST DE L'EXISTENCE DU FICHIER
# --------------------------------------------------

def test_fichier_modele_existe():

    assert MODEL_PATH.exists(), (
        f"Le fichier du modèle est introuvable : {MODEL_PATH}"
    )


# --------------------------------------------------
# 3. TEST DU CHARGEMENT DU MODELE
# --------------------------------------------------

def test_chargement_modele():

    modele = joblib.load(MODEL_PATH)

    assert modele is not None

    assert hasattr(modele, "predict")
    assert hasattr(modele, "predict_proba")


# --------------------------------------------------
# 4. TEST DU NOMBRE DE VARIABLES D'ENTREE
# --------------------------------------------------

def test_nombre_variables_entree():

    modele = joblib.load(MODEL_PATH)

    assert modele.n_features_in_ == 4


# --------------------------------------------------
# 5. TEST DE PREDICTION NORMALE
# --------------------------------------------------

def test_prediction_mesure_normale():

    modele = joblib.load(MODEL_PATH)

    donnees = pd.DataFrame([{
        "temperature": 32.5,
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }])

    prediction = modele.predict(donnees)

    assert int(prediction[0]) == 0


# --------------------------------------------------
# 6. TEST DE DETECTION D'UNE ANOMALIE
# --------------------------------------------------

def test_prediction_mesure_anormale():

    modele = joblib.load(MODEL_PATH)

    donnees = pd.DataFrame([{
        "temperature": 85.0,
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }])

    prediction = modele.predict(donnees)

    assert int(prediction[0]) == 1


# --------------------------------------------------
# 7. TEST DE VALIDITE DES PROBABILITES
# --------------------------------------------------

def test_validite_probabilites():

    modele = joblib.load(MODEL_PATH)

    donnees = pd.DataFrame([{
        "temperature": 32.5,
        "pression": 5.2,
        "vibration": 2.1,
        "humidite": 48.0
    }])

    probabilites = modele.predict_proba(donnees)[0]

    # Vérifier que les probabilités sont comprises entre 0 et 1
    assert np.all(probabilites >= 0)
    assert np.all(probabilites <= 1)

    # Vérifier que leur somme vaut 1
    assert np.isclose(np.sum(probabilites), 1.0)
