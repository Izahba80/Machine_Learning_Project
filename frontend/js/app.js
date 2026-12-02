
/* =========================================================
   SENSORIQ — JAVASCRIPT APPLICATION
   Version : 1.0.0

   Fonctionnalités :
   - Communication avec FastAPI
   - Vérification de disponibilité
   - Prédiction par Random Forest
   - Affichage des diagnostics
   - Visualisation des mesures
   - Gestion du menu responsive
========================================================= */


/* =========================================================
   1. CONFIGURATION GENERALE
========================================================= */

const API_URL = "http://127.0.0.1:8000";

let analysisCount = 0;


/* =========================================================
   2. RECUPERATION DES ELEMENTS HTML
========================================================= */

const sensorForm = document.getElementById("sensor-form");

const analyzeButton = document.getElementById("analyze-button");

const resetButton = document.getElementById("reset-button");

const diagnosticContent = document.getElementById(
    "diagnostic-content"
);

const measurementsDisplay = document.getElementById(
    "measurements-display"
);

const analysisCountElement = document.getElementById(
    "analysis-count"
);

const apiStatus = document.getElementById("api-status");

const apiStatusDot = document.getElementById("api-status-dot");

const apiStatusText = document.getElementById("api-status-text");

const serviceState = document.getElementById("service-state");

const sidebar = document.getElementById("sidebar");

const menuToggle = document.getElementById("menu-toggle");

/*=====================
/* =========================================================
   ELEMENTS DE L'HISTORIQUE
========================================================= */

const historyTableBody = document.getElementById(
    "history-table-body"
);

const historyTotal = document.getElementById(
    "history-total"
);

const historyNormal = document.getElementById(
    "history-normal"
);

const historyAnomalies = document.getElementById(
    "history-anomalies"
);

const historySearch = document.getElementById(
    "history-search"
);

const historyFilter = document.getElementById(
    "history-filter"
);

const historyRefresh = document.getElementById(
    "history-refresh"
);

const historyDetail = document.getElementById(
    "history-detail"
);

const historyDetailContent = document.getElementById(
    "history-detail-content"
);

const historyDetailClose = document.getElementById(
    "history-detail-close"
);

let historyData = [];

/* =========================================================
   3. FONCTION DE GESTION DES ICONES
========================================================= */

function refreshIcons() {

    if (window.lucide) {

        window.lucide.createIcons();

    }

}


/* =========================================================
   4. GESTION DE L'ETAT DE L'API
========================================================= */

function updateApiStatus(available) {

    apiStatusDot.classList.remove(
        "offline",
        "checking"
    );

    if (available) {

        apiStatusDot.classList.add("online");

        apiStatusText.textContent = "API connectée";

        serviceState.textContent = "Opérationnel";

        serviceState.style.color = "#059669";

    } else {

        apiStatusDot.classList.add("offline");

        apiStatusText.textContent = "API indisponible";

        serviceState.textContent = "Indisponible";

        serviceState.style.color = "#DC2626";

    }

}


/* =========================================================
   5. VERIFICATION DE DISPONIBILITE DE L'API
========================================================= */

async function checkApiConnection() {

    apiStatusDot.classList.remove("offline");

    apiStatusDot.classList.add("checking");

    apiStatusText.textContent = "Connexion en cours...";

    serviceState.textContent = "Vérification";

    serviceState.style.color = "#D97706";

    try {

        const response = await fetch(
            `${API_URL}/health`
        );

        if (!response.ok) {

            throw new Error(
                "Le serveur API a retourné une erreur."
            );

        }

        const data = await response.json();

        if (data.statut !== "operationnel") {

            throw new Error(
                "Le service API n'est pas opérationnel."
            );

        }

        updateApiStatus(true);

        return true;

    } catch (error) {

        console.error(
            "Erreur de connexion à l'API :",
            error
        );

        updateApiStatus(false);

        return false;

    }

}


/* =========================================================
   6. RECUPERATION ET VALIDATION DES MESURES
========================================================= */

function getSensorMeasurements() {

    const temperature = document.getElementById(
        "temperature"
    ).valueAsNumber;

    const pression = document.getElementById(
        "pression"
    ).valueAsNumber;

    const vibration = document.getElementById(
        "vibration"
    ).valueAsNumber;

    const humidite = document.getElementById(
        "humidite"
    ).valueAsNumber;


    const mesures = {
        temperature,
        pression,
        vibration,
        humidite
    };


    // Vérification des valeurs numériques

    for (const [nom, valeur] of Object.entries(mesures)) {

        if (!Number.isFinite(valeur)) {

            throw new Error(
                `La mesure "${nom}" doit être un nombre valide.`
            );

        }

    }

    return mesures;

}


/* =========================================================
   7. FORMATAGE DES NOMBRES
========================================================= */

function formatNumber(value, decimals = 2) {

    return Number(value).toFixed(decimals);

}


/* =========================================================
   8. AFFICHAGE DU RESULTAT DU DIAGNOSTIC
========================================================= */

function displayDiagnostic(resultat) {

    const prediction = resultat.prediction;

    const probabilite = Number(
        resultat.probabilite_anomalie
    );

    const isAnomaly = prediction === 1;

    const percentage = formatNumber(
        probabilite * 100,
        1
    );


    const diagnosticTitle = isAnomaly
        ? "Anomalie détectée"
        : "Fonctionnement normal";


    const diagnosticDescription = isAnomaly
        ? "Le modèle a identifié un comportement anormal dans les mesures analysées."
        : "Le modèle n'a détecté aucune anomalie dans les mesures analysées.";


    const statusClass = isAnomaly
        ? "anomaly"
        : "normal";


    const statusIcon = isAnomaly
        ? "alert-triangle"
        : "shield-check";


    diagnosticContent.innerHTML = `

        <div class="result-container ${statusClass}">

            <div class="result-status-icon">

                <i data-lucide="${statusIcon}"></i>

            </div>

            <span class="result-label">
                DIAGNOSTIC DU MODELE
            </span>

            <h4 class="result-title">
                ${diagnosticTitle}
            </h4>

            <p class="result-description">
                ${diagnosticDescription}
            </p>


            <div class="probability-section">

                <div class="probability-header">

                    <span>
                        Probabilité estimée d'anomalie
                    </span>

                    <strong>
                        ${percentage} %
                    </strong>

                </div>


                <div class="probability-track">

                    <div
                        class="probability-fill"
                        style="width: ${Math.min(100, Math.max(0, probabilite * 100))}%">
                    </div>

                </div>

            </div>


            <div class="result-details">

                <div class="result-detail-item">

                    <span>Classe prédite</span>

                    <strong>
                        ${prediction}
                    </strong>

                </div>


                <div class="result-detail-item">

                    <span>Modèle utilisé</span>

                    <strong>
                        Random Forest
                    </strong>

                </div>

            </div>

        </div>

    `;

    refreshIcons();

}


/* =========================================================
   9. VISUALISATION DES MESURES
========================================================= */

function displayMeasurements(mesures) {

    const variables = [

        {
            name: "Température",
            value: mesures.temperature,
            unit: "°C",
            max: 100,
            icon: "thermometer"
        },

        {
            name: "Pression",
            value: mesures.pression,
            unit: "bar",
            max: 20,
            icon: "gauge"
        },

        {
            name: "Vibration",
            value: mesures.vibration,
            unit: "mm/s",
            max: 20,
            icon: "audio-waveform"
        },

        {
            name: "Humidité",
            value: mesures.humidite,
            unit: "%",
            max: 100,
            icon: "droplets"
        }

    ];


    measurementsDisplay.innerHTML = `

        <div class="measurement-list">

            ${variables.map(variable => {

                const percentage = Math.min(
                    100,
                    Math.abs(variable.value) / variable.max * 100
                );

                return `

                    <div class="measurement-item">

                        <div class="measurement-info">

                            <span class="measurement-name">

                                <i data-lucide="${variable.icon}"></i>

                                ${variable.name}

                            </span>

                            <strong>
                                ${formatNumber(variable.value)}
                                ${variable.unit}
                            </strong>

                        </div>


                        <div class="measurement-track">

                            <div
                                class="measurement-fill"
                                style="width: ${percentage}%">
                            </div>

                        </div>

                    </div>

                `;

            }).join("")}

        </div>

    `;

    refreshIcons();

}


/* =========================================================
   10. AFFICHAGE DES ERREURS
========================================================= */

function displayError(message) {

    diagnosticContent.innerHTML = `

        <div class="error-state">

            <div class="error-icon">

                <i data-lucide="alert-circle"></i>

            </div>

            <h4>Analyse impossible</h4>

            <p>
                ${message}
            </p>

        </div>

    `;

    refreshIcons();

}


/* =========================================================
   11. ENVOI DES MESURES A L'API
========================================================= */

async function analyzeMeasurements(mesures) {

    const response = await fetch(
        `${API_URL}/predire`,
        {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify(mesures)

        }

    );


    if (!response.ok) {

        const errorData = await response.json();

        throw new Error(
            `Erreur HTTP ${response.status} : ${
                errorData.detail
                    ? JSON.stringify(errorData.detail)
                    : "Une erreur est survenue."
            }`
        );

    }


    const resultat = await response.json();


    // Vérification de la structure de la réponse

    if (
        typeof resultat.prediction !== "number" ||
        typeof resultat.probabilite_anomalie !== "number"
    ) {

        throw new Error(
            "La réponse de l'API est incomplète ou invalide."
        );

    }


    return resultat;

}


/* =========================================================
   12. GESTION DU FORMULAIRE
========================================================= */

sensorForm.addEventListener(
    "submit",
    async function(event) {

        event.preventDefault();


        // Eviter plusieurs requêtes simultanées

        analyzeButton.disabled = true;

        analyzeButton.innerHTML = `

            <i data-lucide="loader-circle"></i>

            Analyse en cours...

        `;

        refreshIcons();


        try {

            // 1. Récupérer les mesures

            const mesures = getSensorMeasurements();


            // 2. Vérifier la connexion API

            const isConnected = await checkApiConnection();

            if (!isConnected) {

                throw new Error(
                    "Impossible de contacter l'API. Vérifiez que le serveur FastAPI est démarré."
                );

            }


            // 3. Envoyer les mesures au modèle

            const resultat = await analyzeMeasurements(
                mesures
            );


            // 4. Afficher le diagnostic

            displayDiagnostic(resultat);


            // 5. Afficher les mesures

            displayMeasurements(
                resultat.mesures_analysees
            );


            // 6. Mettre à jour le compteur

            analysisCount++;

            analysisCountElement.textContent =
                String(analysisCount).padStart(2, "0");


            console.log(
                "Analyse terminée :",
                resultat
            );

        } catch (error) {

            console.error(
                "Erreur pendant l'analyse :",
                error
            );

            displayError(error.message);

        } finally {

            // Réactiver le bouton

            analyzeButton.disabled = false;

            analyzeButton.innerHTML = `

                <i data-lucide="scan-search"></i>

                Analyser les mesures

            `;

            refreshIcons();

        }

    }

);


/* =========================================================
   13. REINITIALISATION DU FORMULAIRE
========================================================= */

sensorForm.addEventListener(
    "reset",
    function() {

        setTimeout(() => {

            diagnosticContent.innerHTML = `

                <div class="empty-state">

                    <div class="empty-icon">

                        <i data-lucide="scan-search"></i>

                    </div>

                    <h4>En attente d'analyse</h4>

                    <p>
                        Saisissez les mesures des capteurs
                        pour lancer une détection.
                    </p>

                </div>

            `;


            measurementsDisplay.innerHTML = `

                <div class="chart-empty-state">

                    <i data-lucide="chart-column"></i>

                    <p>
                        Les visualisations apparaîtront
                        après la première analyse.
                    </p>

                </div>

            `;

            refreshIcons();

        }, 0);

    }

);


/* =========================================================
   14. MENU RESPONSIVE
========================================================= */

menuToggle.addEventListener(
    "click",
    function() {

        sidebar.classList.toggle("open");

    }

);


// Fermer le menu après sélection d'une rubrique

document.querySelectorAll(".nav-link").forEach(link => {

    link.addEventListener(
        "click",
        function() {

            sidebar.classList.remove("open");

        }

    );

});


/* =========================================================
   15. GESTION DE L'HISTORIQUE
========================================================= */

// Chargement des analyses depuis SQLite via FastAPI

async function loadHistory() {

    historyTableBody.innerHTML = `
        <tr>
            <td colspan="9">Chargement des analyses...</td>
        </tr>
    `;

    try {

        const response = await fetch(
            `${API_URL}/historique?limite=1000`
        );

        if (!response.ok) {
            throw new Error("Impossible de récupérer l'historique.");
        }

        const data = await response.json();

        historyData = data.analyses || [];

        updateHistoryStatistics();

        displayHistory();

        console.log("Historique chargé :", historyData);

    } catch (error) {

        console.error("Erreur historique :", error);

        historyTableBody.innerHTML = `
            <tr>
                <td colspan="9">
                    Impossible de charger l'historique.
                    Vérifiez la connexion à l'API.
                </td>
            </tr>
        `;

    }

}


// Mise à jour des statistiques

function updateHistoryStatistics() {

    const total = historyData.length;

    const normal = historyData.filter(
        analyse => analyse.prediction === 0
    ).length;

    const anomalies = historyData.filter(
        analyse => analyse.prediction === 1
    ).length;

    historyTotal.textContent = total;

    historyNormal.textContent = normal;

    historyAnomalies.textContent = anomalies;

}


// Affichage du tableau

function displayHistory() {

    const searchValue = historySearch.value.trim();

    const filterValue = historyFilter.value;

    let filteredData = historyData.filter(analyse => {

        const matchesSearch = String(analyse.id).includes(
            searchValue
        );

        const matchesFilter =
            filterValue === "all" ||
            (filterValue === "normal" && analyse.prediction === 0) ||
            (filterValue === "anomaly" && analyse.prediction === 1);

        return matchesSearch && matchesFilter;

    });


    if (filteredData.length === 0) {

        historyTableBody.innerHTML = `
            <tr>
                <td colspan="9">
                    Aucune analyse ne correspond à votre recherche.
                </td>
            </tr>
        `;

        return;

    }


    historyTableBody.innerHTML = filteredData.map(analyse => {

        const isAnomaly = analyse.prediction === 1;

        const diagnostic = isAnomaly
            ? "Anomalie détectée"
            : "Fonctionnement normal";

        const date = new Date(
            analyse.date_analyse
        ).toLocaleString("fr-FR");

        const probability = (
            Number(analyse.probabilite_anomalie) * 100
        ).toFixed(1);


        return `

            <tr>

                <td>#${analyse.id}</td>

                <td>${date}</td>

                <td>${formatNumber(analyse.temperature)} °C</td>

                <td>${formatNumber(analyse.pression)} bar</td>

                <td>${formatNumber(analyse.vibration)} mm/s</td>

                <td>${formatNumber(analyse.humidite)} %</td>

                <td>
                    <span class="history-status ${
                        isAnomaly ? "anomaly" : "normal"
                    }">
                        ${diagnostic}
                    </span>
                </td>

                <td>${probability} %</td>

                <td>
                    <button
                        type="button"
                        class="history-details-button"
                        data-id="${analyse.id}">
                        Voir
                    </button>
                </td>

            </tr>

        `;

    }).join("");

}


// Consultation détaillée d'une analyse

async function loadHistoryDetails(id) {

    historyDetail.hidden = false;

    historyDetailContent.textContent = "Chargement des détails...";

    try {

        const response = await fetch(
            `${API_URL}/historique/${id}`
        );

        if (!response.ok) {
            throw new Error("Analyse introuvable.");
        }

        const analyse = await response.json();

        const details = [
            ["Identifiant", `#${analyse.id}`],
            [
                "Date d'analyse",
                new Date(analyse.date_analyse).toLocaleString("fr-FR")
            ],
            ["Température", `${analyse.temperature} °C`],
            ["Pression", `${analyse.pression} bar`],
            ["Vibration", `${analyse.vibration} mm/s`],
            ["Humidité", `${analyse.humidite} %`],
            ["Diagnostic", analyse.diagnostic],
            [
                "Probabilité d'anomalie",
                `${(analyse.probabilite_anomalie * 100).toFixed(1)} %`
            ]
        ];

        historyDetailContent.replaceChildren();

        const list = document.createElement("div");
        list.className = "history-detail-grid";

        details.forEach(([label, value]) => {

            const item = document.createElement("div");
            item.className = "history-detail-item";

            const title = document.createElement("span");
            title.textContent = label;

            const content = document.createElement("strong");
            content.textContent = value;

            item.append(title, content);
            list.appendChild(item);

        });

        historyDetailContent.appendChild(list);

        historyDetail.scrollIntoView({
            behavior: "smooth",
            block: "nearest"
        });

    } catch (error) {

        historyDetailContent.textContent = error.message;

    }

}


// Evénements de recherche et de filtrage

historySearch.addEventListener(
    "input",
    displayHistory
);

historyFilter.addEventListener(
    "change",
    displayHistory
);


// Actualisation manuelle

historyRefresh.addEventListener(
    "click",
    loadHistory
);


// Consultation des détails par délégation d'événement

historyTableBody.addEventListener(
    "click",
    function(event) {

        const button = event.target.closest(
            ".history-details-button"
        );

        if (!button) return;

        loadHistoryDetails(button.dataset.id);

    }
);


// Fermeture du panneau de détails

historyDetailClose.addEventListener(
    "click",
    function() {

        historyDetail.hidden = true;

    }
);


// Chargement automatique à l'ouverture de la rubrique

document.querySelectorAll(
    '.nav-link[href="#historique"]'
).forEach(link => {

    link.addEventListener(
        "click",
        loadHistory
    );

});



/* =========================================================
   15. INITIALISATION DE L'APPLICATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    async function() {

        console.log(
            "SensorIQ : initialisation de l'application..."
        );

        const isConnected = await checkApiConnection();

if (isConnected) {
    await loadHistory();
}

refreshIcons();

        console.log(
            "SensorIQ : application initialisée."
        );

    }

);
