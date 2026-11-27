const SMALL_BUSINESS_SECTORS = [
    {
        value: "commerce",
        label: "Commerce",
        modules: ["Clients", "Produits et stock", "Commandes de vente", "Comptabilité", "Reporting"],
    },
    {
        value: "accounting",
        label: "Comptabilité",
        modules: ["Comptabilité", "Trésorerie et comptes bancaires", "Déclarations fiscales", "Documents", "Reporting"],
    },
    {
        value: "finance",
        label: "Finance",
        modules: ["Comptabilité", "Trésorerie et comptes bancaires", "Paie", "Déclarations fiscales", "Reporting"],
    },
    {
        value: "services",
        label: "Services",
        modules: ["Clients", "Tâches et calendrier", "Documents", "Comptabilité", "Reporting"],
    },
    {
        value: "consulting",
        label: "Conseil",
        modules: ["Clients", "Tâches et calendrier", "Documents", "Comptabilité", "Reporting"],
    },
    {
        value: "it",
        label: "Informatique",
        modules: ["Clients", "Équipements et maintenance", "Achats et fournisseurs", "Tâches", "Comptabilité"],
    },
    {
        value: "telecommunications",
        label: "Télécommunications",
        modules: ["Clients", "Produits et stock", "Commandes de vente", "Équipements et maintenance", "Reporting"],
    },
    {
        value: "logistics",
        label: "Logistique",
        modules: ["Produits et stock", "Achats et fournisseurs", "Clients", "Équipements et maintenance", "Reporting"],
    },
    {
        value: "transport",
        label: "Transport",
        modules: ["Clients", "Commandes de vente", "Équipements et maintenance", "Paie", "Reporting"],
    },
    {
        value: "agriculture",
        label: "Agriculture",
        modules: ["Produits et stock", "Achats et fournisseurs", "Production", "Équipements et maintenance", "Comptabilité"],
    },
    {
        value: "agrifood",
        label: "Agroalimentaire",
        modules: ["Production", "Produits et stock", "Achats et fournisseurs", "Commandes de vente", "Reporting"],
    },
    {
        value: "livestock",
        label: "Élevage",
        modules: ["Produits et stock", "Production", "Achats et fournisseurs", "Équipements et maintenance", "Comptabilité"],
    },
    {
        value: "construction",
        label: "BTP",
        modules: ["Achats et fournisseurs", "Équipements et maintenance", "Tâches et calendrier", "Paie", "Comptabilité"],
    },
    {
        value: "light_industry",
        label: "Industrie légère",
        modules: ["Production", "Produits et stock", "Équipements et maintenance", "Achats et fournisseurs", "Reporting"],
    },
    {
        value: "electricity",
        label: "Électricité",
        modules: ["Clients", "Produits et stock", "Achats et fournisseurs", "Tâches et calendrier", "Comptabilité"],
    },
    {
        value: "solar_energy",
        label: "Énergie solaire",
        modules: ["Clients", "Produits et stock", "Achats et fournisseurs", "Équipements et maintenance", "Reporting"],
    },
    {
        value: "real_estate",
        label: "Immobilier",
        modules: ["Clients", "Documents", "Tâches et calendrier", "Comptabilité", "Reporting"],
    },
    {
        value: "health",
        label: "Santé",
        modules: ["Clients", "Produits et stock", "Employés et paie", "Documents", "Comptabilité"],
    },
    {
        value: "education",
        label: "Éducation",
        modules: ["Clients et apprenants", "Employés et paie", "Tâches et calendrier", "Documents", "Comptabilité"],
    },
    {
        value: "crafts",
        label: "Artisanat",
        modules: ["Produits et stock", "Production", "Commandes de vente", "Achats et fournisseurs", "Comptabilité"],
    },
    {
        value: "events",
        label: "Événementiel",
        modules: ["Clients", "Tâches et calendrier", "Achats et fournisseurs", "Produits et stock", "Reporting"],
    },
    {
        value: "beauty",
        label: "Beauté",
        modules: ["Clients", "Produits et stock", "Commandes de vente", "Tâches et calendrier", "Comptabilité"],
    },
    {
        value: "other",
        label: "Autre",
        modules: ["Tableau de bord", "Clients", "Produits et stock", "Comptabilité", "Reporting"],
    },
];

document.addEventListener("DOMContentLoaded", () => {
    const sectorSelect = document.getElementById("smallBusinessSector");
    const recommendations = document.getElementById("sectorModuleRecommendations");
    const title = document.getElementById("sectorModuleRecommendationsTitle");
    const list = document.getElementById("sectorModuleRecommendationsList");
    if (!sectorSelect || !recommendations || !title || !list) return;

    for (const [index, sector] of SMALL_BUSINESS_SECTORS.entries()) {
        const option = document.createElement("option");
        option.value = sector.value;
        option.textContent = `${String(index + 1).padStart(2, "0")} — ${sector.label}`;
        sectorSelect.append(option);
    }

    sectorSelect.addEventListener("change", () => {
        const sector = SMALL_BUSINESS_SECTORS.find(
            (item) => item.value === sectorSelect.value
        );
        list.replaceChildren();
        if (!sector) {
            recommendations.hidden = true;
            return;
        }

        title.textContent = `Modules conseillés pour ${sector.label}`;
        for (const moduleName of sector.modules) {
            const item = document.createElement("li");
            item.textContent = moduleName;
            list.append(item);
        }
        recommendations.hidden = false;
    });
});
