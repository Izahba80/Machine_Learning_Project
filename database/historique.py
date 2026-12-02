
from pathlib import Path
import sqlite3
from datetime import datetime, timezone


# ============================================================
# CONFIGURATION DE LA BASE DE DONNÉES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "data"
DATABASE_PATH = DATABASE_DIR / "sensoriq.db"


# ============================================================
# CONNEXION À SQLITE
# ============================================================

def obtenir_connexion():
    """
    Établit une connexion à la base de données SQLite.
    """

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connexion = sqlite3.connect(DATABASE_PATH)
    connexion.row_factory = sqlite3.Row

    return connexion


# ============================================================
# INITIALISATION DE LA BASE DE DONNÉES
# ============================================================

def initialiser_base():
    """
    Crée la table historique_analyses si elle n'existe pas.
    """

    connexion = obtenir_connexion()

    try:
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS historique_analyses (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                date_analyse TEXT NOT NULL,

                temperature REAL NOT NULL,
                pression REAL NOT NULL,
                vibration REAL NOT NULL,
                humidite REAL NOT NULL,

                prediction INTEGER NOT NULL
                    CHECK (prediction IN (0, 1)),

                diagnostic TEXT NOT NULL,

                probabilite_anomalie REAL NOT NULL
                    CHECK (
                        probabilite_anomalie >= 0
                        AND probabilite_anomalie <= 1
                    )
            )
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_date_analyse
            ON historique_analyses(date_analyse)
        """)

        connexion.commit()

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT D'UNE ANALYSE
# ============================================================

def enregistrer_analyse(mesures, prediction, diagnostic,
                        probabilite_anomalie):
    """
    Enregistre une analyse effectuée par le modèle ML.

    Retourne l'identifiant de l'analyse enregistrée.
    """

    date_analyse = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connexion = obtenir_connexion()

    try:
        curseur = connexion.execute("""
            INSERT INTO historique_analyses (
                date_analyse,
                temperature,
                pression,
                vibration,
                humidite,
                prediction,
                diagnostic,
                probabilite_anomalie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            date_analyse,
            mesures["temperature"],
            mesures["pression"],
            mesures["vibration"],
            mesures["humidite"],
            prediction,
            diagnostic,
            probabilite_anomalie
        ))

        connexion.commit()

        return curseur.lastrowid

    finally:
        connexion.close()


# ============================================================
# CONSULTATION DE L'HISTORIQUE
# ============================================================

def lister_analyses(limite=100):
    """
    Retourne les analyses les plus récentes.
    """

    connexion = obtenir_connexion()

    try:
        resultats = connexion.execute("""
            SELECT *
            FROM historique_analyses
            ORDER BY id DESC
            LIMIT ?
        """, (limite,)).fetchall()

        return [dict(ligne) for ligne in resultats]

    finally:
        connexion.close()


# ============================================================
# CONSULTATION D'UNE ANALYSE PAR IDENTIFIANT
# ============================================================

def obtenir_analyse(id_analyse):
    """
    Retourne les détails d'une analyse particulière.
    """

    connexion = obtenir_connexion()

    try:
        resultat = connexion.execute("""
            SELECT *
            FROM historique_analyses
            WHERE id = ?
        """, (id_analyse,)).fetchone()

        return dict(resultat) if resultat else None

    finally:
        connexion.close()