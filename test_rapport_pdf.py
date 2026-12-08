
from src.generateur_rapport_pdf import generer_rapport_pdf

donnees_test = {
    "lot": {
        "id": 999,
        "nom_fichier": "test_capteurs.csv",
        "format_fichier": "csv",
        "date_analyse": "2026-12-03T18:00:00+00:00",
        "nombre_total": 5,
        "nombre_valides": 5,
        "nombre_rejetees": 0,
        "nombre_normales": 3,
        "nombre_anomalies": 2,
        "taux_anomalies": 40.0,
        "statut": "termine"
    },
    "qualite": {
        "valeurs_manquantes": 0,
        "valeurs_infinies": 0,
        "doublons": 0,
        "taux_validite": 100.0
    },
    "resultats": [
        {
            "numero_ligne": 2,
            "temperature": 25.5,
            "pression": 5.2,
            "vibration": 1.1,
            "humidite": 45.0,
            "prediction": 0,
            "diagnostic": "Normal",
            "probabilite_anomalie": 0.08
        },
        {
            "numero_ligne": 3,
            "temperature": 27.0,
            "pression": 5.5,
            "vibration": 1.4,
            "humidite": 48.0,
            "prediction": 0,
            "diagnostic": "Normal",
            "probabilite_anomalie": 0.12
        },
        {
            "numero_ligne": 4,
            "temperature": 36.5,
            "pression": 7.8,
            "vibration": 3.7,
            "humidite": 65.0,
            "prediction": 1,
            "diagnostic": "Anomalie",
            "probabilite_anomalie": 0.91
        },
        {
            "numero_ligne": 5,
            "temperature": 24.8,
            "pression": 5.0,
            "vibration": 1.0,
            "humidite": 42.0,
            "prediction": 0,
            "diagnostic": "Normal",
            "probabilite_anomalie": 0.05
        },
        {
            "numero_ligne": 6,
            "temperature": 38.0,
            "pression": 7.5,
            "vibration": 3.9,
            "humidite": 68.0,
            "prediction": 1,
            "diagnostic": "Anomalie",
            "probabilite_anomalie": 0.96
        }
    ]
}



# ============================================================
# GENERATION ET VERIFICATION DU PDF
# ============================================================

pdf = generer_rapport_pdf(donnees_test)

chemin_pdf = "rapport_test_sensoriq.pdf"

with open(chemin_pdf, "wb") as fichier:
    fichier.write(pdf.getvalue())

print("Rapport PDF généré avec succès.")
print(f"Taille du fichier : {len(pdf.getvalue())} octets.")
print(f"Fichier : {chemin_pdf}")
print(f"Signature PDF valide : {pdf.getvalue().startswith(b'%PDF')}")
