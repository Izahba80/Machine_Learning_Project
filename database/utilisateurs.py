
from pathlib import Path
import sqlite3
from datetime import datetime, timezone

from pwdlib import PasswordHash


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "data" / "sensoriq.db"

password_hasher = PasswordHash.recommended()

ROLES_AUTORISES = {"admin", "operateur"}


def obtenir_connexion():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connexion = sqlite3.connect(DATABASE_PATH)
    connexion.row_factory = sqlite3.Row
    connexion.execute("PRAGMA foreign_keys = ON")

    return connexion


def date_utc():
    return datetime.now(timezone.utc).isoformat()


# =========================================================
# INITIALISATION DE LA TABLE UTILISATEURS
# =========================================================

def initialiser_table_utilisateurs():

    connexion = obtenir_connexion()

    try:
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS utilisateurs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identifiant TEXT NOT NULL COLLATE NOCASE UNIQUE,
                mot_de_passe_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'operateur'
                    CHECK(role IN ('admin', 'operateur')),
                actif INTEGER NOT NULL DEFAULT 1
                    CHECK(actif IN (0, 1)),
                date_creation TEXT NOT NULL,
                derniere_connexion TEXT
            )
        """)

        connexion.commit()

    finally:
        connexion.close()


# =========================================================
# CREATION D'UN UTILISATEUR
# =========================================================

def creer_utilisateur(identifiant, mot_de_passe, role="operateur"):

    identifiant = identifiant.strip()

    if not 3 <= len(identifiant) <= 50:
        raise ValueError(
            "L'identifiant doit contenir entre 3 et 50 caractères."
        )

    if len(mot_de_passe) < 12:
        raise ValueError(
            "Le mot de passe doit contenir au moins 12 caractères."
        )

    if role not in ROLES_AUTORISES:
        raise ValueError("Rôle utilisateur invalide.")

    mot_de_passe_hash = password_hasher.hash(mot_de_passe)

    connexion = obtenir_connexion()

    try:
        curseur = connexion.execute("""
            INSERT INTO utilisateurs (
                identifiant,
                mot_de_passe_hash,
                role,
                actif,
                date_creation
            )
            VALUES (?, ?, ?, 1, ?)
        """, (
            identifiant,
            mot_de_passe_hash,
            role,
            date_utc()
        ))

        connexion.commit()

        return curseur.lastrowid

    except sqlite3.IntegrityError as erreur:
        raise ValueError(
            "Cet identifiant existe déjà."
        ) from erreur

    finally:
        connexion.close()


# =========================================================
# RECHERCHE D'UN UTILISATEUR
# =========================================================

def obtenir_utilisateur(identifiant):

    connexion = obtenir_connexion()

    try:
        resultat = connexion.execute("""
            SELECT *
            FROM utilisateurs
            WHERE identifiant = ?
        """, (identifiant.strip(),)).fetchone()

        return dict(resultat) if resultat else None

    finally:
        connexion.close()


# =========================================================
# VERIFICATION DU MOT DE PASSE
# =========================================================

def verifier_mot_de_passe(mot_de_passe, mot_de_passe_hash):

    try:
        return password_hasher.verify(
            mot_de_passe,
            mot_de_passe_hash
        )

    except Exception:
        return False


# =========================================================
# ENREGISTREMENT DE LA CONNEXION
# =========================================================

def enregistrer_connexion(utilisateur_id):

    connexion = obtenir_connexion()

    try:
        connexion.execute("""
            UPDATE utilisateurs
            SET derniere_connexion = ?
            WHERE id = ?
        """, (date_utc(), utilisateur_id))

        connexion.commit()

    finally:
        connexion.close()


# =========================================================
# ACTIVATION / DESACTIVATION D'UN COMPTE
# =========================================================

def modifier_statut_utilisateur(utilisateur_id, actif):

    if actif not in (True, False, 0, 1):
        raise ValueError("Statut utilisateur invalide.")

    connexion = obtenir_connexion()

    try:
        curseur = connexion.execute("""
            UPDATE utilisateurs
            SET actif = ?
            WHERE id = ?
        """, (int(actif), utilisateur_id))

        connexion.commit()

        return curseur.rowcount > 0

    finally:
        connexion.close()

# =========================================================
# RECUPERATION D'UN UTILISATEUR PAR SON IDENTIFIANT
# =========================================================

def obtenir_utilisateur_par_id(utilisateur_id):

    connexion = obtenir_connexion()

    try:
        resultat = connexion.execute("""
            SELECT *
            FROM utilisateurs
            WHERE id = ?
        """, (utilisateur_id,)).fetchone()

        return dict(resultat) if resultat else None

    finally:
        connexion.close()



# =========================================================
# GESTION ADMINISTRATIVE DES UTILISATEURS
# =========================================================

def _valider_identifiant(identifiant):
    identifiant = identifiant.strip()

    if not 3 <= len(identifiant) <= 50:
        raise ValueError(
            "L'identifiant doit contenir entre 3 et 50 caract?res."
        )

    return identifiant


def _valider_mot_de_passe(mot_de_passe):
    if not isinstance(mot_de_passe, str) or len(mot_de_passe) < 12:
        raise ValueError(
            "Le mot de passe doit contenir au moins 12 caract?res."
        )


def _verifier_dernier_admin_actif(connexion, utilisateur_id):
    utilisateur = connexion.execute(
        """
        SELECT id, role, actif
        FROM utilisateurs
        WHERE id = ?
        """,
        (utilisateur_id,)
    ).fetchone()

    if utilisateur is None:
        raise ValueError("Utilisateur introuvable.")

    if utilisateur["role"] == "admin" and utilisateur["actif"] == 1:
        total = connexion.execute(
            """
            SELECT COUNT(*)
            FROM utilisateurs
            WHERE role = 'admin' AND actif = 1
            """
        ).fetchone()[0]

        if total <= 1:
            raise ValueError(
                "Impossible de supprimer, d?sactiver ou r?trograder "
                "le dernier administrateur actif."
            )


def lister_utilisateurs():
    connexion = obtenir_connexion()

    try:
        resultats = connexion.execute(
            """
            SELECT
                id,
                identifiant,
                role,
                actif,
                date_creation,
                derniere_connexion
            FROM utilisateurs
            ORDER BY id ASC
            """
        ).fetchall()

        return [dict(utilisateur) for utilisateur in resultats]

    finally:
        connexion.close()


def compter_administrateurs_actifs():
    connexion = obtenir_connexion()

    try:
        resultat = connexion.execute(
            """
            SELECT COUNT(*)
            FROM utilisateurs
            WHERE role = 'admin' AND actif = 1
            """
        ).fetchone()

        return int(resultat[0])

    finally:
        connexion.close()


def modifier_utilisateur(
    utilisateur_id,
    identifiant=None,
    role=None,
    mot_de_passe=None,
    actif=None
):
    modifications = {}

    if identifiant is not None:
        modifications["identifiant"] = _valider_identifiant(identifiant)

    if role is not None:
        if role not in ROLES_AUTORISES:
            raise ValueError("R?le utilisateur invalide.")
        modifications["role"] = role

    if mot_de_passe is not None:
        _valider_mot_de_passe(mot_de_passe)
        modifications["mot_de_passe_hash"] = password_hasher.hash(
            mot_de_passe
        )

    if actif is not None:
        if actif not in (True, False, 0, 1):
            raise ValueError("Statut utilisateur invalide.")
        modifications["actif"] = int(actif)

    if not modifications:
        raise ValueError("Aucune modification fournie.")

    connexion = obtenir_connexion()

    try:
        connexion.execute("BEGIN IMMEDIATE")

        utilisateur = connexion.execute(
            """
            SELECT id, role, actif
            FROM utilisateurs
            WHERE id = ?
            """,
            (utilisateur_id,)
        ).fetchone()

        if utilisateur is None:
            raise ValueError("Utilisateur introuvable.")

        nouveau_role = modifications.get("role", utilisateur["role"])
        nouveau_statut = modifications.get("actif", utilisateur["actif"])

        if (
            utilisateur["role"] == "admin"
            and utilisateur["actif"] == 1
            and (nouveau_role != "admin" or nouveau_statut != 1)
        ):
            _verifier_dernier_admin_actif(connexion, utilisateur_id)

        colonnes = list(modifications.keys())
        affectations = ", ".join(
            colonne + " = ?" for colonne in colonnes
        )
        valeurs = [modifications[colonne] for colonne in colonnes]

        valeurs.append(utilisateur_id)

        connexion.execute(
            f"UPDATE utilisateurs SET {affectations} WHERE id = ?",
            valeurs
        )

        connexion.commit()
        return True

    except sqlite3.IntegrityError as erreur:
        connexion.rollback()
        if "identifiant" in str(erreur).lower() or "unique" in str(erreur).lower():
            raise ValueError("Cet identifiant existe d?j?.") from erreur
        raise

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


def supprimer_utilisateur(utilisateur_id):
    connexion = obtenir_connexion()

    try:
        connexion.execute("BEGIN IMMEDIATE")

        utilisateur = connexion.execute(
            """
            SELECT id
            FROM utilisateurs
            WHERE id = ?
            """,
            (utilisateur_id,)
        ).fetchone()

        if utilisateur is None:
            raise ValueError("Utilisateur introuvable.")

        _verifier_dernier_admin_actif(connexion, utilisateur_id)

        connexion.execute(
            "DELETE FROM utilisateurs WHERE id = ?",
            (utilisateur_id,)
        )

        connexion.commit()
        return True

    except Exception:
        connexion.rollback()
        raise

    finally:
        connexion.close()


# Compatibilit? avec l'ancienne fonction de changement de statut.
# La nouvelle impl?mentation applique ?galement la protection du dernier admin.

def modifier_statut_utilisateur(utilisateur_id, actif):
    return modifier_utilisateur(
        utilisateur_id=utilisateur_id,
        actif=actif
    )

