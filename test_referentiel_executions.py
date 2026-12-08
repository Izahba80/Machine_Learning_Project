
import sqlite3
import tempfile
from pathlib import Path

import database.historique as historique


def tester_referentiel():
    # Utiliser une base temporaire indépendante
    with tempfile.TemporaryDirectory() as dossier:
        base_originale = historique.DATABASE_PATH
        historique.DATABASE_PATH = Path(dossier) / "test_sensoriq.db"

        try:
            historique.initialiser_tables_executions()

            # 1. Création
            execution_id = historique.creer_execution(
                type_analyse="test_integration",
                nom_fichier="jeu_test.csv",
                format_fichier="csv",
                parametres={"methode": "test"},
                nombre_observations=10,
            )

            print("1. Création :", execution_id)

            # 2. Variables
            nombre_variables = historique.enregistrer_variables_execution(
                execution_id,
                [
                    {
                        "nom_variable": "temperature",
                        "type_detecte": "numerique",
                        "est_numerique": True,
                        "ordre": 0,
                        "valeurs_manquantes": 0,
                        "valeurs_uniques": 10,
                        "statistiques": {"moyenne": 25.5},
                    }
                ],
            )

            print("2. Variables :", nombre_variables)

            # 3. Modèle
            modele_id = historique.enregistrer_modele_execution(
                execution_id=execution_id,
                version_modele="rf-test-001",
                algorithme="Random Forest",
                type_apprentissage="supervise",
                role_modele="principal",
                metadonnees={"version": "rf-test-001"},
                metriques={"accuracy": 0.95},
                parametres={"n_estimators": 100},
            )

            print("3. Modèle :", modele_id)

            # 4. Observations
            nombre_observations = historique.enregistrer_observations_execution(
                execution_id,
                [
                    {
                        "numero_ligne": 1,
                        "donnees_source": {"temperature": 25.0},
                        "donnees_derivees": {"prediction": 0},
                        "partition_donnees": "test",
                    },
                    {
                        "numero_ligne": 2,
                        "donnees_source": {"temperature": 80.0},
                        "donnees_derivees": {"prediction": 1},
                        "partition_donnees": "test",
                    },
                ],
            )

            print("4. Observations :", nombre_observations)

            # 5. Synthese
            historique.enregistrer_synthese_execution(
                execution_id=execution_id,
                resume="Analyse de test reussie.",
                methode="Random Forest",
                interpretation="Deux observations de test.",
                limites="Jeu de donnees artificiel.",
                conclusion="Test du referentiel.",
                recommandations="Poursuivre les verifications.",
                annexes=["histogramme.png"],
            )

            print("5. Synthese : enregistree")

            # 6. Cloture de l'execution
            historique.terminer_execution(
                execution_id,
                statut="terminee",
                statistiques={"nombre_observations": 2},
                qualite={"taux_validite": 100},
                avertissements=[],
            )

            resultat_final = historique.obtenir_execution(execution_id)
            assert resultat_final["statut"] == "terminee"

            print("6. Cloture : reussie")

            # 7. Figure apres cloture
            figure_id = historique.enregistrer_figure_execution(
                execution_id=execution_id,
                type_figure="histogramme",
                titre="Distribution des temperatures",
                chemin_fichier="reports/test/histogramme.png",
                legende="Distribution de test",
                configuration={"bins": 20},
                ordre=0,
            )

            print("7. Figure :", figure_id)

            # 8. Rapport apres cloture
            rapport_id = historique.enregistrer_rapport_execution(
                execution_id=execution_id,
                nom_fichier="rapport_test.pdf",
                version_generateur="1.0.0",
                chemin_pdf="reports/test/rapport_test.pdf",
                empreinte_pdf="empreinte-test",
                statut="genere",
            )

            print("8. Rapport :", rapport_id)

            # 9. Recuperation complete
            resultat = historique.obtenir_execution(execution_id)

            assert resultat is not None
            assert resultat["id"] == execution_id
            assert len(resultat["variables"]) == 1
            assert len(resultat["modeles"]) == 1
            assert len(resultat["observations"]) == 2
            assert len(resultat["figures"]) == 1
            assert resultat["synthese"] is not None
            assert len(resultat["rapports"]) == 1
            assert resultat["statut"] == "terminee"

            print("9. Recuperation complete : reussie")

            # 10. Vérifier la protection après clôture
            protection_verifiee = False

            try:
                historique.enregistrer_synthese_execution(
                    execution_id,
                    resume="Modification interdite.",
                )
            except ValueError:
                protection_verifiee = True

            assert protection_verifiee

            print("10. Protection après clôture : réussie")

            print("\nTOUS LES TESTS D'INTEGRATION SONT REUSSIS.")

        finally:
            historique.DATABASE_PATH = base_originale


if __name__ == "__main__":
    tester_referentiel()