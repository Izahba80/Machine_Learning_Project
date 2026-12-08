import pandas as pd
import pytest

from src.importation_donnees import importer_donnees


@pytest.mark.parametrize("separateur", [",", ";", "\t", "|"])
def test_detection_automatique_separateur_csv(tmp_path, separateur):
    fichier = tmp_path / "mesures.csv"
    fichier.write_text(
        separateur.join(["temperature", "pression", "vibration", "humidite"])
        + "\n"
        + separateur.join(["25", "1010", "0.4", "60"])
        + "\n"
        + separateur.join(["85", "800", "9.8", "10"])
        + "\n",
        encoding="utf-8",
    )

    resultat = importer_donnees(fichier)

    assert resultat["colonnes"] == ["temperature", "pression", "vibration", "humidite"]
    assert resultat["donnees_brutes"].shape == (2, 4)
    assert all(resultat["profil_colonnes"][i]["type_detecte"] == "numerique" for i in range(4))


def test_csv_virgule_standard_reste_compatible(tmp_path):
    fichier = tmp_path / "standard.csv"
    pd.DataFrame({"a": [1, 2], "b": [3, 4]}).to_csv(fichier, index=False)
    resultat = importer_donnees(fichier)
    assert resultat["donnees_brutes"].shape == (2, 2)
