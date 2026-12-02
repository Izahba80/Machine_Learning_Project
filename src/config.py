from pathlib import Path

# Chemin racine du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# Répertoires de stockage
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"

# Dataset
N_OBSERVATIONS = 10_000
RANDOM_STATE = 42

# Proportions des données
NORMAL_RATIO = 0.70
ANOMALY_RATIO = 0.30

# Plages normales de fonctionnement
SENSOR_RANGES = {
    "temperature": (20, 40),
    "pression": (3, 8),
    "vibration": (0.5, 4),
    "humidite": (30, 70)
}

# Nom du fichier de données
DATASET_PATH = DATA_RAW_DIR / "dataset_capteurs.csv"