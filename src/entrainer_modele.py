
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from src.config import DATA_PROCESSED_DIR, MODELS_DIR, RANDOM_STATE


def entrainer_modeles():

    # 1. Charger les variables explicatives et la cible
    X = pd.read_csv(DATA_PROCESSED_DIR / "X_variables.csv")
    y = pd.read_csv(DATA_PROCESSED_DIR / "y_cible.csv")["anomalie"]

    print("Dataset chargé avec succès.")
    print(f"Dimensions X : {X.shape}")
    print(f"Dimensions y : {y.shape}")

    # 2. Séparer les données en entraînement et test
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=RANDOM_STATE,
        stratify=y
    )

    print("\nRépartition des données :")
    print(f"Entraînement : {X_train.shape[0]} observations")
    print(f"Test : {X_test.shape[0]} observations")

    # 3. Définir le pipeline de régression logistique
    pipeline_logistique = Pipeline([
        ("imputation", SimpleImputer(strategy="median")),
        ("standardisation", StandardScaler()),
        ("classification", LogisticRegression(
            max_iter=1000,
            random_state=RANDOM_STATE
        ))
    ])

    # 4. Définir le pipeline Random Forest
    pipeline_foret = Pipeline([
        ("imputation", SimpleImputer(strategy="median")),
        ("classification", RandomForestClassifier(
            n_estimators=100,
            random_state=RANDOM_STATE,
            n_jobs=-1
        ))
    ])

    # 5. Entraîner les deux modèles
    pipeline_logistique.fit(X_train, y_train)
    pipeline_foret.fit(X_train, y_train)

    print("\nEntraînement terminé avec succès.")

    # 6. Créer le dossier des modèles
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # 7. Sauvegarder les modèles
    joblib.dump(
        pipeline_logistique,
        MODELS_DIR / "modele_logistique.pkl"
    )

    joblib.dump(
        pipeline_foret,
        MODELS_DIR / "modele_random_forest.pkl"
    )

    print("\nModèles sauvegardés :")
    print(MODELS_DIR / "modele_logistique.pkl")
    print(MODELS_DIR / "modele_random_forest.pkl")

    return (
        pipeline_logistique,
        pipeline_foret,
        X_train,
        X_test,
        y_train,
        y_test
    )


if __name__ == "__main__":
    entrainer_modeles()