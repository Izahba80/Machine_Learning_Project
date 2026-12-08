from pathlib import Path
import json
import joblib
import pandas as pd
import math
import hashlib
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from api.securite import (
    creer_jeton_acces,
    obtenir_utilisateur_connecte,
)
from database.utilisateurs import (
    obtenir_utilisateur,
    verifier_mot_de_passe,
    enregistrer_connexion,
    initialiser_table_utilisateurs,
    creer_utilisateur,
    lister_utilisateurs,
    modifier_utilisateur,
    supprimer_utilisateur,
    compter_administrateurs_actifs,
)
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from database.historique import (
    initialiser_base,
    obtenir_connexion,
    enregistrer_analyse,
    initialiser_tables_executions,
    lister_analyses,
    obtenir_analyse,
    initialiser_tables_lots,
    enregistrer_analyse_lot_complete,
    lister_lots,
    obtenir_lot,
    creer_execution,
    terminer_execution,
    enregistrer_variables_execution,
    enregistrer_observations_execution,
    enregistrer_synthese_execution,
    enregistrer_modele_execution,
    obtenir_execution,
    lister_executions,
    enregistrer_rapport_execution,
)
from fastapi import UploadFile, File, Form
import tempfile
import zipfile
from src.importation_donnees import (
    importer_donnees,
    profiler_colonnes,
    inspecter_fichier_progressif,
    ErreurImportation
)
from src.generateur_rapport_pdf import generer_rapport_pdf
from src.generateur_rapport_execution import generer_rapport_execution
from src.preparation_donnees import preparer_jeu_donnees, ErreurPreparation
from src.gestion_modeles import (
    entrainer_modeles_personnalises,
    lister_modeles,
    ErreurEntrainement,
    predire_avec_version,
)
from src.analyse_exploratoire import analyser_jeu_donnees, ErreurAnalyseExploratoire
from src.detection_non_supervisee import (
    detecter_anomalies,
    detecter_anomalies_progressif,
    lister_modeles_non_supervises,
    predire_avec_modele_non_supervise,
    ErreurDetection,
)
from src.config import (
    TAILLE_MAX_FICHIER_MO,
    TAILLE_BLOC_CSV,
    TAILLE_ECHANTILLON_ANALYSE,
)
# --------------------------------------------------
# 1. CONFIGURATION DE L'API
# --------------------------------------------------

@asynccontextmanager
async def gestion_cycle_de_vie(application: FastAPI):
    """Initialise les ressources SQLite et le modèle au démarrage."""
    initialiser_table_utilisateurs()
    initialiser_base()
    initialiser_tables_lots()
    initialiser_tables_executions()
    charger_modele_principal()
    yield


app = FastAPI(
    title="API de détection d'anomalies en instrumentation",
    description=(
        "API permettant de détecter les anomalies "
        "à partir des mesures de capteurs."
    ),
    version="1.0.0",
    lifespan=gestion_cycle_de_vie,
)

# --------------------------------------------------
# --------------------------------------------------
# AUTHENTIFICATION CENTRALISEE
# --------------------------------------------------

CHEMINS_PUBLICS = {
    "/",
    "/health",
    "/auth/login",
}


@app.middleware("http")
async def authentification_middleware(request: Request, call_next):

    if request.method == "OPTIONS":
        return await call_next(request)

    if request.url.path in CHEMINS_PUBLICS:
        return await call_next(request)

    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not separator or not token.strip():
        return JSONResponse(
            status_code=401,
            content={"detail": "Authentification requise."},
            headers={"WWW-Authenticate": "Bearer"},
        )

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token.strip(),
    )

    try:
        utilisateur = obtenir_utilisateur_connecte(credentials)
        request.state.utilisateur = utilisateur

    except HTTPException as erreur:
        return JSONResponse(
            status_code=erreur.status_code,
            content={"detail": erreur.detail},
            headers=erreur.headers,
        )

    return await call_next(request)


# --------------------------------------------------
# CONFIGURATION CORS
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"]
)


# --------------------------------------------------
# 2. CHARGEMENT DU MODELE ENTRAINE
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "models" / "modele_random_forest.pkl"

modele = None


def charger_modele_principal():
    global modele
    if modele is None:
        if not MODEL_PATH.is_file():
            return False
        try:
            modele = joblib.load(MODEL_PATH)
        except Exception:
            return False
    return modele is not None



# --------------------------------------------------
# 3. DEFINITION DES DONNEES D'ENTREE
# --------------------------------------------------

class ConnexionRequest(BaseModel):

    identifiant: str = Field(min_length=3, max_length=50)
    mot_de_passe: str = Field(min_length=1, max_length=256)


class CreationUtilisateurRequest(BaseModel):

    identifiant: str = Field(min_length=3, max_length=50)
    mot_de_passe: str = Field(min_length=12, max_length=256)
    role: str = Field(default="operateur", pattern="^(admin|operateur)$")


class ModificationUtilisateurRequest(BaseModel):

    identifiant: str | None = Field(default=None, min_length=3, max_length=50)
    role: str | None = Field(default=None, pattern="^(admin|operateur)$")
    mot_de_passe: str | None = Field(default=None, min_length=12, max_length=256)
    actif: bool | None = None


class MesuresCapteurs(BaseModel):

    temperature: float = Field(
        description="Température mesurée en degrés Celsius"
    )

    pression: float = Field(
        description="Pression mesurée en bar"
    )

    vibration: float = Field(
        description="Vibration mesurée en mm/s"
    )

    humidite: float = Field(
        description="Humidité mesurée en pourcentage"
    )


# --------------------------------------------------
# 4. ROUTE PRINCIPALE
# --------------------------------------------------

@app.get("/")
def accueil():

    return {
        "message": "API de détection d'anomalies opérationnelle",
        "modele": "Random Forest",
        "version": "1.0.0"
    }


# --------------------------------------------------
# 5. ROUTE DE VERIFICATION
# --------------------------------------------------

@app.get("/health")
def verification():
    base_disponible = True
    try:
        connexion = obtenir_connexion()
        connexion.execute("SELECT 1").fetchone()
        connexion.close()
    except Exception:
        base_disponible = False

    modele_charge = charger_modele_principal()
    operationnel = base_disponible and modele_charge

    return {
        "statut": "operationnel" if operationnel else "degrade",
        "modele_charge": bool(modele_charge),
        "base_donnees_disponible": base_disponible,
    }


# --------------------------------------------------
# AUTHENTIFICATION DES UTILISATEURS
# --------------------------------------------------

@app.post("/auth/login")
def connexion_utilisateur(donnees: ConnexionRequest):

    utilisateur = obtenir_utilisateur(donnees.identifiant)

    if (
        utilisateur is None
        or not utilisateur["actif"]
        or not verifier_mot_de_passe(
            donnees.mot_de_passe,
            utilisateur["mot_de_passe_hash"]
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Identifiant ou mot de passe incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    enregistrer_connexion(utilisateur["id"])

    jeton = creer_jeton_acces(utilisateur)

    return {
        "access_token": jeton,
        "token_type": "bearer",
        "expires_in": 1800,
        "utilisateur": {
            "id": utilisateur["id"],
            "identifiant": utilisateur["identifiant"],
            "role": utilisateur["role"],
        },
    }



# --------------------------------------------------


# --------------------------------------------------
# GESTION ADMINISTRATIVE DES UTILISATEURS
# --------------------------------------------------

def exiger_administrateur(request: Request):
    utilisateur = getattr(request.state, "utilisateur", None)

    if utilisateur is None or utilisateur.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Acc?s r?serv? aux administrateurs."
        )

    return utilisateur


@app.get("/admin/utilisateurs")
def api_lister_utilisateurs(request: Request):

    exiger_administrateur(request)

    return {
        "utilisateurs": lister_utilisateurs(),
        "total": len(lister_utilisateurs())
    }


@app.post("/admin/utilisateurs", status_code=201)
def api_creer_utilisateur(
    donnees: CreationUtilisateurRequest,
    request: Request
):

    exiger_administrateur(request)

    try:
        utilisateur_id = creer_utilisateur(
            identifiant=donnees.identifiant,
            mot_de_passe=donnees.mot_de_passe,
            role=donnees.role
        )

    except ValueError as erreur:
        message = str(erreur)

        raise HTTPException(
            status_code=409 if "existe" in message.lower() else 400,
            detail=message
        )

    return {
        "message": "Utilisateur cr?? avec succ?s.",
        "id": utilisateur_id
    }


@app.patch("/admin/utilisateurs/{utilisateur_id}")
def api_modifier_utilisateur(
    utilisateur_id: int,
    donnees: ModificationUtilisateurRequest,
    request: Request
):

    exiger_administrateur(request)

    modifications = donnees.model_dump(exclude_unset=True)

    try:
        modifier_utilisateur(
            utilisateur_id=utilisateur_id,
            **modifications
        )

    except ValueError as erreur:
        message = str(erreur)

        if "introuvable" in message:
            code = 404
        elif "existe d?j?" in message or "dernier administrateur actif" in message:
            code = 409
        else:
            code = 400

        raise HTTPException(
            status_code=code,
            detail=message
        )

    return {
        "message": "Utilisateur modifi? avec succ?s.",
        "id": utilisateur_id
    }


@app.delete("/admin/utilisateurs/{utilisateur_id}")
def api_supprimer_utilisateur(
    utilisateur_id: int,
    request: Request
):

    exiger_administrateur(request)

    try:
        supprimer_utilisateur(utilisateur_id)

    except ValueError as erreur:
        message = str(erreur)

        if "introuvable" in message:
            code = 404
        elif "dernier administrateur actif" in message:
            code = 409
        else:
            code = 400

        raise HTTPException(
            status_code=code,
            detail=message
        )

    return {
        "message": "Utilisateur supprim? avec succ?s.",
        "id": utilisateur_id
    }


# 6. IMPORTATION ET VALIDATION DES FICHIERS
# --------------------------------------------------

TAILLE_MAX_FICHIER = TAILLE_MAX_FICHIER_MO * 1024 * 1024
TAILLE_BLOC = 1024 * 1024  # 1 Mo


@app.post("/importer")
async def importer_fichier(fichier: UploadFile = File(...)):
    """
    Reçoit un fichier CSV ou Excel, vérifie son contenu
    et retourne un rapport de qualité des données.

    Aucune prédiction n'est effectuée à cette étape.
    """

    chemin_temporaire = None

    try:
        # 1. Vérification du nom et de l'extension
        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format refusé. Utilisez CSV, XLSX, JSON ou JSONL."
            )

        # 2. Création d'un fichier temporaire
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as fichier_temporaire:

            chemin_temporaire = Path(fichier_temporaire.name)

            taille_totale = 0

            # 3. Lecture progressive avec limite de taille
            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille_totale += len(bloc)

                if taille_totale > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                fichier_temporaire.write(bloc)

        # 4. Vérification du fichier vide
        if taille_totale == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        # 5. Vérification du conteneur Excel
        if extension == ".xlsx":
            if not zipfile.is_zipfile(chemin_temporaire):
                raise HTTPException(
                    status_code=400,
                    detail="Le fichier XLSX est invalide."
                )

        # 6. Importation et contrôle de qualité
        if extension == ".csv":
            resultat = inspecter_fichier_progressif(
                chemin_temporaire,
                taille_bloc=TAILLE_BLOC_CSV,
                taille_echantillon=TAILLE_ECHANTILLON_ANALYSE,
            )
        else:
            resultat = importer_donnees(chemin_temporaire)

        rapport = resultat["rapport"]

        return {
            "statut": "importation_reussie",
            "message": "Fichier importé et contrôlé avec succès.",
            "nom_fichier": Path(fichier.filename).name,
            "format": extension,
            "taille_octets": taille_totale,
            "nombre_observations": rapport["nombre_total"],
            "nombre_valides": rapport["nombre_valides"],
            "nombre_rejetees": rapport["nombre_rejetees"],
            "colonnes": resultat["colonnes"],
            "profil_colonnes": resultat["profil_colonnes"],
            "rapport_qualite": rapport
        }

    except HTTPException:
        raise

    except ErreurImportation as erreur:
        raise HTTPException(
            status_code=400,
            detail=str(erreur)
        ) from erreur

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Une erreur interne est survenue pendant l'importation."
        )

    finally:
        # 7. Suppression du fichier temporaire
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()





@app.post("/preparer")
async def preparer_fichier(
    fichier: UploadFile = File(...),
    methode_numerique: str = Form("auto"),
    methode_categorielle: str = Form("mode"),
    methode_temporelle: str = Form("interpolation"),
    normalisation: str = Form("aucune"),
):
    """Prépare les données et conserve les résultats dans le référentiel central."""

    chemin_temporaire = None
    execution_id = None

    def cloturer_en_echec(message: str):
        """Clôture l'exécution si une erreur survient après sa création."""
        if execution_id is not None:
            try:
                terminer_execution(
                    execution_id=execution_id,
                    statut="echouee",
                    erreur=message,
                )
            except Exception:
                pass

    try:
        # 1. Validation du fichier
        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        # 2. Copie temporaire sécurisée du fichier
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:
            chemin_temporaire = Path(temp.name)
            taille = 0

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                temp.write(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        # 3. Importation des données
        importe = importer_donnees(chemin_temporaire)

        donnees_originales = importe["donnees_exploitables"]

        # 4. Création de l'exécution centrale
        execution_id = creer_execution(
            type_analyse="pretraitement",
            nom_fichier=Path(fichier.filename).name,
            format_fichier=extension.lstrip("."),
            parametres={
                "methode_numerique": methode_numerique,
                "methode_categorielle": methode_categorielle,
                "methode_temporelle": methode_temporelle,
                "normalisation": normalisation,
                "module": "src.preparation_donnees",
                "limite_observations_persistees": 1000,
            },
            nombre_observations=len(donnees_originales),
        )

        # 5. Préparation des données
        resultat = preparer_jeu_donnees(
            donnees_originales,
            methode_numerique=methode_numerique,
            methode_categorielle=methode_categorielle,
            methode_temporelle=methode_temporelle,
            normalisation=normalisation,
        )

        originales = resultat["donnees_originales"]
        preparees = resultat["donnees_preparees"]

        statistiques_avant = resultat["statistiques_avant"]
        statistiques_apres = resultat["statistiques_apres"]

        # 6. Enregistrement des variables
        variables_a_enregistrer = []

        for index, profil in enumerate(resultat["profil_preparation"]):
            nom = profil["colonne"]

            statistiques_variable = {
                "profil_preparation": profil,
                "statistiques_avant": statistiques_avant.get(nom),
                "statistiques_apres": statistiques_apres.get(nom),
                "est_normalisee": nom in resultat["colonnes_normalisees"],
            }

            variables_a_enregistrer.append({
                "nom_variable": nom,
                "type_detecte": profil["type"],
                "est_numerique": nom in resultat["colonnes_numeriques"],
                "est_temporelle": nom in resultat["colonnes_temporelles"],
                "est_selectionnee": False,
                "ordre_colonne": index,
                "nombre_manquants": profil["manquants_avant"],
                "nombre_valeurs_uniques": (
                    statistiques_avant.get(nom, {}).get("modalites_uniques", 0)
                ),
                "statistiques": statistiques_variable,
            })

        enregistrer_variables_execution(
            execution_id,
            variables_a_enregistrer,
        )

        # 7. Enregistrement des observations sources et préparées
        limite_persistance = 1000

        originales_json = json.loads(
            originales.head(limite_persistance).to_json(
                orient="records",
                date_format="iso"
            )
        )

        preparees_json = json.loads(
            preparees.head(limite_persistance).to_json(
                orient="records",
                date_format="iso"
            )
        )

        observations_a_enregistrer = []

        for index, (source, derivee) in enumerate(
            zip(originales_json, preparees_json),
            start=1
        ):
            observations_a_enregistrer.append({
                "numero_ligne": index,
                "donnees_source": source,
                "donnees_derivees": derivee,
                "partition_donnees": "source",
            })

        enregistrer_observations_execution(
            execution_id,
            observations_a_enregistrer,
        )

        # 8. Calcul des indicateurs de qualité
        nombre_manquants_avant = sum(
            statistiques_avant[nom]["manquantes"]
            for nom in statistiques_avant
        )

        nombre_manquants_apres = sum(
            statistiques_apres[nom]["manquantes"]
            for nom in statistiques_apres
        )

        nombre_cellules = (
            len(preparees) * len(preparees.columns)
        )

        taux_manquants_avant = (
            nombre_manquants_avant / nombre_cellules * 100
            if nombre_cellules else 0.0
        )

        taux_manquants_apres = (
            nombre_manquants_apres / nombre_cellules * 100
            if nombre_cellules else 0.0
        )

        qualite = {
            "nombre_observations": len(preparees),
            "nombre_variables": len(preparees.columns),
            "valeurs_manquantes_avant": nombre_manquants_avant,
            "valeurs_manquantes_apres": nombre_manquants_apres,
            "taux_manquants_avant": taux_manquants_avant,
            "taux_manquants_apres": taux_manquants_apres,
            "observations_persistees": len(observations_a_enregistrer),
            "limite_persistance": limite_persistance,
        }

        # 9. Enregistrement des statistiques globales
        statistiques_globales = {
            "statistiques_avant": statistiques_avant,
            "statistiques_apres": statistiques_apres,
            "profil_preparation": resultat["profil_preparation"],
            "colonnes_numeriques": resultat["colonnes_numeriques"],
            "colonnes_categorielles": resultat["colonnes_categorielles"],
            "colonnes_temporelles": resultat["colonnes_temporelles"],
            "colonnes_non_traitees": resultat["colonnes_non_traitees"],
            "normalisation": resultat["normalisation"],
            "colonnes_normalisees": resultat["colonnes_normalisees"],
        }

        # 10. Enregistrement des avertissements
        avertissements = []

        if resultat.get("avertissement_ml"):
            avertissements.append(resultat["avertissement_ml"])

        if len(preparees) > limite_persistance:
            avertissements.append(
                "Seules les 1000 premières observations sont conservées "
                "dans le référentiel. Le traitement complet a été effectué."
            )

        # 11. Enregistrement de la synthèse
        enregistrer_synthese_execution(
            execution_id=execution_id,
            resume=(
                f"Préparation de {len(preparees)} observations "
                f"et {len(preparees.columns)} variables. "
                f"{len(resultat['colonnes_normalisees'])} variable(s) "
                "normalisée(s)."
            ),
            methode=(
                f"Imputation numérique : {methode_numerique}. "
                f"Imputation catégorielle : {methode_categorielle}. "
                f"Traitement temporel : {methode_temporelle}. "
                f"Normalisation : {normalisation}."
            ),
            interpretation=(
                f"Valeurs manquantes avant préparation : "
                f"{nombre_manquants_avant}. "
                f"Valeurs manquantes après préparation : "
                f"{nombre_manquants_apres}."
            ),
            limites=(
                "La préparation exploratoire ajuste les paramètres "
                "sur l'ensemble du jeu de données. Pour une évaluation "
                "de modèle, l'ajustement doit être effectué sur les "
                "données d'entraînement uniquement."
            ),
            conclusion=(
                "Les données préparées sont conservées séparément "
                "des données sources afin de garantir la traçabilité."
            ),
            annexes=[
                "Statistiques descriptives avant et après préparation.",
                "Profil détaillé des transformations par variable.",
                "Observations sources et préparées conservées dans le référentiel.",
            ],
        )

        # 12. Clôture de l'exécution
        terminer_execution(
            execution_id=execution_id,
            statut="terminee",
            statistiques=statistiques_globales,
            qualite=qualite,
            avertissements=avertissements,
        )

        # 13. Conservation du contrat de réponse existant
        apercu = preparees.head(100)

        return {
            "statut": "preparation_reussie",
            "execution_id": execution_id,
            "nom_fichier": Path(fichier.filename).name,
            "nombre_observations": int(len(preparees)),
            "nombre_colonnes": int(len(preparees.columns)),
            "statistiques_avant": statistiques_avant,
            "statistiques_apres": statistiques_apres,
            "profil_preparation": resultat["profil_preparation"],
            "colonnes_numeriques": resultat["colonnes_numeriques"],
            "colonnes_categorielles": resultat["colonnes_categorielles"],
            "colonnes_temporelles": resultat["colonnes_temporelles"],
            "colonnes_non_traitees": resultat["colonnes_non_traitees"],
            "normalisation": resultat["normalisation"],
            "colonnes_normalisees": resultat["colonnes_normalisees"],
            "apercu_prepare": json.loads(
                apercu.to_json(orient="records", date_format="iso")
            ),
            "avertissement_ml": resultat["avertissement_ml"],
        }

    except HTTPException as exc:
        cloturer_en_echec(str(exc.detail))
        raise

    except (ErreurImportation, ErreurPreparation) as erreur:
        cloturer_en_echec(str(erreur))
        raise HTTPException(
            status_code=400,
            detail=str(erreur)
        ) from erreur

    except Exception as erreur:
        cloturer_en_echec(str(erreur))
        raise HTTPException(
            status_code=500,
            detail="Erreur interne pendant la préparation des données."
        ) from erreur

    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()


@app.post("/explorer")
async def explorer_fichier(fichier: UploadFile = File(...)):
    """Produit une analyse exploratoire et conserve ses résultats."""
    chemin_temporaire = None
    execution_id = None

    def cloturer_en_echec(message: str):
        """Clôture l'exécution si une erreur survient après sa création."""
        if execution_id is not None:
            try:
                terminer_execution(
                    execution_id=execution_id,
                    statut="echouee",
                    erreur=message,
                )
            except Exception:
                # Ne pas masquer l'erreur initiale.
                pass

    try:
        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:
            chemin_temporaire = Path(temp.name)
            taille = 0

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                temp.write(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        # 1. Importation des données
        importe = importer_donnees(chemin_temporaire)
        donnees_brutes = importe["donnees_brutes"]

        # 2. Création de l'exécution centrale
        execution_id = creer_execution(
            type_analyse="analyse_exploratoire",
            nom_fichier=Path(fichier.filename).name,
            format_fichier=extension.lstrip("."),
            parametres={
                "limite_apercu": 1000,
                "limite_categories": 12,
                "module": "src.analyse_exploratoire",
            },
            nombre_observations=len(donnees_brutes),
        )

        # 3. Analyse exploratoire
        resultat = analyser_jeu_donnees(donnees_brutes)

        # 4. Enregistrement des variables détectées
        variables_a_enregistrer = []

        for index, profil in enumerate(resultat["profil"]):
            nom = profil["variable"]
            type_detecte = profil["type"]

            statistiques_variable = {
                "profil": profil,
                "statistiques_numeriques": resultat["statistiques"].get(nom),
                "distribution": resultat["distributions"].get(nom),
                "categories": resultat["categories"].get(nom),
                "profil_temporel": resultat["profil_temporel"].get(nom),
            }

            variables_a_enregistrer.append({
                "nom_variable": nom,
                "type_detecte": type_detecte,
                "est_numerique": nom in resultat["colonnes_numeriques"],
                "est_temporelle": nom in resultat["colonnes_temporelles"],
                "est_selectionnee": False,
                "ordre_colonne": index,
                "nombre_manquants": profil["manquants"],
                "nombre_valeurs_uniques": profil["uniques"],
                "statistiques": statistiques_variable,
            })

        enregistrer_variables_execution(
            execution_id,
            variables_a_enregistrer,
        )

        # 5. Enregistrement de l'aperçu des observations
        observations_a_enregistrer = [
            {
                "numero_ligne": index,
                "donnees_source": observation,
                "donnees_derivees": {},
                "partition_donnees": "source",
            }
            for index, observation in enumerate(
                resultat["apercu"],
                start=1
            )
        ]

        enregistrer_observations_execution(
            execution_id,
            observations_a_enregistrer,
        )

        # 6. Calcul des indicateurs globaux de qualité
        nombre_manquants = sum(
            profil["manquants"]
            for profil in resultat["profil"]
        )

        qualite = {
            "nombre_total_valeurs_manquantes": nombre_manquants,
            "nombre_observations": resultat["nombre_observations"],
            "nombre_variables": resultat["nombre_variables"],
            "taux_valeurs_manquantes": (
                nombre_manquants
                / (
                    resultat["nombre_observations"]
                    * resultat["nombre_variables"]
                )
                * 100
            ),
            "nombre_observations_persistées": len(resultat["apercu"]),
            "apercu_limite": 1000,
        }

        # 7. Enregistrement des résultats analytiques
        statistiques_globales = {
            "nombre_observations": resultat["nombre_observations"],
            "nombre_variables": resultat["nombre_variables"],
            "colonnes_numeriques": resultat["colonnes_numeriques"],
            "colonnes_booleennes": resultat["colonnes_booleennes"],
            "colonnes_temporelles": resultat["colonnes_temporelles"],
            "statistiques": resultat["statistiques"],
            "distributions": resultat["distributions"],
            "categories": resultat["categories"],
            "correlations": resultat["correlations"],
            "profil_temporel": resultat["profil_temporel"],
        }

        enregistrer_synthese_execution(
            execution_id=execution_id,
            resume=(
                f"Analyse exploratoire de "
                f"{resultat['nombre_observations']} observations "
                f"et {resultat['nombre_variables']} variables."
            ),
            methode=(
                "Profilage automatique, statistiques descriptives, "
                "distributions, catégories, corrélations et "
                "profil temporel."
            ),
            annexes=[
                "Les observations conservées sont limitées "
                "aux 1000 premières lignes."
            ],
        )

        # 8. Clôture de l'exécution
        terminer_execution(
            execution_id=execution_id,
            statut="terminee",
            statistiques=statistiques_globales,
            qualite=qualite,
            avertissements=[],
        )

        # 9. Conservation du contrat de réponse existant
        resultat["nom_fichier"] = Path(fichier.filename).name
        resultat["statut"] = "analyse_reussie"
        resultat["execution_id"] = execution_id

        return resultat

    except HTTPException as exc:
        cloturer_en_echec(str(exc.detail))
        raise

    except (ErreurImportation, ErreurAnalyseExploratoire) as exc:
        cloturer_en_echec(str(exc))
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:
        cloturer_en_echec(str(exc))
        raise HTTPException(
            status_code=500,
            detail=f"Erreur pendant l'analyse exploratoire : {exc}"
        ) from exc

    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()



@app.post("/entrainer")
async def entrainer_fichier(
    fichier: UploadFile = File(...),
    cible: str = Form(...),
    variables: str = Form(""),
    algorithmes: str = Form('["logistique", "random_forest"]'),
    taille_test: float = Form(0.2),
    random_state: int = Form(42),
    max_iter: int = Form(1000),
    n_estimators: int = Form(200),
    max_depth: int = Form(0),
):
    """Entraîne des modèles supervisés et conserve leur traçabilité."""

    chemin_temporaire = None
    execution_id = None

    def cloturer_execution_en_echec(message: str):
        """Clôture l'exécution centrale si elle existe encore."""
        if execution_id is not None:
            try:
                terminer_execution(
                    execution_id,
                    statut="echouee",
                    erreur=str(message),
                )
            except Exception:
                # Ne pas masquer l'erreur initiale.
                pass

    try:
        # ----------------------------------------------------
        # 1. VALIDATION ET IMPORT DU FICHIER
        # ----------------------------------------------------

        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        nom_fichier = Path(fichier.filename).name
        extension = Path(nom_fichier).suffix.lower()

        if extension not in {
            ".csv", ".xlsx", ".json", ".jsonl", ".ndjson"
        }:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        empreinte = hashlib.sha256()
        taille = 0

        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:

            chemin_temporaire = Path(temp.name)

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                empreinte.update(bloc)
                temp.write(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        importe = importer_donnees(chemin_temporaire)
        donnees_brutes = importe["donnees_brutes"]

        if not isinstance(donnees_brutes, pd.DataFrame):
            raise HTTPException(
                status_code=400,
                detail="Les données importées ne sont pas un tableau valide."
            )

        # ----------------------------------------------------
        # 2. VALIDATION DES PARAMÈTRES
        # ----------------------------------------------------

        try:
            variables_selectionnees = (
                json.loads(variables) if variables.strip() else None
            )
            algorithmes_selectionnes = json.loads(algorithmes)

        except json.JSONDecodeError as erreur:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Les variables ou algorithmes doivent être "
                    "transmis au format JSON."
                )
            ) from erreur

        if variables_selectionnees is not None and (
            not isinstance(variables_selectionnees, list)
            or not all(
                isinstance(v, str) for v in variables_selectionnees
            )
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Le champ variables doit être une liste JSON "
                    "de noms de colonnes."
                )
            )

        if (
            not isinstance(algorithmes_selectionnes, list)
            or not all(
                isinstance(v, str) for v in algorithmes_selectionnes
            )
        ):
            raise HTTPException(
                status_code=400,
                detail="Le champ algorithmes doit être une liste JSON."
            )

        # ----------------------------------------------------
        # 3. CRÉATION DE L'EXÉCUTION CENTRALE
        # ----------------------------------------------------

        parametres_execution = {
            "cible": cible.strip(),
            "variables_demandees": variables_selectionnees,
            "algorithmes": algorithmes_selectionnes,
            "taille_test": taille_test,
            "random_state": random_state,
            "max_iter": max_iter,
            "n_estimators": n_estimators,
            "max_depth": max_depth if max_depth > 0 else None,
            "limite_observations_persistantes": 1000,
        }

        execution_id = creer_execution(
            type_analyse="entrainement_supervise",
            nom_fichier=nom_fichier,
            format_fichier=extension,
            parametres=parametres_execution,
            nombre_observations=len(donnees_brutes),
            empreinte_source=empreinte.hexdigest(),
        )

        # ----------------------------------------------------
        # 4. ENTRAÎNEMENT DES MODÈLES
        # ----------------------------------------------------

        resultat = entrainer_modeles_personnalises(
            donnees=donnees_brutes,
            cible=cible.strip(),
            variables=variables_selectionnees,
            algorithmes=algorithmes_selectionnes,
            taille_test=taille_test,
            random_state=random_state,
            max_iter=max_iter,
            n_estimators=n_estimators,
            max_depth=max_depth if max_depth > 0 else None,
        )

        variables_effectives = resultat["variables"]
        modeles_resultats = resultat["resultats"]

        # ----------------------------------------------------
        # 5. ENREGISTREMENT DES VARIABLES
        # ----------------------------------------------------

        variables_a_enregistrer = []

        for ordre, colonne in enumerate(donnees_brutes.columns):

            serie = donnees_brutes[colonne]
            nom_variable = str(colonne)

            est_numerique = (
                pd.api.types.is_numeric_dtype(serie)
                and not pd.api.types.is_bool_dtype(serie)
            )

            est_temporelle = (
                pd.api.types.is_datetime64_any_dtype(serie)
            )

            variables_a_enregistrer.append({
                "nom_variable": nom_variable,
                "type_detecte": str(serie.dtype),
                "est_numerique": bool(est_numerique),
                "est_temporelle": bool(est_temporelle),
                "est_selectionnee": (
                    nom_variable in variables_effectives
                ),
                "ordre_colonne": ordre,
                "nombre_manquants": int(serie.isna().sum()),
                "nombre_valeurs_uniques": int(
                    serie.nunique(dropna=True)
                ),
                "statistiques": {
                    "est_cible": nom_variable == cible.strip(),
                    "pourcentage_manquant": (
                        float(serie.isna().mean() * 100)
                        if len(serie) else 0.0
                    ),
                },
            })

        enregistrer_variables_execution(
            execution_id,
            variables_a_enregistrer,
        )

        # ----------------------------------------------------
        # 6. ENREGISTREMENT DES OBSERVATIONS SOURCES
        # ----------------------------------------------------

        limite_observations = 1000
        observations_a_enregistrer = []

        for numero, ligne in enumerate(
            donnees_brutes.head(limite_observations).to_dict(
                orient="records"
            ),
            start=1,
        ):
            observations_a_enregistrer.append({
                "numero_ligne": numero,
                "partition_donnees": "source",
                "donnees_source": ligne,
                "donnees_derivees": {},
            })

        if observations_a_enregistrer:
            enregistrer_observations_execution(
                execution_id,
                observations_a_enregistrer,
            )

        # ----------------------------------------------------
        # 7. ENREGISTREMENT DES MODÈLES
        # ----------------------------------------------------

        for modele_resultat in modeles_resultats:

           enregistrer_modele_execution(
                execution_id=execution_id,
                version_modele=modele_resultat["version"],
                algorithme=modele_resultat["algorithme"],
                type_apprentissage="supervise",
                role_modele="classifieur",
                metadonnees=modele_resultat,
                metriques=modele_resultat.get("metriques", {}),
                parametres=modele_resultat.get("parametres", {}),
            )

        # ----------------------------------------------------
        # 8. SYNTHÈSE DE L'EXÉCUTION
        # ----------------------------------------------------

        versions = [
            modele_resultat["version"]
            for modele_resultat in modeles_resultats
        ]

        synthese = (
            f"Entraînement supervisé réalisé sur "
            f"{resultat['observations_utilisees']} observations "
            f"exploitables, avec {len(modeles_resultats)} modèle(s)."
        )

        methodologie = (
            "Découpage stratifié entraînement/test. "
            "Les valeurs manquantes des variables explicatives "
            "sont imputées dans les pipelines après le découpage. "
            "Les modèles sont évalués sur la partition de test."
        )

        interpretation = (
            "Les métriques enregistrées permettent de comparer "
            "les performances des modèles entraînés."
        )

        limites = (
            "Les lignes dont la cible est manquante sont exclues "
            "de l'apprentissage. Les observations persistées dans "
            "le référentiel central sont des observations sources. "
            "La répartition exacte entraînement/test n'est pas "
            "enregistrée à ce stade."
        )

        recommandations = (
            "Comparer les métriques des modèles avant de choisir "
            "une version pour les prédictions."
        )

        annexes = [{
            "versions_modeles": versions,
            "nombre_observations_persistantes": len(
                observations_a_enregistrer
            ),
            "observations_non_persistees": max(
                0,
                len(donnees_brutes) - len(observations_a_enregistrer),
            ),
            "cible": cible.strip(),
        }]

        enregistrer_synthese_execution(
            execution_id=execution_id,
            resume=synthese,
            methode=methodologie,
            interpretation=interpretation,
            limites=limites,
            conclusion=(
                "L'entraînement supervisé est terminé et les "
                "modèles entraînés sont enregistrés."
            ),
            recommandations=recommandations,
            annexes=annexes,
        )

        # ----------------------------------------------------
        # 9. CLÔTURE DE L'EXÉCUTION
        # ----------------------------------------------------

        avertissements = []

        if resultat["observations_exclues_cible_manquante"] > 0:
            avertissements.append(
                "Certaines observations ont été exclues car leur "
                "variable cible était manquante."
            )

        if len(donnees_brutes) > limite_observations:
            avertissements.append(
                "La persistance des observations est limitée "
                "aux 1000 premières lignes."
            )

        terminer_execution(
            execution_id,
            statut="terminee",
            statistiques={
                "nombre_observations_source": len(donnees_brutes),
                "nombre_observations_utilisees": (
                    resultat["observations_utilisees"]
                ),
                "nombre_observations_exclues": (
                    resultat["observations_exclues_cible_manquante"]
                ),
                "nombre_observations_entrainement": (
                    resultat["observations_entrainement"]
                ),
                "nombre_observations_test": (
                    resultat["observations_test"]
                ),
                "nombre_modeles": len(modeles_resultats),
            },
            qualite={
                "nombre_observations": len(donnees_brutes),
                "nombre_variables": len(donnees_brutes.columns),
                "nombre_valeurs_manquantes": int(
                    donnees_brutes.isna().sum().sum()
                ),
                "observations_persistantes": len(
                    observations_a_enregistrer
                ),
            },
            avertissements=avertissements,
        )

        # ----------------------------------------------------
        # 10. RÉPONSE API
        # ----------------------------------------------------

        resultat["nom_fichier"] = nom_fichier
        resultat["execution_id"] = execution_id

        return resultat

    except HTTPException as erreur:
        cloturer_execution_en_echec(erreur.detail)
        raise

    except (ErreurImportation, ErreurEntrainement) as erreur:
        cloturer_execution_en_echec(str(erreur))
        raise HTTPException(
            status_code=400,
            detail=str(erreur),
        ) from erreur

    except Exception as erreur:
        cloturer_execution_en_echec(str(erreur))
        raise HTTPException(
            status_code=500,
            detail=(
                "Erreur interne pendant l'entraînement : "
                f"{erreur}"
            ),
        ) from erreur

    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()


@app.get("/modeles")
def consulter_modeles():
    """Liste les versions entraînées depuis l'application."""
    return {"nombre_modeles": len(lister_modeles()), "modeles": lister_modeles()}


@app.get("/modeles/{version}")
def consulter_version_modele(version: str):
    """Retourne les métadonnées d'une version enregistrée."""
    versions = {item.get("version"): item for item in lister_modeles()}
    if version not in versions:
        raise HTTPException(status_code=404, detail="Version de modèle introuvable.")
    return versions[version]


@app.post("/inspecter-colonnes")
async def inspecter_colonnes_fichier(fichier: UploadFile = File(...)):
    """Identifie les colonnes compatibles avec Isolation Forest."""
    chemin_temporaire = None

    try:
        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:
            chemin_temporaire = Path(temp.name)
            taille = 0

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                temp.write(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        importe = importer_donnees(chemin_temporaire)
        profil = importe["profil_colonnes"]

        compatibles = [
            {
                "nom": colonne["nom"],
                "type": colonne["type_detecte"],
                "valeurs_manquantes": colonne["valeurs_manquantes"]
            }
            for colonne in profil
            if colonne["type_detecte"] in {"numerique", "booleen"}
            and colonne["valeurs_manquantes"] < importe["rapport"]["nombre_total"]
        ]

        exclues = [
            {
                "nom": colonne["nom"],
                "type": colonne["type_detecte"]
            }
            for colonne in profil
            if colonne not in [
                p for p in profil
                if p["type_detecte"] in {"numerique", "booleen"}
                and p["valeurs_manquantes"] < importe["rapport"]["nombre_total"]
            ]
        ]

        return {
            "statut": "inspection_reussie",
            "nom_fichier": Path(fichier.filename).name,
            "nombre_observations": importe["rapport"]["nombre_total"],
            "colonnes_compatibles": compatibles,
            "colonnes_exclues": exclues
        }

    except HTTPException:
        raise
    except ErreurImportation as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Erreur pendant l'inspection des colonnes."
        ) from exc
    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()


@app.post("/detecter-anomalies")
async def detecter_anomalies_fichier(
    fichier: UploadFile = File(...),
    variables: str = Form(""),
    contamination: float = Form(0.05),
    n_estimators: int = Form(200),
    random_state: int = Form(42),
    taille_echantillon: int = Form(TAILLE_ECHANTILLON_ANALYSE),
    taille_bloc: int = Form(TAILLE_BLOC_CSV),
):
    """Détecte les anomalies et conserve la traçabilité de l'exécution."""

    chemin_temporaire = None
    execution_id = None

    def cloturer_execution_en_echec(message: str):
        """Clôture une exécution ouverte sans masquer l'erreur initiale."""
        if execution_id is None:
            return

        try:
            terminer_execution(
                execution_id=execution_id,
                statut="echouee",
                erreur=str(message)[:2000],
            )
        except Exception:
            pass

    try:
        # --------------------------------------------------
        # 1. VALIDATION ET RECEPTION DU FICHIER
        # --------------------------------------------------

        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        empreinte = hashlib.sha256()

        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:

            chemin_temporaire = Path(temp.name)
            taille = 0

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                empreinte.update(bloc)
                temp.write(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        # --------------------------------------------------
        # 2. IMPORTATION ET VALIDATION DES PARAMETRES
        # --------------------------------------------------

        try:
            selection = json.loads(variables) if variables.strip() else None
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=400,
                detail="Le champ variables doit être une liste JSON."
            ) from exc

        if selection is not None and (
            not isinstance(selection, list)
            or not all(isinstance(v, str) for v in selection)
        ):
            raise HTTPException(
                status_code=400,
                detail="Le champ variables doit être une liste de noms de colonnes."
            )

        mode_progressif = (
            extension == ".csv"
            and taille > 10 * 1024 * 1024
        )

        if mode_progressif:
            inspection = inspecter_fichier_progressif(
                chemin_temporaire,
                taille_bloc=taille_bloc,
                taille_echantillon=taille_echantillon,
            )
            donnees = inspection["echantillon"]
            nombre_observations_connu = inspection["rapport"]["nombre_total"]
        else:
            importe = importer_donnees(chemin_temporaire)
            donnees = importe["donnees_brutes"]
            nombre_observations_connu = len(donnees)

        # --------------------------------------------------
        # 3. CREATION DE L'EXECUTION CENTRALE
        # --------------------------------------------------

        execution_id = creer_execution(
            type_analyse="detection_non_supervisee",
            nom_fichier=Path(fichier.filename).name,
            format_fichier=extension.lstrip("."),
            parametres={
                "variables_demandees": selection,
                "contamination": contamination,
                "n_estimators": n_estimators,
                "random_state": random_state,
                "mode_progressif": mode_progressif,
                "taille_echantillon": taille_echantillon,
                "taille_bloc": taille_bloc,
            },
            nombre_observations=nombre_observations_connu,
            empreinte_source=empreinte.hexdigest(),
        )

        # --------------------------------------------------
        # 4. DETECTION DES ANOMALIES
        # --------------------------------------------------

        if mode_progressif:
            resultat_progressif = detecter_anomalies_progressif(
                chemin_temporaire,
                selection,
                contamination,
                n_estimators,
                random_state,
                taille_bloc,
                taille_echantillon,
            )
            metadata = resultat_progressif["metadata"]
            nombre_anomalies = resultat_progressif["nombre_anomalies"]
            nombre_observations_resultat = resultat_progressif["nombre_observations"]
            resultats = pd.read_csv(
                resultat_progressif["chemin_resultats"],
                nrows=500,
                low_memory=False,
            )
        else:
            resultat = detecter_anomalies(
                donnees,
                selection,
                contamination,
                n_estimators,
                random_state,
            )
            metadata = resultat["metadata"]
            resultats = resultat["resultats"]
            nombre_anomalies = resultat["nombre_anomalies"]
            nombre_observations_resultat = len(resultats)

        variables_selectionnees = metadata["variables"]
        nombre_normales = nombre_observations_resultat - nombre_anomalies

        taux_anomalies = (
            nombre_anomalies / nombre_observations_resultat
            if nombre_observations_resultat else 0.0
        )

        # --------------------------------------------------
        # 5. ENREGISTREMENT DES VARIABLES
        # --------------------------------------------------

        variables_a_enregistrer = []

        for ordre, nom in enumerate(donnees.columns):
            serie = donnees[nom]

            est_numerique = bool(
                pd.api.types.is_numeric_dtype(serie)
            )

            est_temporelle = bool(
                pd.api.types.is_datetime64_any_dtype(serie)
            )

            try:
                nombre_uniques = int(serie.nunique(dropna=True))
            except (TypeError, ValueError):
                nombre_uniques = 0

            statistiques_variable = {
                "nombre_observations": int(len(serie)),
                "nombre_manquants": int(serie.isna().sum()),
                "nombre_valeurs_uniques": nombre_uniques,
            }

            if est_numerique:
                valeurs = pd.to_numeric(
                    serie,
                    errors="coerce"
                ).replace([float("inf"), float("-inf")], float("nan"))

                statistiques_variable.update({
                    "moyenne": valeurs.mean(),
                    "mediane": valeurs.median(),
                    "ecart_type": valeurs.std(),
                    "minimum": valeurs.min(),
                    "maximum": valeurs.max(),
                })

            variables_a_enregistrer.append({
                "nom_variable": str(nom),
                "type_detecte": str(serie.dtype),
                "est_numerique": est_numerique,
                "est_temporelle": est_temporelle,
                "est_selectionnee": nom in variables_selectionnees,
                "ordre_colonne": ordre,
                "nombre_manquants": int(serie.isna().sum()),
                "nombre_valeurs_uniques": nombre_uniques,
                "statistiques": statistiques_variable,
            })

        enregistrer_variables_execution(
            execution_id=execution_id,
            variables=variables_a_enregistrer,
        )

        # --------------------------------------------------
        # 6. ENREGISTREMENT DES OBSERVATIONS
        # --------------------------------------------------

        observations = []

        nombre_a_conserver = min(len(resultats), 1000)

        for index in range(nombre_a_conserver):
            ligne_resultat = resultats.iloc[index]
            ligne_source = ligne_resultat.drop(
                labels=["detection", "score_anomalie"],
                errors="ignore",
            ).to_dict()

            observations.append({
                "numero_ligne": index + 1,
                "partition_donnees": "source",
                "donnees_source": ligne_source,
                "donnees_derivees": {
                    "detection": str(ligne_resultat["detection"]),
                    "score_anomalie": float(
                        ligne_resultat["score_anomalie"]
                    ),
                },
            })

        if observations:
            enregistrer_observations_execution(
                execution_id=execution_id,
                observations=observations,
            )

        # --------------------------------------------------
        # 7. ENREGISTREMENT DU MODELE
        # --------------------------------------------------

        enregistrer_modele_execution(
            execution_id=execution_id,
            version_modele=metadata["version"],
            algorithme=metadata["algorithme"],
            type_apprentissage="non_supervise",
            role_modele="detecteur_anomalies",
            metadonnees=metadata,
            metriques={
                "nombre_observations": nombre_observations_resultat,
                "nombre_anomalies": nombre_anomalies,
                "nombre_normales": nombre_normales,
                "taux_anomalies_observe": taux_anomalies,
            },
            parametres=metadata["parametres"],
        )

        # --------------------------------------------------
        # 8. SYNTHESE DE L'EXECUTION
        # --------------------------------------------------

        resume = (
            f"Détection non supervisée réalisée sur "
            f"{nombre_observations_resultat} observations avec Isolation Forest. "
            f"{nombre_anomalies} anomalies et {nombre_normales} "
            f"observations normales ont été identifiées."
        )

        interpretation = (
            f"Le modèle a identifié {nombre_anomalies} anomalies, "
            f"soit un taux observé de {taux_anomalies:.2%}. "
            "Les scores de décision sont des indicateurs d'atypicité : "
            "plus le score est faible, plus l'observation est atypique. "
            "Ils ne représentent pas des probabilités."
        )

        limites = (
            "La détection repose sur les variables numériques sélectionnées "
            "et sur une imputation des valeurs manquantes par la médiane. "
            "Les résultats dépendent notamment du paramètre contamination. "
            "Une anomalie statistique ne constitue pas automatiquement "
            "une anomalie physique ou opérationnelle."
        )

        avertissements = []

        if nombre_observations_resultat > 1000:
            avertissements.append(
                "La persistance détaillée est limitée aux 1000 premières "
                "observations. La détection a toutefois porté sur le "
                "jeu de données complet."
            )

        if donnees[variables_selectionnees].isna().any().any():
            avertissements.append(
                "Des valeurs manquantes ont été imputées par la médiane "
                "avant la détection."
            )

        if len(variables_selectionnees) < len(donnees.columns):
            avertissements.append(
                "Certaines variables du fichier n'ont pas été utilisées "
                "par le modèle."
            )

        enregistrer_synthese_execution(
            execution_id=execution_id,
            resume=resume,
            methode=(
                "Isolation Forest avec imputation médiane des valeurs "
                "manquantes. Paramètres : "
                f"contamination={contamination}, "
                f"n_estimators={n_estimators}, "
                f"random_state={metadata['parametres']['random_state']}."
            ),
            interpretation=interpretation,
            limites=limites,
            conclusion=(
                f"Détection terminée : {nombre_anomalies} anomalies "
                f"identifiées sur {nombre_observations_resultat} observations."
            ),
            recommandations=(
                "Examiner les observations atypiques dans leur contexte "
                "métier et vérifier les mesures des capteurs concernés "
                "avant toute décision opérationnelle."
            ),
            annexes=[
                {
                    "version_modele": metadata["version"],
                    "variables_selectionnees": variables_selectionnees,
                    "nombre_observations_persistantes": nombre_a_conserver,
                    "nombre_observations_total": nombre_observations_resultat,
                }
            ],
        )

        # --------------------------------------------------
        # 9. CLOTURE DE L'EXECUTION
        # --------------------------------------------------

        terminer_execution(
            execution_id=execution_id,
            statut="terminee",
            statistiques={
                "nombre_observations": nombre_observations_resultat,
                "nombre_variables": len(donnees.columns),
                "nombre_variables_selectionnees": len(variables_selectionnees),
                "nombre_anomalies": nombre_anomalies,
                "nombre_normales": nombre_normales,
                "taux_anomalies_observe": taux_anomalies,
            },
            qualite={
                "nombre_valeurs_manquantes": int(
                    donnees.isna().sum().sum()
                ),
                "nombre_variables_selectionnees": len(
                    variables_selectionnees
                ),
            },
            avertissements=avertissements,
        )

        # --------------------------------------------------
        # 10. REPONSE API : CONTRAT EXISTANT CONSERVE
        # --------------------------------------------------

        apercu = resultats.head(500)

        return {
            "statut": "detection_reussie",
            "execution_id": execution_id,
            "metadata": metadata,
            "nombre_anomalies": nombre_anomalies,
            "apercu": json.loads(
                apercu.to_json(
                    orient="records",
                    date_format="iso"
                )
            ),
        }

    except HTTPException as exc:
        cloturer_execution_en_echec(str(exc.detail))
        raise

    except (ErreurImportation, ErreurDetection) as exc:
        cloturer_execution_en_echec(str(exc))
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:
        cloturer_execution_en_echec("Erreur interne pendant la détection.")
        raise HTTPException(
            status_code=500,
            detail="Erreur interne pendant la détection."
        ) from exc

    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()

@app.get("/modeles-non-supervises")
def consulter_modeles_non_supervises():
    modeles = lister_modeles_non_supervises()
    return {"nombre_modeles": len(modeles), "modeles": modeles}


@app.post("/predire-modele-non-supervise/{version}")
async def predire_modele_non_supervise_version(
    version: str,
    fichier: UploadFile = File(...),
):
    """Applique une version Isolation Forest existante sans réentraînement."""
    chemin_temporaire = None
    try:
        if not fichier.filename:
            raise HTTPException(status_code=400, detail="Aucun nom de fichier fourni.")

        extension = Path(fichier.filename).suffix.lower()
        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(status_code=400, detail="Format non pris en charge.")

        with tempfile.NamedTemporaryFile(mode="wb", suffix=extension, delete=False) as temp:
            chemin_temporaire = Path(temp.name)
            taille = 0
            while True:
                bloc = await fichier.read(TAILLE_BLOC)
                if not bloc:
                    break
                taille += len(bloc)
                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(status_code=413, detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo.")
                temp.write(bloc)

        if taille == 0:
            raise HTTPException(status_code=400, detail="Le fichier transmis est vide.")

        importe = importer_donnees(chemin_temporaire)
        resultat = predire_avec_modele_non_supervise(
            importe["donnees_brutes"],
            version,
        )
        apercu = resultat["resultats"].head(500)
        return {
            "statut": "prediction_non_supervisee_reussie",
            "version": version,
            "nombre_observations": resultat["nombre_observations"],
            "nombre_anomalies": resultat["nombre_anomalies"],
            "metadata": resultat["metadata"],
            "apercu": json.loads(apercu.to_json(orient="records", date_format="iso")),
        }
    except HTTPException:
        raise
    except (ErreurImportation, ErreurDetection) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Erreur pendant l'application du modèle non supervisé.",
        )
    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)
        await fichier.close()



@app.post("/predire-modele/{version}")
async def predire_modele_version(version: str, fichier: UploadFile = File(...)):
    """Prédit avec une version supervisée et conserve la traçabilité complète."""
    chemin_temporaire = None
    execution_id = None

    def cloturer_execution_en_echec(message: str):
        """Clôture une exécution centrale encore ouverte après une erreur."""
        if execution_id is not None:
            try:
                terminer_execution(
                    execution_id=execution_id,
                    statut="echouee",
                    erreur=message,
                )
            except Exception:
                pass

    try:
        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Aucun nom de fichier fourni."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx", ".json", ".jsonl", ".ndjson"}:
            raise HTTPException(
                status_code=400,
                detail="Format non pris en charge."
            )

        # Réception du fichier et calcul de son empreinte SHA-256.
        empreinte = hashlib.sha256()
        taille = 0

        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False
        ) as temp:
            chemin_temporaire = Path(temp.name)

            while True:
                bloc = await fichier.read(TAILLE_BLOC)

                if not bloc:
                    break

                taille += len(bloc)

                if taille > TAILLE_MAX_FICHIER:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux. Limite configurée : {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                temp.write(bloc)
                empreinte.update(bloc)

        if taille == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier transmis est vide."
            )

        importe = importer_donnees(chemin_temporaire)
        donnees = importe["donnees_brutes"]

        # Récupération des métadonnées exactes du modèle.
        metadata = next(
            (
                modele for modele in lister_modeles()
                if modele.get("version") == version
            ),
            None
        )

        if metadata is None:
            raise ErreurEntrainement(
                "Version supervisée introuvable dans le registre."
            )

        variables_modele = metadata.get("variables", [])

        # Création de l'exécution centrale.
        execution_id = creer_execution(
            type_analyse="prediction_versionnee",
            nom_fichier=Path(fichier.filename).name,
            format_fichier=extension.lstrip("."),
            parametres={
                "version_modele": version,
                "algorithme": metadata.get("algorithme"),
                "nom_algorithme": metadata.get("nom_algorithme"),
                "variables_utilisees": variables_modele,
                "cible_originale": metadata.get("cible"),
            },
            nombre_observations=len(donnees),
            empreinte_source=empreinte.hexdigest(),
        )

        # Exécution de la prédiction avec le pipeline sauvegardé.
        resultat = predire_avec_version(donnees, version)
        resultats = resultat["resultats"]

        # Identification des colonnes réellement produites par le modèle.
        colonnes_derivees = [
            colonne for colonne in resultats.columns
            if colonne == "prediction"
            or colonne == "probabilite_maximale"
            or colonne.startswith("probabilite_classe_")
        ]

        probabilites_disponibles = (
            "probabilite_maximale" in colonnes_derivees
        )

        # Enregistrement des variables du fichier source.
        variables_a_enregistrer = []

        for ordre, colonne in enumerate(donnees.columns):
            serie = donnees[colonne]

            est_booleenne = pd.api.types.is_bool_dtype(serie)
            est_numerique = (
                pd.api.types.is_numeric_dtype(serie)
                and not est_booleenne
            )
            est_temporelle = pd.api.types.is_datetime64_any_dtype(serie)

            statistiques_variable = {
                "type_pandas": str(serie.dtype),
                "nombre_manquants": int(serie.isna().sum()),
                "nombre_valeurs_uniques": int(
                    serie.nunique(dropna=True)
                ),
            }

            if est_numerique:
                numerique = pd.to_numeric(
                    serie, errors="coerce"
                ).replace([float("inf"), float("-inf")], float("nan"))

                statistiques_variable.update({
                    "moyenne": numerique.mean(),
                    "mediane": numerique.median(),
                    "ecart_type": numerique.std(),
                    "minimum": numerique.min(),
                    "maximum": numerique.max(),
                })

            variables_a_enregistrer.append({
                "nom_variable": str(colonne),
                "type_detecte": str(serie.dtype),
                "est_numerique": bool(est_numerique),
                "est_temporelle": bool(est_temporelle),
                "est_selectionnee": colonne in variables_modele,
                "ordre_colonne": ordre,
                "nombre_manquants": int(serie.isna().sum()),
                "nombre_valeurs_uniques": int(
                    serie.nunique(dropna=True)
                ),
                "statistiques": statistiques_variable,
            })

        enregistrer_variables_execution(
            execution_id=execution_id,
            variables=variables_a_enregistrer,
        )

        # Conservation des observations et de leurs résultats.
        limite_persistance = 1000
        nombre_persistes = min(len(resultats), limite_persistance)

        observations_a_enregistrer = []

        for index in range(nombre_persistes):
            donnees_source = donnees.iloc[index].to_dict()

            donnees_derivees = {
                colonne: resultats.iloc[index][colonne]
                for colonne in colonnes_derivees
            }

            observations_a_enregistrer.append({
                "numero_ligne": index + 1,
                "partition_donnees": "prediction",
                "donnees_source": donnees_source,
                "donnees_derivees": donnees_derivees,
            })

        enregistrer_observations_execution(
            execution_id=execution_id,
            observations=observations_a_enregistrer,
        )

        # Statistiques des classes prédites.
        repartition = (
            resultats["prediction"]
            .astype(str)
            .value_counts(dropna=False)
            .to_dict()
        )

        statistiques_prediction = {
            "nombre_observations_total": int(len(resultats)),
            "nombre_observations_persistantes": nombre_persistes,
            "nombre_observations_non_persistees": (
                int(len(resultats) - nombre_persistes)
            ),
            "repartition_predictions": repartition,
            "probabilites_disponibles": probabilites_disponibles,
            "nombre_variables_utilisees": len(variables_modele),
        }

        # Enregistrement du modèle utilisé.
        enregistrer_modele_execution(
            execution_id=execution_id,
            version_modele=version,
            algorithme=metadata.get("algorithme", "inconnu"),
            type_apprentissage="supervise",
            role_modele="classifieur_prediction",
            metadonnees=metadata,
            metriques=metadata.get("metriques", {}),
            parametres=metadata.get("parametres", {}),
        )

        # Synthèse technique de l'exécution.
        resume = (
            f"Prédiction supervisée réalisée sur "
            f"{len(resultats)} observations avec "
            f"{metadata.get('nom_algorithme', metadata.get('algorithme'))}. "
            f"Version utilisée : {version}. "
            f"Répartition des classes prédites : {repartition}."
        )

        methode = (
            "Application du pipeline de classification sauvegardé, "
            "incluant son prétraitement intégré. "
            f"Variables explicatives : {', '.join(variables_modele)}. "
            f"Classes connues du modèle : {metadata.get('classes', [])}."
        )

        interpretation = (
            "Les classes produites correspondent aux prédictions du modèle. "
            "Les probabilités par classe et la probabilité maximale sont "
            "conservées uniquement lorsque le pipeline fournit "
            "effectivement predict_proba."
        )

        limites = (
            "Les résultats dépendent de la qualité des données transmises "
            "et de la représentativité du jeu d'entraînement. "
            "Une prédiction constitue une estimation du modèle et ne "
            "remplace pas une validation métier ou physique."
        )

        avertissements = []

        if not probabilites_disponibles:
            avertissements.append(
                "Le pipeline ne fournit pas predict_proba : "
                "aucune probabilité n'a été enregistrée."
            )

        if len(resultats) > limite_persistance:
            avertissements.append(
                f"Seules les {limite_persistance} premières observations "
                "ont été conservées dans le référentiel central."
            )

        enregistrer_synthese_execution(
            execution_id=execution_id,
            resume=resume,
            methode=methode,
            interpretation=interpretation,
            limites=limites,
            conclusion=(
                f"Prédiction terminée sur {len(resultats)} observations "
                f"avec le modèle {version}."
            ),
            recommandations=(
                "Examiner les prédictions dans leur contexte métier. "
                "Vérifier les observations sensibles avant toute "
                "décision opérationnelle."
            ),
            annexes=[{
                "version_modele": version,
                "algorithme": metadata.get("algorithme"),
                "variables_utilisees": variables_modele,
                "classes": metadata.get("classes", []),
                "repartition_predictions": repartition,
                "probabilites_disponibles": probabilites_disponibles,
                "nombre_observations_total": int(len(resultats)),
                "nombre_observations_persistantes": nombre_persistes,
            }],
        )

        # Clôture de l'exécution.
        terminer_execution(
            execution_id=execution_id,
            statut="terminee",
            statistiques=statistiques_prediction,
            qualite={
                "nombre_observations": int(len(donnees)),
                "nombre_valeurs_manquantes": int(
                    donnees.isna().sum().sum()
                ),
                "nombre_variables": int(len(donnees.columns)),
            },
            avertissements=avertissements,
        )

        # Réponse API historique préservée.
        return {
            "statut": "prediction_reussie",
            "version": resultat["version"],
            "algorithme": resultat["algorithme"],
            "nombre_observations": resultat["nombre_observations"],
            "resultats": json.loads(
                resultats.head(500).to_json(
                    orient="records",
                    date_format="iso"
                )
            ),
            "execution_id": execution_id,
        }

    except HTTPException as exc:
        cloturer_execution_en_echec(str(exc.detail))
        raise

    except (ErreurImportation, ErreurEntrainement) as exc:
        cloturer_execution_en_echec(str(exc))
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:
        cloturer_execution_en_echec(str(exc))
        raise HTTPException(
            status_code=500,
            detail=f"Erreur pendant la prédiction : {exc}"
        ) from exc

    finally:
        if chemin_temporaire is not None:
            chemin_temporaire.unlink(missing_ok=True)

        await fichier.close()


@app.post("/analyser-lot")
def analyser_lot(fichier: UploadFile = File(...)):

    chemin_temporaire = None

    try:
        # --------------------------------------------------
        # 1. VERIFICATION DU FICHIER
        # --------------------------------------------------

        if not fichier.filename:
            raise HTTPException(
                status_code=400,
                detail="Nom de fichier manquant."
            )

        extension = Path(fichier.filename).suffix.lower()

        if extension not in {".csv", ".xlsx"}:
            raise HTTPException(
                status_code=400,
                detail="Format non autorisé. Utilisez CSV ou Excel."
            )

        # --------------------------------------------------
        # 2. RECEPTION ET CONTROLE DE LA TAILLE
        # --------------------------------------------------

        taille_max = 10 * 1024 * 1024
        taille_fichier = 0

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension
        ) as temporaire:

            chemin_temporaire = temporaire.name

            while True:
                bloc = fichier.file.read(1024 * 1024)

                if not bloc:
                    break

                taille_fichier += len(bloc)

                if taille_fichier > taille_max:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Le fichier dépasse la limite configurée de {TAILLE_MAX_FICHIER_MO} Mo."
                    )

                temporaire.write(bloc)

        if taille_fichier == 0:
            raise HTTPException(
                status_code=400,
                detail="Le fichier est vide."
            )

        # --------------------------------------------------
        # 3. VERIFICATION DU FICHIER EXCEL
        # --------------------------------------------------

        if extension == ".xlsx":
            if not zipfile.is_zipfile(chemin_temporaire):
                raise HTTPException(
                    status_code=400,
                    detail="Le fichier Excel est invalide."
                )

        # --------------------------------------------------
        # 4. IMPORTATION ET CONTROLE DES DONNEES
        # --------------------------------------------------

        try:
            resultat = importer_donnees(chemin_temporaire)

        except ErreurImportation as erreur:
            raise HTTPException(
                status_code=422,
                detail=str(erreur)
            )

        donnees_valides = resultat["donnees_valides"]
        rapport = resultat["rapport"]

        # Le modèle historique a été entraîné sur quatre variables précises.
        # L'importation accepte les schémas libres, mais la prédiction ne doit
        # pas transmettre arbitrairement ces colonnes au modèle existant.
        if not rapport["schema_historique_capteurs"]:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Ce jeu de données a été importé, mais le modèle actuel "
                    "requiert les variables temperature, pression, vibration et humidite. "
                    "La sélection dynamique des variables sera disponible avec "
                    "le moteur d'entraînement configurable."
                )
            )

        if donnees_valides.empty:
            raise HTTPException(
                status_code=422,
                detail="Aucune observation valide à analyser."
            )

        # --------------------------------------------------
        # 5. VERIFICATION DU MODELE
        # --------------------------------------------------

        if not hasattr(modele, "classes_"):
            raise HTTPException(
                status_code=500,
                detail="Le modèle ne possède pas d'attribut classes_."
            )

        classes_modele = list(modele.classes_)

        if 0 not in classes_modele or 1 not in classes_modele:
            raise HTTPException(
                status_code=500,
                detail="Les classes 0 et 1 doivent être présentes."
            )

        indice_anomalie = classes_modele.index(1)

        # --------------------------------------------------
        # 6. PREDICTION AUTOMATIQUE
        # --------------------------------------------------

        try:
            predictions = modele.predict(donnees_valides)

            probabilites = modele.predict_proba(donnees_valides)

        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Erreur lors de l'analyse des observations."
            )

        if len(predictions) != len(donnees_valides):
            raise HTTPException(
                status_code=500,
                detail="Nombre de prédictions incohérent."
            )

        if len(probabilites) != len(donnees_valides):
            raise HTTPException(
                status_code=500,
                detail="Nombre de probabilités incohérent."
            )

        # --------------------------------------------------
        # 7. CONSTRUCTION DES RESULTATS
        # --------------------------------------------------

        resultats_a_enregistrer = []

        for position, (index, ligne) in enumerate(
            donnees_valides.iterrows()
        ):

            prediction = int(predictions[position])

            probabilites_ligne = probabilites[position]

            if len(probabilites_ligne) != len(classes_modele):
                raise HTTPException(
                    status_code=500,
                    detail="Incohérence entre classes et probabilités."
                )

            probabilites_ligne = [
                float(p) for p in probabilites_ligne
            ]

            if not all(
                math.isfinite(p) and 0.0 <= p <= 1.0
                for p in probabilites_ligne
            ):
                raise HTTPException(
                    status_code=500,
                    detail="Probabilité invalide retournée par le modèle."
                )

            if prediction not in (0, 1):
                raise HTTPException(
                    status_code=500,
                    detail="Le modèle a retourné une classe inconnue."
                )

            probabilite_anomalie = probabilites_ligne[indice_anomalie]

            diagnostic = (
                "Anomalie détectée"
                if prediction == 1
                else "Fonctionnement normal"
            )

            resultats_a_enregistrer.append({
                "numero_ligne": int(index) + 2,
                "temperature": float(ligne["temperature"]),
                "pression": float(ligne["pression"]),
                "vibration": float(ligne["vibration"]),
                "humidite": float(ligne["humidite"]),
                "prediction": prediction,
                "diagnostic": diagnostic,
                "probabilite_anomalie": probabilite_anomalie
            })

        # --------------------------------------------------
        # 8. CALCUL DES STATISTIQUES
        # --------------------------------------------------

        nombre_valides = len(resultats_a_enregistrer)

        nombre_normales = sum(
            r["prediction"] == 0
            for r in resultats_a_enregistrer
        )

        nombre_anomalies = sum(
            r["prediction"] == 1
            for r in resultats_a_enregistrer
        )

        taux_anomalies = round(
            nombre_anomalies / nombre_valides * 100,
            2
        )

        # --------------------------------------------------
        # 9. ENREGISTREMENT TRANSACTIONNEL DANS SQLITE
        # --------------------------------------------------

        try:
            id_lot = enregistrer_analyse_lot_complete(
                nom_fichier=fichier.filename,
                format_fichier=extension,
                nombre_total=rapport["nombre_total"],
                nombre_valides=rapport["nombre_valides"],
                nombre_rejetees=rapport["nombre_rejetees"],
                nombre_normales=nombre_normales,
                nombre_anomalies=nombre_anomalies,
                taux_anomalies=taux_anomalies,
                resultats=resultats_a_enregistrer,
                qualite=rapport
            )

        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Impossible d'enregistrer le lot dans SQLite."
            )

        # --------------------------------------------------
        # 10. REPONSE DE L'API
        # --------------------------------------------------

        return {
            "id_lot": id_lot,
            "nom_fichier": fichier.filename,
            "statut": "termine",
            "statistiques": {
                "nombre_total": rapport["nombre_total"],
                "nombre_valides": nombre_valides,
                "nombre_rejetees": rapport["nombre_rejetees"],
                "nombre_normales": nombre_normales,
                "nombre_anomalies": nombre_anomalies,
                "taux_anomalies": taux_anomalies
            },
            "qualite_donnees": rapport
        }

    finally:
        # --------------------------------------------------
        # 11. NETTOYAGE DES RESSOURCES TEMPORAIRES
        # --------------------------------------------------

        if chemin_temporaire and Path(chemin_temporaire).exists():
            try:
                Path(chemin_temporaire).unlink()
            except OSError:
                pass

        fichier.file.close()



# --------------------------------------------------
# CONSULTATION DE L'HISTORIQUE DES ANALYSES PAR LOT
# --------------------------------------------------

@app.get("/lots")
def consulter_lots(limite: int = Query(default=100, ge=1, le=1000)):

    try:
        lots = lister_lots(limite=limite)

        return {
            "nombre_lots": len(lots),
            "lots": lots
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Impossible de récupérer l'historique des lots."
        )


# --------------------------------------------------
# CONSULTATION DES RESULTATS D'UN LOT
# --------------------------------------------------

@app.get("/lots/{id_lot}")
def consulter_lot(id_lot: int):

    if id_lot < 1:
        raise HTTPException(
            status_code=400,
            detail="Identifiant de lot invalide."
        )

    try:
        lot = obtenir_lot(id_lot)

        if lot is None:
            raise HTTPException(
                status_code=404,
                detail="Aucune analyse trouvée pour cet identifiant."
            )

        return lot

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Impossible de récupérer les détails de cette analyse."
        )

@app.get("/lots/{id_lot}/rapport-pdf")
def telecharger_rapport_pdf(id_lot: int):

    if id_lot < 1:
        raise HTTPException(
            status_code=400,
            detail="Identifiant de lot invalide."
        )

    try:
        donnees_lot = obtenir_lot(id_lot)

        if donnees_lot is None:
            raise HTTPException(
                status_code=404,
                detail="Lot introuvable."
            )

        pdf_buffer = generer_rapport_pdf(donnees_lot)

        nom_fichier = f"SensorIQ_rapport_lot_{id_lot}.pdf"

        headers = {
            "Content-Disposition": (
                f'attachment; filename="{nom_fichier}"'
            )
        }

        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers=headers
        )

    except HTTPException:
        raise

    except ValueError as erreur:
        raise HTTPException(
            status_code=422,
            detail=str(erreur)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Impossible de générer le rapport PDF."
        )


@app.post("/predire")
def predire(mesures: MesuresCapteurs):
    if not charger_modele_principal():
        raise HTTPException(
            status_code=503,
            detail="Le modèle principal est indisponible."
        )

    # --------------------------------------------------
    # 1. PREPARATION DES MESURES
    # --------------------------------------------------

    donnees = pd.DataFrame([{
        "temperature": mesures.temperature,
        "pression": mesures.pression,
        "vibration": mesures.vibration,
        "humidite": mesures.humidite
    }])

    # --------------------------------------------------
    # 2. VERIFICATION DES CLASSES DU MODELE
    # --------------------------------------------------

    if not hasattr(modele, "classes_"):
        raise HTTPException(
            status_code=500,
            detail="Le modèle ne possède pas d'attribut classes_."
        )

    classes_modele = list(modele.classes_)

    if 0 not in classes_modele or 1 not in classes_modele:
        raise HTTPException(
            status_code=500,
            detail=(
                "Configuration invalide du modèle : "
                "les classes 0 et 1 doivent être présentes."
            )
        )

    # --------------------------------------------------
    # 3. PREDICTION
    # --------------------------------------------------

    try:
        prediction = int(modele.predict(donnees)[0])

        probabilites = modele.predict_proba(donnees)[0]

    except Exception as erreur:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la prédiction : {str(erreur)}"
        )

    # Vérification de la cohérence des probabilités
    if len(probabilites) != len(classes_modele):
        raise HTTPException(
            status_code=500,
            detail=(
                "Incohérence entre les classes "
                "et les probabilités du modèle."
            )
        )

    # Vérification de la classe prédite
    if prediction not in (0, 1):
        raise HTTPException(
            status_code=500,
            detail="Le modèle a retourné une classe inconnue."
        )

    # Vérification des valeurs probabilistes
    probabilites = [
        float(probabilite) for probabilite in probabilites
    ]

    if not all(
        0.0 <= probabilite <= 1.0
        for probabilite in probabilites
    ):
        raise HTTPException(
            status_code=500,
            detail="Le modèle a retourné une probabilité invalide."
        )

    # --------------------------------------------------
    # 4. EXTRACTION DE LA PROBABILITE D'ANOMALIE
    # --------------------------------------------------

    indice_anomalie = classes_modele.index(1)

    probabilite_anomalie = probabilites[indice_anomalie]

    # --------------------------------------------------
    # 5. CONSTRUCTION DU DIAGNOSTIC
    # --------------------------------------------------

    diagnostic = (
        "Anomalie détectée"
        if prediction == 1
        else "Fonctionnement normal"
    )

    # --------------------------------------------------
    # 6. ENREGISTREMENT DANS SQLITE
    # --------------------------------------------------

    mesures_dict = donnees.to_dict(orient="records")[0]

    try:
        id_analyse = enregistrer_analyse(
            mesures=mesures_dict,
            prediction=prediction,
            diagnostic=diagnostic,
            probabilite_anomalie=probabilite_anomalie
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Impossible d'enregistrer l'analyse dans SQLite."
        )

    # --------------------------------------------------
    # 7. REPONSE DE L'API
    # --------------------------------------------------

    return {
        "id_analyse": id_analyse,
        "prediction": prediction,
        "diagnostic": diagnostic,
        "probabilite_anomalie": round(
            probabilite_anomalie, 4
        ),
        "mesures_analysees": mesures_dict
    }
# --------------------------------------------------
# 8. CONSULTATION DE L'HISTORIQUE
# --------------------------------------------------

@app.get("/historique")
def consulter_historique(limite: int = Query(default=100, ge=1, le=1000)):

    analyses = lister_analyses(limite)

    return {
        "nombre_analyses": len(analyses),
        "analyses": analyses
    }


# --------------------------------------------------
# 9. CONSULTATION D'UNE ANALYSE
# --------------------------------------------------

@app.get("/historique/{id_analyse}")
def consulter_analyse(id_analyse: int):

    analyse = obtenir_analyse(id_analyse)

    if analyse is None:
        raise HTTPException(
            status_code=404,
            detail="Analyse introuvable."
        )

    return analyse

# --------------------------------------------------
# 10. REFERENTIEL CENTRAL DES EXECUTIONS
# --------------------------------------------------

@app.get("/executions")
def consulter_executions(
    limite: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    try:
        return lister_executions(limite=limite, offset=offset)
    except ValueError as erreur:
        raise HTTPException(status_code=422, detail=str(erreur))


# --------------------------------------------------
# 11. GENERATION ET TELECHARGEMENT DU RAPPORT PDF
# --------------------------------------------------

@app.get("/executions/{execution_id}/rapport-pdf")
def telecharger_rapport_execution(execution_id: int):

    if execution_id < 1:
        raise HTTPException(
            status_code=422,
            detail="Identifiant d'execution invalide.",
        )

    execution = obtenir_execution(execution_id)

    if execution is None:
        raise HTTPException(
            status_code=404,
            detail="Execution introuvable.",
        )

    if execution.get("statut") != "terminee":
        raise HTTPException(
            status_code=409,
            detail="Le rapport PDF exige une execution terminee.",
        )

    dossier_racine = (
        Path(__file__).resolve().parent.parent / "reports" / "executions"
    ).resolve()
    dossier_racine.mkdir(parents=True, exist_ok=True)

    # Reutiliser le dernier rapport valide deja enregistre.
    for rapport in execution.get("rapports", []):
        if rapport.get("statut") != "genere":
            continue

        chemin_enregistre = rapport.get("chemin_pdf")
        if not chemin_enregistre:
            continue

        try:
            chemin_existant = Path(chemin_enregistre).resolve()

            if (
                chemin_existant.is_relative_to(dossier_racine)
                and chemin_existant.is_file()
                and chemin_existant.stat().st_size > 0
            ):
                return FileResponse(
                    path=str(chemin_existant),
                    media_type="application/pdf",
                    filename=chemin_existant.name,
                )
        except (OSError, ValueError):
            continue

    # Aucun rapport reutilisable : generation d'un nouveau PDF.
    try:
        resultat = generer_rapport_execution(
            execution=execution,
            dossier_sortie=dossier_racine,
        )

        chemin_pdf = Path(resultat["chemin_pdf"]).resolve()

        if (
            not chemin_pdf.is_relative_to(dossier_racine)
            or not chemin_pdf.is_file()
            or chemin_pdf.stat().st_size == 0
        ):
            raise RuntimeError("Le fichier PDF genere est invalide.")

        empreinte = hashlib.sha256()
        with chemin_pdf.open("rb") as fichier_pdf:
            for bloc in iter(lambda: fichier_pdf.read(1024 * 1024), b""):
                empreinte.update(bloc)

        enregistrer_rapport_execution(
            execution_id=execution_id,
            nom_fichier=chemin_pdf.name,
            version_generateur=resultat["version_generateur"],
            chemin_pdf=str(chemin_pdf),
            empreinte_pdf=empreinte.hexdigest(),
            statut="genere",
        )

        return FileResponse(
            path=str(chemin_pdf),
            media_type="application/pdf",
            filename=chemin_pdf.name,
        )

    except HTTPException:
        raise
    except Exception as erreur:
        raise HTTPException(
            status_code=500,
            detail=f"Impossible de generer le rapport PDF : {erreur}",
        )
