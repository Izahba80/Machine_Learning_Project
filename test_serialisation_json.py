
import json
import numpy as np
import pandas as pd

from database.historique import _convertir_valeur_json


def tester_serialisation():

    donnees = {
        "entier_numpy": np.int64(25),
        "decimal_numpy": np.float64(23.5),
        "booleen_numpy": np.bool_(True),
        "valeur_nan": np.nan,
        "valeur_inf": np.inf,
        "valeur_manquante": pd.NA,
        "date": pd.Timestamp("2026-12-06 10:30:00"),
        "tableau": np.array([1, 2, 3]),
        "structure": {
            "mesures": [np.float64(12.5), np.nan, np.int32(8)]
        },
    }

    converties = _convertir_valeur_json(donnees)

    resultat_json = json.dumps(
        converties,
        ensure_ascii=False,
        allow_nan=False,
    )

    resultat = json.loads(resultat_json)

    assert resultat["entier_numpy"] == 25
    assert resultat["decimal_numpy"] == 23.5
    assert resultat["booleen_numpy"] is True
    assert resultat["valeur_nan"] is None
    assert resultat["valeur_inf"] is None
    assert resultat["valeur_manquante"] is None
    assert resultat["date"] == "2026-12-06T10:30:00"
    assert resultat["tableau"] == [1, 2, 3]
    assert resultat["structure"]["mesures"] == [12.5, None, 8]

    print("1. Types NumPy : réussis")
    print("2. Valeurs manquantes : réussies")
    print("3. Dates : réussies")
    print("4. Tableaux et structures imbriquées : réussis")
    print("5. Sérialisation JSON stricte : réussie")
    print("\nTOUS LES TESTS DE SÉRIALISATION SONT RÉUSSIS.")


if __name__ == "__main__":
    tester_serialisation()
