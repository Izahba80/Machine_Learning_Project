from datetime import datetime, timedelta, timezone
from pathlib import Path
import os

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database.utilisateurs import obtenir_utilisateur_par_id


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_JWT = os.getenv("SENSORIQ_JWT_SECRET")

if not SECRET_JWT or len(SECRET_JWT) < 64:
    raise RuntimeError(
        "SENSORIQ_JWT_SECRET absent ou insuffisant dans le fichier .env."
    )

ALGORITHME_JWT = "HS256"
DUREE_JETON_MINUTES = 30

schema_bearer = HTTPBearer(auto_error=False)


# =========================================================
# GENERATION DU JETON JWT
# =========================================================

def creer_jeton_acces(utilisateur):

    maintenant = datetime.now(timezone.utc)

    payload = {
        "sub": str(utilisateur["id"]),
        "role": utilisateur["role"],
        "iat": maintenant,
        "exp": maintenant + timedelta(minutes=DUREE_JETON_MINUTES),
    }

    return jwt.encode(
        payload,
        SECRET_JWT,
        algorithm=ALGORITHME_JWT
    )


# =========================================================
# VERIFICATION DU JETON ET DU COMPTE UTILISATEUR
# =========================================================

def obtenir_utilisateur_connecte(
    credentials: HTTPAuthorizationCredentials = Depends(schema_bearer)
):

    erreur_authentification = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentification requise ou session invalide.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise erreur_authentification

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_JWT,
            algorithms=[ALGORITHME_JWT],
            options={"require": ["exp", "sub", "iat", "role"]}
        )

        utilisateur_id = int(payload["sub"])

        if utilisateur_id <= 0:
            raise erreur_authentification

    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise erreur_authentification

    utilisateur = obtenir_utilisateur_par_id(utilisateur_id)

    if utilisateur is None or not utilisateur["actif"]:
        raise erreur_authentification

    if utilisateur["role"] != payload["role"]:
        raise erreur_authentification

    return {
        "id": utilisateur["id"],
        "identifiant": utilisateur["identifiant"],
        "role": utilisateur["role"],
    }
