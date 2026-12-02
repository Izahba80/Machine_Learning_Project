
import pandas as pd

from src.config import DATA_PROCESSED_DIR


# --------------------------------------------------
# 1. CHARGEMENT DU DATASET
# --------------------------------------------------

DATASET_PATH = DATA_PROCESSED_DIR / "dataset_nettoye.csv"


def charger_dataset():

    assert DATASET_PATH.exists(), (
        f"Dataset introuvable : {DATASET_PATH}"
    )

    return pd.read_csv(DATASET_PATH)


# --------------------------------------------------
# 2. TEST DE L'EXISTENCE DU DATASET
# --------------------------------------------------

def test_dataset_existe():

    assert DATASET_PATH.exists()


# --------------------------------------------------
# 3. TEST DU NOMBRE D'OBSERVATIONS
# --------------------------------------------------

def test_nombre_observations():

    df = charger_dataset()

    assert len(df) == 10000


# --------------------------------------------------
# 4. TEST DES COLONNES
# --------------------------------------------------

def test_colonnes_dataset():

    df = charger_dataset()

    colonnes_attendues = [
        "timestamp",
        "temperature",
        "pression",
        "vibration",
        "humidite",
        "anomalie",
        "type_anomalie"
    ]

    assert list(df.columns) == colonnes_attendues


# --------------------------------------------------
# 5. TEST DES VALEURS MANQUANTES
# --------------------------------------------------

def test_absence_valeurs_manquantes():

    df = charger_dataset()

    assert df.isnull().sum().sum() == 0


# --------------------------------------------------
# 6. TEST DES DOUBLONS
# --------------------------------------------------

def test_absence_doublons():

    df = charger_dataset()

    assert df.duplicated().sum() == 0


# --------------------------------------------------
# 7. TEST DE LA REPARTITION DES CLASSES
# --------------------------------------------------

def test_repartition_classes():

    df = charger_dataset()

    repartition = df["anomalie"].value_counts().to_dict()

    assert repartition.get(0, 0) == 7000
    assert repartition.get(1, 0) == 3000


# --------------------------------------------------
# 8. TEST DE VALIDITE DES MESURES
# --------------------------------------------------

def test_validite_mesures_capteurs():

    df = charger_dataset()

    colonnes_capteurs = [
        "temperature",
        "pression",
        "vibration",
        "humidite"
    ]

    # Vérifier que les valeurs sont numériques
    assert df[colonnes_capteurs].select_dtypes(
        include="number"
    ).shape[1] == 4

    # Vérifier que les valeurs sont finies
    assert df[colonnes_capteurs].notna().all().all()
    assert df[colonnes_capteurs].apply(
        lambda colonne: colonne.map(
            lambda valeur: abs(valeur) != float("inf")
        )
    ).all().all()
