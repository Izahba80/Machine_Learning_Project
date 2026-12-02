
from pathlib import Path

import joblib
import pandas as pd
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from database.historique import (
    initialiser_base,
    enregistrer_analyse,
    lister_analyses,
    obtenir_analyse
)

# --------------------------------------------------
# 1. CONFIGURATION DE L'API
# --------------------------------------------------

app = FastAPI(
    title="API de détection d'anomalies en instrumentation",
    description=(
        "API permettant de détecter les anomalies "
        "à partir des mesures de capteurs."
    ),
    version="1.0.0"
)

# --------------------------------------------------
# CONFIGURATION CORS
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)


# --------------------------------------------------
# 2. CHARGEMENT DU MODELE ENTRAINE
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "models" / "modele_random_forest.pkl"

modele = joblib.load(MODEL_PATH)
# Initialisation de la base de données SQLite
initialiser_base()

# --------------------------------------------------
# 3. DEFINITION DES DONNEES D'ENTREE
# --------------------------------------------------

class MesuresCapteurs(BaseModel):

    temperature: float = Field(
        description="Température mesurée en degrés Celsius"
    )

    pression: float = Field(
        description="Pression mesurée en bar"
    )

    vibration: float = Field(
        description="Vibration mesurée en mm/s"
    )

    humidite: float = Field(
        description="Humidité mesurée en pourcentage"
    )


# --------------------------------------------------
# 4. ROUTE PRINCIPALE
# --------------------------------------------------

@app.get("/")
def accueil():

    return {
        "message": "API de détection d'anomalies opérationnelle",
        "modele": "Random Forest",
        "version": "1.0.0"
    }


# --------------------------------------------------
# 5. ROUTE DE VERIFICATION
# --------------------------------------------------

@app.get("/health")
def verification():

    return {
        "statut": "operationnel",
        "modele_charge": True
    }


# --------------------------------------------------
# 6. ROUTE DE PREDICTION
# --------------------------------------------------



@app.post("/predire")
def predire(mesures: MesuresCapteurs):

    # --------------------------------------------------
    # 1. PREPARATION DES MESURES
    # --------------------------------------------------

    donnees = pd.DataFrame([{
        "temperature": mesures.temperature,
        "pression": mesures.pression,
        "vibration": mesures.vibration,
        "humidite": mesures.humidite
    }])

    # --------------------------------------------------
    # 2. VERIFICATION DES CLASSES DU MODELE
    # --------------------------------------------------

    if not hasattr(modele, "classes_"):
        raise HTTPException(
            status_code=500,
            detail="Le modèle ne possède pas d'attribut classes_."
        )

    classes_modele = list(modele.classes_)

    if 0 not in classes_modele or 1 not in classes_modele:
        raise HTTPException(
            status_code=500,
            detail=(
                "Configuration invalide du modèle : "
                "les classes 0 et 1 doivent être présentes."
            )
        )

    # --------------------------------------------------
    # 3. PREDICTION
    # --------------------------------------------------

    try:
        prediction = int(modele.predict(donnees)[0])

        probabilites = modele.predict_proba(donnees)[0]

    except Exception as erreur:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la prédiction : {str(erreur)}"
        )

    # Vérification de la cohérence des probabilités
    if len(probabilites) != len(classes_modele):
        raise HTTPException(
            status_code=500,
            detail=(
                "Incohérence entre les classes "
                "et les probabilités du modèle."
            )
        )

    # Vérification de la classe prédite
    if prediction not in (0, 1):
        raise HTTPException(
            status_code=500,
            detail="Le modèle a retourné une classe inconnue."
        )

    # Vérification des valeurs probabilistes
    probabilites = [
        float(probabilite) for probabilite in probabilites
    ]

    if not all(
        0.0 <= probabilite <= 1.0
        for probabilite in probabilites
    ):
        raise HTTPException(
            status_code=500,
            detail="Le modèle a retourné une probabilité invalide."
        )

    # --------------------------------------------------
    # 4. EXTRACTION DE LA PROBABILITE D'ANOMALIE
    # --------------------------------------------------

    indice_anomalie = classes_modele.index(1)

    probabilite_anomalie = probabilites[indice_anomalie]

    # --------------------------------------------------
    # 5. CONSTRUCTION DU DIAGNOSTIC
    # --------------------------------------------------

    diagnostic = (
        "Anomalie détectée"
        if prediction == 1
        else "Fonctionnement normal"
    )

    # --------------------------------------------------
    # 6. ENREGISTREMENT DANS SQLITE
    # --------------------------------------------------

    mesures_dict = donnees.to_dict(orient="records")[0]

    try:
        id_analyse = enregistrer_analyse(
            mesures=mesures_dict,
            prediction=prediction,
            diagnostic=diagnostic,
            probabilite_anomalie=probabilite_anomalie
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Impossible d'enregistrer l'analyse dans SQLite."
        )

    # --------------------------------------------------
    # 7. REPONSE DE L'API
    # --------------------------------------------------

    return {
        "id_analyse": id_analyse,
        "prediction": prediction,
        "diagnostic": diagnostic,
        "probabilite_anomalie": round(
            probabilite_anomalie, 4
        ),
        "mesures_analysees": mesures_dict
    }
# --------------------------------------------------
# 8. CONSULTATION DE L'HISTORIQUE
# --------------------------------------------------

@app.get("/historique")
def consulter_historique(limite: int = Query(default=100, ge=1, le=1000)):

    analyses = lister_analyses(limite)

    return {
        "nombre_analyses": len(analyses),
        "analyses": analyses
    }


# --------------------------------------------------
# 9. CONSULTATION D'UNE ANALYSE
# --------------------------------------------------

@app.get("/historique/{id_analyse}")
def consulter_analyse(id_analyse: int):

    analyse = obtenir_analyse(id_analyse)

    if analyse is None:
        raise HTTPException(
            status_code=404,
            detail="Analyse introuvable."
        )

    return analyse