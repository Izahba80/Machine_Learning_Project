
import pandas as pd

from src.config import DATASET_PATH


def analyser_dataset():

    # 1. Charger le dataset
    df = pd.read_csv(DATASET_PATH)

    print("=" * 60)
    print("1. PREMIERES OBSERVATIONS")
    print("=" * 60)
    print(df.head())

    # 2. Examiner la structure
    print("\n" + "=" * 60)
    print("2. STRUCTURE DU DATASET")
    print("=" * 60)
    df.info()

    # 3. Statistiques descriptives
    print("\n" + "=" * 60)
    print("3. STATISTIQUES DESCRIPTIVES")
    print("=" * 60)
    print(df.describe())

    # 4. Répartition des classes
    print("\n" + "=" * 60)
    print("4. REPARTITION DES CLASSES")
    print("=" * 60)
    print(df["anomalie"].value_counts())

    # 5. Répartition des types d'anomalies
    print("\n" + "=" * 60)
    print("5. TYPES D'ANOMALIES")
    print("=" * 60)
    print(df["type_anomalie"].value_counts())

    # 6. Vérification des valeurs manquantes
    print("\n" + "=" * 60)
    print("6. VALEURS MANQUANTES")
    print("=" * 60)
    print(df.isnull().sum())

    return df


if __name__ == "__main__":
    analyser_dataset()