
import pandas as pd
import pytest

from src.importation_donnees import (
    ErreurImportation,
    importer_donnees,
    inspecter_fichier_progressif,
)


@pytest.fixture
def donnees_valides():
    return pd.DataFrame({
        "temperature": [25.5, 32.0, 28.5],
        "pression": [5.2, 6.0, 4.8],
        "vibration": [2.1, 3.0, 1.5],
        "humidite": [48.0, 55.0, 60.0]
    })


def test_importation_csv(tmp_path, donnees_valides):
    fichier = tmp_path / "capteurs.csv"
    donnees_valides.to_csv(fichier, index=False)

    resultat = importer_donnees(fichier)

    assert len(resultat["donnees_valides"]) == 3
    assert resultat["rapport"]["nombre_valides"] == 3
    assert resultat["format"] == ".csv"


def test_importation_excel(tmp_path, donnees_valides):
    fichier = tmp_path / "capteurs.xlsx"
    donnees_valides.to_excel(fichier, index=False)

    resultat = importer_donnees(fichier)

    assert len(resultat["donnees_valides"]) == 3
    assert resultat["rapport"]["nombre_valides"] == 3
    assert resultat["format"] == ".xlsx"


def test_reconnaissance_ordre_colonnes(tmp_path, donnees_valides):
    fichier = tmp_path / "colonnes_inversees.csv"

    donnees_valides[
        ["humidite", "vibration", "temperature", "pression"]
    ].to_csv(fichier, index=False)

    resultat = importer_donnees(fichier)

    assert list(resultat["donnees_valides"].columns) == [
        "temperature",
        "pression",
        "vibration",
        "humidite"
    ]


def test_detection_valeurs_invalides(tmp_path):
    donnees = pd.DataFrame({
        "temperature": [25.0, None, 30.0, float("inf")],
        "pression": [5.0, 6.0, 4.0, 5.0],
        "vibration": [2.0, 2.5, "invalide", 3.0],
        "humidite": [45.0, 50.0, 55.0, 60.0]
    })

    fichier = tmp_path / "donnees_invalides.csv"
    donnees.to_csv(fichier, index=False)

    resultat = importer_donnees(fichier)
    rapport = resultat["rapport"]

    assert rapport["nombre_total"] == 4
    assert rapport["nombre_valides"] == 1
    assert rapport["nombre_rejetees"] == 3
    assert rapport["valeurs_manquantes"] == 2
    assert rapport["valeurs_infinies"] == 1


def test_acceptation_schema_personnalise(tmp_path):
    donnees = pd.DataFrame({
        "temperature_air": [25.0],
        "niveau_eau": [1.8],
    })
    fichier = tmp_path / "schema_personnalise.csv"
    donnees.to_csv(fichier, index=False)

    resultat = importer_donnees(fichier)
    assert resultat["colonnes"] == ["temperature_air", "niveau_eau"]
    assert resultat["rapport"]["schema_historique_capteurs"] is False


def test_rejet_format_non_autorise(tmp_path):
    fichier = tmp_path / "donnees.txt"
    fichier.write_text("Données de test", encoding="utf-8")

    with pytest.raises(ErreurImportation):
        importer_donnees(fichier)


def test_importation_json_tableau_objets(tmp_path):
    fichier = tmp_path / "mesures.json"
    fichier.write_text(
        '[{"temperature_air": 25.2, "station": "A"}, '
        '{"temperature_air": 27.1, "station": "B"}]',
        encoding="utf-8",
    )
    resultat = importer_donnees(fichier)
    assert resultat["colonnes"] == ["temperature_air", "station"]
    assert resultat["rapport"]["nombre_total"] == 2
    assert resultat["profil_colonnes"][0]["type_detecte"] == "numerique"
    assert resultat["profil_colonnes"][1]["type_detecte"] == "categoriel"


def test_importation_json_enveloppe_records(tmp_path):
    fichier = tmp_path / "records.json"
    fichier.write_text(
        '{"records": [{"mesure": 1}, {"mesure": 2}]}',
        encoding="utf-8",
    )
    resultat = importer_donnees(fichier)
    assert len(resultat["donnees_exploitables"]) == 2
    assert resultat["rapport"]["schema_historique_capteurs"] is False


def test_importation_jsonl(tmp_path):
    fichier = tmp_path / "mesures.jsonl"
    fichier.write_text('{"pression": 4.2}\n{"pression": 4.8}\n', encoding="utf-8")
    resultat = importer_donnees(fichier)
    assert resultat["rapport"]["nombre_total"] == 2
    assert resultat["colonnes"] == ["pression"]


def test_importation_csv_variables_personnalisees(tmp_path):
    fichier = tmp_path / "personnalise.csv"
    pd.DataFrame({
        "temperature_air": [22.5, 23.0],
        "station_id": ["ST01", "ST02"],
        "etat": ["normal", "alerte"],
    }).to_csv(fichier, index=False)
    resultat = importer_donnees(fichier)
    assert resultat["colonnes"] == ["temperature_air", "station_id", "etat"]
    assert len(resultat["donnees_valides"].columns) == 3
    assert resultat["rapport"]["nombre_valides"] == 2


def test_json_invalide_est_refuse(tmp_path):
    fichier = tmp_path / "invalide.json"
    fichier.write_text('{not-json}', encoding="utf-8")
    with pytest.raises(ErreurImportation):
        importer_donnees(fichier)


def test_inspection_progressive_csv_grand_volume(tmp_path):
    fichier = tmp_path / "grand.csv"
    with fichier.open("w", encoding="utf-8") as flux:
        flux.write("index,temperature,station\n")
        for index in range(120_000):
            flux.write(f"{index},{20 + index % 100},S-{index % 10}\n")

    resultat = inspecter_fichier_progressif(
        fichier,
        taille_bloc=10_000,
        taille_echantillon=5_000,
    )
    assert resultat["progressif"] is True
    assert resultat["rapport"]["nombre_total"] == 120_000
    assert resultat["rapport"]["nombre_colonnes"] == 3
    assert resultat["rapport"]["taille_echantillon"] == 5_000
