
import numpy as np
import pandas as pd

from src.config import (
    N_OBSERVATIONS,
    RANDOM_STATE,
    NORMAL_RATIO,
    SENSOR_RANGES,
    DATASET_PATH
)


def generer_dataset():

    rng = np.random.default_rng(RANDOM_STATE)

    # 1. Déterminer le nombre de mesures
    n = N_OBSERVATIONS
    n_normal = int(n * NORMAL_RATIO)
    n_anormal = n - n_normal

    # 2. Générer les mesures normales
    temperature = rng.uniform(20, 40, n)
    pression = rng.uniform(3, 8, n)
    vibration = rng.uniform(0.5, 4, n)
    humidite = rng.uniform(30, 70, n)

    # 3. Initialiser les étiquettes
    anomalie = np.zeros(n, dtype=int)

    type_anomalie = np.full(
        n, "normale", dtype=object
    )

    # 4. Choisir les observations anormales
    indices = rng.choice(
        n,
        size=n_anormal,
        replace=False
    )

    # Répartir les anomalies en six catégories
    categories = [
        "temperature_elevee",
        "temperature_faible",
        "pression_elevee",
        "pression_faible",
        "vibration_elevee",
        "anomalie_combinee"
    ]

    affectations = rng.choice(
        categories,
        size=n_anormal
    )

    for index, categorie in zip(indices, affectations):

        anomalie[index] = 1
        type_anomalie[index] = categorie

        if categorie == "temperature_elevee":
            temperature[index] = rng.uniform(60, 100)

        elif categorie == "temperature_faible":
            temperature[index] = rng.uniform(-10, 10)

        elif categorie == "pression_elevee":
            pression[index] = rng.uniform(12, 20)

        elif categorie == "pression_faible":
            pression[index] = rng.uniform(0, 1.5)

        elif categorie == "vibration_elevee":
            vibration[index] = rng.uniform(8, 20)

        elif categorie == "anomalie_combinee":
            temperature[index] = rng.uniform(60, 100)
            vibration[index] = rng.uniform(8, 20)

    # 5. Construire le DataFrame
    df = pd.DataFrame({
        "timestamp": pd.date_range(
            start="2026-01-01",
            periods=n,
            freq="min"
        ),
        "temperature": temperature,
        "pression": pression,
        "vibration": vibration,
        "humidite": humidite,
        "anomalie": anomalie,
        "type_anomalie": type_anomalie
    })

    # 6. Mélanger les observations
    df = df.sample(
        frac=1,
        random_state=RANDOM_STATE
    ).reset_index(drop=True)

    # 7. Enregistrer le dataset
    DATASET_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(DATASET_PATH, index=False)

    print("Dataset généré avec succès !")
    print(f"Nombre d'observations : {len(df)}")
    print(f"Fichier : {DATASET_PATH}")

    return df


if __name__ == "__main__":
    generer_dataset()