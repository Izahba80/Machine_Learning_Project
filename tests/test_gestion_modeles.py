import json

import joblib
import numpy as np
import pandas as pd
import pytest

import src.gestion_modeles as gestion
from src.gestion_modeles import (
    ErreurEntrainement,
    entrainer_modeles_personnalises,
    lister_modeles,
)


def jeu_test(n=100):
    rng = np.random.default_rng(42)
    temperature = rng.normal(30, 8, n)
    vibration = rng.normal(2.5, 1.2, n)
    station = np.where(np.arange(n) % 2 == 0, "A", "B")
    anomalie = ((temperature > 30) | (vibration > 3)).astype(int)
    donnees = pd.DataFrame({
        "temperature": temperature,
        "vibration": vibration,
        "station": station,
        "anomalie": anomalie,
    })
    donnees.loc[[3, 12, 25], "temperature"] = np.nan
    donnees.loc[[5, 19], "station"] = None
    return donnees


def test_entraine_les_deux_modeles_et_calcule_metriques(tmp_path, monkeypatch):
    monkeypatch.setattr(gestion, "MODELS_DIR", tmp_path)
    resultat = entrainer_modeles_personnalises(
        jeu_test(), cible="anomalie", variables=["temperature", "vibration", "station"],
        algorithmes=["logistique", "random_forest"], random_state=42,
    )

    assert resultat["statut"] == "entrainement_reussi"
    assert len(resultat["resultats"]) == 2
    for modele in resultat["resultats"]:
        assert set(modele["metriques"]) == {"accuracy", "precision", "recall", "f1"}
        assert all(0 <= valeur <= 1 for valeur in modele["metriques"].values())
        chemin = tmp_path / modele["fichier_modele"]
        pipeline = joblib.load(chemin)
        assert pipeline.predict(jeu_test().loc[:4, ["temperature", "vibration", "station"]]).shape == (5,)

    registre = json.loads((tmp_path / "registre_modeles.json").read_text(encoding="utf-8"))
    assert len(registre) == 2
    assert len(lister_modeles()) == 2


def test_exclut_lignes_dont_la_cible_est_manquante(tmp_path, monkeypatch):
    monkeypatch.setattr(gestion, "MODELS_DIR", tmp_path)
    donnees = jeu_test()
    donnees.loc[[0, 1], "anomalie"] = np.nan
    resultat = entrainer_modeles_personnalises(
        donnees, cible="anomalie", algorithmes=["logistique"]
    )
    assert resultat["observations_exclues_cible_manquante"] == 2
    assert resultat["observations_utilisees"] == len(donnees) - 2


def test_refuse_cible_absente():
    with pytest.raises(ErreurEntrainement, match="introuvable"):
        entrainer_modeles_personnalises(jeu_test(), cible="classe_absente")


def test_refuse_cible_avec_une_seule_classe():
    donnees = jeu_test()
    donnees["anomalie"] = 0
    with pytest.raises(ErreurEntrainement, match="deux classes"):
        entrainer_modeles_personnalises(donnees, cible="anomalie")


def test_refuse_variable_cible_dans_les_features():
    with pytest.raises(ErreurEntrainement, match="ne doit pas figurer"):
        entrainer_modeles_personnalises(
            jeu_test(), cible="anomalie", variables=["temperature", "anomalie"]
        )


def test_pipeline_imputation_et_encodage_sont_persistes(tmp_path, monkeypatch):
    monkeypatch.setattr(gestion, "MODELS_DIR", tmp_path)
    resultat = entrainer_modeles_personnalises(
        jeu_test(), cible="anomalie", variables=["temperature", "station"],
        algorithmes=["logistique"],
    )
    version = resultat["resultats"][0]
    pipeline = joblib.load(tmp_path / version["fichier_modele"])
    assert "pretraitement" in pipeline.named_steps
    preprocesseur = pipeline.named_steps["pretraitement"]
    assert "numerique" in preprocesseur.named_transformers_
    assert "categoriel" in preprocesseur.named_transformers_


def test_selection_automatique_exclut_dates_et_colonnes_de_cible_derivees(tmp_path, monkeypatch):
    monkeypatch.setattr(gestion, "MODELS_DIR", tmp_path)
    donnees = jeu_test()
    donnees["timestamp"] = pd.date_range("2026-01-01", periods=len(donnees), freq="h").astype(str)
    donnees["type_anomalie"] = donnees["anomalie"].map({0: "normale", 1: "capteur"})
    resultat = entrainer_modeles_personnalises(
        donnees, cible="anomalie", algorithmes=["logistique"]
    )
    variables = resultat["resultats"][0]["variables"]
    assert "timestamp" not in variables
    assert "type_anomalie" not in variables
    assert "temperature" in variables
    assert "station" in variables
