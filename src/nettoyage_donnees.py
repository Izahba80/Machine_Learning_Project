
import pandas as pd

from src.config import DATASET_PATH, DATA_PROCESSED_DIR


def nettoyer_dataset():

    # 1. Charger le dataset brut
    df = pd.read_csv(DATASET_PATH)

    print("=" * 60)
    print("1. DIMENSIONS INITIALES")
    print("=" * 60)
    print(f"Nombre de lignes : {df.shape[0]}")
    print(f"Nombre de colonnes : {df.shape[1]}")

    # 2. Vérifier les doublons
    print("\n" + "=" * 60)
    print("2. VERIFICATION DES DOUBLONS")
    print("=" * 60)

    doublons = df.duplicated().sum()
    print(f"Nombre de doublons : {doublons}")

    df = df.drop_duplicates()

    # 3. Convertir timestamp en datetime
    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        errors="coerce"
    )

    # 4. Vérifier les valeurs manquantes
    print("\n" + "=" * 60)
    print("3. VALEURS MANQUANTES")
    print("=" * 60)

    print(df.isnull().sum())

    # 5. Supprimer les lignes contenant des valeurs manquantes
    df = df.dropna()

    # 6. Vérifier les dimensions finales
    print("\n" + "=" * 60)
    print("4. DIMENSIONS FINALES")
    print("=" * 60)

    print(f"Nombre de lignes : {df.shape[0]}")
    print(f"Nombre de colonnes : {df.shape[1]}")

    # 7. Enregistrer le dataset nettoyé
    DATA_PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    chemin_sortie = DATA_PROCESSED_DIR / "dataset_nettoye.csv"

    df.to_csv(chemin_sortie, index=False)

    print("\nDataset nettoyé enregistré avec succès !")
    print(f"Emplacement : {chemin_sortie}")

##########################

    # 8. Séparer les variables explicatives X et la cible y
    colonnes_capteurs = [
        "temperature",
        "pression",
        "vibration",
        "humidite"
    ]

    X = df[colonnes_capteurs]
    y = df["anomalie"]

    # 9. Enregistrer X et y séparément
    X.to_csv(
        DATA_PROCESSED_DIR / "X_variables.csv",
        index=False
    )

    y.to_csv(
        DATA_PROCESSED_DIR / "y_cible.csv",
        index=False
    )

    print("\nSéparation des variables terminée !")
    print(f"Dimensions de X : {X.shape}")
    print(f"Dimensions de y : {y.shape}")
    print("\nRépartition de la cible :")
    print(y.value_counts())

#####################""
    return df


if __name__ == "__main__":
    nettoyer_dataset()
