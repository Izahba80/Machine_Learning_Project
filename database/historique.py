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
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connexion = sqlite3.connect(DATABASE_PATH)
    connexion.row_factory = sqlite3.Row

    # Activation des contraintes de clés étrangères
    connexion.execute("PRAGMA foreign_keys = ON")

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
# INITIALISATION DU STOCKAGE DES ANALYSES PAR LOTS
# ============================================================

def initialiser_tables_lots():
    """
    Crée les tables nécessaires au stockage des analyses
    individuelles et globales effectuées à partir de fichiers.
    """

    connexion = obtenir_connexion()

    try:
        # Table principale des lots
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS analyses_lots (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                nom_fichier TEXT NOT NULL,

                format_fichier TEXT NOT NULL
                    CHECK (format_fichier IN ('csv', 'xlsx')),

                date_analyse TEXT NOT NULL,

                nombre_total INTEGER NOT NULL
                    CHECK (nombre_total >= 0),

                nombre_valides INTEGER NOT NULL
                    CHECK (nombre_valides >= 0),

                nombre_rejetees INTEGER NOT NULL
                    CHECK (nombre_rejetees >= 0),

                nombre_normales INTEGER NOT NULL DEFAULT 0
                    CHECK (nombre_normales >= 0),

                nombre_anomalies INTEGER NOT NULL DEFAULT 0
                    CHECK (nombre_anomalies >= 0),

                taux_anomalies REAL NOT NULL DEFAULT 0
                    CHECK (
                        taux_anomalies >= 0
                        AND taux_anomalies <= 100
                    ),

                statut TEXT NOT NULL DEFAULT 'termine'
                    CHECK (
                        statut IN ('en_cours', 'termine', 'echec')
                    )
            )
        """)

        # Table des résultats individuels
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS resultats_lots (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                lot_id INTEGER NOT NULL,

                numero_ligne INTEGER NOT NULL,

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
                    ),

                FOREIGN KEY (lot_id)
                    REFERENCES analyses_lots(id)
                    ON DELETE CASCADE,

                UNIQUE (lot_id, numero_ligne)
            )
        """)

        # Table du rapport de qualité
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS qualite_lots (

                lot_id INTEGER PRIMARY KEY,

                valeurs_manquantes INTEGER NOT NULL DEFAULT 0,

                valeurs_infinies INTEGER NOT NULL DEFAULT 0,

                doublons INTEGER NOT NULL DEFAULT 0,

                taux_validite REAL NOT NULL DEFAULT 0
                    CHECK (
                        taux_validite >= 0
                        AND taux_validite <= 100
                    ),

                FOREIGN KEY (lot_id)
                    REFERENCES analyses_lots(id)
                    ON DELETE CASCADE
            )
        """)

                # Table des paramètres détectés dans chaque lot
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS parametres_lots (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                lot_id INTEGER NOT NULL,

                nom_parametre TEXT NOT NULL,

                type_donnee TEXT NOT NULL,

                est_numerique INTEGER NOT NULL DEFAULT 0,

                est_horodatage INTEGER NOT NULL DEFAULT 0,

                ordre_colonne INTEGER NOT NULL,

                FOREIGN KEY (lot_id)
                    REFERENCES analyses_lots(id)
                    ON DELETE CASCADE,

                UNIQUE (lot_id, nom_parametre)
            )
        """)

        # Table des valeurs numériques des paramètres
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS valeurs_parametres_lots (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                lot_id INTEGER NOT NULL,

                numero_ligne INTEGER NOT NULL,

                parametre_id INTEGER NOT NULL,

                valeur REAL,

                valeur_originale TEXT,

                FOREIGN KEY (lot_id)
                    REFERENCES analyses_lots(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (parametre_id)
                    REFERENCES parametres_lots(id)
                    ON DELETE CASCADE,

                UNIQUE (
                    lot_id,
                    numero_ligne,
                    parametre_id
                )
            )
        """)

        # Migration : ajout de la colonne des valeurs originales
        colonnes_valeurs = {
            colonne["name"]
            for colonne in connexion.execute(
                "PRAGMA table_info(valeurs_parametres_lots)"
            ).fetchall()
        }

        if "valeur_originale" not in colonnes_valeurs:
            connexion.execute("""
                ALTER TABLE valeurs_parametres_lots
                ADD COLUMN valeur_originale TEXT
            """)

        # Index pour accélérer les recherches
        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_lots_date
            ON analyses_lots(date_analyse)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_resultats_lot
            ON resultats_lots(lot_id)
        """)

        connexion.commit()

    finally:
        connexion.close()



# ============================================================
# INITIALISATION DU REFERENTIEL CENTRAL DES EXECUTIONS
# ============================================================

def initialiser_tables_executions():
    """
    Initialise le référentiel central de persistance de SensorIQ.

    Les tables historiques sont conservées.
    Chaque exécution possède ses propres variables, modèles,
    observations, figures, synthèses et rapports.
    """

    connexion = obtenir_connexion()

    try:
        # ----------------------------------------------------
        # 1. TABLE PRINCIPALE DES EXECUTIONS
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS executions_analyses (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                type_analyse TEXT NOT NULL,

                nom_fichier TEXT,

                format_fichier TEXT,

                date_debut TEXT NOT NULL,

                date_fin TEXT,

                duree_secondes REAL,

                statut TEXT NOT NULL DEFAULT 'en_cours'
                    CHECK (
                        statut IN ('en_cours', 'terminee', 'echouee')
                    ),

                parametres_json TEXT NOT NULL DEFAULT '{}',

                statistiques_json TEXT NOT NULL DEFAULT '{}',

                qualite_json TEXT NOT NULL DEFAULT '{}',

                avertissements_json TEXT NOT NULL DEFAULT '[]',

                erreur TEXT,

                empreinte_source TEXT,

                chemin_source TEXT,

                nombre_observations INTEGER NOT NULL DEFAULT 0
                    CHECK (nombre_observations >= 0)
            )
        """)

        # ----------------------------------------------------
        # 2. VARIABLES DETECTEES
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS variables_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL,

                nom_variable TEXT NOT NULL,

                type_detecte TEXT NOT NULL,

                est_numerique INTEGER NOT NULL DEFAULT 0,

                est_temporelle INTEGER NOT NULL DEFAULT 0,

                est_selectionnee INTEGER NOT NULL DEFAULT 0,

                ordre_colonne INTEGER NOT NULL DEFAULT 0,

                nombre_manquants INTEGER NOT NULL DEFAULT 0,

                nombre_valeurs_uniques INTEGER NOT NULL DEFAULT 0,

                statistiques_json TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE,

                UNIQUE (execution_id, nom_variable)
            )
        """)

        # ----------------------------------------------------
        # 3. MODELES ASSOCIES AUX EXECUTIONS
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS modeles_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL,

                version_modele TEXT NOT NULL,

                algorithme TEXT NOT NULL,

                type_apprentissage TEXT NOT NULL,

                role_modele TEXT NOT NULL,

                metadonnees_json TEXT NOT NULL DEFAULT '{}',

                metriques_json TEXT NOT NULL DEFAULT '{}',

                parametres_json TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE,

                UNIQUE (
                    execution_id,
                    version_modele,
                    role_modele
                )
            )
        """)

        # ----------------------------------------------------
        # 4. OBSERVATIONS ET RESULTATS INDIVIDUELS
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS observations_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL,

                numero_ligne INTEGER NOT NULL,

                partition_donnees TEXT NOT NULL DEFAULT 'source',

                donnees_source_json TEXT NOT NULL DEFAULT '{}',

                donnees_derivees_json TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE,

                UNIQUE (
                    execution_id,
                    numero_ligne,
                    partition_donnees
                )
            )
        """)

        # ----------------------------------------------------
        # 5. FIGURES GENEREES
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS figures_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL,

                type_figure TEXT NOT NULL,

                titre TEXT NOT NULL,

                legende TEXT,

                chemin_fichier TEXT NOT NULL,

                configuration_json TEXT NOT NULL DEFAULT '{}',

                ordre_affichage INTEGER NOT NULL DEFAULT 0,

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE
            )
        """)

        # ----------------------------------------------------
        # 6. SYNTHESES ET INTERPRETATIONS
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS syntheses_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL UNIQUE,

                resume_executif TEXT,

                methodologie TEXT,

                interpretation TEXT,

                limites TEXT,

                conclusion TEXT,

                recommandations TEXT,

                contenu_annexes_json TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE
            )
        """)

        # ----------------------------------------------------
        # 7. RAPPORTS PDF GENERES
        # ----------------------------------------------------

        connexion.execute("""
            CREATE TABLE IF NOT EXISTS rapports_executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                execution_id INTEGER NOT NULL,

                nom_rapport TEXT NOT NULL,

                version_generateur TEXT,

                chemin_pdf TEXT NOT NULL,

                date_generation TEXT NOT NULL,

                empreinte_pdf TEXT,

                statut TEXT NOT NULL DEFAULT 'genere'
                    CHECK (
                        statut IN ('genere', 'echec')
                    ),

                FOREIGN KEY (execution_id)
                    REFERENCES executions_analyses(id)
                    ON DELETE CASCADE
            )
        """)

        # ----------------------------------------------------
        # 8. INDEX POUR LES RECHERCHES
        # ----------------------------------------------------

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_date
            ON executions_analyses(date_debut)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_type
            ON executions_analyses(type_analyse)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_executions_statut
            ON executions_analyses(statut)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_variables_execution
            ON variables_executions(execution_id)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_modeles_execution
            ON modeles_executions(execution_id)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_observations_execution
            ON observations_executions(execution_id)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_figures_execution
            ON figures_executions(execution_id)
        """)

        connexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_rapports_execution
            ON rapports_executions(execution_id)
        """)

        connexion.commit()

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()
    
# ============================================================
# CREATION D'UNE EXECUTION D'ANALYSE
# ============================================================

def creer_execution(
    type_analyse: str,
    nom_fichier: str | None = None,
    format_fichier: str | None = None,
    parametres: dict | None = None,
    nombre_observations: int = 0,
    empreinte_source: str | None = None,
    chemin_source: str | None = None,
) -> int:
    """
    Crée une nouvelle exécution dans le référentiel central.

    Retourne l'identifiant unique de l'exécution créée.
    """

    import json
    from datetime import datetime, timezone

    # --------------------------------------------------------
    # 1. VALIDATION DES ENTREES
    # --------------------------------------------------------

    if not isinstance(type_analyse, str) or not type_analyse.strip():
        raise ValueError("Le type d'analyse est obligatoire.")

    if (
        not isinstance(nombre_observations, int)
        or isinstance(nombre_observations, bool)
        or nombre_observations < 0
    ):
        raise ValueError(
            "Le nombre d'observations doit être un entier positif ou nul."
        )

    if parametres is not None and not isinstance(parametres, dict):
        raise ValueError(
            "Les paramètres doivent être fournis sous forme de dictionnaire."
        )

    champs_optionnels = {
        "nom_fichier": nom_fichier,
        "format_fichier": format_fichier,
        "empreinte_source": empreinte_source,
        "chemin_source": chemin_source,
    }

    for nom, valeur in champs_optionnels.items():
        if valeur is not None and (
            not isinstance(valeur, str) or not valeur.strip()
        ):
            raise ValueError(
                f"Le champ {nom} doit être une chaîne non vide ou None."
            )

    # --------------------------------------------------------
    # 2. NORMALISATION
    # --------------------------------------------------------

    type_analyse = type_analyse.strip()

    nom_fichier = (
        nom_fichier.strip()
        if nom_fichier is not None
        else None
    )

    format_fichier = (
        format_fichier.strip().lower()
        if format_fichier is not None
        else None
    )

    empreinte_source = (
        empreinte_source.strip()
        if empreinte_source is not None
        else None
    )

    chemin_source = (
        chemin_source.strip()
        if chemin_source is not None
        else None
    )

    if format_fichier == "":
        raise ValueError("Le format du fichier ne peut pas être vide.")

    # --------------------------------------------------------
    # 3. PREPARATION DES DONNEES
    # --------------------------------------------------------

    date_debut = datetime.now(timezone.utc).isoformat()

    parametres_json = json.dumps(
        _convertir_valeur_json(parametres or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    # --------------------------------------------------------
    # 4. INSERTION TRANSACTIONNELLE
    # --------------------------------------------------------

    connexion = obtenir_connexion()

    try:
        curseur = connexion.execute(
            """
            INSERT INTO executions_analyses (
                type_analyse,
                nom_fichier,
                format_fichier,
                date_debut,
                statut,
                parametres_json,
                nombre_observations,
                empreinte_source,
                chemin_source
            )
            VALUES (?, ?, ?, ?, 'en_cours', ?, ?, ?, ?)
            """,
            (
                type_analyse,
                nom_fichier,
                format_fichier,
                date_debut,
                parametres_json,
                nombre_observations,
                empreinte_source,
                chemin_source,
            ),
        )

        execution_id = curseur.lastrowid

        if execution_id is None:
            raise RuntimeError(
                "Impossible de récupérer l'identifiant de l'exécution créée."
            )

        connexion.commit()

        return int(execution_id)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()

# ============================================================
# CLOTURE D'UNE EXECUTION D'ANALYSE
# ============================================================


def terminer_execution(
    execution_id: int,
    statut: str = "terminee",
    statistiques: dict | None = None,
    qualite: dict | None = None,
    avertissements: list | None = None,
    erreur: str | None = None,
) -> None:
    """
    Termine une exécution et enregistre son bilan final.

    Statuts autorisés :
    - terminee
    - echouee
    """

    import json
    from datetime import datetime, timezone

    # --------------------------------------------------------
    # 1. VALIDATION DES ENTREES
    # --------------------------------------------------------

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    if not isinstance(statut, str) or statut not in ("terminee", "echouee"):
        raise ValueError(
            "Le statut doit être 'terminee' ou 'echouee'."
        )

    if statistiques is not None and not isinstance(statistiques, dict):
        raise ValueError("Les statistiques doivent être un dictionnaire.")

    if qualite is not None and not isinstance(qualite, dict):
        raise ValueError(
            "Les informations de qualité doivent être un dictionnaire."
        )

    if avertissements is not None and not isinstance(avertissements, list):
        raise ValueError(
            "Les avertissements doivent être fournis sous forme de liste."
        )

    if erreur is not None and not isinstance(erreur, str):
        raise ValueError("Le champ erreur doit être une chaîne de caractères.")

    erreur = erreur.strip() if erreur is not None else None

    if statut == "echouee" and not erreur:
        raise ValueError(
            "Une exécution échouée doit comporter une description de l'erreur."
        )

    if statut == "terminee" and erreur:
        raise ValueError(
            "Une exécution terminée ne doit pas comporter d'erreur bloquante."
        )

    # --------------------------------------------------------
    # 2. SERIALISATION JSON
    # --------------------------------------------------------

    statistiques_json = json.dumps(
        _convertir_valeur_json(statistiques or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    qualite_json = json.dumps(
        _convertir_valeur_json(qualite or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    avertissements_json = json.dumps(
        _convertir_valeur_json(avertissements or []),
        ensure_ascii=False,
        allow_nan=False,
    )

    # --------------------------------------------------------
    # 3. PREPARATION DE LA CLOTURE
    # --------------------------------------------------------

    date_fin = datetime.now(timezone.utc)

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT date_debut, statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError("L'exécution demandée n'existe pas.")

        if execution["statut"] != "en_cours":
            raise ValueError("Cette exécution est déjà clôturée.")

        debut = datetime.fromisoformat(execution["date_debut"])

        if debut.tzinfo is None or debut.utcoffset() is None:
            raise ValueError(
                "La date de début doit contenir un fuseau horaire."
            )

        if debut > date_fin:
            raise ValueError(
                "La date de début ne peut pas être postérieure à la date de fin."
            )

        duree_secondes = (date_fin - debut).total_seconds()

        date_fin_iso = date_fin.isoformat()

        # ----------------------------------------------------
        # 4. MISE A JOUR TRANSACTIONNELLE
        # ----------------------------------------------------

        curseur = connexion.execute(
            """
            UPDATE executions_analyses
            SET
                date_fin = ?,
                duree_secondes = ?,
                statut = ?,
                statistiques_json = ?,
                qualite_json = ?,
                avertissements_json = ?,
                erreur = ?
            WHERE id = ?
              AND statut = 'en_cours'
            """,
            (
                date_fin_iso,
                duree_secondes,
                statut,
                statistiques_json,
                qualite_json,
                avertissements_json,
                erreur,
                execution_id,
            ),
        )

        if curseur.rowcount != 1:
            raise RuntimeError(
                "La clôture de l'exécution n'a pas pu être effectuée."
            )

        connexion.commit()

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()

# ============================================================
# ENREGISTREMENT DES VARIABLES D'UNE EXECUTION
# ============================================================

def enregistrer_variables_execution(
    execution_id: int,
    variables: list[dict],
) -> int:
    """
    Enregistre les variables détectées lors d'une exécution.

    Chaque élément de variables doit contenir au minimum :
    - nom_variable
    - type_detecte

    Les statistiques NumPy/Pandas sont converties en JSON compatible.

    Retourne le nombre de variables enregistrées.
    """

    import json

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    if not isinstance(variables, list):
        raise ValueError(
            "Les variables doivent être fournies sous forme de liste."
        )

    donnees_a_enregistrer = []

    for index, variable in enumerate(variables):

        if not isinstance(variable, dict):
            raise ValueError(
                "Chaque variable doit être un dictionnaire."
            )

        nom = variable.get("nom_variable")
        type_detecte = variable.get("type_detecte")

        if not isinstance(nom, str) or not nom.strip():
            raise ValueError(
                "Le nom de chaque variable est obligatoire."
            )

        if not isinstance(type_detecte, str) or not type_detecte.strip():
            raise ValueError(
                "Le type détecté de chaque variable est obligatoire."
            )

        statistiques = variable.get("statistiques", {})

        if not isinstance(statistiques, dict):
            raise ValueError(
                "Les statistiques d'une variable doivent être un dictionnaire."
            )

        est_numerique = variable.get("est_numerique", False)
        est_temporelle = variable.get("est_temporelle", False)
        est_selectionnee = variable.get("est_selectionnee", False)

        for valeur, nom_champ in (
            (est_numerique, "est_numerique"),
            (est_temporelle, "est_temporelle"),
            (est_selectionnee, "est_selectionnee"),
        ):
            if not isinstance(valeur, (bool, int)) or valeur not in (0, 1, False, True):
                raise ValueError(
                    f"Valeur invalide pour {nom_champ}."
                )

        ordre = variable.get("ordre_colonne", index)
        manquants = variable.get("nombre_manquants", 0)
        uniques = variable.get("nombre_valeurs_uniques", 0)

        for valeur, nom_champ in (
            (ordre, "ordre_colonne"),
            (manquants, "nombre_manquants"),
            (uniques, "nombre_valeurs_uniques"),
        ):
            if (
                not isinstance(valeur, int)
                or isinstance(valeur, bool)
                or valeur < 0
            ):
                raise ValueError(
                    f"{nom_champ} doit être un entier positif ou nul."
                )

        statistiques_json = json.dumps(
            _convertir_valeur_json(statistiques),
            ensure_ascii=False,
            allow_nan=False,
        )

        donnees_a_enregistrer.append(
            (
                execution_id,
                nom.strip(),
                type_detecte.strip(),
                int(bool(est_numerique)),
                int(bool(est_temporelle)),
                int(bool(est_selectionnee)),
                ordre,
                manquants,
                uniques,
                statistiques_json,
            )
        )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError(
                "L'exécution demandée n'existe pas."
            )

        if execution["statut"] != "en_cours":
            raise ValueError(
                "Impossible de modifier une exécution clôturée."
            )

        connexion.executemany(
            """
            INSERT INTO variables_executions (
                execution_id,
                nom_variable,
                type_detecte,
                est_numerique,
                est_temporelle,
                est_selectionnee,
                ordre_colonne,
                nombre_manquants,
                nombre_valeurs_uniques,
                statistiques_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            donnees_a_enregistrer,
        )

        connexion.commit()

        return len(donnees_a_enregistrer)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT DES MODELES D'UNE EXECUTION
# ============================================================

def enregistrer_modele_execution(
    execution_id: int,
    version_modele: str,
    algorithme: str,
    type_apprentissage: str,
    role_modele: str,
    metadonnees: dict | None = None,
    metriques: dict | None = None,
    parametres: dict | None = None,
) -> int:
    """
    Associe un modèle à une exécution.

    Les métadonnées, métriques et paramètres sont convertis
    en JSON compatible avec les types NumPy et Pandas.

    Retourne l'identifiant de l'association créée.
    """

    import json

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    champs_obligatoires = {
        "version_modele": version_modele,
        "algorithme": algorithme,
        "type_apprentissage": type_apprentissage,
        "role_modele": role_modele,
    }

    for nom, valeur in champs_obligatoires.items():
        if not isinstance(valeur, str) or not valeur.strip():
            raise ValueError(f"Le champ {nom} est obligatoire.")

    for nom, valeur in (
        ("métadonnées", metadonnees),
        ("métriques", metriques),
        ("paramètres", parametres),
    ):
        if valeur is not None and not isinstance(valeur, dict):
            raise ValueError(
                f"Les {nom} doivent être fournis sous forme de dictionnaire."
            )

    metadonnees_json = json.dumps(
        _convertir_valeur_json(metadonnees or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    metriques_json = json.dumps(
        _convertir_valeur_json(metriques or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    parametres_json = json.dumps(
        _convertir_valeur_json(parametres or {}),
        ensure_ascii=False,
        allow_nan=False,
    )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError(
                "L'exécution demandée n'existe pas."
            )

        if execution["statut"] != "en_cours":
            raise ValueError(
                "Impossible de modifier une exécution clôturée."
            )

        curseur = connexion.execute(
            """
            INSERT INTO modeles_executions (
                execution_id,
                version_modele,
                algorithme,
                type_apprentissage,
                role_modele,
                metadonnees_json,
                metriques_json,
                parametres_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution_id,
                version_modele.strip(),
                algorithme.strip(),
                type_apprentissage.strip(),
                role_modele.strip(),
                metadonnees_json,
                metriques_json,
                parametres_json,
            ),
        )

        modele_id = curseur.lastrowid

        if modele_id is None:
            raise RuntimeError(
                "Impossible de récupérer l'identifiant du modèle enregistré."
            )

        connexion.commit()

        return int(modele_id)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()



def _convertir_valeur_json(valeur):
    """
    Convertit récursivement les valeurs Python, NumPy et Pandas
    en valeurs compatibles avec JSON.

    Les valeurs numériques non finies sont converties en None.
    Les dates sont converties au format ISO 8601.
    """

    import math
    from datetime import date, datetime
    from decimal import Decimal

    import pandas as pd

    if valeur is None or valeur is pd.NA or valeur is pd.NaT:
        return None

    if isinstance(valeur, (str, bool, int)):
        return valeur

    if isinstance(valeur, float):
        return valeur if math.isfinite(valeur) else None

    if isinstance(valeur, Decimal):
        nombre = float(valeur)
        return nombre if math.isfinite(nombre) else None

    if isinstance(valeur, (datetime, date)):
        return valeur.isoformat()

    if isinstance(valeur, dict):
        return {
            str(cle): _convertir_valeur_json(contenu)
            for cle, contenu in valeur.items()
        }

    if isinstance(valeur, (list, tuple)):
        return [
            _convertir_valeur_json(element)
            for element in valeur
        ]

    # Gestion des tableaux NumPy et des scalaires NumPy.
    if hasattr(valeur, "tolist"):
        return _convertir_valeur_json(valeur.tolist())

    if hasattr(valeur, "item"):
        return _convertir_valeur_json(valeur.item())

    raise TypeError(
        f"Type de donnée non pris en charge pour JSON : "
        f"{type(valeur).__name__}"
    )


# ============================================================
# ENREGISTREMENT DES OBSERVATIONS D'UNE EXECUTION
# ============================================================
def enregistrer_observations_execution(
    execution_id: int,
    observations: list[dict],
    taille_lot: int = 500,
) -> int:
    """
    Enregistre les observations et leurs résultats dérivés.

    Chaque observation contient :
    - numero_ligne
    - donnees_source
    - donnees_derivees (facultatif)
    - partition_donnees (facultatif)

    Les valeurs NumPy, Pandas, dates et valeurs non finies
    sont converties avant leur sérialisation JSON.

    Les insertions sont réalisées par lots.

    Retourne le nombre d'observations enregistrées.
    """

    import json

    if not isinstance(execution_id, int) or execution_id < 1:
        raise ValueError("Identifiant d'exécution invalide.")

    if not isinstance(observations, list):
        raise ValueError(
            "Les observations doivent être fournies sous forme de liste."
        )

    if not isinstance(taille_lot, int) or isinstance(taille_lot, bool) or taille_lot < 1:
        raise ValueError("La taille du lot doit être un entier positif.")

    donnees_a_enregistrer = []

    for observation in observations:

        if not isinstance(observation, dict):
            raise ValueError(
                "Chaque observation doit être un dictionnaire."
            )

        numero_ligne = observation.get("numero_ligne")

        if (
            not isinstance(numero_ligne, int)
            or isinstance(numero_ligne, bool)
            or numero_ligne < 1
        ):
            raise ValueError(
                "Chaque observation doit posséder un numéro de ligne positif."
            )

        donnees_source = observation.get("donnees_source", {})
        donnees_derivees = observation.get("donnees_derivees", {})
        partition = observation.get("partition_donnees", "source")

        if not isinstance(donnees_source, dict):
            raise ValueError(
                "Les données source doivent être un dictionnaire."
            )

        if not isinstance(donnees_derivees, dict):
            raise ValueError(
                "Les données dérivées doivent être un dictionnaire."
            )

        if partition not in (
            "source",
            "entrainement",
            "test",
            "prediction",
        ):
            raise ValueError("Partition de données invalide.")

        source_json = json.dumps(
            _convertir_valeur_json(donnees_source),
            ensure_ascii=False,
            allow_nan=False,
        )

        derivees_json = json.dumps(
            _convertir_valeur_json(donnees_derivees),
            ensure_ascii=False,
            allow_nan=False,
        )

        donnees_a_enregistrer.append(
            (
                execution_id,
                numero_ligne,
                partition,
                source_json,
                derivees_json,
            )
        )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError(
                "L'exécution demandée n'existe pas."
            )

        if execution["statut"] != "en_cours":
            raise ValueError(
                "Impossible de modifier une exécution clôturée."
            )

        for debut in range(0, len(donnees_a_enregistrer), taille_lot):

            lot = donnees_a_enregistrer[
                debut:debut + taille_lot
            ]

            connexion.executemany(
                """
                INSERT INTO observations_executions (
                    execution_id,
                    numero_ligne,
                    partition_donnees,
                    donnees_source_json,
                    donnees_derivees_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                lot,
            )

        connexion.commit()

        return len(donnees_a_enregistrer)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()

# ============================================================
# ENREGISTREMENT DES FIGURES D'UNE EXECUTION
# ============================================================


def enregistrer_figure_execution(
    execution_id: int,
    type_figure: str,
    titre: str,
    chemin_fichier: str,
    legende: str | None = None,
    configuration: dict | None = None,
    ordre: int = 0,
) -> int:
    """Enregistre une figure associée à une exécution."""

    import json

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    if not isinstance(type_figure, str) or not type_figure.strip():
        raise ValueError("Le type de figure est obligatoire.")

    if not isinstance(titre, str) or not titre.strip():
        raise ValueError("Le titre de la figure est obligatoire.")

    if not isinstance(chemin_fichier, str) or not chemin_fichier.strip():
        raise ValueError("Le chemin du fichier graphique est obligatoire.")

    if legende is not None:
        if not isinstance(legende, str) or not legende.strip():
            raise ValueError(
                "La légende doit être une chaîne non vide ou None."
            )
        legende = legende.strip()

    if configuration is None:
        configuration = {}

    if not isinstance(configuration, dict):
        raise ValueError("La configuration doit être un dictionnaire.")

    if (
        not isinstance(ordre, int)
        or isinstance(ordre, bool)
        or ordre < 0
    ):
        raise ValueError("L'ordre doit être un entier positif ou nul.")

    configuration_convertie = _convertir_valeur_json(configuration)

    configuration_json = json.dumps(
        configuration_convertie,
        ensure_ascii=False,
        allow_nan=False,
    )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError("L'exécution demandée n'existe pas.")

        if execution["statut"] != "terminee":
            raise ValueError(
                "Un rapport PDF ne peut être associé qu'à une exécution terminée."
            )

        curseur = connexion.execute(
            """
            INSERT INTO figures_executions (
                execution_id,
                type_figure,
                titre,
                legende,
                chemin_fichier,
                configuration_json,
                ordre_affichage
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution_id,
                type_figure.strip(),
                titre.strip(),
                legende,
                chemin_fichier.strip(),
                configuration_json,
                ordre,
            ),
        )

        figure_id = curseur.lastrowid

        if figure_id is None:
            raise RuntimeError(
                "Impossible de récupérer l'identifiant de la figure."
            )

        connexion.commit()
        return int(figure_id)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT DE LA SYNTHESE D'UNE EXECUTION
# ============================================================


def enregistrer_synthese_execution(
    execution_id: int,
    resume: str,
    methode: str | None = None,
    interpretation: str | None = None,
    limites: str | None = None,
    conclusion: str | None = None,
    recommandations: str | None = None,
    annexes: list | None = None,
) -> None:
    """Enregistre ou actualise la synthèse d'une exécution."""

    import json

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    if not isinstance(resume, str) or not resume.strip():
        raise ValueError("Le résumé de l'analyse est obligatoire.")

    champs_texte = {
        "méthode": methode,
        "interprétation": interpretation,
        "limites": limites,
        "conclusion": conclusion,
        "recommandations": recommandations,
    }

    for nom, valeur in champs_texte.items():
        if valeur is not None and not isinstance(valeur, str):
            raise ValueError(
                f"Le champ {nom} doit être une chaîne de caractères."
            )

    if annexes is None:
        annexes = []

    if not isinstance(annexes, list):
        raise ValueError(
            "Les annexes doivent être fournies sous forme de liste."
        )

    annexes_json = json.dumps(
        _convertir_valeur_json(annexes),
        ensure_ascii=False,
        allow_nan=False,
    )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError(
                "L'exécution demandée n'existe pas."
            )

        if execution["statut"] != "en_cours":
            raise ValueError(
                "Impossible de modifier une exécution clôturée."
            )

        connexion.execute(
            """
            INSERT INTO syntheses_executions (
                execution_id,
                resume_executif,
                methodologie,
                interpretation,
                limites,
                conclusion,
                recommandations,
                contenu_annexes_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(execution_id) DO UPDATE SET
                resume_executif = excluded.resume_executif,
                methodologie = excluded.methodologie,
                interpretation = excluded.interpretation,
                limites = excluded.limites,
                conclusion = excluded.conclusion,
                recommandations = excluded.recommandations,
                contenu_annexes_json = excluded.contenu_annexes_json
            """,
            (
                execution_id,
                resume.strip(),
                methode.strip() if methode is not None else None,
                interpretation.strip() if interpretation is not None else None,
                limites.strip() if limites is not None else None,
                conclusion.strip() if conclusion is not None else None,
                recommandations.strip() if recommandations is not None else None,
                annexes_json,
            ),
        )

        connexion.commit()

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()

# ============================================================
# ENREGISTREMENT DES RAPPORTS PDF D'UNE EXECUTION
# ============================================================

def enregistrer_rapport_execution(
    execution_id: int,
    nom_fichier: str,
    version_generateur: str,
    chemin_pdf: str,
    empreinte_pdf: str | None = None,
    statut: str = "genere",
) -> int:
    """
    Enregistre les informations d'un rapport PDF.

    Le fichier PDF reste stocké sur le système de fichiers.
    La base conserve ses informations de traçabilité.
    """

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    champs_obligatoires = {
        "nom du fichier": nom_fichier,
        "version du générateur": version_generateur,
        "chemin du PDF": chemin_pdf,
    }

    for nom, valeur in champs_obligatoires.items():
        if not isinstance(valeur, str) or not valeur.strip():
            raise ValueError(f"Le {nom} est obligatoire.")

    if not isinstance(statut, str) or statut not in ("genere", "echec"):
        raise ValueError("Statut du rapport invalide.")

    if empreinte_pdf is not None:
        if not isinstance(empreinte_pdf, str) or not empreinte_pdf.strip():
            raise ValueError(
                "L'empreinte PDF doit être une chaîne non vide ou None."
            )

        empreinte_pdf = empreinte_pdf.strip()

    from datetime import datetime, timezone

    date_generation = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT statut
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            raise ValueError("L'exécution demandée n'existe pas.")

        if execution["statut"] != "terminee":
            raise ValueError(
                "Un rapport PDF ne peut être associé qu'à une exécution terminée."
            )

        curseur = connexion.execute(
            """
            INSERT INTO rapports_executions (
                execution_id,
                nom_rapport,
                version_generateur,
                chemin_pdf,
                date_generation,
                empreinte_pdf,
                statut
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution_id,
                nom_fichier.strip(),
                version_generateur.strip(),
                chemin_pdf.strip(),
                date_generation,
                empreinte_pdf,
                statut,
            ),
        )

        rapport_id = curseur.lastrowid

        if rapport_id is None:
            raise RuntimeError(
                "Impossible de récupérer l'identifiant du rapport PDF."
            )

        connexion.commit()

        return int(rapport_id)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# RECUPERATION COMPLETE D'UNE EXECUTION
# ============================================================

def obtenir_execution(execution_id: int) -> dict | None:
    """
    Récupère une exécution et toutes ses données associées.

    Décode les champs JSON et retourne une structure
    directement exploitable par le générateur de rapports.
    """

    import json

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
    ):
        raise ValueError("Identifiant d'exécution invalide.")

    def decoder_json(valeur, valeur_defaut=None, champ="inconnu"):
        if valeur is None:
            return valeur_defaut

        try:
            return json.loads(valeur)
        except (json.JSONDecodeError, TypeError) as erreur:
            raise ValueError(
                f"Données JSON invalides dans le champ '{champ}' "
                f"de l'exécution {execution_id}."
            ) from erreur

    connexion = obtenir_connexion()

    try:
        execution = connexion.execute(
            """
            SELECT *
            FROM executions_analyses
            WHERE id = ?
            """,
            (execution_id,),
        ).fetchone()

        if execution is None:
            return None

        resultat = dict(execution)

        # Décodage des métadonnées générales
        for champ in (
            "parametres_json",
            "statistiques_json",
            "qualite_json",
            "avertissements_json",
        ):
            resultat[champ.removesuffix("_json")] = decoder_json(
                resultat.get(champ),
                [] if champ == "avertissements_json" else {},
                champ,
            )

        # Variables de l'exécution
        variables = connexion.execute(
            """
            SELECT *
            FROM variables_executions
            WHERE execution_id = ?
            ORDER BY ordre_colonne ASC, id ASC
            """,
            (execution_id,),
        ).fetchall()

        resultat["variables"] = []

        for variable in variables:
            element = dict(variable)
            element["statistiques"] = decoder_json(
                element.pop("statistiques_json", None),
                {},
                "variables_executions.statistiques_json",
            )
            resultat["variables"].append(element)

        # Modèles associés
        modeles = connexion.execute(
            """
            SELECT *
            FROM modeles_executions
            WHERE execution_id = ?
            ORDER BY id ASC
            """,
            (execution_id,),
        ).fetchall()

        resultat["modeles"] = []

        for modele in modeles:
            element = dict(modele)

            for champ in (
                "metadonnees_json",
                "metriques_json",
                "parametres_json",
            ):
                element[champ.removesuffix("_json")] = decoder_json(
                    element.pop(champ, None),
                    {},
                    f"modeles_executions.{champ}",
                )

            resultat["modeles"].append(element)

        # Observations
        observations = connexion.execute(
            """
            SELECT *
            FROM observations_executions
            WHERE execution_id = ?
            ORDER BY numero_ligne ASC, id ASC
            """,
            (execution_id,),
        ).fetchall()

        resultat["observations"] = []

        for observation in observations:
            element = dict(observation)

            element["donnees_source"] = decoder_json(
                element.pop("donnees_source_json", None),
                {},
                "observations_executions.donnees_source_json",
            )

            element["donnees_derivees"] = decoder_json(
                element.pop("donnees_derivees_json", None),
                {},
                "observations_executions.donnees_derivees_json",
            )

            resultat["observations"].append(element)

        # Figures
        figures = connexion.execute(
            """
            SELECT *
            FROM figures_executions
            WHERE execution_id = ?
            ORDER BY ordre_affichage ASC, id ASC
            """,
            (execution_id,),
        ).fetchall()

        resultat["figures"] = []

        for figure in figures:
            element = dict(figure)
            element["configuration"] = decoder_json(
                element.pop("configuration_json", None),
                {},
                "figures_executions.configuration_json",
            )
            resultat["figures"].append(element)

       
        # Synthèse
        synthese = connexion.execute(
            """
            SELECT *
            FROM syntheses_executions
            WHERE execution_id = ?
            """,
            (execution_id,),
        ).fetchone()

        if synthese is not None:
            resultat["synthese"] = dict(synthese)

            resultat["synthese"]["annexes"] = decoder_json(
                resultat["synthese"].pop("contenu_annexes_json", None),
                [],
                "syntheses_executions.contenu_annexes_json",
            )
        else:
            resultat["synthese"] = None


        # Rapports PDF
        rapports = connexion.execute(
            """
            SELECT *
            FROM rapports_executions
            WHERE execution_id = ?
            ORDER BY date_generation DESC, id DESC
            """,
            (execution_id,),
        ).fetchall()

        resultat["rapports"] = [
            dict(rapport)
            for rapport in rapports
        ]

        return resultat

    finally:
        connexion.close()



# ============================================================
# LISTE PAGINEE DES EXECUTIONS
# ============================================================

def lister_executions(limite: int = 50, offset: int = 0) -> dict:
    """
    Retourne une liste paginee des executions les plus recentes.

    Les informations des rapports PDF sont recuperees sans charger
    les donnees detaillees de chaque execution.
    """

    if (
        not isinstance(limite, int)
        or isinstance(limite, bool)
        or limite < 1
        or limite > 200
    ):
        raise ValueError("La limite doit etre un entier compris entre 1 et 200.")

    if (
        not isinstance(offset, int)
        or isinstance(offset, bool)
        or offset < 0
    ):
        raise ValueError("Le decalage doit etre un entier positif ou nul.")

    connexion = obtenir_connexion()

    try:
        total = connexion.execute(
            "SELECT COUNT(*) FROM executions_analyses"
        ).fetchone()[0]

        executions = connexion.execute(
            """
            SELECT
                e.*,

                (
                    SELECT COUNT(*)
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                ) AS nombre_rapports,

                (
                    SELECT r.id
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                    ORDER BY r.date_generation DESC, r.id DESC
                    LIMIT 1
                ) AS dernier_rapport_id,

                (
                    SELECT r.nom_rapport
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                    ORDER BY r.date_generation DESC, r.id DESC
                    LIMIT 1
                ) AS dernier_rapport_nom,

                (
                    SELECT r.chemin_pdf
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                    ORDER BY r.date_generation DESC, r.id DESC
                    LIMIT 1
                ) AS dernier_rapport_chemin,

                (
                    SELECT r.statut
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                    ORDER BY r.date_generation DESC, r.id DESC
                    LIMIT 1
                ) AS dernier_rapport_statut,

                (
                    SELECT r.date_generation
                    FROM rapports_executions r
                    WHERE r.execution_id = e.id
                    ORDER BY r.date_generation DESC, r.id DESC
                    LIMIT 1
                ) AS dernier_rapport_date

            FROM executions_analyses e
            ORDER BY e.id DESC
            LIMIT ? OFFSET ?
            """,
            (limite, offset),
        ).fetchall()

        return {
            "executions": [dict(execution) for execution in executions],
            "total": total,
            "limite": limite,
            "offset": offset,
        }

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT D'UNE ANALYSE PAR LOT
# ============================================================

def enregistrer_lot(
    nom_fichier,
    format_fichier,
    nombre_total,
    nombre_valides,
    nombre_rejetees,
    nombre_normales=0,
    nombre_anomalies=0,
    taux_anomalies=0,
    statut="termine"
):
    """
    Enregistre les informations générales d'une analyse par lot.

    Retourne l'identifiant du lot enregistré.
    """

    date_analyse = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    # Normalisation du format (.csv -> csv)
    format_fichier = format_fichier.lower().lstrip(".")

    connexion = obtenir_connexion()

    try:
        curseur = connexion.execute("""
            INSERT INTO analyses_lots (
                nom_fichier,
                format_fichier,
                date_analyse,
                nombre_total,
                nombre_valides,
                nombre_rejetees,
                nombre_normales,
                nombre_anomalies,
                taux_anomalies,
                statut
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            nom_fichier,
            format_fichier,
            date_analyse,
            nombre_total,
            nombre_valides,
            nombre_rejetees,
            nombre_normales,
            nombre_anomalies,
            taux_anomalies,
            statut
        ))

        connexion.commit()

        return curseur.lastrowid

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT DES RÉSULTATS INDIVIDUELS D'UN LOT
# ============================================================

def enregistrer_resultats_lot(lot_id, resultats):
    """
    Enregistre les prédictions individuelles d'un lot.

    resultats : liste de dictionnaires contenant :
        numero_ligne
        temperature
        pression
        vibration
        humidite
        prediction
        diagnostic
        probabilite_anomalie
    """

    connexion = obtenir_connexion()

    try:
        connexion.executemany("""
            INSERT INTO resultats_lots (
                lot_id,
                numero_ligne,
                temperature,
                pression,
                vibration,
                humidite,
                prediction,
                diagnostic,
                probabilite_anomalie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (
                lot_id,
                resultat["numero_ligne"],
                resultat["temperature"],
                resultat["pression"],
                resultat["vibration"],
                resultat["humidite"],
                resultat["prediction"],
                resultat["diagnostic"],
                resultat["probabilite_anomalie"]
            )
            for resultat in resultats
        ])

        connexion.commit()

        return len(resultats)

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT DU RAPPORT DE QUALITÉ D'UN LOT
# ============================================================

def enregistrer_qualite_lot(
    lot_id,
    valeurs_manquantes=0,
    valeurs_infinies=0,
    doublons=0,
    taux_validite=0
):
    """
    Enregistre les indicateurs de qualité des données
    associées à un lot.
    """

    connexion = obtenir_connexion()

    try:
        connexion.execute("""
            INSERT INTO qualite_lots (
                lot_id,
                valeurs_manquantes,
                valeurs_infinies,
                doublons,
                taux_validite
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            lot_id,
            valeurs_manquantes,
            valeurs_infinies,
            doublons,
            taux_validite
        ))

        connexion.commit()

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# ============================================================
# ENREGISTREMENT COMPLET ET TRANSACTIONNEL D'UN LOT
# ============================================================

def enregistrer_analyse_lot_complete(
    nom_fichier,
    format_fichier,
    nombre_total,
    nombre_valides,
    nombre_rejetees,
    nombre_normales,
    nombre_anomalies,
    taux_anomalies,
    resultats,
    qualite
):
    """
    Enregistre un lot, ses prédictions et son rapport qualité
    dans une seule transaction SQLite.

    En cas d'erreur, toutes les opérations sont annulées.
    """

    date_analyse = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    format_fichier = format_fichier.lower().lstrip(".")

    connexion = obtenir_connexion()

    try:
        # 1. Enregistrement du lot
        curseur = connexion.execute("""
            INSERT INTO analyses_lots (
                nom_fichier,
                format_fichier,
                date_analyse,
                nombre_total,
                nombre_valides,
                nombre_rejetees,
                nombre_normales,
                nombre_anomalies,
                taux_anomalies,
                statut
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            nom_fichier,
            format_fichier,
            date_analyse,
            nombre_total,
            nombre_valides,
            nombre_rejetees,
            nombre_normales,
            nombre_anomalies,
            taux_anomalies,
            "termine"
        ))

        lot_id = curseur.lastrowid

        # 2. Enregistrement des prédictions
        connexion.executemany("""
            INSERT INTO resultats_lots (
                lot_id,
                numero_ligne,
                temperature,
                pression,
                vibration,
                humidite,
                prediction,
                diagnostic,
                probabilite_anomalie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (
                lot_id,
                resultat["numero_ligne"],
                resultat["temperature"],
                resultat["pression"],
                resultat["vibration"],
                resultat["humidite"],
                resultat["prediction"],
                resultat["diagnostic"],
                resultat["probabilite_anomalie"]
            )
            for resultat in resultats
        ])

        # 3. Enregistrement du rapport qualité
        connexion.execute("""
            INSERT INTO qualite_lots (
                lot_id,
                valeurs_manquantes,
                valeurs_infinies,
                doublons,
                taux_validite
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            lot_id,
            qualite["valeurs_manquantes"],
            qualite["valeurs_infinies"],
            qualite["doublons"],
            qualite["taux_validite"]
        ))

        # 4. Validation de toute la transaction
        connexion.commit()

        return lot_id

    except Exception:
        connexion.rollback()
        raise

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


    # ============================================================
# CONSULTATION D'UN LOT
# ============================================================

def obtenir_lot(lot_id):
    """
    Retourne les informations générales d'un lot,
    son rapport de qualité et ses résultats.
    """

    connexion = obtenir_connexion()

    try:
        lot = connexion.execute("""
            SELECT *
            FROM analyses_lots
            WHERE id = ?
        """, (lot_id,)).fetchone()

        if lot is None:
            return None

        qualite = connexion.execute("""
            SELECT *
            FROM qualite_lots
            WHERE lot_id = ?
        """, (lot_id,)).fetchone()

        resultats = connexion.execute("""
            SELECT *
            FROM resultats_lots
            WHERE lot_id = ?
            ORDER BY numero_ligne ASC
        """, (lot_id,)).fetchall()

        return {
            "lot": dict(lot),
            "qualite": dict(qualite) if qualite else None,
            "resultats": [dict(r) for r in resultats]
        }

    finally:
        connexion.close()

# ============================================================
# LISTE DES ANALYSES PAR LOTS
# ============================================================

def lister_lots(limite=100):
    """
    Retourne les lots les plus récents.
    """

    connexion = obtenir_connexion()

    try:
        lots = connexion.execute("""
            SELECT *
            FROM analyses_lots
            ORDER BY id DESC
            LIMIT ?
        """, (limite,)).fetchall()

        return [dict(lot) for lot in lots]

    finally:
        connexion.close()

