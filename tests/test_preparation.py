import pandas as pd
import numpy as np
import pytest

from src.preparation_donnees import preparer_jeu_donnees, ErreurPreparation


def test_imputation_numerique_et_categorielle_sans_modifier_source():
    source = pd.DataFrame({
        "temperature_air": [10.0, np.nan, 30.0],
        "station": ["A", None, "A"],
    })
    copie = source.copy(deep=True)
    resultat = preparer_jeu_donnees(source)
    prepare = resultat["donnees_preparees"]
    assert prepare["temperature_air"].isna().sum() == 0
    assert prepare["temperature_air"].iloc[1] == 20.0
    assert prepare["station"].iloc[1] == "A"
    pd.testing.assert_frame_equal(source, copie)
    assert resultat["statistiques_avant"]["temperature_air"]["manquantes"] == 1
    assert resultat["statistiques_apres"]["temperature_air"]["manquantes"] == 0


def test_colonne_numerique_entierement_vide():
    source = pd.DataFrame({"mesure": [np.nan, np.nan]})
    resultat = preparer_jeu_donnees(source)
    assert resultat["donnees_preparees"]["mesure"].tolist() == [0.0, 0.0]


def test_normalisation_standard():
    source = pd.DataFrame({"x": [1.0, 2.0, 3.0], "station": ["A", "B", "A"]})
    resultat = preparer_jeu_donnees(source, normalisation="standard")
    x = resultat["donnees_preparees"]["x"]
    assert abs(float(x.mean())) < 1e-9
    assert abs(float(x.std(ddof=0)) - 1.0) < 1e-9
    assert resultat["colonnes_normalisees"] == ["x"]


def test_interpolation_temporelle():
    source = pd.DataFrame({
        "timestamp": ["2026-01-01", None, "2026-01-03"],
        "mesure": [1.0, 2.0, 3.0],
    })
    resultat = preparer_jeu_donnees(source)
    dates = resultat["donnees_preparees"]["timestamp"]
    assert dates.isna().sum() == 0
    assert dates.iloc[1] == pd.Timestamp("2026-01-02")


def test_structure_non_traitee_est_preservee():
    source = pd.DataFrame({"objet": [{"a": 1}, {"b": 2}]})
    resultat = preparer_jeu_donnees(source)
    assert resultat["donnees_preparees"]["objet"].tolist() == source["objet"].tolist()
    assert resultat["colonnes_non_traitees"] == ["objet"]


def test_methodes_invalides_refusees():
    with pytest.raises(ErreurPreparation):
        preparer_jeu_donnees(pd.DataFrame({"x": [1, 2]}), normalisation="zscore")
