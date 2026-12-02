
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from src.config import DATASET_PATH, REPORTS_DIR


def visualiser_dataset():

    # 1. Charger les données
    df = pd.read_csv(DATASET_PATH)

    # Créer le répertoire des figures
    figures_dir = REPORTS_DIR / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    # Définir un style graphique
    sns.set_theme(style="whitegrid")

    # 2. Distribution des classes
    plt.figure(figsize=(8, 5))
    sns.countplot(data=df, x="anomalie")
    plt.title("Répartition des observations normales et anormales")
    plt.xlabel("Classe (0 = normale, 1 = anormale)")
    plt.ylabel("Nombre d'observations")
    plt.tight_layout()
    plt.savefig(figures_dir / "repartition_classes.png")
    plt.show()

    # 3. Distribution des mesures des capteurs
    capteurs = [
        "temperature",
        "pression",
        "vibration",
        "humidite"
    ]

    for capteur in capteurs:

        plt.figure(figsize=(8, 5))

        sns.histplot(
            data=df,
            x=capteur,
            hue="anomalie",
            bins=40,
            kde=True,
            element="step"
        )

        plt.title(f"Distribution de {capteur}")
        plt.xlabel(capteur)
        plt.ylabel("Fréquence")
        plt.tight_layout()

        plt.savefig(
            figures_dir / f"distribution_{capteur}.png"
        )

        plt.show()

    # 4. Comparaison normale/anormale
    plt.figure(figsize=(10, 6))

    sns.boxplot(
        data=df,
        x="anomalie",
        y="temperature"
    )

    plt.title("Comparaison des températures")
    plt.xlabel("Classe (0 = normale, 1 = anormale)")
    plt.ylabel("Température (°C)")
    plt.tight_layout()

    plt.savefig(figures_dir / "boxplot_temperature.png")
    plt.show()

    # 5. Matrice de corrélation
    plt.figure(figsize=(8, 6))

    correlation = df[capteurs].corr()

    sns.heatmap(
        correlation,
        annot=True,
        cmap="coolwarm",
        fmt=".2f"
    )

    plt.title("Matrice de corrélation des capteurs")
    plt.tight_layout()

    plt.savefig(figures_dir / "matrice_correlation.png")
    plt.show()

    print("Visualisations générées avec succès !")
    print(f"Figures enregistrées dans : {figures_dir}")


if __name__ == "__main__":
    visualiser_dataset()
