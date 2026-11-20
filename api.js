const API_BASE_URL =
    document.querySelector("meta[name='api-base-url']")?.content || "";
let csrfToken = "";

class APIError extends Error {
    constructor(message, statusCode) {
        super(message);
        this.name = "APIError";
        this.status = statusCode;
    }
}

async function readJsonResponse(response) {
    let data = {};
    if (response.status !== 204) {
        try {
            data = await response.json();
        } catch {
            throw new Error("Le serveur a renvoyé une réponse illisible.");
        }
    }

    if (!response.ok) {
        const detail = data && typeof data.detail === "string"
            ? data.detail
            : firstValidationMessage(data);
        throw new APIError(
            detail || `La requête a échoué (HTTP ${response.status}).`,
            response.status
        );
    }
    return data;
}

function firstValidationMessage(data) {
    if (!data || typeof data !== "object") return "";
    for (const [field, errors] of Object.entries(data)) {
        const message = Array.isArray(errors) ? errors[0] : errors;
        if (typeof message === "string") {
            return field === "non_field_errors"
                ? message
                : `${field}: ${message}`;
        }
        if (message && typeof message === "object") {
            const nested = firstValidationMessage(message);
            if (nested) return `${field}: ${nested}`;
        }
    }
    return "";
}

async function initializeCsrfToken() {
    const response = await fetch(`${API_BASE_URL}/api/auth/csrf/`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
    });
    const data = await readJsonResponse(response);
    if (typeof data.csrfToken !== "string" || !data.csrfToken) {
        throw new Error("Impossible de sécuriser la session.");
    }
    csrfToken = data.csrfToken;
}

async function apiRequest(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");

    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }
    if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
        if (!csrfToken) {
            await initializeCsrfToken();
        }
        headers.set("X-CSRFToken", csrfToken);
    }

    let response;
    try {
        response = await fetch(`${API_BASE_URL}${path}`, {
            ...options,
            method,
            headers,
            credentials: "same-origin",
        });
    } catch (error) {
        console.error("Erreur réseau lors de l’appel à l’API.", error);
        throw new Error("Le serveur est injoignable. Vérifiez votre connexion.");
    }
    return readJsonResponse(response);
}

async function getDashboardData() {
    const data = await apiRequest("/api/dashboard/kpis/");
    if (!data || typeof data !== "object" || Array.isArray(data)) {
        throw new Error("La réponse du tableau de bord est invalide.");
    }
    return data;
}
