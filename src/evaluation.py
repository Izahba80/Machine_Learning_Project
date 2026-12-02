
import pandas as pd
import joblib
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
    ConfusionMatrixDisplay
)

from src.config import (
    DATA_PROCESSED_DIR,
    MODELS_DIR,
    REPORTS_DIR,
    RANDOM_STATE
)


def evaluer_modeles():

    # 1. Charger les données
    X = pd.read_csv(DATA_PROCESSED_DIR / "X_variables.csv")
    y = pd.read_csv(DATA_PROCESSED_DIR / "y_cible.csv")["anomalie"]

    # 2. Reproduire exactement la séparation utilisée
    # pendant l'entraînement
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=RANDOM_STATE,
        stratify=y
    )

    # 3. Charger les modèles entraînés
    modeles = {
        "Logistic Regression": joblib.load(
            MODELS_DIR / "modele_logistique.pkl"
        ),
        "Random Forest": joblib.load(
            MODELS_DIR / "modele_random_forest.pkl"
        )
    }

    resultats = []

    # 4. Évaluer chaque modèle
    for nom, modele in modeles.items():

        print("\n" + "=" * 60)
        print(f"EVALUATION : {nom}")
        print("=" * 60)

        # Effectuer les prédictions
        y_pred = modele.predict(X_test)

        # Calculer les métriques
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(
            y_test, y_pred, zero_division=0
        )
        recall = recall_score(
            y_test, y_pred, zero_division=0
        )
        f1 = f1_score(
            y_test, y_pred, zero_division=0
        )

        print(f"Accuracy  : {accuracy:.4f}")
        print(f"Precision : {precision:.4f}")
        print(f"Recall    : {recall:.4f}")
        print(f"F1-score  : {f1:.4f}")

        # Rapport de classification
        print("\nRapport de classification :")
        print(classification_report(
            y_test,
            y_pred,
            target_names=["Normale", "Anomalie"],
            zero_division=0
        ))

        # Matrice de confusion
        matrice = confusion_matrix(y_test, y_pred)

        print("Matrice de confusion :")
        print(matrice)

        # Enregistrer les résultats
        resultats.append({
            "Modele": nom,
            "Accuracy": accuracy,
            "Precision": precision,
            "Recall": recall,
            "F1-score": f1
        })

        # Générer la visualisation
        affichage = ConfusionMatrixDisplay(
            confusion_matrix=matrice,
            display_labels=["Normale", "Anomalie"]
        )

        affichage.plot(cmap="Blues", values_format="d")
        plt.title(f"Matrice de confusion - {nom}")
        plt.tight_layout()

        nom_fichier = nom.lower().replace(" ", "_")
        plt.savefig(
            REPORTS_DIR / "figures" /
            f"matrice_confusion_{nom_fichier}.png"
        )

        plt.show()
        plt.close()

    # 5. Comparer les modèles
    df_resultats = pd.DataFrame(resultats)

    print("\n" + "=" * 60)
    print("COMPARAISON DES MODELES")
    print("=" * 60)
    print(df_resultats.to_string(index=False))

    # 6. Enregistrer les résultats
    chemin_resultats = REPORTS_DIR / "comparaison_modeles.csv"

    df_resultats.to_csv(
        chemin_resultats,
        index=False
    )

    print("\nRésultats enregistrés dans :")
    print(chemin_resultats)


if __name__ == "__main__":
    evaluer_modeles()
