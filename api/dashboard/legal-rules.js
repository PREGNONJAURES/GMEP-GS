function legalRuleDate(value) {
    if (!value) return "sans limite";
    return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(
        new Date(`${value}T00:00:00`)
    );
}

async function loadLegalRuleSets() {
    const list = document.getElementById("legalRulesList");
    if (!list) return;
    try {
        const profile = await apiRequest("/api/auth/me/");
        const organization = profile.memberships?.[0];
        const canManageRules = ["admin", "director"].includes(organization?.role);
        const form = document.getElementById("legalRulesForm");
        const message = document.getElementById("legalRulesMessage");
        if (form) form.hidden = !canManageRules;
        if (!canManageRules && message) {
            message.textContent = "La création et la vérification des barèmes sont réservées aux administrateurs et directeurs.";
        }
        const country = document.getElementById("ruleCountry");
        const regime = document.getElementById("ruleRegime");
        if (country && !country.value) country.value = organization?.country_code || "";
        if (regime && !regime.value) regime.value = organization?.tax_regime || "";
        const response = await apiRequest("/api/legal/rule-sets/");
        const rules = Array.isArray(response) ? response : response.results;
        if (!Array.isArray(rules)) throw new Error("La liste des barèmes est invalide.");
        list.replaceChildren();
        if (!rules.length) {
            const empty = document.createElement("li");
            empty.textContent = "Aucun barème configuré.";
            list.append(empty);
            return;
        }
        for (const rule of rules) {
            const item = document.createElement("li");
            const description = document.createElement("span");
            description.textContent =
                `${rule.country_code} · ${rule.tax_regime} · ` +
                `${legalRuleDate(rule.effective_from)} – ${legalRuleDate(rule.effective_to)} · ` +
                `${rule.source_label} · ${rule.verified ? "Vérifié" : "Brouillon"}`;
            item.append(description);
            if (!rule.verified && canManageRules) {
                const verifyButton = document.createElement("button");
                verifyButton.type = "button";
                verifyButton.textContent = "Vérifier et activer";
                verifyButton.addEventListener("click", async () => {
                    if (!window.confirm("Confirmez-vous avoir vérifié ces règles auprès de la source officielle ?")) {
                        return;
                    }
                    verifyButton.disabled = true;
                    try {
                        await apiRequest(`/api/legal/rule-sets/${rule.id}/verify/`, {
                            method: "POST",
                            body: JSON.stringify({}),
                        });
                        await loadLegalRuleSets();
                    } catch (error) {
                        const message = document.getElementById("legalRulesMessage");
                        if (message) message.textContent = error instanceof Error
                            ? error.message
                            : "Impossible de vérifier le barème.";
                        verifyButton.disabled = false;
                    }
                });
                item.append(" ", verifyButton);
            }
            list.append(item);
        }
    } catch (error) {
        const message = document.getElementById("legalRulesMessage");
        if (message) message.textContent = error instanceof Error
            ? error.message
            : "Impossible de charger les barèmes.";
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("legalRulesForm");
    form?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.getElementById("legalRulesMessage");
        const button = form.querySelector("button[type='submit']");
        if (message) message.textContent = "";
        if (button) button.disabled = true;
        try {
            const values = Object.fromEntries(new FormData(form).entries());
            const payrollRules = JSON.parse(String(values.payroll_rules));
            const taxRules = JSON.parse(String(values.tax_rules));
            values.country_code = String(values.country_code).trim().toUpperCase();
            values.effective_to = values.effective_to || null;
            values.payroll_rules = payrollRules;
            values.tax_rules = taxRules;
            await apiRequest("/api/legal/rule-sets/", {
                method: "POST",
                body: JSON.stringify(values),
            });
            form.reset();
            if (message) message.textContent =
                "Barème enregistré en brouillon. Il ne sera utilisé qu’après vérification.";
            await loadLegalRuleSets();
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "Impossible d’enregistrer le barème.";
        } finally {
            if (button) button.disabled = false;
        }
    });
});
