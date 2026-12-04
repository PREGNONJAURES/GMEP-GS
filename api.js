const API_BASE_URL =
    document.querySelector("meta[name='api-base-url']")?.content || "";
let csrfToken = "";

document.addEventListener("DOMContentLoaded", () => {
    for (const input of document.querySelectorAll("input[type='password']")) {
        const wrapper = document.createElement("div");
        wrapper.className = "password-input-wrapper";
        input.parentNode.insertBefore(wrapper, input);
        wrapper.append(input);

        const toggle = document.createElement("button");
        toggle.className = "password-visibility-toggle";
        toggle.type = "button";
        toggle.setAttribute("aria-label", "Afficher le mot de passe");
        toggle.setAttribute("aria-pressed", "false");
        const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        icon.setAttribute("viewBox", "0 0 24 24");
        icon.setAttribute("aria-hidden", "true");
        icon.setAttribute("focusable", "false");
        for (const [tag, attributes] of [
            ["path", {
                d: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z",
            }],
            ["circle", { cx: "12", cy: "12", r: "3" }],
            ["path", {
                d: "m3 3 18 18",
                class: "password-visibility-slash",
            }],
        ]) {
            const shape = document.createElementNS(
                "http://www.w3.org/2000/svg",
                tag
            );
            for (const [name, value] of Object.entries(attributes)) {
                shape.setAttribute(name, value);
            }
            icon.append(shape);
        }
        toggle.append(icon);
        toggle.addEventListener("click", () => {
            const isVisible = input.type === "text";
            input.type = isVisible ? "password" : "text";
            toggle.setAttribute(
                "aria-label",
                `${isVisible ? "Afficher" : "Masquer"} le mot de passe`
            );
            toggle.setAttribute("aria-pressed", String(!isVisible));
        });
        wrapper.append(toggle);
    }
});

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
        const body = await response.text();
        try {
            data = body ? JSON.parse(body) : {};
        } catch {
            let requestPath = "";
            try {
                requestPath = new URL(response.url, window.location.href).pathname;
            } catch {
                requestPath = "";
            }
            const location = requestPath ? ` sur ${requestPath}` : "";
            const message = response.ok
                ? `Le serveur a renvoyé un format inattendu (HTTP ${response.status}).`
                : `Le serveur a renvoyé une erreur non JSON (HTTP ${response.status}${location}).`;
            if (!response.ok) throw new APIError(message, response.status);
            throw new Error(message);
        }
    }

    if (!response.ok) {
        if (isCsrfFailureData(data)) {
            throw new APIError(
                "La session de sécurité a été renouvelée. Actualisez la page et réessayez.",
                response.status
            );
        }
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

function isCsrfFailureData(data) {
    if (!data || typeof data !== "object") return false;
    if (data.code === "csrf_failed") return true;
    return typeof data.detail === "string"
        && /^CSRF Failed:/i.test(data.detail.trim());
}

async function isCsrfFailure(response) {
    if (response.status !== 403) return false;
    try {
        const data = await response.clone().json();
        return isCsrfFailureData(data);
    } catch {
        try {
            return /^CSRF Failed:/im.test(await response.clone().text());
        } catch {
            return false;
        }
    }
}

function readCsrfCookie() {
    return document.cookie
        .split(";")
        .map((cookie) => cookie.trim())
        .find((cookie) => cookie.startsWith("csrftoken="))
        ?.slice("csrftoken=".length);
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

async function initializeCsrfToken({ forceRefresh = false } = {}) {
    const useCsrfCookie = () => {
        const token = readCsrfCookie();
        if (!token) return false;
        csrfToken = token;
        return true;
    };
    if (!forceRefresh && useCsrfCookie()) return;

    if (!forceRefresh) {
        const pageResponse = await fetch(window.location.pathname, {
            credentials: "same-origin",
            cache: "no-store",
            headers: { Accept: "text/html" },
        });
        if (pageResponse.ok && useCsrfCookie()) {
            return;
        }
    }

    const response = await fetch(`${API_BASE_URL}/api/auth/csrf/`, {
        credentials: "same-origin",
        cache: "no-store",
        headers: { Accept: "application/json" },
    });
    if (response.status === 404) {
        throw new APIError(
            "Le service CSRF est introuvable. Vérifiez le déploiement du serveur.",
            response.status
        );
    }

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
        } else {
            csrfToken = readCsrfCookie() || csrfToken;
        }
        headers.set("X-CSRFToken", csrfToken);
    }

    const sendRequest = async () => {
        try {
            return await fetch(`${API_BASE_URL}${path}`, {
                ...options,
                method,
                headers,
                credentials: "same-origin",
            });
        } catch (error) {
            console.error("Erreur réseau lors de l’appel à l’API.", error);
            throw new Error("Le serveur est injoignable. Vérifiez votre connexion.");
        }
    };
    let response = await sendRequest();
    if (
        !["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)
        && await isCsrfFailure(response)
    ) {
        await initializeCsrfToken({ forceRefresh: true });
        headers.set("X-CSRFToken", csrfToken);
        response = await sendRequest();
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
