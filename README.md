# SensorIQ

SensorIQ est une application académique de détection d'anomalies sur des
mesures de capteurs. Elle combine une interface web, une API FastAPI, SQLite,
des modèles supervisés et une détection non supervisée par Isolation Forest.

## Installation

Créer un environnement virtuel avec Python 3.11 ou une version compatible,
installer les dépendances puis lancer l'API :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn api.app:app --reload --host 127.0.0.1 --port 8000
```

L'interface peut être servie depuis `frontend/` avec une serveur HTTP local.
La documentation Swagger est disponible sur `/docs`.

## Configuration

L'API nécessite un secret JWT dans un fichier `.env` à la racine :

```text
SENSORIQ_JWT_SECRET=<secret aleatoire d'au moins 64 caracteres>
```

Ne pas ajouter de secret ou de compte administrateur au dépôt. L'application
utilise `data/sensoriq.db` pour les utilisateurs, l'historique et les
exécutions. Les modèles générés sont placés sous `models/`.

## Parcours principaux

1. Importer un CSV, Excel ou JSON et contrôler sa qualité.
2. Préparer et explorer les données.
3. Entraîner un modèle ou choisir une version enregistrée.
4. Exécuter une prédiction ou une détection Isolation Forest.
5. Consulter les exécutions, les résultats et les rapports PDF.

Isolation Forest attend des variables numériques ou booléennes. Les valeurs
manquantes sont imputées par la médiane, les valeurs infinies sont remplacées
par des valeurs manquantes, puis imputées. Les colonnes constantes ou entièrement
vides sont refusées. Les colonnes catégorielles et temporelles ne sont pas
converties arbitrairement. Le modèle enregistré conserve le pipeline ajusté,
les noms et l'ordre des variables utilisées.

Le score de décision Isolation Forest mesure l'atypicité : une valeur plus faible
indique une observation plus atypique. Ce score n'est pas une probabilité.
`contamination` est une proportion estimée utilisée par le modèle ; elle ne
garantit pas le taux réel d'anomalies observées.

## Tests

```powershell
python -m pytest -q
```

Les tests doivent utiliser des fichiers temporaires et ne doivent pas modifier
le jeu de données ou les modèles réels.

## Grands fichiers CSV

Trois paramètres environnementaux peuvent adapter l'usage aux ressources
disponibles :

```text
SENSORIQ_MAX_UPLOAD_MB=1024
SENSORIQ_CSV_CHUNK_SIZE=50000
SENSORIQ_TRAIN_SAMPLE_SIZE=100000
```

Pour les CSV supérieurs à 10 Mo, l'importation inspecte les lignes par blocs.
Les compteurs complets portent sur tout le fichier ; les types sont inférés
sur un échantillon borné. Isolation Forest utilise un échantillon reservoir
uniforme reproductible, puis applique le modèle à tous les blocs et écrit les
résultats complets dans un CSV d'export. Les observations détaillées ne sont
pas retournées entièrement par HTTP ni copiées intégralement dans SQLite.

Le chemin progressif conserve `random_state`, le nombre d'observations
d'entraînement, le nombre total analysé, la taille des blocs, la durée
d'entraînement/analyse et les paramètres du modèle dans le registre.

### MetroPT-3

Après téléchargement légal du fichier CSV depuis UCI, importer le fichier via
`POST /importer` ou l'écran d'importation. Sélectionner uniquement les mesures
analogiques pertinentes. Exclure les index, horodatages bruts, identifiants,
colonnes constantes, cibles et colonnes catégorielles. Ne pas utiliser les
périodes de défaillance UCI pour l'entraînement.

Dans l'interface, choisir plusieurs variables dans `Détection non supervisée`,
configurer la contamination, le nombre d'arbres, la graine aléatoire et la
taille d'échantillon, puis lancer l'analyse. Les résultats peuvent être
exportés depuis le fichier généré par l'analyse.

## Limites

- Les données synthétiques ou locales ne garantissent pas les performances sur
  un système industriel réel.
- Les observations détaillées peuvent être limitées dans les exécutions ;
  les fichiers source ne sont pas dupliqués intégralement dans SQLite.
- Le stockage SQLite versionne les métadonnées, statistiques et résultats
  individuels nécessaires, tandis que les modèles complets restent dans
  `models/`.
- Les exécutions interrompues doivent être vérifiées et clôturées comme
  échouées ; le système actuel conserve leur état `en_cours`.
- L'authentification JWT à secret local convient à un usage local ou académique.
  CORS n'est pas un mécanisme d'authentification.