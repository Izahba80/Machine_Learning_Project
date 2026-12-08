import pandas as pd
import pytest
from src.analyse_exploratoire import analyser_jeu_donnees, ErreurAnalyseExploratoire


def test_analyse_numerique_et_correlation():
    df = pd.DataFrame({"temperature": [20, 21, 22, 23], "pression": [1000, 1001, 1002, 1003]})
    result = analyser_jeu_donnees(df)
    assert result["nombre_observations"] == 4
    assert result["colonnes_numeriques"] == ["temperature", "pression"]
    assert result["statistiques"]["temperature"]["moyenne"] == 21.5
    assert result["correlations"]["temperature"]["pression"] == pytest.approx(1.0)
    assert "temperature" in result["distributions"]


def test_analyse_categories_et_manquants():
    df = pd.DataFrame({"mesure": [1.0, None, 3.0], "etat": ["OK", "OK", "Alerte"]})
    result = analyser_jeu_donnees(df)
    assert result["statistiques"]["mesure"]["manquants"] == 1
    assert result["categories"]["etat"][0] == {"modalite": "OK", "effectif": 2}


def test_detection_colonne_temporelle():
    df = pd.DataFrame({"date_mesure": ["2026-01-01", "2026-01-02"], "temperature": [20, 21]})
    result = analyser_jeu_donnees(df)
    assert "date_mesure" in result["colonnes_temporelles"]
    assert result["profil_temporel"]["date_mesure"]["dates_valides"] == 2


def test_jeu_vide_refuse():
    with pytest.raises(ErreurAnalyseExploratoire):
        analyser_jeu_donnees(pd.DataFrame())
