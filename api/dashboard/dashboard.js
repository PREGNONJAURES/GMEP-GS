const dashboardMetrics = {
    clientsCount: "clients",
    productsCount: "produits",
    ordersCount: "commandes",
    employeesCount: "employes",
    revenusCount: "revenus",
    lowStockCount: "low_stock_count",
    tasksCount: "tasks_count",
    notificationsCount: "notifications_count",
};

const homeDashboardMetrics = {
    clientsCount: "homeClientsKpi",
    productsCount: "homeProductsKpi",
    ordersCount: "homeOrdersKpi",
    employeesCount: "homeEmployeesKpi",
    revenusCount: "homeRevenueKpi",
};

function formatDashboardValue(value) {
    if (value === null || value === undefined || value === "") {
        throw new Error("Une valeur du tableau de bord est manquante.");
    }

    const number = Number(value);
    if (!Number.isFinite(number)) {
        throw new Error("Une valeur du tableau de bord n'est pas numérique.");
    }

    return new Intl.NumberFormat("fr-FR").format(number);
}

async function loadDashboard() {
    const errorElement = document.getElementById("dashboardError");

    try {
        const [data, overview] = await Promise.all([
            getDashboardData(),
            apiRequest("/api/dashboard/overview/"),
        ]);
        if (!overview || typeof overview !== "object") {
            throw new Error("Les données détaillées du tableau de bord sont invalides.");
        }
        data.low_stock_count = Array.isArray(overview.low_stock)
            ? overview.low_stock.length
            : 0;
        data.tasks_count = Array.isArray(overview.tasks) ? overview.tasks.length : 0;
        data.notifications_count = Array.isArray(overview.notifications)
            ? overview.notifications.length
            : 0;
        const updates = [];

        for (const [elementId, field] of Object.entries(dashboardMetrics)) {
            const element = document.getElementById(elementId);
            if (!element) {
                throw new Error(`Élément du tableau de bord introuvable : ${elementId}`);
            }

            const value = formatDashboardValue(data[field]);
            updates.push({
                element,
                value: field === "revenus" ? `${value} FCFA` : value,
            });
            const homeMetricId = homeDashboardMetrics[elementId];
            const homeMetric = homeMetricId
                ? document.getElementById(homeMetricId)
                : null;
            if (homeMetric) {
                updates.push({
                    element: homeMetric,
                    value: field === "revenus" ? `${value} FCFA` : value,
                });
            }
        }

        for (const { element, value } of updates) {
            element.textContent = value;
        }

        renderDashboardList("lowStockList", overview.low_stock, (item) =>
            `${item.designation} — ${item.stock_actuel} / minimum ${item.stock_minimum}`
        );
        renderDashboardList("tasksList", overview.tasks, (item) =>
            `${item.title}${item.due_at ? ` — échéance ${formatDate(item.due_at)}` : ""}`
        );
        renderDashboardList("notificationsList", overview.notifications, (item) =>
            `${item.title} — ${item.message}`
        );
        renderDashboardList("activityList", overview.recent_activity, (item) =>
            `${item.summary} — ${formatDate(item.created_at)}`
        );

        if (errorElement) {
            errorElement.textContent = "";
            errorElement.hidden = true;
        }
        return true;
    } catch (error) {
        console.error("Erreur lors du chargement du tableau de bord :", error);

        for (const elementId of Object.keys(dashboardMetrics)) {
            const element = document.getElementById(elementId);
            if (element) {
                element.textContent = "—";
            }
        }
        for (const elementId of Object.values(homeDashboardMetrics)) {
            const element = document.getElementById(elementId);
            if (element) element.textContent = "—";
        }

        if (errorElement) {
            const detail = error instanceof Error ? ` ${error.message}` : "";
            errorElement.textContent =
                `Impossible de charger les indicateurs.${detail}`;
            errorElement.hidden = false;
        }
        return false;
    }
}

function renderDashboardList(elementId, items, formatter) {
    const list = document.getElementById(elementId);
    if (!list) return;
    list.replaceChildren();

    if (!Array.isArray(items) || items.length === 0) {
        const item = document.createElement("li");
        item.textContent = "Aucun élément.";
        list.append(item);
        return;
    }

    for (const value of items) {
        const item = document.createElement("li");
        item.textContent = formatter(value);
        list.append(item);
    }
}

function formatDate(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime())
        ? "date inconnue"
        : new Intl.DateTimeFormat("fr-FR", {
            dateStyle: "medium",
            timeStyle: "short",
        }).format(date);
}

document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("globalSearch");
    const searchResults = document.getElementById("searchResults");
    let searchTimeout;

    searchInput?.addEventListener("input", () => {
        window.clearTimeout(searchTimeout);
        searchTimeout = window.setTimeout(async () => {
            const query = searchInput.value.trim();
            if (query.length < 2) {
                searchResults?.replaceChildren();
                return;
            }
            try {
                const data = await apiRequest(
                    `/api/search/?q=${encodeURIComponent(query)}`
                );
                searchResults?.replaceChildren();
                for (const result of data.results || []) {
                    const item = document.createElement("li");
                    item.textContent =
                        `${result.category} — ${result.label} (${result.reference})`;
                    searchResults?.append(item);
                }
            } catch (error) {
                console.error("Erreur de recherche globale :", error);
            }
        }, 250);
    });

    document.getElementById("assistantForm")?.addEventListener(
        "submit",
        async (event) => {
            event.preventDefault();
            const input = document.getElementById("assistantMessage");
            const output = document.getElementById("assistantResponse");
            const button = event.currentTarget.querySelector("button");
            button.disabled = true;
            try {
                const response = await apiRequest("/api/assistant/", {
                    method: "POST",
                    body: JSON.stringify({ message: input.value.trim() }),
                });
                output.textContent = response.message;
                input.value = "";
            } catch (error) {
                output.textContent = error instanceof Error
                    ? error.message
                    : "L’assistant est indisponible.";
            } finally {
                button.disabled = false;
            }
        }
    );
}, { once: true });
