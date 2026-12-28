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

const SECTOR_WORKSPACE_DETAILS = {
    commerce: { accent: "#00b8a9", process: ["Prospecter et enregistrer", "Confirmer la commande", "Livrer et encaisser", "Suivre les stocks"] },
    accounting: { accent: "#6d7cff", process: ["Renseigner les journaux", "Saisir les écritures", "Rapprocher la banque", "Préparer les déclarations"] },
    finance: { accent: "#1689ff", process: ["Collecter les données financières", "Analyser la trésorerie", "Valider la paie", "Produire le reporting"] },
    services: { accent: "#8b6ce0", process: ["Qualifier le besoin", "Planifier la mission", "Exécuter et documenter", "Facturer et clôturer"] },
    consulting: { accent: "#7957d5", process: ["Cadrer la mission", "Planifier les livrables", "Suivre les interventions", "Remettre le rapport"] },
    it: { accent: "#00a8cc", process: ["Ouvrir la demande", "Diagnostiquer", "Maintenir l’équipement", "Clôturer l’intervention"] },
    telecommunications: { accent: "#06a6b5", process: ["Acquérir le client", "Activer le service", "Gérer les équipements", "Suivre les ventes"] },
    logistics: { accent: "#f09b37", process: ["Planifier l’expédition", "Recevoir ou expédier", "Contrôler les stocks", "Rapprocher les mouvements"] },
    transport: { accent: "#df7e36", process: ["Planifier le trajet", "Affecter le véhicule", "Exécuter la livraison", "Clôturer et facturer"] },
    agriculture: { accent: "#56a94a", process: ["Planifier la campagne", "Approvisionner", "Suivre la production", "Valoriser la récolte"] },
    agrifood: { accent: "#d89b2b", process: ["Planifier les lots", "Préparer les matières", "Produire", "Contrôler et vendre"] },
    livestock: { accent: "#8d7252", process: ["Suivre les troupeaux", "Planifier l’alimentation", "Produire", "Suivre les intrants"] },
    construction: { accent: "#b86a2d", process: ["Chiffrer le chantier", "Approvisionner", "Planifier les équipes", "Suivre les interventions"] },
    light_industry: { accent: "#d07a45", process: ["Planifier la fabrication", "Préparer les composants", "Produire", "Contrôler la qualité"] },
    electricity: { accent: "#f0b323", process: ["Recevoir la demande", "Établir le devis", "Intervenir", "Finaliser la facturation"] },
    solar_energy: { accent: "#f2a51a", process: ["Étudier le site", "Concevoir l’installation", "Installer", "Assurer la maintenance"] },
    real_estate: { accent: "#2d9db5", process: ["Référencer le bien", "Qualifier le prospect", "Visiter", "Finaliser le dossier"] },
    health: { accent: "#25a88a", process: ["Accueil du patient", "Créer le dossier", "Suivre les soins", "Clôturer les documents"] },
    education: { accent: "#4679d1", process: ["Inscrire", "Affecter les classes", "Suivre les apprenants", "Préparer les paiements"] },
    crafts: { accent: "#c46c8a", process: ["Recevoir la commande", "Préparer les matières", "Fabriquer", "Livrer"] },
    events: { accent: "#a85fca", process: ["Cadrer l’événement", "Sélectionner les fournisseurs", "Planifier", "Clôturer"] },
    beauty: { accent: "#e06e91", process: ["Prendre rendez-vous", "Accueillir", "Réaliser la prestation", "Encaisser"] },
    other: { accent: "#477fba", process: ["Configurer l’activité", "Enregistrer les opérations", "Suivre les indicateurs", "Analyser"] },
};

const SECTOR_MODULE_SLUGS = {
    commerce: ["clients", "products", "sales", "accounting", "reporting"],
    accounting: ["accounting", "banking", "tax", "documents", "reporting"],
    finance: ["accounting", "banking", "payroll", "tax", "reporting"],
    services: ["clients", "documents", "accounting", "reporting"],
    consulting: ["clients", "documents", "accounting", "reporting"],
    it: ["clients", "maintenance", "purchases", "accounting"],
    telecommunications: ["clients", "products", "sales", "maintenance", "reporting"],
    logistics: ["products", "purchases", "clients", "maintenance", "reporting"],
    transport: ["clients", "sales", "maintenance", "payroll", "reporting"],
    agriculture: ["products", "purchases", "production", "maintenance", "accounting"],
    agrifood: ["production", "products", "purchases", "sales", "reporting"],
    livestock: ["products", "production", "purchases", "maintenance", "accounting"],
    construction: ["purchases", "maintenance", "payroll", "accounting"],
    light_industry: ["production", "products", "maintenance", "purchases", "reporting"],
    electricity: ["clients", "products", "purchases", "accounting"],
    solar_energy: ["clients", "products", "purchases", "maintenance", "reporting"],
    real_estate: ["clients", "documents", "accounting", "reporting"],
    health: ["clients", "products", "payroll", "documents", "accounting"],
    education: ["clients", "payroll", "documents", "accounting"],
    crafts: ["products", "production", "sales", "purchases", "accounting"],
    events: ["clients", "purchases", "products", "reporting"],
    beauty: ["clients", "products", "sales", "accounting"],
    other: ["reporting", "clients", "products", "accounting"],
};

window.GMEP_SECTOR_WORKSPACES = Object.fromEntries(
    SMALL_BUSINESS_SECTORS.map((sector) => [sector.value, {
        label: sector.label,
        modules: SECTOR_MODULE_SLUGS[sector.value] || [],
        labels: sector.modules,
        ...SECTOR_WORKSPACE_DETAILS[sector.value],
    }])
);

const SECTOR_PRESENTATION = {
    commerce: { icon: "◈", en: "Commerce", description: "Sales, customers, products and cash flow.", enDescription: "Sales, customers, products and cash flow." },
    accounting: { icon: "▤", en: "Accounting", description: "Journaux, écritures, banque et déclarations.", enDescription: "Ledgers, entries, banking and tax filings." },
    finance: { icon: "◉", en: "Finance", description: "Trésorerie, paie, fiscalité et pilotage.", enDescription: "Treasury, payroll, tax and financial reporting." },
    services: { icon: "✦", en: "Services", description: "Clients, missions, tâches et documents.", enDescription: "Clients, assignments, tasks and documents." },
    consulting: { icon: "⌁", en: "Consulting", description: "Missions, livrables, suivi et facturation.", enDescription: "Assignments, deliverables, tracking and invoicing." },
    it: { icon: "⌘", en: "IT", description: "Demandes, équipements, maintenance et achats.", enDescription: "Requests, equipment, maintenance and purchasing." },
    telecommunications: { icon: "⌇", en: "Telecommunications", description: "Clients, ventes, stocks et équipements.", enDescription: "Customers, sales, inventory and equipment." },
    logistics: { icon: "↗", en: "Logistics", description: "Expéditions, fournisseurs, stocks et flux.", enDescription: "Shipments, suppliers, inventory and flows." },
    transport: { icon: "➜", en: "Transport", description: "Livraisons, véhicules, paie et suivi.", enDescription: "Deliveries, vehicles, payroll and tracking." },
    agriculture: { icon: "⌁", en: "Agriculture", description: "Campagnes, production, intrants et stocks.", enDescription: "Seasons, production, inputs and inventory." },
    agrifood: { icon: "▦", en: "Agri-food", description: "Lot, matières premières, production et ventes.", enDescription: "Batches, raw materials, production and sales." },
    livestock: { icon: "♢", en: "Livestock", description: "Troupeaux, production, intrants et équipements.", enDescription: "Herds, production, inputs and equipment." },
    construction: { icon: "▰", en: "Construction", description: "Chantiers, achats, équipes et maintenance.", enDescription: "Projects, purchasing, teams and maintenance." },
    light_industry: { icon: "⚙", en: "Light industry", description: "Fabrication, composants, stocks et qualité.", enDescription: "Manufacturing, components, inventory and quality." },
    electricity: { icon: "ϟ", en: "Electrical services", description: "Demandes, devis, interventions et facturation.", enDescription: "Requests, quotes, interventions and invoicing." },
    solar_energy: { icon: "☼", en: "Solar energy", description: "Études, installations, ventes et maintenance.", enDescription: "Studies, installations, sales and maintenance." },
    real_estate: { icon: "⌂", en: "Real estate", description: "Biens, prospects, visites et dossiers.", enDescription: "Properties, prospects, visits and files." },
    health: { icon: "＋", en: "Healthcare", description: "Patients, soins, produits et documents.", enDescription: "Patients, care, products and documents." },
    education: { icon: "◎", en: "Education", description: "Apprenants, employés, paiements et suivi.", enDescription: "Learners, staff, payments and tracking." },
    crafts: { icon: "◇", en: "Crafts", description: "Commandes, fabrication, stocks et fournisseurs.", enDescription: "Orders, fabrication, inventory and suppliers." },
    events: { icon: "✦", en: "Events", description: "Planification, clients, fournisseurs et prestations.", enDescription: "Planning, clients, suppliers and services." },
    beauty: { icon: "✺", en: "Beauty", description: "Rendez-vous, clients, produits et encaissements.", enDescription: "Appointments, clients, products and payments." },
    other: { icon: "◎", en: "Other", description: "Outils essentiels adaptés à votre activité.", enDescription: "Essential tools tailored to your activity." },
};

for (const sector of SMALL_BUSINESS_SECTORS) {
    if (window.GMEP_SECTOR_WORKSPACES?.[sector.value]) {
        window.GMEP_SECTOR_WORKSPACES[sector.value].labelEn =
            SECTOR_PRESENTATION[sector.value].en;
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const sectorSelect = document.getElementById("smallBusinessSector");
    const recommendations = document.getElementById("sectorModuleRecommendations");
    const title = document.getElementById("sectorModuleRecommendationsTitle");
    const list = document.getElementById("sectorModuleRecommendationsList");
    const catalogGrid = document.getElementById("sectorCatalogGrid");
    if (!sectorSelect || !recommendations || !title || !list) return;

    const currentLanguage = () => {
        try {
            return localStorage.getItem("gmep-language") === "en" ? "en" : "fr";
        } catch {
            return document.documentElement.lang === "en" ? "en" : "fr";
        }
    };

    const renderCatalog = () => {
        if (!catalogGrid) return;
        const language = currentLanguage();
        catalogGrid.replaceChildren();
        for (const sector of SMALL_BUSINESS_SECTORS) {
            const presentation = SECTOR_PRESENTATION[sector.value];
            const card = document.createElement("article");
            card.className = "sector-catalog-card";
            card.style.setProperty("--sector-accent", SECTOR_WORKSPACE_DETAILS[sector.value].accent);
            card.innerHTML =
                `<span class="sector-catalog-icon" aria-hidden="true">${presentation.icon}</span>` +
                `<span class="sector-catalog-index">${String(SMALL_BUSINESS_SECTORS.indexOf(sector) + 1).padStart(2, "0")}</span>` +
                `<h3>${language === "en" ? presentation.en : sector.label}</h3>` +
                `<p>${language === "en" ? presentation.enDescription : presentation.description}</p>` +
                `<div class="sector-catalog-capabilities"><span>${language === "en" ? "Dashboard" : "Tableau de bord"}</span><span>${language === "en" ? "Processes" : "Processus"}</span></div>`;
            catalogGrid.append(card);
        }
    };

    renderCatalog();

    for (const [index, sector] of SMALL_BUSINESS_SECTORS.entries()) {
        const option = document.createElement("option");
        option.value = sector.value;
        const presentation = SECTOR_PRESENTATION[sector.value];
        option.textContent = `${String(index + 1).padStart(2, "0")} — ${currentLanguage() === "en" ? presentation.en : sector.label}`;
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

        const language = currentLanguage();
        const presentation = SECTOR_PRESENTATION[sector.value];
        title.textContent = language === "en"
            ? `Recommended modules for ${presentation.en}`
            : `Modules conseillés pour ${sector.label}`;
        for (const moduleName of sector.modules) {
            const item = document.createElement("li");
            item.textContent = moduleName;
            list.append(item);
        }
        recommendations.hidden = false;
    });

    document.getElementById("languageSelect")?.addEventListener("change", () => {
        renderCatalog();
        for (const option of sectorSelect.options) {
            if (!option.value) continue;
            const sector = SMALL_BUSINESS_SECTORS.find((item) => item.value === option.value);
            if (!sector) continue;
            const presentation = SECTOR_PRESENTATION[sector.value];
            const index = SMALL_BUSINESS_SECTORS.indexOf(sector);
            option.textContent = `${String(index + 1).padStart(2, "0")} — ${currentLanguage() === "en" ? presentation.en : sector.label}`;
        }
        if (sectorSelect.value) sectorSelect.dispatchEvent(new Event("change"));
    });
});
