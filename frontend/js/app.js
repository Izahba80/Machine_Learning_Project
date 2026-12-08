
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

/* =========================================================
   AUTHENTIFICATION ET REQUETES API
========================================================= */

let jetonAcces = sessionStorage.getItem("sensoriq_access_token");

let utilisateurConnecte = null;

try {
    const utilisateurStocke = JSON.parse(
        sessionStorage.getItem("sensoriq_user") || "null"
    );

    if (
        utilisateurStocke &&
        typeof utilisateurStocke.identifiant === "string" &&
        typeof utilisateurStocke.role === "string"
    ) {
        utilisateurConnecte = utilisateurStocke;
    }
} catch {
    sessionStorage.removeItem("sensoriq_user");
}

function actualiserProfilUtilisateur() {
    const nomElement = document.getElementById("sidebar-username");
    const roleElement = document.getElementById("sidebar-user-role");

    if (!nomElement || !roleElement) return;

    nomElement.textContent =
        utilisateurConnecte?.identifiant || "Utilisateur";

    const roles = {
        admin: "Administrateur",
        operateur: "Opérateur"
    };

    roleElement.textContent =
        roles[utilisateurConnecte?.role] || "Session active";
}

async function apiFetch(url, options = {}) {

    const headers = new Headers(options.headers || {});
    const jetonUtilise = jetonAcces;

    if (jetonUtilise) {
        headers.set("Authorization", `Bearer ${jetonUtilise}`);
    }

    const response = await fetch(url, {
        ...options,
        headers
    });

    if (
        response.status === 401 &&
        jetonUtilise &&
        jetonAcces === jetonUtilise
    ) {
        deconnecterUtilisateur();
    }

    return response;
}


/* =========================================================
   GESTION DE LA SESSION UTILISATEUR
========================================================= */

async function afficherApplication() {

    const loginScreen = document.getElementById("login-screen");
    const appContainer = document.getElementById("app-container");

    const validation = await apiFetch(`${API_URL}/modeles`);

    if (validation.status === 401) {
        deconnecterUtilisateur();
        return;
    }

    if (!validation.ok) {
        throw new Error("Impossible de vérifier la session auprès du serveur.");
    }

    actualiserProfilUtilisateur();

    loginScreen.hidden = true;
    appContainer.hidden = false;

    const isConnected = await checkApiConnection();

    if (isConnected) {
        await loadHistory();
    }

    document.dispatchEvent(new Event("sensoriq:authenticated"));

    if (typeof refreshIcons === "function") {
        refreshIcons();
    }
}

async function gererConnexion(event) {

    event.preventDefault();

    const formulaire = document.getElementById("login-form");
    const bouton = document.getElementById("login-button");
    const erreur = document.getElementById("login-error");

    const identifiant = document.getElementById("login-identifier").value.trim();
    const motDePasse = document.getElementById("login-password").value;

    erreur.hidden = true;
    erreur.textContent = "";
    bouton.disabled = true;
    bouton.textContent = "Connexion en cours...";

    try {
        const response = await fetch(`${API_URL}/auth/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                identifiant: identifiant,
                mot_de_passe: motDePasse
            })
        });

        const donnees = await response.json();

        if (!response.ok) {
            throw new Error(
                donnees.detail || "Identifiants incorrects."
            );
        }

        jetonAcces = donnees.access_token;
        sessionStorage.setItem("sensoriq_access_token", jetonAcces);

        utilisateurConnecte = donnees.utilisateur || null;

        if (utilisateurConnecte) {
            sessionStorage.setItem(
                "sensoriq_user",
                JSON.stringify(utilisateurConnecte)
            );
        }

        document.getElementById("login-password").value = "";

        await afficherApplication();

    } catch (error) {
        erreur.textContent = error.message || "Impossible de se connecter au serveur.";
        erreur.hidden = false;
    } finally {
        bouton.disabled = false;
        bouton.textContent = "Se connecter";
    }
}

function deconnecterUtilisateur() {

    jetonAcces = null;
    utilisateurConnecte = null;

    sessionStorage.removeItem("sensoriq_access_token");
    sessionStorage.removeItem("sensoriq_user");

    document.getElementById("app-container").hidden = true;
    document.getElementById("login-screen").hidden = false;
    document.getElementById("login-form").reset();

    const erreur = document.getElementById("login-error");
    erreur.hidden = true;
    erreur.textContent = "";

    document.getElementById("login-identifier").focus();
}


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

const historyPageSize = document.getElementById(
    "history-page-size"
);

const historyPaginationInfo = document.getElementById(
    "history-pagination-info"
);

const historyPageNumber = document.getElementById(
    "history-page-number"
);

const historyPrevPage = document.getElementById(
    "history-prev-page"
);

const historyNextPage = document.getElementById(
    "history-next-page"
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

let currentHistoryPage = 1;

let historyPageSizeValue = 10;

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

        const response = await apiFetch(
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

    const response = await apiFetch(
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
   ESPACES DE NAVIGATION PRINCIPAUX
========================================================= */

const workspaceLabels = {
    overview: "Tableau de bord",
    data: "Données et analyses",
    models: "Modèles et prédictions",
    history: "Historique et rapports",
    admin: "Administration"
};

function afficherEspaceTravail(workspace, targetId = null) {
    if (!["overview", "data", "models", "history", "admin"].includes(workspace)) {
        workspace = "overview";
    }

    if (workspace === "admin" && utilisateurConnecte?.role !== "admin") {
        workspace = "overview";
    }

    document.querySelectorAll(".workspace-tab").forEach(tab => {
        const active = tab.dataset.workspace === workspace;
        tab.classList.toggle("active", active);
        if (active) {
            tab.setAttribute("aria-current", "page");
        } else {
            tab.removeAttribute("aria-current");
        }
    });

    const breadcrumb = document.querySelector(".topbar .breadcrumb");
    const title = document.querySelector(".topbar h1");
    if (breadcrumb) breadcrumb.textContent = `Plateforme / ${workspaceLabels[workspace]}`;
    if (title) title.textContent = workspaceLabels[workspace];

    if (targetId) {
        window.setTimeout(() => {
            document.getElementById(targetId)?.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }, 0);
    } else {
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    try {
        sessionStorage.setItem("sensoriq_workspace", workspace);
    } catch (_) {}
}

document.querySelectorAll(".workspace-tab").forEach(tab => {
    tab.addEventListener("click", () => {
        const workspaceTargets = {
            overview: "dashboard",
            data: "preparation",
            models: "analyse",
            history: "historique",
            admin: "gestion-utilisateurs"
        };
        const targetId = workspaceTargets[tab.dataset.workspace];
        afficherEspaceTravail(tab.dataset.workspace, targetId);
    });
});

const workspaceBySection = {
    dashboard: "overview",
    analyse: "models",
    preparation: "data",
    exploration: "data",
    modeles: "models",
    "non-supervise": "models",
    "analyse-lots": "models",
    diagnostic: "models",
    historique: "history",
    "historique-lots": "history",
    "historique-executions": "history",
    "gestion-utilisateurs": "admin"
};

document.querySelectorAll('.nav-link[href^="#"]').forEach(link => {
    link.addEventListener("click", event => {
        const targetId = link.getAttribute("href").slice(1);
        const workspace = workspaceBySection[targetId];
        if (!workspace) return;

        event.preventDefault();
        afficherEspaceTravail(workspace, targetId);
    });
});

const hashWorkspace = workspaceBySection[
    window.location.hash ? window.location.hash.slice(1) : ""
];
const workspaceInitial =
    hashWorkspace ||
    sessionStorage.getItem("sensoriq_workspace") ||
    "overview";
afficherEspaceTravail(workspaceInitial);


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

        const response = await apiFetch(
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

    // Nombre total de pages
    const totalPages = Math.max(
        1,
        Math.ceil(filteredData.length / historyPageSizeValue)
    );

    // Sécuriser la page courante
    if (currentHistoryPage > totalPages) {
        currentHistoryPage = totalPages;
    }

    // Calculer les limites de la page
    const startIndex = (currentHistoryPage - 1) * historyPageSizeValue;

    const endIndex = Math.min(
        startIndex + historyPageSizeValue,
        filteredData.length
    );

    // Mettre à jour les informations de pagination
    historyPaginationInfo.textContent =
        filteredData.length === 0
            ? "Aucune analyse à afficher"
            : `Affichage de ${startIndex + 1} à ${endIndex} sur ${filteredData.length} analyses`;

    historyPageNumber.textContent =
        `Page ${currentHistoryPage} / ${totalPages}`;

    historyPrevPage.disabled = currentHistoryPage === 1;

    historyNextPage.disabled = currentHistoryPage === totalPages;

    // Aucun résultat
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

    // Sélectionner uniquement les analyses de la page courante
    const pageData = filteredData.slice(startIndex, endIndex);

    historyTableBody.innerHTML = pageData.map(analyse => {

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

        const response = await apiFetch(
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

// Événements de pagination

historyPageSize.addEventListener("change", function() {

    historyPageSizeValue = Number(historyPageSize.value);

    currentHistoryPage = 1;

    displayHistory();

});

historyPrevPage.addEventListener("click", function() {

    if (currentHistoryPage > 1) {

        currentHistoryPage--;

        displayHistory();

    }

});

historyNextPage.addEventListener("click", function() {

    currentHistoryPage++;

    displayHistory();

});
// Actualisation manuelle

historyRefresh.addEventListener(
    "click",
    loadHistory
);
// --------------------------------------------------
// REPLI / DEVELOPPEMENT DE L'HISTORIQUE INDIVIDUEL
// --------------------------------------------------


const historyToggle = document.getElementById("history-toggle");
const historyCollapsibleContent = document.getElementById(
    "history-collapsible-content"
);

historyToggle.addEventListener("click", function() {

    const isExpanded =
        historyToggle.getAttribute("aria-expanded") === "true";

    historyCollapsibleContent.hidden = isExpanded;

    historyToggle.setAttribute(
        "aria-expanded",
        String(!isExpanded)
    );

    historyToggle.innerHTML = isExpanded
        ? '<i data-lucide="chevron-down"></i> Développer'
        : '<i data-lucide="chevron-up"></i> Réduire';

    if (window.lucide) {
    window.lucide.createIcons();
}
});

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

document.addEventListener("DOMContentLoaded", async function() {

    console.log("SensorIQ : initialisation de l'application...");

    document.getElementById("login-form").addEventListener(
        "submit",
        gererConnexion
    );

    const boutonDeconnexion = document.getElementById("logout-button");

    if (boutonDeconnexion) {
        boutonDeconnexion.addEventListener(
            "click",
            deconnecterUtilisateur
        );
    }

    refreshIcons();

    if (jetonAcces) {
        try {
            await afficherApplication();
        } catch (error) {
            deconnecterUtilisateur();
            console.error("Session non restaurée :", error);
        }
    } else {
        document.getElementById("login-screen").hidden = false;
        document.getElementById("app-container").hidden = true;
    }

    console.log("SensorIQ : initialisation terminée.");
});



/* =========================================================
   SENSORIQ — MODULE D'ANALYSE PAR LOTS
   Intégration avec FastAPI
========================================================= */

(() => {
    "use strict";

    // --------------------------------------------------
    // 1. ELEMENTS HTML
    // --------------------------------------------------

    const batchFileInput = document.getElementById("batch-file-input");
    const batchFileInfo = document.getElementById("batch-file-info");
    const batchAnalyzeButton = document.getElementById("batch-analyze-button");
    const batchResetButton = document.getElementById("batch-reset-button");
    const batchStatus = document.getElementById("batch-status");

    const batchResults = document.getElementById("batch-results");
    const batchTotal = document.getElementById("batch-total");
    const batchValid = document.getElementById("batch-valid");
    const batchRejected = document.getElementById("batch-rejected");
    const batchNormal = document.getElementById("batch-normal");
    const batchAnomalies = document.getElementById("batch-anomalies");
    const batchAnomalyRate = document.getElementById("batch-anomaly-rate");

    const batchQualityDetails = document.getElementById(
        "batch-quality-details"
    );

    const batchResultsTableBody = document.getElementById(
        "batch-results-table-body"
    );
const batchExportCsvButton = document.getElementById(
    "batch-export-csv"
);

const batchExportExcelButton = document.getElementById(
    "batch-export-excel"
);
    const batchHistoryRefresh = document.getElementById(
        "batch-history-refresh"
    );

    const batchHistoryCount = document.getElementById(
        "batch-history-count"
    );

    const batchHistoryTableBody = document.getElementById(
        "batch-history-table-body"
    );

    const batchHistoryPageSize = document.getElementById(
    "batch-history-page-size"
);

    const batchHistoryPaginationInfo = document.getElementById(
        "batch-history-pagination-info"
    );

    const batchHistoryPageNumber = document.getElementById(
        "batch-history-page-number"
    );

    const batchHistoryPrevPage = document.getElementById(
        "batch-history-prev-page"
    );

    const batchHistoryNextPage = document.getElementById(
        "batch-history-next-page"
    );
    const batchDetailContainer = document.getElementById(
        "batch-detail-container"
    );

    const batchDetailContent = document.getElementById(
        "batch-detail-content"
    );

    const batchDetailClose = document.getElementById(
        "batch-detail-close"
    );

    // --------------------------------------------------
    // 2. CONFIGURATION
    // --------------------------------------------------

    const BATCH_MAX_SIZE = 10 * 1024 * 1024;

            let selectedBatchFile = null;

            // --------------------------------------------------
            // INSTANCES DES GRAPHIQUES PAR LOTS
            // --------------------------------------------------

            let batchDiagnosisChart = null;
            let batchParametersChart = null;
            let batchAnomaliesChart = null;

            // --------------------------------------------------
        // INSTANCES DES GRAPHIQUES DE L'HISTORIQUE
        // --------------------------------------------------

        let historyDiagnosisChart = null;
        let historyParametersChart = null;
        let historyAnomaliesChart = null;

    // --------------------------------------------------
    // 3. UTILITAIRES
    // --------------------------------------------------

    function escapeBatchHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, character => {
            const entities = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            };

            return entities[character];
        });
    }

    function batchNumber(value, decimals = 2) {
        const number = Number(value);

        if (!Number.isFinite(number)) {
            return "—";
        }

        return number.toFixed(decimals);
    }

    function batchDate(value) {
        if (!value) return "—";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return String(value);
        }

        return date.toLocaleString("fr-FR");
    }

    function batchField(object, ...names) {
        for (const name of names) {
            if (object && object[name] !== undefined && object[name] !== null) {
                return object[name];
            }
        }

        return null;
    }

    function refreshBatchIcons() {
        if (window.lucide) {
            window.lucide.createIcons();
        }
    }

    function showBatchStatus(message, type = "info") {
        if (!batchStatus) return;

        const colors = {
            info: {
                background: "#eff6ff",
                border: "#bfdbfe",
                text: "#1e40af"
            },
            success: {
                background: "#f0fdf4",
                border: "#bbf7d0",
                text: "#166534"
            },
            error: {
                background: "#fef2f2",
                border: "#fecaca",
                text: "#991b1b"
            }
        };

        const style = colors[type] || colors.info;

        batchStatus.hidden = false;
        batchStatus.textContent = message;

        batchStatus.style.backgroundColor = style.background;
        batchStatus.style.borderColor = style.border;
        batchStatus.style.color = style.text;
    }

    function hideBatchStatus() {
        if (!batchStatus) return;

        batchStatus.hidden = true;
        batchStatus.textContent = "";
    }

    // --------------------------------------------------
    // 4. SELECTION ET VALIDATION DU FICHIER
    // --------------------------------------------------

    function validateBatchFile(file) {
        if (!file) {
            return "Veuillez sélectionner un fichier.";
        }

        const extension = file.name.split(".").pop().toLowerCase();

        if (!["csv", "xlsx"].includes(extension)) {
            return "Format non autorisé. Sélectionnez un fichier CSV ou XLSX.";
        }

        if (file.size === 0) {
            return "Le fichier sélectionné est vide.";
        }

        if (file.size > BATCH_MAX_SIZE) {
            return "Le fichier dépasse la taille maximale configurée.";
        }

        return null;
    }

    function handleBatchFileSelection() {
        const file = batchFileInput.files[0];

        selectedBatchFile = null;
        batchAnalyzeButton.disabled = true;

        batchResults.hidden = true;
        batchDetailContainer.hidden = true;

        hideBatchStatus();

        if (!file) {
            batchFileInfo.textContent = "Aucun fichier sélectionné.";
            return;
        }

        const error = validateBatchFile(file);

        if (error) {
            batchFileInfo.textContent = error;
            showBatchStatus(error, "error");
            return;
        }

        selectedBatchFile = file;

        const sizeMo = (file.size / (1024 * 1024)).toFixed(2);
        const extension = file.name.split(".").pop().toUpperCase();

        batchFileInfo.textContent =
            `${file.name} — ${sizeMo} Mo — Format ${extension}`;

        batchAnalyzeButton.disabled = false;

        showBatchStatus(
            "Fichier sélectionné. Vous pouvez lancer l'analyse.",
            "success"
        );
    }

    // --------------------------------------------------
    // 5. AFFICHAGE DES STATISTIQUES
    // --------------------------------------------------

    function displayBatchStatistics(statistics) {
        batchTotal.textContent = statistics.nombre_total ?? 0;
        batchValid.textContent = statistics.nombre_valides ?? 0;
        batchRejected.textContent = statistics.nombre_rejetees ?? 0;
        batchNormal.textContent = statistics.nombre_normales ?? 0;
        batchAnomalies.textContent = statistics.nombre_anomalies ?? 0;

        batchAnomalyRate.textContent =
            `${batchNumber(statistics.taux_anomalies, 2)} %`;
    }

    // --------------------------------------------------
    // 6. AFFICHAGE DE LA QUALITE DES DONNEES
    // --------------------------------------------------

    
function displayBatchQuality(quality) {
    const total = Number(batchField(quality, "nombre_total") ?? 0);
    const valid = Number(batchField(quality, "nombre_valides") ?? 0);
    const rejected = Number(batchField(quality, "nombre_rejetees") ?? 0);

    const missing = Number(
        batchField(quality, "nombre_manquantes", "valeurs_manquantes") ?? 0
    );

    const infinite = Number(
        batchField(quality, "nombre_infinies", "valeurs_infinies") ?? 0
    );

    const duplicates = Number(
        batchField(quality, "nombre_doublons", "doublons") ?? 0
    );

    const validityRate = Math.min(
        100,
        Math.max(0, Number(batchField(quality, "taux_validite") ?? 0))
    );

    const html = `
        <div class="batch-quality-overview">

            <div class="batch-quality-progress">
                <div class="batch-quality-progress-header">
                    <span>Taux de validité des données</span>
                    <strong>${batchNumber(validityRate, 2)} %</strong>
                </div>

                <div class="batch-quality-progress-track">
                    <div
                        class="batch-quality-progress-fill"
                        style="width: ${validityRate}%"
                    ></div>
                </div>
            </div>

            <div class="batch-quality-grid">

                <div class="batch-quality-item">
                    <span>Observations totales</span>
                    <strong>${escapeBatchHTML(total)}</strong>
                </div>

                <div class="batch-quality-item">
                    <span>Observations valides</span>
                    <strong>${escapeBatchHTML(valid)}</strong>
                </div>

                <div class="batch-quality-item">
                    <span>Observations rejetées</span>
                    <strong>${escapeBatchHTML(rejected)}</strong>
                </div>

                <div class="batch-quality-item">
                    <span>Valeurs manquantes</span>
                    <strong>${escapeBatchHTML(missing)}</strong>
                </div>

                <div class="batch-quality-item">
                    <span>Valeurs infinies</span>
                    <strong>${escapeBatchHTML(infinite)}</strong>
                </div>

                <div class="batch-quality-item">
                    <span>Doublons détectés</span>
                    <strong>${escapeBatchHTML(duplicates)}</strong>
                </div>

            </div>
        </div>
    `;

    batchQualityDetails.innerHTML = html;
}
// --------------------------------------------------
// VISUALISATIONS ANALYTIQUES DES LOTS
// --------------------------------------------------

function destroyBatchCharts() {

    [
        batchDiagnosisChart,
        batchParametersChart,
        batchAnomaliesChart
    ].forEach(chart => {
        if (chart) {
            chart.destroy();
        }
    });

    batchDiagnosisChart = null;
    batchParametersChart = null;
    batchAnomaliesChart = null;

}


// --------------------------------------------------
// CREATION DES TROIS GRAPHIQUES
// --------------------------------------------------

function renderBatchCharts(results) {

    if (!Array.isArray(results) || results.length === 0) {
        destroyBatchCharts();
        return;
    }

    if (typeof Chart === "undefined") {
        console.error("Chart.js n'est pas disponible.");
        return;
    }

    // Préparation des données

    const labels = results.map(result =>
        `Ligne ${result.numero_ligne}`
    );

    const predictions = results.map(result =>
        Number(result.prediction)
    );

    const probabilities = results.map(result =>
        Number(result.probabilite_anomalie) * 100
    );

    const normalCount = predictions.filter(value => value === 0).length;
    const anomalyCount = predictions.filter(value => value === 1).length;

    // Suppression des anciens graphiques

    destroyBatchCharts();


    // ==============================================
    // 1. REPARTITION DES DIAGNOSTICS
    // ==============================================

    const diagnosisCanvas = document.getElementById(
        "batch-diagnosis-chart"
    );

    batchDiagnosisChart = new Chart(diagnosisCanvas, {

        type: "doughnut",

        data: {
            labels: [
                "Fonctionnement normal",
                "Anomalies détectées"
            ],

            datasets: [{
                data: [
                    normalCount,
                    anomalyCount
                ],

                backgroundColor: [
                    "#16a34a",
                    "#dc2626"
                ],

                borderWidth: 2,
                hoverOffset: 8
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    position: "bottom"
                },

                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return `${context.label} : ${context.raw}`;
                        }
                    }
                }
            },

            cutout: "65%"
        }
    });


    // ==============================================
    // 2. COMPARAISON DES PARAMETRES INSTRUMENTAUX
    // ==============================================

    const parametersCanvas = document.getElementById(
        "batch-parameters-chart"
    );

    batchParametersChart = new Chart(parametersCanvas, {

        type: "line",

        data: {
            labels: labels,

            datasets: [

                {
                    label: "Température (°C)",
                    data: results.map(r => Number(r.temperature)),
                    borderColor: "#ef4444",
                    backgroundColor: "#ef4444",
                    tension: 0.3
                },

                {
                    label: "Pression (bar)",
                    data: results.map(r => Number(r.pression)),
                    borderColor: "#3b82f6",
                    backgroundColor: "#3b82f6",
                    tension: 0.3
                },

                {
                    label: "Vibration (mm/s)",
                    data: results.map(r => Number(r.vibration)),
                    borderColor: "#f59e0b",
                    backgroundColor: "#f59e0b",
                    tension: 0.3
                },

                {
                    label: "Humidité (%)",
                    data: results.map(r => Number(r.humidite)),
                    borderColor: "#06b6d4",
                    backgroundColor: "#06b6d4",
                    tension: 0.3
                }

            ]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            interaction: {
                mode: "index",
                intersect: false
            },

            plugins: {
                legend: {
                    position: "bottom"
                }
            },

            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Valeurs mesurées (unités différentes)"
                    }
                }
            }
        }
    });


    // ==============================================
    // 3. DISTRIBUTION DES ANOMALIES
    // ==============================================

    const anomaliesCanvas = document.getElementById(
        "batch-anomalies-chart"
    );

    batchAnomaliesChart = new Chart(anomaliesCanvas, {

        type: "bar",

        data: {
            labels: labels,

            datasets: [{
                label: "Probabilité d'anomalie (%)",

                data: probabilities,

                backgroundColor: predictions.map(value =>
                    value === 1
                        ? "#dc2626"
                        : "#16a34a"
                ),

                borderRadius: 5
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: false
                }
            },

            scales: {
                y: {
                    beginAtZero: true,
                    max: 100,

                    title: {
                        display: true,
                        text: "Probabilité (%)"
                    }
                },

                x: {
                    title: {
                        display: true,
                        text: "Observations analysées"
                    }
                }
            }
        }
    });

    console.log("SensorIQ : graphiques du lot générés.");
}


// --------------------------------------------------
// GRAPHIQUES DE L'HISTORIQUE D'UN LOT
// --------------------------------------------------

function destroyHistoryCharts() {
    if (historyDiagnosisChart) {
        historyDiagnosisChart.destroy();
        historyDiagnosisChart = null;
    }

    if (historyParametersChart) {
        historyParametersChart.destroy();
        historyParametersChart = null;
    }

    if (historyAnomaliesChart) {
        historyAnomaliesChart.destroy();
        historyAnomaliesChart = null;
    }
}


function renderHistoryCharts(results) {

    destroyHistoryCharts();

    if (!Array.isArray(results) || results.length === 0) {
        return;
    }

    if (typeof Chart === "undefined") {
        console.error("Chart.js n'est pas disponible.");
        return;
    }

    const diagnosisCanvas = document.getElementById("history-diagnosis-chart");
    const parametersCanvas = document.getElementById("history-parameters-chart");
    const anomaliesCanvas = document.getElementById("history-anomalies-chart");

    if (!diagnosisCanvas || !parametersCanvas || !anomaliesCanvas) {
        console.error("Un ou plusieurs graphiques historiques sont introuvables.");
        return;
    }

    // 1. Répartition des diagnostics
    const normalCount = results.filter(
        item => Number(item.prediction) === 0
    ).length;

    const anomalyCount = results.length - normalCount;

    historyDiagnosisChart = new Chart(diagnosisCanvas, {
        type: "doughnut",
        data: {
            labels: ["Normales", "Anomalies"],
            datasets: [{
                data: [normalCount, anomalyCount],
                backgroundColor: ["#22c55e", "#ef4444"]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false
        }
    });

    // 2. Évolution des paramètres mesurés
    historyParametersChart = new Chart(parametersCanvas, {
        type: "line",
        data: {
            labels: results.map(item => `Ligne ${item.numero_ligne}`),
            datasets: [
                {
                    label: "Température",
                    data: results.map(item => item.temperature),
                    borderColor: "#f97316",
                    tension: 0.3
                },
                {
                    label: "Pression",
                    data: results.map(item => item.pression),
                    borderColor: "#3b82f6",
                    tension: 0.3
                },
                {
                    label: "Vibration",
                    data: results.map(item => item.vibration),
                    borderColor: "#a855f7",
                    tension: 0.3
                },
                {
                    label: "Humidité",
                    data: results.map(item => item.humidite),
                    borderColor: "#06b6d4",
                    tension: 0.3
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false
        }
    });

    // 3. Probabilité d'anomalie par observation
    historyAnomaliesChart = new Chart(anomaliesCanvas, {
        type: "bar",
        data: {
            labels: results.map(item => `Ligne ${item.numero_ligne}`),
            datasets: [{
                label: "Probabilité d'anomalie (%)",
                data: results.map(
                    item => Number(item.probabilite_anomalie) * 100
                ),
                backgroundColor: results.map(
                    item => Number(item.prediction) === 1
                        ? "#ef4444"
                        : "#22c55e"
                )
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    max: 100
                }
            }
        }
    });
}

    // --------------------------------------------------
    // 7. AFFICHAGE DES RESULTATS
    // --------------------------------------------------
    let currentBatchResults = [];
    function displayBatchResults(results) {
        currentBatchResults = Array.isArray(results)
            ? results
            : [];
        if (!Array.isArray(results) || results.length === 0) {
            batchResultsTableBody.innerHTML = `
                <tr>
                    <td colspan="7">
                        Aucun résultat détaillé disponible.
                    </td>
                </tr>
            `;

            return;
        }

        batchResultsTableBody.innerHTML = results.map(result => {
            const prediction = Number(result.prediction);

            const diagnostic = prediction === 1
                ? "Anomalie détectée"
                : "Fonctionnement normal";

            const probability =
                Number(result.probabilite_anomalie) * 100;

            const statusClass = prediction === 1
                ? "anomaly"
                : "normal";

            return `
                <tr>
                    <td>${escapeBatchHTML(result.numero_ligne)}</td>
                    <td>${batchNumber(result.temperature)}</td>
                    <td>${batchNumber(result.pression)}</td>
                    <td>${batchNumber(result.vibration)}</td>
                    <td>${batchNumber(result.humidite)}</td>
                    <td>
                        <span class="history-status ${statusClass}">
                            ${diagnostic}
                        </span>
                    </td>
                    <td>${batchNumber(probability)} %</td>
                </tr>
            `;
        }).join("");
    }
    // --------------------------------------------------
    // EXPORT DES RESULTATS AU FORMAT CSV
    // --------------------------------------------------

    function exportBatchCSV() {

        if (!currentBatchResults.length) {
            showBatchStatus(
                "Aucun résultat disponible pour l'exportation.",
                "error"
            );

            return;
        }

        const headers = [
            "Numéro de ligne",
            "Température",
            "Pression",
            "Vibration",
            "Humidité",
            "Diagnostic",
            "Probabilité d'anomalie (%)"
        ];

        const rows = currentBatchResults.map(result => {

            const prediction = Number(result.prediction);

            const diagnostic = prediction === 1
                ? "Anomalie détectée"
                : "Fonctionnement normal";

            const probability =
                Number(result.probabilite_anomalie) * 100;

            return [
                result.numero_ligne,
                result.temperature,
                result.pression,
                result.vibration,
                result.humidite,
                diagnostic,
                probability.toFixed(2)
            ];

        });

        const csvContent = [headers, ...rows]
            .map(row =>
                row.map(value =>
                    `"${String(value ?? "").replace(/"/g, '""')}"`
                ).join(";")
            )
            .join("\r\n");

        const blob = new Blob(
            ["\uFEFF" + csvContent],
            { type: "text/csv;charset=utf-8;" }
        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;
        link.download = "SensorIQ_resultats_lot.csv";

        document.body.appendChild(link);

        link.click();

        document.body.removeChild(link);

        URL.revokeObjectURL(url);

    }

    // --------------------------------------------------
    // EXPORT DES RESULTATS AU FORMAT EXCEL
    // --------------------------------------------------

    function exportBatchExcel() {

        if (!currentBatchResults.length) {
            showBatchStatus(
                "Aucun résultat disponible pour l'exportation.",
                "error"
            );

            return;
        }

        if (typeof XLSX === "undefined") {
            showBatchStatus(
                "La bibliothèque Excel n'est pas disponible.",
                "error"
            );

            return;
        }

        const headers = [
            "Numéro de ligne",
            "Température",
            "Pression",
            "Vibration",
            "Humidité",
            "Diagnostic",
            "Probabilité d'anomalie (%)"
        ];

        const rows = currentBatchResults.map(result => {

            const prediction = Number(result.prediction);

            const diagnostic = prediction === 1
                ? "Anomalie détectée"
                : "Fonctionnement normal";

            const probability =
                Number(result.probabilite_anomalie) * 100;

            return [
                result.numero_ligne,
                result.temperature,
                result.pression,
                result.vibration,
                result.humidite,
                diagnostic,
                probability
            ];

        });

        const worksheet = XLSX.utils.aoa_to_sheet([
            headers,
            ...rows
        ]);

        worksheet["!cols"] = [
            { wch: 18 },
            { wch: 15 },
            { wch: 15 },
            { wch: 15 },
            { wch: 15 },
            { wch: 28 },
            { wch: 30 }
        ];

        const workbook = XLSX.utils.book_new();

        XLSX.utils.book_append_sheet(
            workbook,
            worksheet,
            "Résultats"
        );

        XLSX.writeFile(
            workbook,
            "SensorIQ_resultats_lot.xlsx"
        );

    }


    // --------------------------------------------------
    // 8. ANALYSE DU FICHIER
    // --------------------------------------------------

    async function analyzeBatchFile() {
        if (!selectedBatchFile) {
            showBatchStatus(
                "Veuillez sélectionner un fichier valide.",
                "error"
            );

            return;
        }

        batchAnalyzeButton.disabled = true;
        batchResetButton.disabled = true;

        batchResults.hidden = true;
        batchDetailContainer.hidden = true;

        showBatchStatus(
            "Importation du fichier et analyse des observations en cours...",
            "info"
        );

        const formData = new FormData();

        formData.append("fichier", selectedBatchFile);

        try {
            const response = await apiFetch(
                `${API_URL}/analyser-lot`,
                {
                    method: "POST",
                    body: formData
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Une erreur est survenue pendant l'analyse."
                );
            }

            const statistics = data.statistiques || {};
            const quality = data.qualite_donnees || {};
            console.log("Rapport qualité reçu :", quality);

            displayBatchStatistics(statistics);
            displayBatchQuality(quality);

            // L'API d'analyse retourne l'identifiant du lot.
            // On récupère ensuite les détails enregistrés dans SQLite.

            const lotId = data.id_lot;

            if (!lotId) {
                throw new Error(
                    "L'analyse est terminée, mais aucun identifiant de lot n'a été retourné."
                );
            }

            const detailResponse = await apiFetch(
                `${API_URL}/lots/${encodeURIComponent(lotId)}`
            );

            const detailData = await detailResponse.json();

            if (!detailResponse.ok) {
                throw new Error(
                    detailData.detail ||
                    "Impossible de récupérer les détails du lot."
                );
            }

            
            const results = detailData.resultats || [];

            displayBatchResults(results);

            // Afficher d'abord le conteneur des résultats
            batchResults.hidden = false;
                        // Créer les graphiques lorsque le conteneur est visible
            requestAnimationFrame(() => {
                renderBatchCharts(results);
            });


            showBatchStatus(
                `Analyse terminée avec succès. Lot enregistré sous l'identifiant ${lotId}.`,
                "success"
            );

            await loadBatchHistory();

            refreshBatchIcons();

        } catch (error) {
            console.error("Erreur analyse par lots :", error);

            showBatchStatus(
                error.message || "Impossible de réaliser l'analyse.",
                "error"
            );

        } finally {
            batchAnalyzeButton.disabled = !selectedBatchFile;
            batchResetButton.disabled = false;
        }
    }

    // --------------------------------------------------
    // 9. REINITIALISATION
    // --------------------------------------------------

    function resetBatchAnalysis() {
        batchFileInput.value = "";
        selectedBatchFile = null;

        batchFileInfo.textContent = "Aucun fichier sélectionné.";

        batchAnalyzeButton.disabled = true;

        batchResults.hidden = true;
        batchDetailContainer.hidden = true;

        batchResultsTableBody.innerHTML = `
            <tr>
                <td colspan="7">
                    Aucun résultat disponible.
                </td>
            </tr>
        `;

        hideBatchStatus();
    }

    // --------------------------------------------------
    // 10. CHARGEMENT DE L'HISTORIQUE DES LOTS
    // --------------------------------------------------

    let batchHistoryData = [];

    let currentBatchHistoryPage = 1;

    let batchHistoryPageSizeValue = 10;
    async function loadBatchHistory() {
        try {
            const response = await apiFetch(`${API_URL}/lots`);

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Impossible de charger l'historique des lots."
                );
            }

            batchHistoryData = data.lots || [];

        const lots = batchHistoryData;

        currentBatchHistoryPage = 1;

            batchHistoryCount.textContent =
                `${lots.length} analyse(s) par lots enregistrée(s).`;

            displayBatchHistory();
        } catch (error) {
            console.error("Erreur historique des lots :", error);

            batchHistoryCount.textContent =
                "Erreur lors du chargement de l'historique.";

            batchHistoryTableBody.innerHTML = `
                <tr>
                    <td colspan="9">
                        ${escapeBatchHTML(error.message)}
                    </td>
                </tr>
            `;
        }
    }


    // --------------------------------------------------
    // AFFICHAGE PAGINE DE L'HISTORIQUE DES LOTS
    // --------------------------------------------------

    function displayBatchHistory() {

        const totalPages = Math.max(
            1,
            Math.ceil(
                batchHistoryData.length / batchHistoryPageSizeValue
            )
        );

        if (currentBatchHistoryPage > totalPages) {
            currentBatchHistoryPage = totalPages;
        }

        const startIndex =
            (currentBatchHistoryPage - 1) * batchHistoryPageSizeValue;

        const endIndex = Math.min(
            startIndex + batchHistoryPageSizeValue,
            batchHistoryData.length
        );

        batchHistoryPaginationInfo.textContent =
            batchHistoryData.length === 0
                ? "Aucun lot à afficher"
                : `Affichage de ${startIndex + 1} à ${endIndex} sur ${batchHistoryData.length} lots`;

        batchHistoryPageNumber.textContent =
            `Page ${currentBatchHistoryPage} / ${totalPages}`;

        batchHistoryPrevPage.disabled =
            currentBatchHistoryPage === 1;

        batchHistoryNextPage.disabled =
            currentBatchHistoryPage === totalPages;

        if (batchHistoryData.length === 0) {

            batchHistoryTableBody.innerHTML = `
                <tr>
                    <td colspan="9">
                        Aucun lot enregistré pour le moment.
                    </td>
                </tr>
            `;

            return;
        }

        const pageData = batchHistoryData.slice(
            startIndex,
            endIndex
        );

        batchHistoryTableBody.innerHTML = pageData.map(lot => {

            const id = batchField(lot, "id_lot", "id");

            const filename = batchField(
                lot,
                "nom_fichier",
                "filename"
            );

            const format = batchField(
                lot,
                "format_fichier",
                "format"
            );

            const date = batchField(
                lot,
                "date_analyse",
                "date_creation",
                "date"
            );

            const total = batchField(
                lot,
                "nombre_total",
                "total"
            );

            const valid = batchField(
                lot,
                "nombre_valides",
                "valides"
            );

            const rejected = batchField(
                lot,
                "nombre_rejetees",
                "rejetes"
            );

            const anomalies = batchField(
                lot,
                "nombre_anomalies",
                "anomalies"
            );

            return `
                <tr>
                    <td>${escapeBatchHTML(id)}</td>
                    <td>${escapeBatchHTML(filename)}</td>
                    <td>${escapeBatchHTML(format)}</td>
                    <td>${escapeBatchHTML(batchDate(date))}</td>
                    <td>${escapeBatchHTML(total)}</td>
                    <td>${escapeBatchHTML(valid)}</td>
                    <td>${escapeBatchHTML(rejected)}</td>
                    <td>${escapeBatchHTML(anomalies)}</td>
                    <td>
                        <button
                            type="button"
                            class="btn-secondary batch-detail-button"
                            data-lot-id="${escapeBatchHTML(id)}"
                        >
                            Consulter
                        </button>
                    </td>
                </tr>
            `;

        }).join("");

        refreshBatchIcons();

    }

    // --------------------------------------------------
    // 11. CONSULTATION DES DETAILS D'UN LOT
    // --------------------------------------------------

    async function loadBatchDetails(lotId) {
        try {
            const response = await apiFetch(
                `${API_URL}/lots/${encodeURIComponent(lotId)}`
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Impossible de consulter ce lot."
                );
            }

            const lot = data.lot || {};
            const quality = data.qualite || {};
            const results = data.resultats || [];

            const filename = batchField(
                lot,
                "nom_fichier",
                "filename"
            );

            const date = batchField(
                lot,
                "date_analyse",
                "date_creation",
                "date"
            );

            let html = `
                <div class="batch-detail-summary">
                    <p><strong>Identifiant :</strong> ${escapeBatchHTML(lotId)}</p>
                    <p><strong>Fichier :</strong> ${escapeBatchHTML(filename)}</p>
                    <p><strong>Date :</strong> ${escapeBatchHTML(batchDate(date))}</p>
                    <p><strong>Total :</strong> ${escapeBatchHTML(
                        batchField(lot, "nombre_total", "total")
                    )}</p>
                    <p><strong>Valides :</strong> ${escapeBatchHTML(
                        batchField(lot, "nombre_valides", "valides")
                    )}</p>
                    <p><strong>Rejetées :</strong> ${escapeBatchHTML(
                        batchField(lot, "nombre_rejetees", "rejetes")
                    )}</p>
                    <p><strong>Anomalies :</strong> ${escapeBatchHTML(
                        batchField(lot, "nombre_anomalies", "anomalies")
                    )}</p>
                </div>

                <div class="batch-detail-actions">
                    <button
                        type="button"
                        class="btn-primary"
                        id="download-batch-pdf"
                    >
                        <i class="fas fa-file-pdf"></i>
                        Télécharger le rapport PDF
                    </button>
                </div>

                <h4>Qualité des données</h4>
            `;

            const qualityEntries = Object.entries(quality);

            if (qualityEntries.length > 0) {
                html += "<ul>";

                for (const [key, value] of qualityEntries) {
                    html += `
                        <li>
                            <strong>${escapeBatchHTML(key)} :</strong>
                            ${escapeBatchHTML(value)}
                        </li>
                    `;
                }

                html += "</ul>";
            } else {
                html += "<p>Aucune information de qualité disponible.</p>";
            }

            html += `
            <h4>Visualisations analytiques du lot</h4>

                <div class="batch-detail-charts-grid">

                    <div class="batch-detail-chart-card">
                        <h5>Répartition des diagnostics</h5>
                        <div class="batch-detail-chart-container">
                            <canvas id="history-diagnosis-chart"></canvas>
                        </div>
                    </div>

                    <div class="batch-detail-chart-card">
                        <h5>Comparaison des paramètres</h5>
                        <div class="batch-detail-chart-container">
                            <canvas id="history-parameters-chart"></canvas>
                        </div>
                    </div>

                    <div class="batch-detail-chart-card batch-detail-chart-wide">
                        <h5>Distribution des anomalies</h5>
                        <div class="batch-detail-chart-container">
                            <canvas id="history-anomalies-chart"></canvas>
                        </div>
                    </div>

                </div>
                <h4>Observations analysées (${results.length})</h4>

                <div class="history-table-container">
                    <table class="history-table">
                        <thead>
                            <tr>
                                <th>Ligne</th>
                                <th>Température</th>
                                <th>Pression</th>
                                <th>Vibration</th>
                                <th>Humidité</th>
                                <th>Diagnostic</th>
                                <th>Probabilité</th>
                            </tr>
                        </thead>
                        <tbody>
            `;

            html += results.map(result => {
                const prediction = Number(result.prediction);

                const diagnostic = prediction === 1
                    ? "Anomalie détectée"
                    : "Fonctionnement normal";

                const statusClass = prediction === 1
                    ? "anomaly"
                    : "normal";

                return `
                    <tr>
                        <td>${escapeBatchHTML(result.numero_ligne)}</td>
                        <td>${batchNumber(result.temperature)}</td>
                        <td>${batchNumber(result.pression)}</td>
                        <td>${batchNumber(result.vibration)}</td>
                        <td>${batchNumber(result.humidite)}</td>
                        <td>
                            <span class="history-status ${statusClass}">
                                ${diagnostic}
                            </span>
                        </td>
                        <td>
                            ${batchNumber(
                                Number(result.probabilite_anomalie) * 100
                            )} %
                        </td>
                    </tr>
                `;
            }).join("");

            html += `
                        </tbody>
                    </table>
                </div>
            `;

            batchDetailContent.innerHTML = html;
            const pdfButton = document.getElementById("download-batch-pdf");

                    if (pdfButton) {
                        pdfButton.addEventListener("click", () => {
                            telechargerRapportPDF(lotId);
                        });
                    }
            batchDetailContainer.hidden = false;
            refreshBatchIcons();
            requestAnimationFrame(() => {
            renderHistoryCharts(results);
            });

        } catch (error) {
            console.error("Erreur détails du lot :", error);

            showBatchStatus(
                error.message || "Impossible de consulter ce lot.",
                "error"
            );
        }
    }


    async function telechargerRapportPDF(lotId) {

    try {

        const response = await apiFetch(
            `${API_URL}/lots/${encodeURIComponent(lotId)}/rapport-pdf`
        );

        if (!response.ok) {

            const data = await response.json();

            throw new Error(
                data.detail || "Impossible de générer le rapport PDF."
            );
        }

        const blob = await response.blob();

        const url = URL.createObjectURL(blob);

        const lien = document.createElement("a");

        lien.href = url;

        lien.download = `SensorIQ_rapport_lot_${lotId}.pdf`;

        document.body.appendChild(lien);

        lien.click();

        lien.remove();

        setTimeout(() => {
            URL.revokeObjectURL(url);
        }, 1000);

    } catch (error) {

        console.error("Erreur téléchargement PDF :", error);

        showBatchStatus(
            error.message || "Impossible de télécharger le rapport PDF.",
            "error"
        );
    }
}
    // --------------------------------------------------
    // 12. EVENEMENTS
    // --------------------------------------------------

    batchFileInput.addEventListener(
        "change",
        handleBatchFileSelection
    );

    batchAnalyzeButton.addEventListener(
        "click",
        analyzeBatchFile
    );
    // --------------------------------------------------
    // EVENEMENTS DES BOUTONS D'EXPORTATION
    // --------------------------------------------------

    batchExportCsvButton.addEventListener(
        "click",
        exportBatchCSV
    );

    batchExportExcelButton.addEventListener(
        "click",
        exportBatchExcel
    );
    batchResetButton.addEventListener(
        "click",
        resetBatchAnalysis
    );

    batchHistoryRefresh.addEventListener(
        "click",
        loadBatchHistory
    );


    // --------------------------------------------------
// REPLI / DEVELOPPEMENT DE L'HISTORIQUE DES LOTS
// --------------------------------------------------

const batchHistoryToggle = document.getElementById(
    "batch-history-toggle"
);

const batchHistoryCollapsibleContent = document.getElementById(
    "batch-history-collapsible-content"
);

batchHistoryToggle.addEventListener("click", function() {

    const isExpanded =
        batchHistoryToggle.getAttribute("aria-expanded") === "true";

    batchHistoryCollapsibleContent.hidden = isExpanded;

    batchHistoryToggle.setAttribute(
        "aria-expanded",
        String(!isExpanded)
    );

    batchHistoryToggle.innerHTML = isExpanded
        ? '<i data-lucide="chevron-down"></i> Développer'
        : '<i data-lucide="chevron-up"></i> Réduire';

    if (window.lucide) {
        window.lucide.createIcons();
    }
});

// --------------------------------------------------
// REPLI / DEVELOPPEMENT DES AUTRES LISTES DE DONNEES
// --------------------------------------------------

function initialiserBoutonRepli(buttonId, contentId) {
    const button = document.getElementById(buttonId);
    const content = document.getElementById(contentId);
    if (!button || !content) return;

    button.addEventListener("click", () => {
        const expanded = button.getAttribute("aria-expanded") === "true";
        content.hidden = expanded;
        button.setAttribute("aria-expanded", String(!expanded));
        button.innerHTML = expanded
            ? '<i data-lucide="chevron-down"></i> Développer'
            : '<i data-lucide="chevron-up"></i> Réduire';

        if (window.lucide) {
            window.lucide.createIcons();
        }
    });
}

initialiserBoutonRepli(
    "batch-results-toggle",
    "batch-results-collapsible-content"
);
initialiserBoutonRepli(
    "execution-history-toggle",
    "execution-history-collapsible-content"
);
initialiserBoutonRepli(
    "admin-users-toggle",
    "admin-users-collapsible-content"
);


// --------------------------------------------------
// REPLI / DEVELOPPEMENT DES PANNEAUX PRINCIPAUX
// --------------------------------------------------
function initialiserPanneauxRepliables() {
    document.querySelectorAll(".panel").forEach((panel, index) => {
        const header = panel.querySelector(":scope > .panel-header");
        if (!header || header.querySelector(".panel-collapse-toggle")) return;

        const content = document.createElement("div");
        content.className = "panel-collapsible-content";
        content.id = `panel-collapsible-${index + 1}`;

        while (header.nextSibling) {
            content.appendChild(header.nextSibling);
        }
        panel.appendChild(content);

        const button = document.createElement("button");
        button.type = "button";
        button.className = "panel-collapse-toggle";
        button.setAttribute("aria-expanded", "true");
        button.setAttribute("aria-controls", content.id);
        button.innerHTML = '<i data-lucide="chevron-up"></i><span>Réduire</span>';
        button.addEventListener("click", () => {
            const expanded = button.getAttribute("aria-expanded") === "true";
            content.hidden = expanded;
            button.setAttribute("aria-expanded", String(!expanded));
            button.innerHTML = expanded
                ? '<i data-lucide="chevron-down"></i><span>Développer</span>'
                : '<i data-lucide="chevron-up"></i><span>Réduire</span>';
            if (window.lucide) window.lucide.createIcons();
        });

        header.appendChild(button);
    });

    if (window.lucide) window.lucide.createIcons();
}

initialiserPanneauxRepliables();

    // Pagination de l'historique des lots

    batchHistoryPageSize.addEventListener("change", function() {
        batchHistoryPageSizeValue = Number(
            batchHistoryPageSize.value
        );

        currentBatchHistoryPage = 1;

        displayBatchHistory();
    });

    batchHistoryPrevPage.addEventListener("click", function() {
        if (currentBatchHistoryPage > 1) {
            currentBatchHistoryPage--;

            displayBatchHistory();
        }
    });

    batchHistoryNextPage.addEventListener("click", function() {
        const totalPages = Math.ceil(
            batchHistoryData.length / batchHistoryPageSizeValue
        );

        if (currentBatchHistoryPage < totalPages) {
            currentBatchHistoryPage++;

            displayBatchHistory();
        }
    });

    batchHistoryTableBody.addEventListener("click", event => {
        const button = event.target.closest(".batch-detail-button");

        if (!button) return;

        const lotId = button.dataset.lotId;

        if (lotId) {
            loadBatchDetails(lotId);
        }
    });

    batchDetailClose.addEventListener("click", () => {
        batchDetailContainer.hidden = true;
    });

    // Actualisation lorsque l'utilisateur ouvre l'historique des lots.

    document.querySelectorAll('.nav-link[href="#historique-lots"]')
        .forEach(link => {
            link.addEventListener("click", loadBatchHistory);
        });


    // --------------------------------------------------
    // HISTORIQUE DES EXECUTIONS CENTRALES
    // --------------------------------------------------

    const executionHistoryCount = document.getElementById(
        "execution-history-count"
    );
    const executionHistoryTableBody = document.getElementById(
        "execution-history-table-body"
    );
    const executionHistoryRefresh = document.getElementById(
        "execution-history-refresh"
    );
    const executionHistoryPageSize = document.getElementById(
        "execution-history-page-size"
    );
    const executionHistoryPaginationInfo = document.getElementById(
        "execution-history-pagination-info"
    );
    const executionHistoryPageNumber = document.getElementById(
        "execution-history-page-number"
    );
    const executionHistoryPrevPage = document.getElementById(
        "execution-history-prev-page"
    );
    const executionHistoryNextPage = document.getElementById(
        "execution-history-next-page"
    );

    let executionHistoryCurrentPage = 1;
    let executionHistoryPageSizeValue = 10;
    let executionHistoryTotal = 0;

    function escapeExecutionHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]);
    }

    function formatExecutionDate(value) {
        if (!value) return "?";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return String(value);
        }

        return date.toLocaleString("fr-FR");
    }

    function executionStatusLabel(status) {
        const labels = {
            terminee: "Terminée",
            echouee: "Échouée",
            en_cours: "En cours"
        };

        return labels[status] || status || "Inconnu";
    }

    async function loadExecutionHistory() {
        executionHistoryCount.textContent =
            "Chargement des exécutions...";

        executionHistoryTableBody.innerHTML = `
            <tr>
                <td colspan="8">Chargement des exécutions...</td>
            </tr>
        `;

        const offset =
            (executionHistoryCurrentPage - 1) *
            executionHistoryPageSizeValue;

        try {
            const response = await apiFetch(
                `${API_URL}/executions?limite=${executionHistoryPageSizeValue}&offset=${offset}`
            );

            if (!response.ok) {
                throw new Error(
                    `Erreur HTTP ${response.status} lors du chargement.`
                );
            }

            const resultat = await response.json();

            executionHistoryTotal = Number(resultat.total || 0);

            displayExecutionHistory(resultat.executions || []);

        } catch (error) {
            console.error(
                "Erreur historique des exécutions :",
                error
            );

            executionHistoryCount.textContent =
                "Erreur lors du chargement de l'historique.";

            executionHistoryTableBody.innerHTML = `
                <tr>
                    <td colspan="8">
                        ${escapeExecutionHTML(error.message)}
                    </td>
                </tr>
            `;

            executionHistoryPaginationInfo.textContent =
                "Données indisponibles";
            executionHistoryPageNumber.textContent = "Page ?";
            executionHistoryPrevPage.disabled = true;
            executionHistoryNextPage.disabled = true;
        }
    }

    function displayExecutionHistory(executions) {
        const totalPages = Math.max(
            1,
            Math.ceil(
                executionHistoryTotal /
                executionHistoryPageSizeValue
            )
        );

        const debut = executionHistoryTotal === 0
            ? 0
            : (executionHistoryCurrentPage - 1) *
                executionHistoryPageSizeValue + 1;

        const fin = Math.min(
            executionHistoryCurrentPage *
                executionHistoryPageSizeValue,
            executionHistoryTotal
        );

        executionHistoryCount.textContent =
            `${executionHistoryTotal} exécution(s) enregistrée(s).`;

        executionHistoryPaginationInfo.textContent =
            `Affichage de ${debut} ? ${fin} sur ${executionHistoryTotal} exécution(s)`;

        executionHistoryPageNumber.textContent =
            `Page ${executionHistoryCurrentPage} / ${totalPages}`;

        executionHistoryPrevPage.disabled =
            executionHistoryCurrentPage <= 1;

        executionHistoryNextPage.disabled =
            executionHistoryCurrentPage >= totalPages;

        if (executions.length === 0) {
            executionHistoryTableBody.innerHTML = `
                <tr>
                    <td colspan="8">
                        Aucune exécution enregistrée pour le moment.
                    </td>
                </tr>
            `;
            return;
        }

        executionHistoryTableBody.innerHTML = executions.map(execution => {
            const id = Number(execution.id);
            const statut = execution.statut || "";
            const type = execution.type_analyse ||
                execution.type ||
                execution.type_execution ||
                "?";
            const fichierSource = execution.nom_fichier ||
                execution.fichier_source ||
                execution.nom_source ||
                "?";
            const dateDebut = formatExecutionDate(
                execution.date_debut
            );
            const dateFin = formatExecutionDate(
                execution.date_fin
            );

            const statistiques = execution.statistiques || {};
            const nombreObservations =
                execution.nombre_observations ??
                statistiques.nombre_observations ??
                statistiques.nombre_lignes ??
                "?";

            const boutonRapport = statut === "terminee"
                ? `
                    <button
                        type="button"
                        class="btn-secondary execution-download-button"
                        data-execution-id="${id}"
                    >
                        <i data-lucide="file-down"></i>
                        Télécharger
                    </button>
                `
                : '<span class="form-note">Non disponible</span>';

            return `
                <tr>
                    <td>${escapeExecutionHTML(id)}</td>
                    <td>${escapeExecutionHTML(type)}</td>
                    <td>${escapeExecutionHTML(fichierSource)}</td>
                    <td>${escapeExecutionHTML(dateDebut)}</td>
                    <td>${escapeExecutionHTML(dateFin)}</td>
                    <td>
                        <span class="status-badge">
                            ${escapeExecutionHTML(
                                executionStatusLabel(statut)
                            )}
                        </span>
                    </td>
                    <td>${escapeExecutionHTML(nombreObservations)}</td>
                    <td>${boutonRapport}</td>
                </tr>
            `;
        }).join("");

        if (window.lucide) {
            window.lucide.createIcons();
        }
    }

    async function downloadExecutionReport(executionId, button) {
        const texteInitial = button.innerHTML;

        button.disabled = true;
        button.textContent = "Génération...";

        try {
            const response = await apiFetch(
                `${API_URL}/executions/${executionId}/rapport-pdf`
            );

            if (!response.ok) {
                let message =
                    `Erreur HTTP ${response.status} lors du téléchargement.`;

                try {
                    const erreur = await response.json();
                    message = erreur.detail || message;
                } catch (_) {
                    // Conserver le message HTTP par défaut.
                }

                throw new Error(message);
            }

            const blob = await response.blob();

            if (
                blob.size === 0 ||
                blob.type !== "application/pdf"
            ) {
                throw new Error(
                    "Le serveur n'a pas retourné un fichier PDF valide."
                );
            }

            const disposition =
                response.headers.get("Content-Disposition") || "";

            const correspondance = disposition.match(
                /filename\*?=(?:UTF-8''|")?([^";]+)/i
            );

            const nomFichier = correspondance
                ? decodeURIComponent(
                    correspondance[1].replace(/"/g, "").trim()
                )
                : `SensorIQ_execution_${executionId}.pdf`;

            const url = URL.createObjectURL(blob);
            const lien = document.createElement("a");

            lien.href = url;
            lien.download = nomFichier;

            document.body.appendChild(lien);
            lien.click();
            lien.remove();

            URL.revokeObjectURL(url);

        } catch (error) {
            console.error(
                "Erreur téléchargement rapport d'exécution :",
                error
            );

            executionHistoryCount.textContent =
                `Téléchargement impossible : ${error.message}`;

        } finally {
            button.disabled = false;
            button.innerHTML = texteInitial;

            if (window.lucide) {
                window.lucide.createIcons();
            }
        }
    }

    executionHistoryRefresh.addEventListener(
        "click",
        () => {
            executionHistoryCurrentPage = 1;
            loadExecutionHistory();
        }
    );

    executionHistoryPageSize.addEventListener(
        "change",
        () => {
            executionHistoryPageSizeValue = Number(
                executionHistoryPageSize.value
            );
            executionHistoryCurrentPage = 1;
            loadExecutionHistory();
        }
    );

    executionHistoryPrevPage.addEventListener(
        "click",
        () => {
            if (executionHistoryCurrentPage > 1) {
                executionHistoryCurrentPage--;
                loadExecutionHistory();
            }
        }
    );

    executionHistoryNextPage.addEventListener(
        "click",
        () => {
            const totalPages = Math.ceil(
                executionHistoryTotal /
                executionHistoryPageSizeValue
            );

            if (executionHistoryCurrentPage < totalPages) {
                executionHistoryCurrentPage++;
                loadExecutionHistory();
            }
        }
    );

    executionHistoryTableBody.addEventListener(
        "click",
        event => {
            const button = event.target.closest(
                ".execution-download-button"
            );

            if (!button) return;

            const executionId = Number(
                button.dataset.executionId
            );

            if (Number.isInteger(executionId) && executionId > 0) {
                downloadExecutionReport(executionId, button);
            }
        }
    );

    document.querySelectorAll(
        '.nav-link[href="#historique-executions"]'
    ).forEach(link => {
        link.addEventListener(
            "click",
            loadExecutionHistory
        );
    });

    // --------------------------------------------------
    // PREPARATION AUTOMATIQUE DES DONNEES
    // --------------------------------------------------

    const prepFile = document.getElementById("prep-file");
    const prepRun = document.getElementById("prep-run");
    const prepStatus = document.getElementById("prep-status");
    const prepOutput = document.getElementById("prep-output");

    function prepEscape(value) {
        return String(value ?? "").replace(/[&<>"']/g, char => ({
            "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
        })[char]);
    }

    function prepShowStatus(message, error = false) {
        prepStatus.hidden = false;
        prepStatus.textContent = message;
        prepStatus.style.color = error ? "#b42318" : "";
    }

    if (prepRun && prepFile) {
        prepRun.addEventListener("click", async () => {
            if (!prepFile.files.length) {
                prepShowStatus("Sélectionnez d'abord un fichier.", true);
                return;
            }

            const form = new FormData();
            form.append("fichier", prepFile.files[0]);
            form.append("methode_numerique", document.getElementById("prep-numeric").value);
            form.append("methode_categorielle", document.getElementById("prep-category").value);
            form.append("methode_temporelle", document.getElementById("prep-temporal").value);
            form.append("normalisation", document.getElementById("prep-scaling").value);

            prepRun.disabled = true;
            prepShowStatus("Préparation et calcul des statistiques en cours...");
            prepOutput.hidden = true;

            try {
                const response = await apiFetch(`${API_URL}/preparer`, {
                    method: "POST",
                    body: form
                });
                const result = await response.json();
                if (!response.ok) {
                    throw new Error(result.detail || "La préparation a échoué.");
                }

                const profileRows = result.profil_preparation.map(item => `
                    <tr>
                        <td>${prepEscape(item.colonne)}</td>
                        <td>${prepEscape(item.type)}</td>
                        <td>${item.manquants_avant}</td>
                        <td>${item.manquants_apres}</td>
                        <td>${prepEscape(item.methode)}</td>
                    </tr>`).join("");

                const statRows = Object.keys(result.statistiques_avant).map(name => {
                    const before = result.statistiques_avant[name];
                    const after = result.statistiques_apres[name] || {};
                    const metrics = ["moyenne", "mediane", "ecart_type", "minimum",
                                     "maximum", "modalite_dominante", "modalites_uniques"];
                    return `<tr>
                        <td>${prepEscape(name)}</td>
                        <td>${prepEscape(before.type)}</td>
                        ${metrics.map(key => `<td>${prepEscape(before[key] ?? "—")}</td><td>${prepEscape(after[key] ?? "—")}</td>`).join("")}
                        <td>${before.manquantes}</td>
                        <td>${after.manquantes}</td>
                    </tr>`;
                }).join("");
                const statHeaders = ["Moyenne", "Médiane", "Écart-type", "Minimum",
                                     "Maximum", "Mode", "Modalités uniques"];
                const tableStyle = "width:100%;border-collapse:collapse;text-align:left;";
                prepOutput.querySelector("#prep-profile").innerHTML = `
                    <table style="${tableStyle}">
                        <thead><tr><th>Variable</th><th>Type</th><th>Manquants avant</th><th>Après</th><th>Méthode</th></tr></thead>
                        <tbody>${profileRows}</tbody>
                    </table>`;
                prepOutput.querySelector("#prep-statistics").innerHTML = `
                    <table style="${tableStyle}">
                        <thead><tr><th>Variable</th><th>Type</th>${statHeaders.map(label => `<th>${label} avant</th><th>${label} après</th>`).join("")}<th>Manquants avant</th><th>Après</th></tr></thead>
                        <tbody>${statRows}</tbody>
                    </table>`;
                document.getElementById("prep-preview").textContent =
                    JSON.stringify(result.apercu_prepare, null, 2);
                document.getElementById("prep-warning").textContent =
                    result.avertissement_ml;
                prepOutput.hidden = false;
                prepShowStatus(
                    `Préparation terminée : ${result.nombre_observations} observations et ${result.nombre_colonnes} variables.`
                );
            } catch (error) {
                prepShowStatus(error.message, true);
            } finally {
                prepRun.disabled = false;
            }
        });
    }

    // --------------------------------------------------
    // ENTRAINEMENT ET VERSIONNEMENT DES MODELES
    // --------------------------------------------------
    const trainFile = document.getElementById("train-file");
    const trainRun = document.getElementById("train-run");
    const trainStatus = document.getElementById("train-status");
    const trainOutput = document.getElementById("train-output");
    const modelsRegistry = document.getElementById("models-registry");
    const modelsRefresh = document.getElementById("models-refresh");

    function trainShowStatus(message, error = false) {
        trainStatus.hidden = false;
        trainStatus.textContent = message;
        trainStatus.style.color = error ? "#b42318" : "";
    }

    async function loadModelsRegistry() {
        if (!modelsRegistry) return;
        try {
            const response = await apiFetch(`${API_URL}/modeles`);
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Chargement des versions impossible.");
            if (!data.modeles.length) {
                modelsRegistry.innerHTML = "<p>Aucune version entraînée depuis l'application.</p>";
                return;
            }
            const rows = data.modeles.map(model => `
                <tr>
                    <td>${prepEscape(model.version)}</td>
                    <td>${prepEscape(model.nom_algorithme)}</td>
                    <td>${prepEscape(model.cible)}</td>
                    <td>${model["observations_entraînement"] ?? "—"}</td>
                    <td>${model.observations_test ?? "—"}</td>
                    <td>${Number(model.metriques.accuracy).toFixed(3)}</td>
                    <td>${Number(model.metriques.recall).toFixed(3)}</td>
                    <td>${Number(model.metriques.f1).toFixed(3)}</td>
                </tr>`).join("");
            modelsRegistry.innerHTML = `
                <table style="width:100%;border-collapse:collapse;text-align:left;">
                    <thead><tr><th>Version</th><th>Modèle</th><th>Cible</th><th>Train</th><th>Test</th><th>Accuracy</th><th>Recall</th><th>F1</th></tr></thead>
                    <tbody>${rows}</tbody>
                </table>`;
        } catch (error) {
            modelsRegistry.textContent = error.message;
        }
    }

    if (trainRun && trainFile) {
        trainRun.addEventListener("click", async () => {
            if (!trainFile.files.length) {
                trainShowStatus("Sélectionnez un fichier de données.", true);
                return;
            }
            const cible = document.getElementById("train-target").value.trim();
            if (!cible) {
                trainShowStatus("Indiquez le nom de la colonne cible.", true);
                return;
            }
            const algorithmes = Array.from(document.querySelectorAll('input[name="train-algorithm"]:checked')).map(input => input.value);
            if (!algorithmes.length) {
                trainShowStatus("Sélectionnez au moins un algorithme.", true);
                return;
            }
            const featuresText = document.getElementById("train-features").value.trim();
            const variables = featuresText ? featuresText.split(",").map(item => item.trim()).filter(Boolean) : null;
            const form = new FormData();
            form.append("fichier", trainFile.files[0]);
            form.append("cible", cible);
            form.append("variables", JSON.stringify(variables));
            form.append("algorithmes", JSON.stringify(algorithmes));
            form.append("taille_test", document.getElementById("train-test-size").value);
            form.append("max_iter", document.getElementById("train-max-iter").value);
            form.append("n_estimators", document.getElementById("train-estimators").value);
            form.append("max_depth", document.getElementById("train-max-depth").value);

            trainRun.disabled = true;
            trainOutput.hidden = true;
            trainShowStatus("Entraînement, prétraitement et évaluation en cours...");
            try {
                const response = await apiFetch(`${API_URL}/entrainer`, { method: "POST", body: form });
                const result = await response.json();
                if (!response.ok) throw new Error(result.detail || "L'entraînement a échoué.");
                const rows = result.resultats.map(model => `
                    <tr>
                        <td>${prepEscape(model.nom_algorithme)}</td>
                        <td>${Number(model.metriques.accuracy).toFixed(4)}</td>
                        <td>${Number(model.metriques.precision).toFixed(4)}</td>
                        <td>${Number(model.metriques.recall).toFixed(4)}</td>
                        <td>${Number(model.metriques.f1).toFixed(4)}</td>
                        <td>${prepEscape(model.version)}</td>
                    </tr>`).join("");
                document.getElementById("train-results").innerHTML = `
                    <p>${result.observations_entrainement} observations d'entraînement · ${result.observations_test} observations de test · ${result.observations_exclues_cible_manquante} ligne(s) exclue(s) pour cible manquante.</p>
                    <table style="width:100%;border-collapse:collapse;text-align:left;">
                        <thead><tr><th>Modèle</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1-score</th><th>Version</th></tr></thead>
                        <tbody>${rows}</tbody>
                    </table>`;
                trainOutput.hidden = false;
                trainShowStatus(`Entraînement terminé : ${result.resultats.length} modèle(s) versionné(s).`);
                await loadModelsRegistry();
            } catch (error) {
                trainShowStatus(error.message, true);
            } finally {
                trainRun.disabled = false;
            }
        });
    }
    if (modelsRefresh) modelsRefresh.addEventListener("click", loadModelsRegistry);
    document.addEventListener("sensoriq:authenticated", loadModelsRegistry);

    // PREDICTION AVEC UNE VERSION SUPERVISÉE ENREGISTRÉE
    let supervisedPredictionData = null;
    let supervisedPredictionPage = 1;
    const supervisedPredictionPageSize = 25;

    function predictionColumns(rows) {
        const technical = new Set([
            "prediction", "probabilite_maximale", "probabilite_classe_0",
            "probabilite_classe_1", "probabilite_anomalie", "score_anomalie",
            "detection", "numero_ligne"
        ]);
        const keys = [...new Set(rows.flatMap(row => Object.keys(row || {})))];
        return keys.filter(key => !technical.has(key.toLowerCase()));
    }

    function predictionLabel(value) {
        const n = Number(value);
        if (n === 0) return "Normale";
        if (n === 1) return "Anormale";
        return String(value ?? "Non déterminée");
    }

    function predictionExportRows(rows, columns) {
        return rows.map((row, index) => {
            const item = {"N°": row.numero_ligne ?? index + 1};
            columns.forEach(key => { item[key] = row[key] ?? ""; });
            item["Classe prédite"] = predictionLabel(row.prediction);
            item["Probabilité classe 0"] = row.probabilite_classe_0 ?? "";
            item["Probabilité classe 1"] = row.probabilite_classe_1 ?? "";
            item["Probabilité maximale"] = row.probabilite_maximale ?? "";
            return item;
        });
    }

    function exportSupervisedPrediction(format) {
        if (!supervisedPredictionData?.resultats?.length) return;
        const rows = supervisedPredictionData.resultats;
        const columns = predictionColumns(rows);
        const exportRows = predictionExportRows(rows, columns);
        const filename = "SensorIQ_predictions_supervisees";
        if (format === "csv") {
            const headers = Object.keys(exportRows[0]);
            const content = [headers, ...exportRows.map(row => headers.map(h => row[h]))]
                .map(row => row.map(value => `"${String(value ?? "").replace(/"/g, '""')}"`).join(";"))
                .join("\r\n");
            const blob = new Blob(["\uFEFF" + content], {type:"text/csv;charset=utf-8;"});
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url; link.download = `${filename}.csv`;
            document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
            return;
        }
        if (typeof XLSX === "undefined") {
            const status = document.getElementById("predict-status");
            status.hidden = false;
            status.textContent = "La bibliothèque Excel n'est pas disponible. Vérifiez votre connexion puis rechargez la page.";
            status.style.color = "#b42318";
            return;
        }
        const worksheet = XLSX.utils.json_to_sheet(exportRows);
        worksheet["!cols"] = Object.keys(exportRows[0]).map(key => ({wch: Math.min(30, Math.max(14, key.length + 3))}));
        const workbook = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(workbook, worksheet, "Prédictions");
        XLSX.writeFile(workbook, `${filename}.xlsx`);
    }

    function renderSupervisedPrediction() {
        const output = document.getElementById("predict-output");
        const payload = supervisedPredictionData;
        const rows = Array.isArray(payload?.resultats) ? payload.resultats : [];
        if (!rows.length) {
            output.innerHTML = `<p class="form-note">La prédiction ne contient aucune observation exploitable.</p><details><summary>Détails techniques — JSON brut</summary><pre>${prepEscape(JSON.stringify(payload, null, 2))}</pre></details>`;
            output.hidden = false;
            return;
        }
        const normal = rows.filter(row => Number(row.prediction) === 0).length;
        const abnormal = rows.filter(row => Number(row.prediction) === 1).length;
        const rate = rows.length ? (abnormal / rows.length * 100) : 0;
        const columns = predictionColumns(rows);
        const state = {filter:"all", query:"", page:1};
        const esc = value => prepEscape(value);
        const card = (value, label) => `<div style="background:var(--surface-secondary,#f5f6f8);border:1px solid var(--border,#e5e7eb);border-radius:12px;padding:15px;min-width:130px;flex:1"><div style="font-size:1.55rem;font-weight:700">${value}</div><div style="font-size:.82rem;color:var(--text-secondary,#667085)">${label}</div></div>`;
        output.innerHTML = `
          <div style="display:flex;flex-wrap:wrap;gap:12px;margin:18px 0">
            ${card(rows.length,"Observations analysées")}${card(normal,"Normales")}${card(abnormal,"Anormales")}${card(rate.toFixed(1)+" %","Taux d'anomalies")}
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:16px 0">
            <label style="min-width:180px;flex:1">Filtrer les résultats
              <select id="predict-filter" class="form-control"><option value="all">Toutes les observations</option><option value="0">Normales uniquement</option><option value="1">Anormales uniquement</option></select>
            </label>
            <label style="min-width:200px;flex:2">Rechercher
              <input id="predict-search" class="form-control" type="search" placeholder="Rechercher une valeur ou une variable…">
            </label>
            <button type="button" class="btn-secondary" id="predict-export-csv">Exporter CSV</button>
            <button type="button" class="btn-secondary" id="predict-export-xlsx">Exporter Excel</button>
          </div>
          <p id="predict-table-count" class="form-note"></p>
          <div style="overflow-x:auto;border:1px solid var(--border,#e5e7eb);border-radius:10px">
            <table style="width:100%;border-collapse:collapse;text-align:left;white-space:nowrap">
              <thead id="predict-table-head"></thead><tbody id="predict-table-body"></tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:flex-end;gap:12px;margin:12px 0">
            <button type="button" class="btn-secondary" id="predict-prev">Précédent</button><span id="predict-page-info"></span><button type="button" class="btn-secondary" id="predict-next">Suivant</button>
          </div>
          <details style="margin-top:18px"><summary style="cursor:pointer;font-weight:600">Détails techniques — JSON brut</summary><pre style="max-height:360px;overflow:auto;white-space:pre-wrap;background:var(--surface-secondary,#f5f6f8);padding:12px;border-radius:8px">${esc(JSON.stringify(payload, null, 2))}</pre></details>`;

        const head = output.querySelector("#predict-table-head");
        const body = output.querySelector("#predict-table-body");
        const count = output.querySelector("#predict-table-count");
        const pageInfo = output.querySelector("#predict-page-info");
        function drawTable() {
            let filtered = rows.filter(row => state.filter === "all" || String(row.prediction) === state.filter);
            if (state.query) {
                const q = state.query.toLocaleLowerCase();
                filtered = filtered.filter(row => Object.entries(row).some(([key, value]) => `${key} ${value}`.toLocaleLowerCase().includes(q)));
            }
            const pages = Math.max(1, Math.ceil(filtered.length / supervisedPredictionPageSize));
            state.page = Math.min(state.page, pages);
            const visible = filtered.slice((state.page - 1) * supervisedPredictionPageSize, state.page * supervisedPredictionPageSize);
            const headers = [...columns, "Classe prédite", "Probabilité classe 0", "Probabilité classe 1", "Probabilité maximale"];
            head.innerHTML = `<tr>${headers.map(h => `<th style="padding:10px;border-bottom:1px solid var(--border,#e5e7eb)">${esc(h)}</th>`).join("")}</tr>`;
            body.innerHTML = visible.length ? visible.map(row => {
                const pred = Number(row.prediction);
                const cells = columns.map(key => `<td style="padding:9px;border-bottom:1px solid var(--border,#e5e7eb)">${esc(row[key] ?? "—")}</td>`);
                cells.push(`<td style="padding:9px;border-bottom:1px solid var(--border,#e5e7eb);font-weight:600;color:${pred === 1 ? "#b42318" : "#067647"}">${esc(predictionLabel(row.prediction))}</td>`);
                ["probabilite_classe_0","probabilite_classe_1","probabilite_maximale"].forEach(key => {
                    const value = Number(row[key]);
                    cells.push(`<td style="padding:9px;border-bottom:1px solid var(--border,#e5e7eb)">${Number.isFinite(value) ? (value * 100).toFixed(1) + " %" : "—"}</td>`);
                });
                return `<tr>${cells.join("")}</tr>`;
            }).join("") : `<tr><td colspan="${headers.length}" style="padding:16px;text-align:center">Aucun résultat correspondant.</td></tr>`;
            count.textContent = `${filtered.length} observation(s) affichée(s) sur ${rows.length}. Les exports contiennent toujours les ${rows.length} observations.`;
            pageInfo.textContent = `Page ${state.page} / ${pages}`;
            output.querySelector("#predict-prev").disabled = state.page <= 1;
            output.querySelector("#predict-next").disabled = state.page >= pages;
        }
        output.querySelector("#predict-filter").addEventListener("change", event => {state.filter=event.target.value;state.page=1;drawTable();});
        output.querySelector("#predict-search").addEventListener("input", event => {state.query=event.target.value.trim();state.page=1;drawTable();});
        output.querySelector("#predict-prev").addEventListener("click", () => {state.page--;drawTable();});
        output.querySelector("#predict-next").addEventListener("click", () => {state.page++;drawTable();});
        output.querySelector("#predict-export-csv").addEventListener("click", () => exportSupervisedPrediction("csv"));
        output.querySelector("#predict-export-xlsx").addEventListener("click", () => exportSupervisedPrediction("xlsx"));
        drawTable();
        output.hidden = false;
    }

    const predictRun = document.getElementById("predict-run");
    if (predictRun) {
        predictRun.addEventListener("click", async () => {
            const version = document.getElementById("predict-version").value.trim();
            const file = document.getElementById("predict-file").files[0];
            const status = document.getElementById("predict-status");
            const output = document.getElementById("predict-output");
            const show = (message, error = false) => { status.hidden = false; status.textContent = message; status.style.color = error ? "#b42318" : ""; };
            if (!version || !file) { show("Indiquez une version et sélectionnez un fichier.", true); return; }
            const form = new FormData(); form.append("fichier", file);
            predictRun.disabled = true; output.hidden = true; show("Prédictions en cours...");
            try {
                const response = await apiFetch(`${API_URL}/predire-modele/${encodeURIComponent(version)}`, { method: "POST", body: form });
                const result = await response.json();
                if (!response.ok) throw new Error(result.detail || "La prédiction a échoué.");
                if (!Array.isArray(result.resultats)) throw new Error("La réponse de l'API ne contient pas de tableau de résultats valide.");
                supervisedPredictionData = result;
                supervisedPredictionPage = 1;
                renderSupervisedPrediction();
                show(`Prédiction terminée : ${result.nombre_observations ?? result.resultats.length} observation(s).`);
            } catch (error) { show(error.message, true); }
            finally { predictRun.disabled = false; }
        });
    }

    
    // DETECTION NON SUPERVISEE — ISOLATION FOREST
    // --------------------------------------------------
    const iforestFile = document.getElementById("iforest-file");
    const iforestRun = document.getElementById("iforest-run");
    const iforestStatus = document.getElementById("iforest-status");
    const iforestOutput = document.getElementById("iforest-output");
    const iforestRegistry = document.getElementById("iforest-registry");

    const iforestFeaturePanel = document.getElementById("iforest-feature-panel");
    const iforestFeatureList = document.getElementById("iforest-feature-list");
    const iforestFeatureSummary = document.getElementById("iforest-feature-summary");
    const iforestSelectAll = document.getElementById("iforest-select-all");
    const iforestDeselectAll = document.getElementById("iforest-deselect-all");
    const iforestModeInputs = document.querySelectorAll('input[name="iforest-mode"]');

    let iforestAvailableColumns = [];
    let iforestInspectionSignature = null;
    let iforestInspectionRequest = 0;

    function iforestMessage(message, error = false) {
        iforestStatus.hidden = false;
        iforestStatus.textContent = message;
        iforestStatus.style.color = error ? "#b42318" : "";
    }

    const fileSignature = file =>
        file ? `${file.name}|${file.size}|${file.lastModified}` : null;

    function getIforestMode() {
        return document.querySelector('input[name="iforest-mode"]:checked')?.value || "auto";
    }

    function getIforestSelectedVariables() {
        return [...iforestFeatureList.querySelectorAll(
            'input[name="iforest-variable"]:checked'
        )].map(input => input.value);
    }

    function updateIforestSelectionSummary() {
        const total = iforestAvailableColumns.length;
        const selected = getIforestSelectedVariables().length;

        iforestFeatureSummary.textContent =
            `${selected} variable(s) sélectionnée(s) sur ${total} disponible(s).`;
    }

    function renderIforestColumns(columns) {
        iforestAvailableColumns = Array.isArray(columns) ? columns : [];
        iforestFeatureList.innerHTML = "";

        if (!iforestAvailableColumns.length) {
            iforestFeatureSummary.textContent =
                "Aucune variable numérique ou booléenne exploitable n'a été détectée.";
            iforestRun.disabled = true;
            return;
        }

        const targetCandidates = iforestAvailableColumns
            .filter(column =>
                /^(anomalie|anomaly|classe|class|label|cible|target|y)$/i.test(column.nom)
            );

        iforestFeatureList.innerHTML = iforestAvailableColumns.map((column, index) => `
            <label style="display:flex;align-items:flex-start;gap:9px;padding:10px;border:1px solid #e2e8f0;border-radius:8px;">
                <input
                    type="checkbox"
                    name="iforest-variable"
                    value="${prepEscape(column.nom)}"
                    checked
                    style="margin-top:3px;"
                >
                <span style="min-width:0;">
                    <strong style="display:block;overflow-wrap:anywhere;">
                        ${prepEscape(column.nom)}
                    </strong>
                    <small style="display:block;color:#64748b;">
                        ${prepEscape(column.type)}
                        · ${column.valeurs_manquantes} valeur(s) manquante(s)
                    </small>
                </span>
            </label>
        `).join("");

        updateIforestSelectionSummary();

        if (targetCandidates.length) {
            iforestFeatureSummary.innerHTML =
                `<strong style="color:#b54708;">Attention :</strong> certaines colonnes ont un nom pouvant correspondre à une cible ou à une étiquette : ${targetCandidates.map(c => prepEscape(c.nom)).join(", ")}. Ne les sélectionnez pas si elles contiennent déjà les classes normales/anormales.`;
        }

        iforestRun.disabled = false;
    }

    async function inspectIforestFile(file) {
        if (!file) return;

        const requestId = ++iforestInspectionRequest;
        const signature = fileSignature(file);

        iforestRun.disabled = true;
        iforestOutput.hidden = true;
        iforestAvailableColumns = [];
        iforestInspectionSignature = null;
        iforestFeatureList.innerHTML = "";
        iforestFeatureSummary.textContent = "Inspection des colonnes en cours...";

        iforestMessage("Analyse du fichier et identification des variables compatibles...");

        const form = new FormData();
        form.append("fichier", file);

        try {
            const response = await apiFetch(`${API_URL}/inspecter-colonnes`, {
                method: "POST",
                body: form
            });

            const result = await response.json();

            if (requestId !== iforestInspectionRequest) return;

            if (!response.ok) {
                throw new Error(result.detail || "Impossible d'inspecter les colonnes.");
            }

            if (result.statut !== "inspection_reussie") {
                throw new Error("La réponse d'inspection est invalide.");
            }

            if (fileSignature(iforestFile.files[0]) !== signature) return;

            iforestInspectionSignature = signature;
            renderIforestColumns(result.colonnes_compatibles || []);

            const excludedCount = (result.colonnes_exclues || []).length;

            iforestMessage(
                `Inspection terminée : ${result.nombre_observations} observations, ${iforestAvailableColumns.length} variable(s) compatible(s), ${excludedCount} colonne(s) exclue(s).`
            );

            if (!iforestAvailableColumns.length) {
                iforestMessage(
                    "Aucune variable compatible avec Isolation Forest n'a été trouvée.",
                    true
                );
            }

        } catch (error) {
            if (requestId !== iforestInspectionRequest) return;

            iforestFeatureSummary.textContent = error.message;
            iforestMessage(error.message, true);
            iforestRun.disabled = true;
        }
    }

    // Inspection automatique à chaque sélection de fichier.
    if (iforestFile) {
        iforestFile.addEventListener("change", () => {
            const file = iforestFile.files[0];

            latestIforestResult = null;
            latestIforestFileSignature = null;

            iforestOutput.hidden = true;

            if (!file) {
                iforestInspectionRequest++;
                iforestInspectionSignature = null;
                iforestAvailableColumns = [];
                iforestFeatureList.innerHTML = "";
                iforestFeatureSummary.textContent =
                    "Sélectionnez un fichier pour détecter les variables disponibles.";
                iforestRun.disabled = true;
                return;
            }

            inspectIforestFile(file);
        });
    }

    // Gestion du mode automatique ou manuel.
    iforestModeInputs.forEach(input => {
        input.addEventListener("change", () => {
            const manualMode = getIforestMode() === "manual";

            iforestFeaturePanel.hidden = !manualMode;

            if (manualMode && iforestAvailableColumns.length) {
                updateIforestSelectionSummary();
            }
        });
    });

    // Gestion de la sélection individuelle.
    iforestFeatureList.addEventListener("change", event => {
        if (event.target.matches('input[name="iforest-variable"]')) {
            updateIforestSelectionSummary();
        }
    });

    // Tout sélectionner.
    iforestSelectAll.addEventListener("click", () => {
        iforestFeatureList.querySelectorAll(
            'input[name="iforest-variable"]'
        ).forEach(input => {
            input.checked = true;
        });

        updateIforestSelectionSummary();
    });

    // Tout désélectionner.
    iforestDeselectAll.addEventListener("click", () => {
        iforestFeatureList.querySelectorAll(
            'input[name="iforest-variable"]'
        ).forEach(input => {
            input.checked = false;
        });

        updateIforestSelectionSummary();
    });

    async function loadIforestRegistry() {
        if (!iforestRegistry) return;

        try {
            const response = await apiFetch(`${API_URL}/modeles-non-supervises`);
            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Chargement du registre impossible.");
            }

            if (!data.modeles.length) {
                iforestRegistry.textContent =
                    "Aucune version non supervisée enregistrée.";
                return;
            }

            const rows = data.modeles.map(model => `
                <tr>
                    <td>${prepEscape(model.version)}</td>
                    <td>${model.nombre_observations}</td>
                    <td>${model.nombre_anomalies}</td>
                    <td>${(100 * model.taux_anomalies_observe).toFixed(2)} %</td>
                    <td>${prepEscape(model.date_creation)}</td>
                </tr>
            `).join("");

            iforestRegistry.innerHTML = `
                <table style="width:100%;border-collapse:collapse;text-align:left;">
                    <thead>
                        <tr>
                            <th>Version</th>
                            <th>Observations</th>
                            <th>Anomalies</th>
                            <th>Taux observé</th>
                            <th>Création</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>`;
        } catch (error) {
            iforestRegistry.textContent = error.message;
        }
    }

    // Dernier résultat Isolation Forest conservé en mémoire pour l'exploration
    // du même fichier.
    let latestIforestResult = null;
    let latestIforestFileSignature = null;

    if (iforestRun && iforestFile) {
        iforestRun.addEventListener("click", async () => {
            const file = iforestFile.files[0];

            if (!file) {
                iforestMessage("Sélectionnez un fichier de données.", true);
                return;
            }

            if (iforestInspectionSignature !== fileSignature(file)) {
                iforestMessage(
                    "Veuillez attendre la fin de l'inspection du fichier.",
                    true
                );
                return;
            }

            const contamination = Number(
                document.getElementById("iforest-contamination").value
            );

            const estimators = Number(
                document.getElementById("iforest-estimators").value
            );

            if (
                !(contamination >= 0.001 && contamination <= 0.5) ||
                !(estimators >= 50 && estimators <= 1000)
            ) {
                iforestMessage(
                    "Vérifiez la contamination (0,001–0,5) et le nombre d'arbres (50–1000).",
                    true
                );
                return;
            }

            let selectedVariables = null;

            if (getIforestMode() === "manual") {
                selectedVariables = getIforestSelectedVariables();

                if (!selectedVariables.length) {
                    iforestMessage(
                        "Sélectionnez au moins une variable ou choisissez le mode automatique.",
                        true
                    );
                    return;
                }
            }

            const form = new FormData();
            form.append("fichier", file);
            form.append("variables", JSON.stringify(selectedVariables));
            form.append("contamination", String(contamination));
            form.append("n_estimators", String(estimators));
            form.append(
                "random_state",
                String(document.getElementById("iforest-random-state")?.value || "42")
            );
            form.append(
                "taille_echantillon",
                String(document.getElementById("iforest-sample-size")?.value || "100000")
            );

            iforestRun.disabled = true;
            iforestOutput.hidden = true;

            iforestMessage(
                "Apprentissage Isolation Forest et calcul des scores en cours..."
            );

            try {
                const response = await apiFetch(`${API_URL}/detecter-anomalies`, {
                    method: "POST",
                    body: form
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(result.detail || "La détection a échoué.");
                }

                const rows = result.apercu.slice(0, 100).map(row => `
                    <tr>
                        <td>${prepEscape(row.detection)}</td>
                        <td>${Number(row.score_anomalie).toFixed(6)}</td>
                    </tr>
                `).join("");

                latestIforestResult = result;
                latestIforestFileSignature = fileSignature(file);

                const variablesUtilisees = result.metadata.variables || [];

                iforestOutput.innerHTML = `
                    <p>
                        <strong>${result.nombre_anomalies}</strong>
                        anomalie(s) détectée(s) sur
                        ${result.metadata.nombre_observations} observations.
                    </p>
                    <p><strong>Version :</strong> ${prepEscape(result.metadata.version)}</p>
                    <p><strong>Variables utilisées :</strong>
                        ${variablesUtilisees.map(v => prepEscape(v)).join(", ")}
                    </p>
                    <p>${prepEscape(result.metadata.interpretation_score)}</p>
                    <table style="width:100%;border-collapse:collapse;text-align:left;">
                        <thead>
                            <tr>
                                <th>Détection</th>
                                <th>Score de décision</th>
                            </tr>
                        </thead>
                        <tbody>${rows}</tbody>
                    </table>
                    <p>
                        Aperçu limité aux 500 premières lignes retournées par l'API ;
                        tableau affiché limité à 100 lignes.
                    </p>
                    <p>
                        Résultat disponible pour filtrer l'analyse exploratoire
                        du même fichier pendant cette session.
                    </p>`;

                iforestOutput.hidden = false;

                iforestMessage(
                    "Détection terminée et modèle non supervisé enregistré."
                );

                await loadIforestRegistry();

            } catch (error) {
                iforestMessage(error.message, true);
            } finally {
                iforestRun.disabled = false;
            }
        });
    }
    const iforestRefresh = document.getElementById("iforest-refresh");
    if (iforestRefresh) iforestRefresh.addEventListener("click", loadIforestRegistry);

    const iforestPredictRun = document.getElementById("iforest-predict-run");
    const iforestPredictFile = document.getElementById("iforest-predict-file");
    const iforestPredictVersion = document.getElementById("iforest-version");
    const iforestPredictStatus = document.getElementById("iforest-predict-status");
    const iforestPredictOutput = document.getElementById("iforest-predict-output");

    if (iforestPredictRun) {
        iforestPredictRun.addEventListener("click", async () => {
            const file = iforestPredictFile?.files[0];
            const version = iforestPredictVersion?.value.trim();
            if (!version || !file) {
                iforestPredictStatus.hidden = false;
                iforestPredictStatus.textContent =
                    "Indiquez une version et sélectionnez un nouveau fichier.";
                iforestPredictStatus.style.color = "#b42318";
                return;
            }

            const form = new FormData();
            form.append("fichier", file);
            iforestPredictRun.disabled = true;
            iforestPredictStatus.hidden = false;
            iforestPredictStatus.textContent =
                "Application du modèle enregistré en cours...";
            iforestPredictStatus.style.color = "";
            iforestPredictOutput.hidden = true;

            try {
                const response = await apiFetch(
                    `${API_URL}/predire-modele-non-supervise/${encodeURIComponent(version)}`,
                    { method: "POST", body: form }
                );
                const result = await response.json();
                if (!response.ok) {
                    throw new Error(result.detail || "Application du modèle impossible.");
                }

                const variables = result.metadata.variables || [];
                const rows = (result.apercu || []).slice(0, 100).map(row => `
                    <tr>
                        <td>${prepEscape(row.detection)}</td>
                        <td>${Number(row.score_anomalie).toFixed(6)}</td>
                    </tr>`).join("");
                iforestPredictStatus.textContent =
                    `Application terminée : ${result.nombre_anomalies} anomalie(s) sur ${result.nombre_observations} observation(s).`;
                iforestPredictOutput.hidden = false;
                iforestPredictOutput.innerHTML = `
                    <p><strong>Variables utilisées :</strong> ${variables.map(prepEscape).join(", ")}</p>
                    <p>${prepEscape(result.metadata.interpretation_score)}</p>
                    <table style="width:100%;border-collapse:collapse;text-align:left;">
                        <thead><tr><th>Détection</th><th>Score de décision</th></tr></thead>
                        <tbody>${rows}</tbody>
                    </table>`;
            } catch (error) {
                iforestPredictStatus.textContent = error.message;
                iforestPredictStatus.style.color = "#b42318";
            } finally {
                iforestPredictRun.disabled = false;
            }
        });
    }

    loadIforestRegistry();

    // --------------------------------------------------
    // ANALYSE EXPLORATOIRE AUTOMATIQUE
    // --------------------------------------------------
    const edaFile = document.getElementById("eda-file");
    const edaRun = document.getElementById("eda-run");
    const edaStatus = document.getElementById("eda-status");
    const edaOutput = document.getElementById("eda-output");
    let edaData = null;
    let edaDistributionChart = null;
    let edaTemporalChart = null;

    function edaMessage(message, error = false) {
        edaStatus.hidden = false;
        edaStatus.textContent = message;
        edaStatus.style.color = error ? "#b42318" : "";
    }

    function edaDestroyCharts() {
        if (edaDistributionChart) edaDistributionChart.destroy();
        if (edaTemporalChart) edaTemporalChart.destroy();
        edaDistributionChart = null;
        edaTemporalChart = null;
    }

    function edaDraw() {
        if (!edaData) return;
        const variable = document.getElementById("eda-variable").value;
        const filter = document.getElementById("eda-filter").value;
        const dateColumn = document.getElementById("eda-date").value;
        let rows = edaData.apercu || [];
        if (filter !== "all") {
            const labelColumn = Object.keys(rows[0] || {}).find(k => ["detection", "anomalie", "anomaly", "classe", "label", "__eda_detection"].includes(k.toLowerCase()));
            if (labelColumn) rows = rows.filter(row => String(row[labelColumn]).toLowerCase() === filter);
        }
        const values = rows.map(row => Number(row[variable])).filter(Number.isFinite);
        const canvas = document.getElementById("eda-distribution");
        if (edaDistributionChart) edaDistributionChart.destroy();
        if (values.length) {
            const min = Math.min(...values), max = Math.max(...values);
            const bins = Math.min(20, Math.max(5, Math.ceil(Math.sqrt(values.length))));
            const width = max === min ? 1 : (max - min) / bins;
            const counts = Array(bins).fill(0);
            values.forEach(v => counts[Math.min(bins - 1, Math.floor((v - min) / width))]++);
            edaDistributionChart = new Chart(canvas, {type:"bar", data:{labels:counts.map((_,i)=>`${(min+i*width).toFixed(2)} – ${(min+(i+1)*width).toFixed(2)}`), datasets:[{label:"Effectif",data:counts}]}, options:{responsive:true,plugins:{legend:{display:false}},scales:{x:{ticks:{maxRotation:45,minRotation:30}}}}});
        }
        const temporalCanvas = document.getElementById("eda-temporal");
        const temporalNote = document.getElementById("eda-temporal-note");
        if (edaTemporalChart) edaTemporalChart.destroy();
        if (dateColumn && variable) {
            const points = rows.map(row => ({x:Date.parse(row[dateColumn]), y:Number(row[variable])})).filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)).sort((a,b)=>a.x-b.x);
            if (points.length) {
                edaTemporalChart = new Chart(temporalCanvas,{type:"line",data:{labels:points.map(p=>new Date(p.x).toLocaleString()),datasets:[{label:variable,data:points.map(p=>p.y),tension:0.15,pointRadius:2}]},options:{responsive:true,scales:{x:{ticks:{maxTicksLimit:8,maxRotation:45}},y:{title:{display:true,text:variable}}},plugins:{legend:{display:false}}}});
                temporalNote.textContent = `Série calculée sur ${points.length} observations de l'aperçu (1 000 lignes maximum).`;
            } else temporalNote.textContent = "Aucune paire date/valeur exploitable dans l'aperçu.";
        } else temporalNote.textContent = "Aucune colonne temporelle détectée ou sélectionnée.";
    }

    if (edaRun && edaFile) edaRun.addEventListener("click", async () => {
        if (!edaFile.files.length) { edaMessage("Sélectionnez un fichier à explorer.", true); return; }
        const form = new FormData(); form.append("fichier", edaFile.files[0]);
        edaRun.disabled = true; edaOutput.hidden = true; edaDestroyCharts();
        edaMessage("Importation et calcul des indicateurs exploratoires en cours...");
        try {
            const response = await apiFetch(`${API_URL}/explorer`, {method:"POST",body:form});
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "L'analyse exploratoire a échoué.");
            edaData = result;
            const sameAnalyzedFile = latestIforestResult
                && latestIforestFileSignature === fileSignature(edaFile.files[0])
                && latestIforestResult.apercu.length === result.apercu.length
                && latestIforestResult.metadata.nombre_observations === result.nombre_observations;
            if (sameAnalyzedFile) {
                edaData.apercu = result.apercu.map((row, index) => ({
                    ...row,
                    __eda_detection: latestIforestResult.apercu[index]?.detection || null,
                    __eda_score: latestIforestResult.apercu[index]?.score_anomalie ?? null,
                }));
            }
            document.getElementById("eda-summary").innerHTML = `
                <div class="stat-card"><span>Observations</span><strong>${result.nombre_observations}</strong></div>
                <div class="stat-card"><span>Variables</span><strong>${result.nombre_variables}</strong></div>
                <div class="stat-card"><span>Variables numériques</span><strong>${result.colonnes_numeriques.length}</strong></div>
                <div class="stat-card"><span>Variables temporelles</span><strong>${result.colonnes_temporelles.length}</strong></div>`;
            document.getElementById("eda-profile").innerHTML = `<table style="width:100%;border-collapse:collapse;text-align:left;"><thead><tr><th>Variable</th><th>Type détecté</th><th>Valeurs manquantes</th><th>Valeurs uniques</th></tr></thead><tbody>${result.profil.map(p=>`<tr><td>${prepEscape(p.variable)}</td><td>${prepEscape(p.type)}</td><td>${p.manquants}</td><td>${p.uniques}</td></tr>`).join("")}</tbody></table>`;
            const variableSelect = document.getElementById("eda-variable");
            variableSelect.innerHTML = result.colonnes_numeriques.map(c=>`<option value="${prepEscape(c)}">${prepEscape(c)}</option>`).join("");
            const dateSelect = document.getElementById("eda-date");
            dateSelect.innerHTML = `<option value="">Aucune</option>` + result.colonnes_temporelles.map(c=>`<option value="${prepEscape(c)}">${prepEscape(c)}</option>`).join("");
            const filterSelect = document.getElementById("eda-filter");
            const labelColumn = sameAnalyzedFile ? "__eda_detection" : Object.keys(result.apercu[0] || {}).find(k=>["detection","anomalie","anomaly","classe","label"].includes(k.toLowerCase()));
            filterSelect.innerHTML = `<option value="all">Toutes les observations</option>`;
            if (labelColumn) {
                [...new Set(edaData.apercu.map(r=>String(r[labelColumn] ?? "").toLowerCase()).filter(Boolean))].forEach(v=>filterSelect.insertAdjacentHTML("beforeend",`<option value="${prepEscape(v)}">${prepEscape(v)}</option>`));
            }
            const filterNote = sameAnalyzedFile
                ? "Filtrage activé à partir du dernier résultat Isolation Forest calculé sur ce même fichier."
                : "Aucun résultat de classification associé : toutes les observations sont affichées. Pour filtrer les normales/anomalies, lancez d'abord Isolation Forest sur ce fichier, puis relancez l'analyse exploratoire.";
            edaMessage(`Analyse terminée : ${result.nombre_observations} observations et ${result.nombre_variables} variables analysées. ${filterNote}`);
            const corrNames = Object.keys(result.correlations || {});
            document.getElementById("eda-correlation").innerHTML = corrNames.length ? `<table style="width:100%;border-collapse:collapse;text-align:left;"><thead><tr><th>Variable</th>${corrNames.map(c=>`<th>${prepEscape(c)}</th>`).join("")}</tr></thead><tbody>${corrNames.map(r=>`<tr><th>${prepEscape(r)}</th>${corrNames.map(c=>`<td>${result.correlations[r][c] == null ? "—" : Number(result.correlations[r][c]).toFixed(3)}</td>`).join("")}</tr>`).join("")}</tbody></table>` : "Au moins deux variables numériques sont nécessaires pour calculer les corrélations.";
            const catNames = Object.keys(result.categories || {});
            document.getElementById("eda-categories").innerHTML = catNames.length ? catNames.map(name=>`<div style="margin-bottom:14px;"><strong>${prepEscape(name)}</strong><table style="width:100%;border-collapse:collapse;text-align:left;"><tbody>${result.categories[name].map(x=>`<tr><td>${prepEscape(x.modalite)}</td><td>${x.effectif}</td></tr>`).join("")}</tbody></table></div>`).join("") : "Aucune variable catégorielle détectée.";
            const previewCols = Object.keys(result.apercu[0] || {});
            const displayCols = sameAnalyzedFile ? [...previewCols, "__eda_detection"] : previewCols;
            document.getElementById("eda-preview").innerHTML = edaData.apercu.length ? `<table style="width:100%;border-collapse:collapse;text-align:left;"><thead><tr>${displayCols.map(c=>`<th>${c === "__eda_detection" ? "Détection" : prepEscape(c)}</th>`).join("")}</tr></thead><tbody>${edaData.apercu.slice(0,100).map(row=>`<tr>${displayCols.map(c=>`<td>${prepEscape(row[c] ?? "—")}</td>`).join("")}</tr>`).join("")}</tbody></table><p>Aperçu limité à 1 000 lignes par l'API ; tableau affiché limité à 100 lignes.</p>` : "Aucune observation à afficher.";
            edaOutput.hidden = false;
            edaDraw();
        } catch (error) { edaMessage(error.message, true); }
        finally { edaRun.disabled = false; }
    });
    ["eda-variable","eda-filter","eda-date"].forEach(id=>document.getElementById(id)?.addEventListener("change",edaDraw));

    // --------------------------------------------------
    // 13. INITIALISATION
    // --------------------------------------------------

    loadBatchHistory();

    refreshBatchIcons();

})();



/* =========================================================
   SENSORIQ ? MODULE ADMINISTRATION DES UTILISATEURS
========================================================= */

(() => {
    "use strict";

    const lienAdmin = document.getElementById("nav-gestion-utilisateurs");
    const panneauAdmin = document.getElementById("gestion-utilisateurs");

    if (!lienAdmin || !panneauAdmin) {
        console.error("SensorIQ : Éléments HTML d'administration introuvables.");
        return;
    }

    const formulaireCreation = document.getElementById("admin-user-create-form");
    const formulaireModification = document.getElementById("admin-user-edit-form");
    const panneauModification = document.getElementById("admin-user-edit-panel");
    const tableau = document.getElementById("admin-user-table-body");
    const compteur = document.getElementById("admin-user-count");
    const feedback = document.getElementById("admin-user-feedback");

    let utilisateurs = [];

    function actualiserDroitsAdmin() {
        const estAdmin = utilisateurConnecte?.role === "admin";

        lienAdmin.hidden = !estAdmin;
        const ongletAdmin = document.getElementById("workspace-tab-admin");
        if (ongletAdmin) ongletAdmin.hidden = !estAdmin;

        panneauAdmin.hidden = !estAdmin;

        if (!estAdmin && window.location.hash === "#gestion-utilisateurs") {
            window.location.hash = "#dashboard";
            afficherEspaceTravail("overview");
        }

        if (estAdmin && window.location.hash === "#gestion-utilisateurs") {
            chargerUtilisateursAdmin();
        }
    }

    function afficherMessage(message, erreur = false) {
        feedback.textContent = message;
        feedback.hidden = false;
        feedback.classList.toggle("admin-feedback-error", erreur);
        feedback.classList.toggle("admin-feedback-success", !erreur);
    }

    function masquerMessage() {
        feedback.hidden = true;
        feedback.textContent = "";
        feedback.classList.remove(
            "admin-feedback-error",
            "admin-feedback-success"
        );
    }

    async function lireReponse(response) {
        let donnees = {};

        try {
            donnees = await response.json();
        } catch {
            donnees = {};
        }

        if (!response.ok) {
            throw new Error(
                donnees.detail || `Erreur serveur (${response.status}).`
            );
        }

        return donnees;
    }

    function formaterDate(valeur) {
        if (!valeur) return "Jamais";

        const date = new Date(valeur);

        if (Number.isNaN(date.getTime())) return "Non disponible";

        return new Intl.DateTimeFormat("fr-FR", {
            dateStyle: "short",
            timeStyle: "short"
        }).format(date);
    }

    function creerCellule(texte) {
        const cellule = document.createElement("td");
        cellule.textContent = texte;
        return cellule;
    }

    function creerBouton(texte, classe, action) {
        const bouton = document.createElement("button");
        bouton.type = "button";
        bouton.className = classe;
        bouton.textContent = texte;
        bouton.addEventListener("click", action);
        return bouton;
    }

    function afficherUtilisateurs(liste) {
        tableau.replaceChildren();

        if (!liste.length) {
            const ligne = document.createElement("tr");
            const cellule = creerCellule("Aucun utilisateur enregistré.");
            cellule.colSpan = 7;
            ligne.appendChild(cellule);
            tableau.appendChild(ligne);
            return;
        }

        liste.forEach(utilisateur => {
            const ligne = document.createElement("tr");

            ligne.appendChild(creerCellule(String(utilisateur.id)));
            ligne.appendChild(creerCellule(utilisateur.identifiant));
            ligne.appendChild(creerCellule(
                utilisateur.role === "admin" ? "Administrateur" : "Opérateur"
            ));
            ligne.appendChild(creerCellule(
                utilisateur.actif ? "Actif" : "Désactivé"
            ));
            ligne.appendChild(creerCellule(
                formaterDate(utilisateur.date_creation)
            ));
            ligne.appendChild(creerCellule(
                formaterDate(utilisateur.derniere_connexion)
            ));

            const actions = document.createElement("td");

            const boutonModifier = creerBouton(
                "Modifier",
                "btn-secondary",
                () => ouvrirModification(utilisateur)
            );

            const boutonSupprimer = creerBouton(
                "Supprimer",
                "admin-user-delete-button",
                () => supprimerUtilisateur(utilisateur)
            );

            actions.append(boutonModifier, boutonSupprimer);
            ligne.appendChild(actions);
            tableau.appendChild(ligne);
        });
    }

    async function chargerUtilisateursAdmin() {
        if (utilisateurConnecte?.role !== "admin") return;

        masquerMessage();
        compteur.textContent = "Chargement des utilisateurs...";

        try {
            const response = await apiFetch(`${API_URL}/admin/utilisateurs`);
            const donnees = await lireReponse(response);

            utilisateurs = donnees.utilisateurs || [];
            compteur.textContent =
                `${utilisateurs.length} compte(s) enregistré(s).`;

            afficherUtilisateurs(utilisateurs);

        } catch (error) {
            compteur.textContent = "Chargement impossible.";
            afficherMessage(error.message, true);
        }
    }

    function ouvrirModification(utilisateur) {
        formulaireModification.reset();

        document.getElementById("admin-user-edit-id").value = utilisateur.id;
        document.getElementById("admin-user-edit-identifier").value =
            utilisateur.identifiant;
        document.getElementById("admin-user-edit-role").value =
            utilisateur.role;
        document.getElementById("admin-user-edit-status").value =
            String(Boolean(utilisateur.actif));

        document.getElementById("admin-user-edit-password").value = "";

        document.getElementById("admin-user-edit-description").textContent =
            `Modification du compte ${utilisateur.identifiant} (ID ${utilisateur.id}).`;

        panneauModification.hidden = false;
        masquerMessage();

        panneauModification.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

    async function supprimerUtilisateur(utilisateur) {
        const confirmation = window.confirm(
            `Voulez-vous réellement supprimer définitivement le compte "${utilisateur.identifiant}" ?`
        );

        if (!confirmation) return;

        masquerMessage();

        try {
            const response = await apiFetch(
                `${API_URL}/admin/utilisateurs/${utilisateur.id}`,
                { method: "DELETE" }
            );

            await lireReponse(response);

            if (Number(utilisateurConnecte?.id) === Number(utilisateur.id)) {
                deconnecterUtilisateur();
                return;
            }

            afficherMessage("Compte supprimé avec succès.");
            await chargerUtilisateursAdmin();

        } catch (error) {
            afficherMessage(error.message, true);
        }
    }

    formulaireCreation.addEventListener("submit", async event => {
        event.preventDefault();
        masquerMessage();

        const bouton = document.getElementById("admin-user-create-submit");
        bouton.disabled = true;

        const donnees = {
            identifiant: document.getElementById("admin-user-identifier").value.trim(),
            mot_de_passe: document.getElementById("admin-user-password").value,
            role: document.getElementById("admin-user-role").value
        };

        try {
            const response = await apiFetch(
                `${API_URL}/admin/utilisateurs`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(donnees)
                }
            );

            await lireReponse(response);

            formulaireCreation.reset();
            afficherMessage("Utilisateur créé avec succès.");
            await chargerUtilisateursAdmin();

        } catch (error) {
            afficherMessage(error.message, true);
        } finally {
            bouton.disabled = false;
        }
    });

    formulaireModification.addEventListener("submit", async event => {
        event.preventDefault();
        masquerMessage();

        const bouton = document.getElementById("admin-user-edit-submit");
        bouton.disabled = true;

        const id = Number(
            document.getElementById("admin-user-edit-id").value
        );

        const identifiant = document.getElementById(
            "admin-user-edit-identifier"
        ).value.trim();

        const role = document.getElementById(
            "admin-user-edit-role"
        ).value;

        const actif = document.getElementById(
            "admin-user-edit-status"
        ).value === "true";

        const motDePasse = document.getElementById(
            "admin-user-edit-password"
        ).value;

        const donnees = { identifiant, role, actif };

        if (motDePasse) {
            donnees.mot_de_passe = motDePasse;
        }

        try {
            const response = await apiFetch(
                `${API_URL}/admin/utilisateurs/${id}`,
                {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(donnees)
                }
            );

            await lireReponse(response);

            const modificationPropreCompte =
                Number(utilisateurConnecte?.id) === id;

            if (modificationPropreCompte && (!actif || role !== "admin")) {
                deconnecterUtilisateur();
                return;
            }

            if (modificationPropreCompte) {
                utilisateurConnecte.identifiant = identifiant;
                sessionStorage.setItem(
                    "sensoriq_user",
                    JSON.stringify(utilisateurConnecte)
                );
                actualiserProfilUtilisateur();
            }

            panneauModification.hidden = true;
            formulaireModification.reset();

            afficherMessage("Modifications enregistrées avec succès.");
            await chargerUtilisateursAdmin();

        } catch (error) {
            afficherMessage(error.message, true);
        } finally {
            bouton.disabled = false;
        }
    });

    document.getElementById("admin-user-edit-cancel").addEventListener(
        "click",
        () => {
            formulaireModification.reset();
            panneauModification.hidden = true;
        }
    );

    document.getElementById("admin-user-refresh").addEventListener(
        "click",
        chargerUtilisateursAdmin
    );

    lienAdmin.addEventListener("click", () => {
        if (utilisateurConnecte?.role === "admin") {
            chargerUtilisateursAdmin();
        }
    });

    document.addEventListener(
        "sensoriq:authenticated",
        actualiserDroitsAdmin
    );

    actualiserDroitsAdmin();

})();
