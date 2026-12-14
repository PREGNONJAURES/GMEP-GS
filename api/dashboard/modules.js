function moduleResults(response) {
    const results = Array.isArray(response) ? response : response?.results;
    if (!Array.isArray(results)) throw new Error("La liste reçue du serveur est invalide.");
    return results;
}

async function moduleList(path) {
    return moduleResults(await apiRequest(path));
}

function moduleTextList(elementId, values, format) {
    const list = document.getElementById(elementId);
    if (!list) return;
    list.replaceChildren();
    if (!values.length) {
        const empty = document.createElement("li");
        empty.textContent = "Aucun élément.";
        list.append(empty);
        return;
    }
    for (const value of values) {
        const item = document.createElement("li");
        item.append(document.createTextNode(format(value)));
        list.append(item);
    }
}

function addModuleAction(item, label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", async () => {
        button.disabled = true;
        try {
            await action();
            await loadErpModules();
        } catch (error) {
            showModuleError(error);
            button.disabled = false;
        }
    });
    item.append(" ", button);
}

function showModuleError(error) {
    const message = error instanceof Error ? error.message : "L’opération a échoué.";
    for (const id of [
        "accountingMessage", "payrollMessage", "taxMessage",
        "purchaseMessage", "maintenanceMessage",
        "productionMessage", "recruitmentMessage",         "reportingMessage", "procurementMessage", "documentMessage", "bankMessage",
        "dataImportMessage", "clientsMessage",
    ]) {
        const element = document.getElementById(id);
        if (element && !element.textContent) element.textContent = message;
    }
}

function registerModuleForm(formId, messageId, createPayload, endpoint, reload = true) {
    const form = document.getElementById(formId);
    form?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.getElementById(messageId);
        const button = form.querySelector("button[type='submit']");
        if (message) message.textContent = "";
        if (button) button.disabled = true;
        try {
            await apiRequest(endpoint, {
                method: "POST",
                body: JSON.stringify(createPayload(new FormData(form))),
            });
            form.reset();
            if (message) message.textContent = "Enregistré avec succès.";
            if (reload) await loadErpModules();
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "L’enregistrement a échoué.";
        } finally {
            if (button) button.disabled = false;
        }
    });
}

function registerFileForm(formId, messageId, endpoint, buildPayload = null) {
    const form = document.getElementById(formId);
    form?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.getElementById(messageId);
        const button = form.querySelector("button[type='submit']");
        if (message) message.textContent = "";
        if (button) button.disabled = true;
        try {
            const formData = new FormData(form);
            const body = buildPayload ? buildPayload(formData) : formData;
            const result = await apiRequest(endpoint, { method: "POST", body });
            form.reset();
            if (message) {
                message.textContent = result.imported !== undefined
                    ? `Import réussi : ${result.imported} ligne(s).`
                    : "Enregistré avec succès.";
            }
            await loadErpModules();
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "L’enregistrement a échoué.";
        } finally {
            if (button) button.disabled = false;
        }
    });
}

function jsonField(values, field) {
    try {
        return JSON.parse(String(values.get(field)));
    } catch {
        throw new Error(`Le champ ${field} doit contenir un JSON valide.`);
    }
}

async function loadAccountingModule() {
    const [accounts, journals, entries] = await Promise.all([
        moduleList("/api/accounting/accounts/"),
        moduleList("/api/accounting/journals/"),
        moduleList("/api/accounting/entries/"),
    ]);
    moduleTextList("accountingAccountsList", accounts, (item) =>
        `${item.code} — ${item.name} (${item.account_type}) · ID ${item.id}`
    );
    moduleTextList("accountingJournalsList", journals, (item) =>
        `${item.code} — ${item.name} · ID ${item.id}`
    );
    const journalSelect = document.getElementById("entryJournal");
    if (journalSelect) {
        journalSelect.replaceChildren();
        for (const journal of journals) {
            const option = document.createElement("option");
            option.value = journal.id;
            option.textContent = `${journal.code} — ${journal.name}`;
            journalSelect.append(option);
        }
    }
    const list = document.getElementById("accountingEntriesList");
    list?.replaceChildren();
    for (const entry of entries) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${entry.reference} · ${entry.entry_date} · ${entry.status} · débit ${entry.total_debit} / crédit ${entry.total_credit}`
        ));
        if (entry.status === "draft") {
            addModuleAction(item, "Comptabiliser", async () => {
                await apiRequest(`/api/accounting/entries/${entry.id}/post/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        } else if (entry.status === "posted" && !entry.reversal_of) {
            addModuleAction(item, "Extourner", async () => {
                await apiRequest(`/api/accounting/entries/${entry.id}/reverse/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!entries.length) moduleTextList("accountingEntriesList", [], () => "");
}

async function loadPayrollModule() {
    const [employees, runs] = await Promise.all([
        moduleList("/api/employees/"),
        moduleList("/api/payroll/runs/"),
    ]);
    moduleTextList("payrollEmployeesList", employees, (employee) =>
        `${employee.prenom} ${employee.nom} · matricule ${employee.matricule} · ID ${employee.id}`
    );
    const list = document.getElementById("payrollRunsList");
    list?.replaceChildren();
    for (const run of runs) {
        const item = document.createElement("li");
        const netTotal = (run.slips || []).reduce(
            (total, slip) => total + Number(slip.net_pay || 0), 0
        );
        item.append(document.createTextNode(
            `${run.period_start} – ${run.period_end} · ${run.status} · net ${new Intl.NumberFormat("fr-FR").format(netTotal)}`
        ));
        if (run.status === "draft") {
            addModuleAction(item, "Valider", async () => {
                await apiRequest(`/api/payroll/runs/${run.id}/approve/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        } else if (run.status === "approved") {
            addModuleAction(item, "Marquer payée", async () => {
                await apiRequest(`/api/payroll/runs/${run.id}/mark_paid/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!runs.length) moduleTextList("payrollRunsList", [], () => "");
}

async function loadTaxModule() {
    const declarations = await moduleList("/api/tax/declarations/");
    const list = document.getElementById("taxDeclarationsList");
    list?.replaceChildren();
    for (const declaration of declarations) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${declaration.tax_type} · ${declaration.period_start} – ${declaration.period_end} · ` +
            `${declaration.status} · dû ${declaration.amount_due} ${declaration.currency}`
        ));
        if (declaration.status === "draft") {
            addModuleAction(item, "Confirmer le dépôt externe", async () => {
                const externalReference = window.prompt(
                    "Après le dépôt sur le portail fiscal officiel, saisissez sa référence de confirmation."
                );
                if (!externalReference?.trim()) {
                    throw new Error("Le dépôt externe et sa référence sont requis.");
                }
                await apiRequest(`/api/tax/declarations/${declaration.id}/file/`, {
                    method: "POST",
                    body: JSON.stringify({
                        external_reference: externalReference.trim(),
                        confirm_external_filing: true,
                    }),
                });
            });
        } else if (declaration.status === "filed") {
            addModuleAction(item, "Marquer payée", async () => {
                await apiRequest(`/api/tax/declarations/${declaration.id}/mark_paid/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!declarations.length) moduleTextList("taxDeclarationsList", [], () => "");
}

async function loadPurchaseModule() {
    const [suppliers, products, orders] = await Promise.all([
        moduleList("/api/suppliers/"),
        moduleList("/api/products/"),
        moduleList("/api/purchase-orders/"),
    ]);
    moduleTextList("purchaseReferencesList", [
        ...suppliers.map((item) => ({
            label: `Fournisseur ${item.code} — ${item.name}`, id: item.id,
        })),
        ...products.map((item) => ({
            label: `Produit ${item.code} — ${item.designation}`, id: item.id,
        })),
    ], (item) => `${item.label} · ID ${item.id}`);
    const list = document.getElementById("purchaseOrdersList");
    list?.replaceChildren();
    for (const order of orders) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${order.reference} · ${order.status} · total ${order.total_amount}`
        ));
        const actionNames = {
            draft: ["Soumettre", "submit"],
            submitted: ["Approuver", "approve"],
            approved: ["Réceptionner le stock", "receive"],
        };
        const action = actionNames[order.status];
        if (action) {
            addModuleAction(item, action[0], async () => {
                await apiRequest(`/api/purchase-orders/${order.id}/${action[1]}/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        if (["draft", "submitted"].includes(order.status)) {
            addModuleAction(item, "Annuler", async () => {
                await apiRequest(`/api/purchase-orders/${order.id}/cancel/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!orders.length) moduleTextList("purchaseOrdersList", [], () => "");
}

async function loadMaintenanceModule() {
    const [equipment, workOrders] = await Promise.all([
        moduleList("/api/equipment/"),
        moduleList("/api/maintenance/work-orders/"),
    ]);
    const options = document.getElementById("workOrderEquipment");
    if (options) {
        options.replaceChildren();
        for (const item of equipment) {
            const option = document.createElement("option");
            option.value = item.id;
            option.textContent = `${item.code} — ${item.name}`;
            options.append(option);
        }
    }
    moduleTextList("equipmentList", equipment, (item) =>
        `${item.code} — ${item.name} · ${item.status} · ID ${item.id}`
    );
    const list = document.getElementById("workOrdersList");
    list?.replaceChildren();
    for (const workOrder of workOrders) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${workOrder.title} · ${workOrder.equipment_code} · ${workOrder.status}`
        ));
        if (workOrder.status === "open") {
            addModuleAction(item, "Démarrer", async () => {
                await apiRequest(`/api/maintenance/work-orders/${workOrder.id}/start/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        } else if (workOrder.status === "in_progress") {
            addModuleAction(item, "Terminer", async () => {
                await apiRequest(`/api/maintenance/work-orders/${workOrder.id}/complete/`, {
                    method: "POST", body: JSON.stringify({ cost: workOrder.cost }),
                });
            });
        }
        if (["open", "in_progress"].includes(workOrder.status)) {
            addModuleAction(item, "Annuler", async () => {
                await apiRequest(`/api/maintenance/work-orders/${workOrder.id}/cancel/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!workOrders.length) moduleTextList("workOrdersList", [], () => "");
}

async function loadProductionModule() {
    const [products, boms, orders] = await Promise.all([
        moduleList("/api/products/"),
        moduleList("/api/production/boms/"),
        moduleList("/api/production/orders/"),
    ]);
    moduleTextList("productionProductsList", products, (product) =>
        `${product.code} — ${product.designation} · stock ${product.stock_actuel} · ID ${product.id}`
    );
    moduleTextList("bomsList", boms, (bom) =>
        `${bom.code} — ${bom.name} · produit fini ${bom.product_name} · ID ${bom.id}`
    );
    const list = document.getElementById("productionOrdersList");
    list?.replaceChildren();
    for (const order of orders) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${order.reference} · ${order.product_name} × ${order.quantity} · ${order.status}`
        ));
        if (order.status === "planned") {
            addModuleAction(item, "Démarrer (consommer matières)", async () => {
                await apiRequest(`/api/production/orders/${order.id}/start/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
            addModuleAction(item, "Annuler", async () => {
                await apiRequest(`/api/production/orders/${order.id}/cancel/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        } else if (order.status === "in_progress") {
            addModuleAction(item, "Terminer (ajouter produit fini)", async () => {
                await apiRequest(`/api/production/orders/${order.id}/complete/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        list?.append(item);
    }
    if (!orders.length) moduleTextList("productionOrdersList", [], () => "");
}

async function loadRecruitmentModule() {
    const applications = await moduleList("/api/recruitment/applications/");
    const list = document.getElementById("applicationsList");
    list?.replaceChildren();
    const nextStages = {
        received: ["Présélection", "screening"],
        screening: ["Planifier un entretien", "interview"],
        interview: ["Faire une offre", "offered"],
    };
    for (const application of applications) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${application.position} · ${application.first_name} ${application.last_name} · ` +
            `${application.email} · ${application.status}`
        ));
        const stage = nextStages[application.status];
        if (stage) {
            addModuleAction(item, stage[0], async () => {
                await apiRequest(`/api/recruitment/applications/${application.id}/update_status/`, {
                    method: "POST",
                    body: JSON.stringify({ status: stage[1] }),
                });
            });
            addModuleAction(item, "Refuser", async () => {
                await apiRequest(`/api/recruitment/applications/${application.id}/update_status/`, {
                    method: "POST",
                    body: JSON.stringify({ status: "rejected" }),
                });
            });
        }
        if (application.status === "offered") {
            const matricule = document.createElement("input");
            matricule.type = "text";
            matricule.maxLength = 50;
            matricule.required = true;
            matricule.placeholder = "Matricule employé";
            matricule.setAttribute("aria-label", `Matricule pour ${application.first_name} ${application.last_name}`);
            const hireButton = document.createElement("button");
            hireButton.type = "button";
            hireButton.textContent = "Embaucher";
            hireButton.addEventListener("click", async () => {
                if (!matricule.value.trim()) {
                    matricule.reportValidity();
                    return;
                }
                hireButton.disabled = true;
                try {
                    await apiRequest(`/api/recruitment/applications/${application.id}/hire/`, {
                        method: "POST",
                        body: JSON.stringify({ matricule: matricule.value.trim() }),
                    });
                    await loadErpModules();
                } catch (error) {
                    showModuleError(error);
                    hireButton.disabled = false;
                }
            });
            item.append(" ", matricule, " ", hireButton);
            addModuleAction(item, "Refuser", async () => {
                await apiRequest(`/api/recruitment/applications/${application.id}/update_status/`, {
                    method: "POST",
                    body: JSON.stringify({ status: "rejected" }),
                });
            });
        }
        list.append(item);
    }
    if (!applications.length) moduleTextList("applicationsList", [], () => "");
}

async function loadTenderModule() {
    const [tenders, suppliers] = await Promise.all([
        moduleList("/api/tenders/"),
        moduleList("/api/suppliers/"),
    ]);
    const tenderSelect = document.getElementById("tenderBidTender");
    const supplierSelect = document.getElementById("tenderBidSupplier");
    tenderSelect?.replaceChildren();
    supplierSelect?.replaceChildren();
    for (const tender of tenders.filter((item) => item.status === "open")) {
        const option = document.createElement("option");
        option.value = tender.id;
        option.textContent = `${tender.reference} — ${tender.title}`;
        tenderSelect?.append(option);
    }
    for (const supplier of suppliers) {
        const option = document.createElement("option");
        option.value = supplier.id;
        option.textContent = `${supplier.code} — ${supplier.name}`;
        supplierSelect?.append(option);
    }
    const list = document.getElementById("tendersList");
    list?.replaceChildren();
    for (const tender of tenders) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${tender.reference} · ${tender.title} · ${tender.status} · ` +
            `échéance ${tender.closes_at} · ${tender.bids.length} offre(s)`
        ));
        if (tender.status === "draft") {
            addModuleAction(item, "Publier", async () => {
                await apiRequest(`/api/tenders/${tender.id}/publish/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        } else if (tender.status === "open") {
            addModuleAction(item, "Clôturer", async () => {
                await apiRequest(`/api/tenders/${tender.id}/close/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        if (["draft", "open", "closed"].includes(tender.status)) {
            addModuleAction(item, "Annuler", async () => {
                await apiRequest(`/api/tenders/${tender.id}/cancel/`, {
                    method: "POST", body: JSON.stringify({}),
                });
            });
        }
        if (tender.status === "closed" && tender.bids.length) {
            const bidSelect = document.createElement("select");
            bidSelect.setAttribute("aria-label", `Offre retenue pour ${tender.reference}`);
            for (const bid of tender.bids) {
                const option = document.createElement("option");
                option.value = bid.id;
                option.textContent = `${bid.supplier_name} · ${bid.amount} ${bid.currency}`;
                bidSelect.append(option);
            }
            const awardButton = document.createElement("button");
            awardButton.type = "button";
            awardButton.textContent = "Attribuer";
            awardButton.addEventListener("click", async () => {
                awardButton.disabled = true;
                try {
                    await apiRequest(`/api/tenders/${tender.id}/award/`, {
                        method: "POST",
                        body: JSON.stringify({ bid: Number(bidSelect.value) }),
                    });
                    await loadErpModules();
                } catch (error) {
                    showModuleError(error);
                    awardButton.disabled = false;
                }
            });
            item.append(" ", bidSelect, " ", awardButton);
        }
        for (const bid of tender.bids) {
            const bidLine = document.createElement("p");
            bidLine.textContent = `Offre ${bid.supplier_name} : ${bid.amount} ${bid.currency}`;
            item.append(bidLine);
        }
        list?.append(item);
    }
    if (!tenders.length) moduleTextList("tendersList", [], () => "");
}

async function loadBankingModule() {
    const [accounts, statementLines, accountingAccounts] = await Promise.all([
        moduleList("/api/bank/accounts/"),
        moduleList("/api/bank/statement-lines/"),
        moduleList("/api/accounting/accounts/"),
    ]);
    const bankAccountSelect = document.getElementById("bankStatementAccount");
    const accountingAccountSelect = document.getElementById("bankAccountingAccount");
    bankAccountSelect?.replaceChildren();
    accountingAccountSelect?.replaceChildren();
    if (accountingAccountSelect) {
        const empty = document.createElement("option");
        empty.value = "";
        empty.textContent = "Aucun";
        accountingAccountSelect.append(empty);
    }
    for (const account of accounts.filter((item) => item.is_active)) {
        const option = document.createElement("option");
        option.value = account.id;
        option.textContent = `${account.name} · ${account.currency}`;
        bankAccountSelect?.append(option);
    }
    for (const account of accountingAccounts) {
        const option = document.createElement("option");
        option.value = account.id;
        option.textContent = `${account.code} — ${account.name}`;
        accountingAccountSelect?.append(option);
    }
    moduleTextList("bankAccountsList", accounts, (account) =>
        `${account.name} · ${account.bank_name} · ${account.currency} · ` +
        `compte se terminant par ${account.account_last4 || "—"}`
    );
    const lineList = document.getElementById("bankStatementList");
    lineList?.replaceChildren();
    for (const line of statementLines.filter((item) => !item.accounting_transaction)) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${line.transaction_date} · ${line.description} · débit ${line.debit} / crédit ${line.credit}`
        ));
        const entryId = document.createElement("input");
        entryId.type = "number";
        entryId.min = "1";
        entryId.placeholder = "ID écriture comptabilisée";
        entryId.setAttribute("aria-label", `ID écriture pour ${line.description}`);
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "Rapprocher";
        button.addEventListener("click", async () => {
            if (!entryId.value) {
                entryId.reportValidity();
                return;
            }
            button.disabled = true;
            try {
                await apiRequest(`/api/bank/statement-lines/${line.id}/reconcile/`, {
                    method: "POST",
                    body: JSON.stringify({ accounting_transaction: Number(entryId.value) }),
                });
                await loadErpModules();
            } catch (error) {
                showModuleError(error);
                button.disabled = false;
            }
        });
        item.append(" ", entryId, " ", button);
        lineList?.append(item);
    }
    if (!lineList?.children.length) moduleTextList("bankStatementList", [], () => "");
}

async function loadDocumentModule() {
    const documents = await moduleList("/api/documents/");
    const list = document.getElementById("documentsList");
    list?.replaceChildren();
    for (const documentRecord of documents) {
        const item = document.createElement("li");
        item.append(document.createTextNode(
            `${documentRecord.title} · ${documentRecord.category || "Sans catégorie"} · ` +
            `${documentRecord.original_filename} · ${(documentRecord.file_size / 1024).toFixed(1)} Ko · ` +
            `SHA-256 ${documentRecord.sha256}`
        ));
        const download = document.createElement("a");
        download.href = documentRecord.download_url;
        download.textContent = "Télécharger";
        item.append(" ", download);
        list?.append(item);
    }
    if (!documents.length) moduleTextList("documentsList", [], () => "");
}

function renderReportingMetrics(report) {
    const container = document.getElementById("reportingMetrics");
    if (!container) return;
    container.replaceChildren();
    const labels = {
        confirmed_revenue: "Revenus confirmés",
        approved_purchase_value: "Achats approuvés",
        approved_payroll_gross: "Masse salariale brute validée",
        inventory_purchase_value: "Valeur de stock au coût d’achat",
        active_customers: "Clients actifs",
        active_products: "Produits actifs",
        active_employees: "Employés actifs",
        production_orders: "Ordres de production",
        recruitment_applications: "Candidatures",
    };
    for (const [key, value] of Object.entries(report.metrics)) {
        const card = document.createElement("article");
        card.className = "module";
        const heading = document.createElement("h3");
        heading.textContent = labels[key] || key;
        const metric = document.createElement("p");
        const number = Number(value);
        metric.textContent = Number.isFinite(number)
            ? new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(number)
            : String(value);
        card.append(heading, metric);
        container.append(card);
    }
}

function renderReportingTrends(report) {
    const chart = document.getElementById("reportingTrendChart");
    const body = document.getElementById("reportingTrends");
    if (!body || !chart) return;
    body.replaceChildren();
    chart.replaceChildren();
    const series = [
        ["confirmed_revenue", "Revenus"],
        ["approved_purchase_value", "Achats"],
        ["approved_payroll_gross", "Masse salariale"],
    ];
    const maxValue = Math.max(
        0,
        ...report.trends.flatMap((trend) =>
            series.map(([key]) => Number(trend[key])).filter(Number.isFinite)
        )
    );
    for (const trend of report.trends) {
        const monthCard = document.createElement("article");
        monthCard.className = "trend-month";
        monthCard.setAttribute("role", "listitem");
        const monthTitle = document.createElement("h4");
        monthTitle.textContent = trend.month;
        monthCard.append(monthTitle);
        for (const [key, label] of series) {
            const value = Number(trend[key]);
            const line = document.createElement("div");
            line.className = "trend-line";
            const caption = document.createElement("span");
            caption.textContent = `${label} · ${new Intl.NumberFormat("fr-FR", {
                maximumFractionDigits: 2,
            }).format(value)} ${report.currency}`;
            const progress = document.createElement("progress");
            progress.max = maxValue || 1;
            progress.value = Number.isFinite(value) ? value : 0;
            progress.setAttribute("aria-label", `${trend.month} : ${label}`);
            line.append(caption, progress);
            monthCard.append(line);
        }
        chart.append(monthCard);

        const row = document.createElement("tr");
        const values = [
            trend.month,
            trend.confirmed_revenue,
            trend.approved_purchase_value,
            trend.approved_payroll_gross,
            report.currency,
        ];
        for (const value of values) {
            const cell = document.createElement("td");
            const amount = Number(value);
            cell.textContent = Number.isFinite(amount) && String(value) !== trend.month
                ? new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(amount)
                : String(value);
            row.append(cell);
        }
        body.append(row);
    }
}

function renderReportingForecast(forecast, currency) {
    const container = document.getElementById("reportingForecast");
    if (!container) return;
    container.replaceChildren();
    if (!forecast?.available || !Array.isArray(forecast.series)) {
        const explanation = document.createElement("p");
        explanation.textContent = forecast?.reason || "Prévision non disponible.";
        container.append(explanation);
        return;
    }

    const note = document.createElement("p");
    note.textContent =
        "Projection linéaire indicative fondée sur l’historique affiché ; ce n’est pas une prévision certifiée.";
    container.append(note);
    const table = document.createElement("table");
    const heading = document.createElement("thead");
    const headerRow = document.createElement("tr");
    for (const label of [
        "Mois projeté", "Revenus", "Achats", "Masse salariale",
    ]) {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headerRow.append(cell);
    }
    heading.append(headerRow);
    table.append(heading);

    const body = document.createElement("tbody");
    const metrics = [
        "confirmed_revenue",
        "approved_purchase_value",
        "approved_payroll_gross",
    ];
    for (const row of forecast.series) {
        const tableRow = document.createElement("tr");
        const month = document.createElement("td");
        month.textContent = row.month;
        tableRow.append(month);
        for (const key of metrics) {
            const cell = document.createElement("td");
            const amount = Number(row[key]);
            cell.textContent = Number.isFinite(amount)
                ? `${new Intl.NumberFormat("fr-FR", {
                    maximumFractionDigits: 2,
                }).format(amount)} ${currency}`
                : "—";
            tableRow.append(cell);
        }
        body.append(tableRow);
    }
    table.append(body);
    container.append(table);
}

async function loadReportingModule(startDate, endDate) {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const summaryQuery = params.toString();
    const summarySuffix = summaryQuery ? `?${summaryQuery}` : "";
    const trendsParams = new URLSearchParams(params);
    trendsParams.set("forecast_months", "6");
    const [report, trends] = await Promise.all([
        apiRequest(`/api/reporting/summary/${summarySuffix}`),
        apiRequest(`/api/reporting/trends/?${trendsParams.toString()}`),
    ]);
    renderReportingMetrics(report);
    renderReportingTrends(trends);
    renderReportingForecast(trends.forecast, trends.currency);
    const csvLink = document.getElementById("reportCsvLink");
    if (csvLink) {
        const csvParams = new URLSearchParams(params);
        csvParams.set("export", "csv");
        csvLink.href = `/api/reporting/summary/?${csvParams.toString()}`;
    }
    const trendsCsvLink = document.getElementById("reportTrendsCsvLink");
    if (trendsCsvLink) {
        const csvParams = new URLSearchParams(params);
        csvParams.set("export", "csv");
        trendsCsvLink.href = `/api/reporting/trends/?${csvParams.toString()}`;
    }
}

let activeModuleRole = "";
let activeEnabledModules = [];

async function loadErpModules(
    role = activeModuleRole,
    enabledModules = activeEnabledModules
) {
    activeModuleRole = role;
    activeEnabledModules = enabledModules;
    const loadersByModule = {
        clients: loadClientsModule,
        accounting: loadAccountingModule,
        payroll: loadPayrollModule,
        tax: loadTaxModule,
        purchases: loadPurchaseModule,
        maintenance: loadMaintenanceModule,
        production: loadProductionModule,
        recruitment: loadRecruitmentModule,
        tenders: loadTenderModule,
        banking: loadBankingModule,
        documents: loadDocumentModule,
        reporting: () => loadReportingModule(),
    };
    const modules = ["admin", "director"].includes(role)
        ? Object.keys(loadersByModule)
        : enabledModules;
    const loaders = [...new Set(modules)]
        .map((module) => loadersByModule[module])
        .filter((loader) => typeof loader === "function");
    const results = await Promise.allSettled(loaders.map((load) => load()));
    const failed = results.find((result) => result.status === "rejected");
    if (failed) showModuleError(failed.reason);
}

async function loadClientsModule() {
    const clients = await moduleList("/api/clients/");
    document.getElementById("clientForm")?.removeAttribute("hidden");
    document.getElementById("clientsList")?.removeAttribute("hidden");
    moduleTextList(
        "clientsList",
        clients,
        (client) => `${client.code_client} · ${client.raison_sociale}`
    );
}

document.addEventListener("DOMContentLoaded", () => {
    registerModuleForm("clientForm", "clientsMessage", (values) => ({
        code_client: values.get("code_client"),
        raison_sociale: values.get("raison_sociale"),
        telephone: values.get("telephone"),
        email: values.get("email"),
        adresse: values.get("adresse"),
        notes: values.get("notes"),
    }), "/api/clients/");
    registerModuleForm("accountForm", "accountingMessage", (values) => ({
        code: values.get("code"), name: values.get("name"),
        account_type: values.get("account_type"),
    }), "/api/accounting/accounts/");
    registerModuleForm("journalForm", "accountingMessage", (values) => ({
        code: values.get("code"), name: values.get("name"),
    }), "/api/accounting/journals/");
    registerModuleForm("accountingEntryForm", "accountingMessage", (values) => ({
        journal: Number(values.get("journal")),
        reference: values.get("reference"),
        description: values.get("description"),
        entry_date: values.get("entry_date"),
        lines: jsonField(values, "lines"),
    }), "/api/accounting/entries/");
    registerModuleForm("payrollRunForm", "payrollMessage", (values) => ({
        period_start: values.get("period_start"),
        period_end: values.get("period_end"),
        payslips: jsonField(values, "payslips"),
    }), "/api/payroll/runs/");
    registerModuleForm("taxDeclarationForm", "taxMessage", (values) =>
        Object.fromEntries(values.entries()), "/api/tax/declarations/");
    registerModuleForm("purchaseOrderForm", "purchaseMessage", (values) => ({
        supplier: Number(values.get("supplier")),
        reference: values.get("reference"),
        expected_at: values.get("expected_at") || null,
        lines: jsonField(values, "lines"),
    }), "/api/purchase-orders/");
    registerModuleForm("equipmentForm", "maintenanceMessage", (values) => ({
        code: values.get("code"), name: values.get("name"),
        location: values.get("location"),
        acquired_at: values.get("acquired_at") || null,
    }), "/api/equipment/");
    registerModuleForm("workOrderForm", "maintenanceMessage", (values) => ({
        equipment: Number(values.get("equipment")),
        work_type: values.get("work_type"),
        title: values.get("title"),
        description: values.get("description"),
        scheduled_at: values.get("scheduled_at")
            ? new Date(values.get("scheduled_at")).toISOString()
            : null,
    }), "/api/maintenance/work-orders/");
    registerModuleForm("bomForm", "productionMessage", (values) => ({
        code: values.get("code"),
        name: values.get("name"),
        product: Number(values.get("product")),
        lines: jsonField(values, "lines"),
    }), "/api/production/boms/");
    registerModuleForm("productionOrderForm", "productionMessage", (values) => ({
        bill_of_materials: Number(values.get("bill_of_materials")),
        reference: values.get("reference"),
        quantity: values.get("quantity"),
    }), "/api/production/orders/");
    registerModuleForm("applicationForm", "recruitmentMessage", (values) =>
        Object.fromEntries(values.entries()), "/api/recruitment/applications/");
    registerModuleForm("tenderForm", "procurementMessage", (values) => ({
        reference: values.get("reference"),
        title: values.get("title"),
        description: values.get("description"),
        closes_at: new Date(values.get("closes_at")).toISOString(),
    }), "/api/tenders/");
    registerModuleForm("tenderBidForm", "procurementMessage", (values) => ({
        tender: Number(values.get("tender")),
        supplier: Number(values.get("supplier")),
        amount: values.get("amount"),
        proposal: values.get("proposal"),
    }), "/api/tender-bids/");
    registerModuleForm("bankAccountForm", "bankMessage", (values) => ({
        name: values.get("name"),
        bank_name: values.get("bank_name"),
        account_number: values.get("account_number"),
        currency: values.get("currency").toUpperCase(),
        opening_balance: values.get("opening_balance"),
        accounting_account: values.get("accounting_account")
            ? Number(values.get("accounting_account"))
            : null,
    }), "/api/bank/accounts/");
    registerFileForm("bankStatementForm", "bankMessage", "/api/bank/statement-import/");
    registerFileForm("documentForm", "documentMessage", "/api/documents/");
    registerFileForm(
        "clientImportForm", "dataImportMessage", "/api/data/clients/import/"
    );
    registerFileForm(
        "productImportForm", "dataImportMessage", "/api/data/products/import/"
    );

    document.getElementById("reportingForm")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        const message = document.getElementById("reportingMessage");
        if (message) message.textContent = "";
        try {
            await loadReportingModule(values.get("start_date"), values.get("end_date"));
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "Impossible de charger le rapport.";
        }
    });
});
