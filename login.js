async function login(email, password) {
    const data = await apiRequest("/api/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
    });
    await initializeCsrfToken();
    return data;
}

async function registerAccount(formData) {
    const values = Object.fromEntries(formData.entries());
    if (values.password !== values.password_confirm) {
        throw new Error("Les mots de passe ne correspondent pas.");
    }
    delete values.password_confirm;
    return apiRequest("/api/auth/register/", {
        method: "POST",
        body: JSON.stringify(values),
    });
}

async function registerSmallBusiness(formData) {
    const values = Object.fromEntries(formData.entries());
    if (values.password !== values.password_confirm) {
        throw new Error("Les mots de passe ne correspondent pas.");
    }
    delete values.password_confirm;
    return apiRequest("/api/auth/register/small-business/", {
        method: "POST",
        body: JSON.stringify(values),
    });
}

async function registerEmployee(formData) {
    const values = Object.fromEntries(formData.entries());
    if (values.password !== values.password_confirm) {
        throw new Error("Les mots de passe ne correspondent pas.");
    }
    delete values.password_confirm;
    return apiRequest("/api/auth/register/employee/", {
        method: "POST",
        body: JSON.stringify(values),
    });
}

async function verifyEmployeeEmail(formData) {
    return apiRequest("/api/auth/verify-email/", {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(formData.entries())),
    });
}

function isOrganizationManager(profile) {
    return profile.memberships?.some((membership) =>
        ["admin", "director"].includes(membership.role)
    ) || false;
}

function setRegistrationChoice(formId) {
    document.getElementById("registrationChoices")?.setAttribute("hidden", "");
    for (const id of [
        "smallBusinessRegistrationForm",
        "registrationForm",
        "employeeRegistrationForm",
        "employeeVerificationForm",
    ]) {
        const form = document.getElementById(id);
        if (form) form.hidden = id !== formId;
    }
}

async function loadRegistrationCountries() {
    const select = document.getElementById("organizationCountryCode");
    const help = document.getElementById("countryCodeHelp");
    if (!select) return;

    try {
        const result = await apiRequest("/api/reference/countries/");
        if (!Array.isArray(result.countries) || !result.countries.length) {
            throw new Error("La liste des pays ISO est invalide.");
        }
        const displayNames = new Intl.DisplayNames(["fr"], { type: "region" });
        const countries = result.countries.map((code) => ({
            code,
            name: displayNames.of(code) || code,
        })).sort((first, second) =>
            first.name.localeCompare(second.name, "fr")
        );
        select.replaceChildren(new Option("Sélectionnez un pays", ""));
        for (const country of countries) {
            select.add(new Option(`${country.name} (${country.code})`, country.code));
        }
    } catch (error) {
        const fallback = document.createElement("input");
        fallback.id = select.id;
        fallback.name = select.name;
        fallback.type = "text";
        fallback.autocomplete = "country";
        fallback.maxLength = 2;
        fallback.pattern = "[A-Za-z]{2}";
        fallback.placeholder = "Ex. CI";
        fallback.required = true;
        select.replaceWith(fallback);
        if (help) {
            help.textContent =
                "La liste ISO est indisponible. Saisissez un code pays ISO 3166-1 alpha-2 valide.";
        }
        console.error("Chargement de la liste des pays ISO impossible :", error);
    }
}

async function logout() {
    try {
        await apiRequest("/api/auth/logout/", { method: "POST" });
    } finally {
    document.getElementById("loginSection")?.setAttribute("hidden", "");
    document.getElementById("homeSection")?.removeAttribute("hidden");
    document.getElementById("toolbarLogin")?.removeAttribute("hidden");
    document.body.classList.remove("login-page-active");
    const brandLink = document.querySelector(".app-toolbar .brand-lockup");
    if (brandLink) brandLink.href = "#homeSection";
    window.history.replaceState({ page: "home" }, "", "#homeSection");
    document.getElementById("dashboardSection")?.setAttribute("hidden", "");
    document.getElementById("logoutButton")?.setAttribute("hidden", "");
    document.getElementById("toolbarSearch")?.setAttribute("hidden", "");
    document.getElementById("moduleMenuToggle")?.setAttribute("hidden", "");
    document.getElementById("moduleNavigation")?.setAttribute("hidden", "");
    document.getElementById("moduleMenuToggle")?.setAttribute("aria-expanded", "false");
    document.getElementById("registerToggle")?.removeAttribute("hidden");
    document.getElementById("registerSection")?.setAttribute("hidden", "");
    document.getElementById("authRegisterPrompt")?.removeAttribute("hidden");
    document.getElementById("loginForm")?.removeAttribute("hidden");
    document.getElementById("authHeading")?.removeAttribute("hidden");
    document.getElementById("passwordResetToggle")?.removeAttribute("hidden");
    document.getElementById("passwordResetRequestSection")?.setAttribute("hidden", "");
    document.getElementById("passwordResetToggle")?.setAttribute("aria-expanded", "false");
    document.getElementById("mfaLoginForm")?.setAttribute("hidden", "");
    document.getElementById("employeeVerificationForm")?.setAttribute("hidden", "");
    document.getElementById("smallBusinessRegistrationForm")?.setAttribute("hidden", "");
    document.getElementById("employeeRegistrationForm")?.setAttribute("hidden", "");
    document.getElementById("registrationChoices")?.removeAttribute("hidden");
    document.getElementById("teamManagementSection")?.setAttribute("hidden", "");
    showCompanyEnrollmentCode("");
    document.getElementById("teamProgressRows")?.replaceChildren();
    document.getElementById("securityHeading")?.closest("section")?.setAttribute("hidden", "");
    for (const id of [
        "homeClientsKpi",
        "homeEmployeesKpi",
        "homeProductsKpi",
        "homeOrdersKpi",
        "homeRevenueKpi",
    ]) {
        const metric = document.getElementById(id);
        if (metric) metric.textContent = "—";
    }
    const dashboardError = document.getElementById("dashboardError");
    const loginError = document.getElementById("loginError");
    if (dashboardError) {
        dashboardError.textContent = "";
        dashboardError.hidden = true;
    }
    if (loginError) {
        loginError.textContent = "";
        loginError.hidden = true;
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
    }
}

function displayValidationErrors(target, error) {
    if (!target) return;
    target.textContent = error instanceof Error
        ? error.message
        : "Une erreur inattendue est survenue.";
    target.hidden = false;
}

function setupPasswordConfirmation(form) {
    const password = form?.querySelector("[name='password']");
    const confirmation = form?.querySelector("[name='password_confirm']");
    const message = form?.querySelector("[data-password-match]");
    if (!password || !confirmation || !message) return;

    const updateMatch = () => {
        const hasConfirmation = confirmation.value.length > 0;
        const matches = password.value === confirmation.value;
        confirmation.setCustomValidity(
            hasConfirmation && !matches
                ? "Les mots de passe ne correspondent pas."
                : ""
        );
        confirmation.setAttribute(
            "aria-invalid",
            String(hasConfirmation && !matches)
        );
        message.hidden = !hasConfirmation;
        message.dataset.state = matches ? "match" : "mismatch";
        message.textContent = !hasConfirmation
            ? ""
            : matches
                ? "Les mots de passe correspondent."
                : "Les mots de passe ne correspondent pas.";
    };

    password.addEventListener("input", updateMatch);
    confirmation.addEventListener("input", updateMatch);
}

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("loginForm");
    const mfaForm = document.getElementById("mfaLoginForm");
    const registrationForm = document.getElementById("registrationForm");
    const smallBusinessForm = document.getElementById("smallBusinessRegistrationForm");
    const employeeForm = document.getElementById("employeeRegistrationForm");
    const employeeVerificationForm = document.getElementById("employeeVerificationForm");
    [
        registrationForm,
        smallBusinessForm,
        employeeForm,
    ].forEach(setupPasswordConfirmation);
    const registrationButton = registrationForm?.querySelector("button[type='submit']");
    const errorElement = document.getElementById("loginError");
    const registerError = document.getElementById("registerError");
    const submitButton = form?.querySelector("button[type='submit']");
    const logoutButton = document.getElementById("logoutButton");
    const registerToggle = document.getElementById("registerToggle");
    const backToLogin = document.getElementById("backToLogin");
    const resetToggle = document.getElementById("passwordResetToggle");
    const resetForm = document.getElementById("passwordResetRequestSection");
    const resetMessage = document.getElementById("passwordResetRequestMessage");
    const mfaLoginError = document.getElementById("mfaLoginError");
    const mfaSetupButton = document.getElementById("mfaSetupButton");
    const mfaInstructions = document.getElementById("mfaSetupInstructions");
    const mfaSecret = document.getElementById("mfaSecret");
    const mfaSettingsMessage = document.getElementById("mfaSettingsMessage");
    const mfaDisableForm = document.getElementById("mfaDisableForm");
    const mfaRecoveryCodes = document.getElementById("mfaRecoveryCodes");
    const companyCodeButton = document.getElementById("rotateCompanyCode");

    if (registrationButton) registrationButton.disabled = true;
    void loadRegistrationCountries().finally(() => {
        if (registrationButton) registrationButton.disabled = false;
    });

    mfaSetupButton?.addEventListener("click", async () => {
        if (mfaSettingsMessage) mfaSettingsMessage.textContent = "";
        try {
            const setup = await apiRequest("/api/auth/mfa/setup/", { method: "POST" });
            if (mfaSecret) mfaSecret.textContent = setup.secret;
            mfaInstructions?.removeAttribute("hidden");
            mfaSetupButton.setAttribute("hidden", "");
        } catch (error) {
            if (mfaSettingsMessage) {
                mfaSettingsMessage.textContent = error instanceof Error
                    ? error.message
                    : "Impossible de préparer la double authentification.";
            }
        }
    });

    companyCodeButton?.addEventListener("click", async () => {
        const message = document.getElementById("teamManagementMessage");
        if (message) message.textContent = "";
        companyCodeButton.disabled = true;
        try {
            const result = await apiRequest("/api/auth/company-code/", {
                method: "POST",
                body: JSON.stringify({}),
            });
            showCompanyEnrollmentCode(result.enrollment_code);
            if (message) {
                message.textContent = "Le mot clé a été renouvelé. L’ancien mot clé n’est plus valide.";
            }
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "Impossible de renouveler le mot clé.";
        } finally {
            companyCodeButton.disabled = false;
        }
    });

    document.getElementById("mfaConfirmForm")?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (mfaSettingsMessage) mfaSettingsMessage.textContent = "";
        const values = new FormData(event.currentTarget);
        try {
            const result = await apiRequest("/api/auth/mfa/confirm/", {
                method: "POST",
                body: JSON.stringify({ otp: values.get("otp") }),
            });
            if (mfaSettingsMessage) mfaSettingsMessage.textContent = result.detail;
            if (mfaRecoveryCodes && Array.isArray(result.recovery_codes)) {
                mfaRecoveryCodes.textContent = result.recovery_codes.join("\n");
                mfaRecoveryCodes.hidden = false;
            }
            mfaInstructions?.setAttribute("hidden", "");
            await refreshMfaStatus();
        } catch (error) {
            if (mfaSettingsMessage) {
                mfaSettingsMessage.textContent = error instanceof Error
                    ? error.message
                    : "Impossible d’activer la double authentification.";
            }
        }
    });

    mfaDisableForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (mfaSettingsMessage) mfaSettingsMessage.textContent = "";
        const values = new FormData(mfaDisableForm);
        try {
            const result = await apiRequest("/api/auth/mfa/disable/", {
                method: "POST",
                body: JSON.stringify({
                    password: values.get("password"),
                    otp: values.get("otp"),
                }),
            });
            if (mfaSettingsMessage) mfaSettingsMessage.textContent = result.detail;
            mfaDisableForm.reset();
            await refreshMfaStatus();
        } catch (error) {
            if (mfaSettingsMessage) {
                mfaSettingsMessage.textContent = error instanceof Error
                    ? error.message
                    : "Impossible de désactiver la double authentification.";
            }
        }
    });

    mfaForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (mfaLoginError) {
            mfaLoginError.hidden = true;
            mfaLoginError.textContent = "";
        }
        try {
            const session = await apiRequest("/api/auth/mfa/verify/", {
                method: "POST",
                body: JSON.stringify({ otp: new FormData(mfaForm).get("otp") }),
            });
            await initializeCsrfToken();
            const profile = session.user;
            if (!profile || !Array.isArray(profile.memberships)) {
                throw new Error("Le serveur n’a pas renvoyé le profil de connexion.");
            }
            if (isOrganizationManager(profile)) await loadDashboard();
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        } catch (error) {
            displayValidationErrors(mfaLoginError, error);
        }
    });

    resetToggle?.addEventListener("click", () => {
        resetForm?.toggleAttribute("hidden");
        resetToggle.setAttribute("aria-expanded", String(!resetForm?.hidden));
    });
    resetForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (resetMessage) resetMessage.textContent = "";
        const button = resetForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const email = new FormData(resetForm).get("email");
            const result = await apiRequest("/api/auth/password-reset/", {
                method: "POST",
                body: JSON.stringify({ email }),
            });
            if (resetMessage) resetMessage.textContent = result.detail;
            resetForm.reset();
        } catch (error) {
            if (resetMessage) {
                resetMessage.textContent = error instanceof Error
                    ? error.message
                    : "Impossible d’envoyer la demande.";
            }
        } finally {
            if (button) button.disabled = false;
        }
    });
    if (logoutButton) {
        logoutButton.addEventListener("click", () => {
            void logout().catch((error) => {
                console.error("Erreur lors de la déconnexion :", error);
            });
        });
    }
    if (registerToggle) {
        registerToggle.addEventListener("click", () => {
            document.getElementById("registerSection")?.removeAttribute("hidden");
            document.getElementById("authRegisterPrompt")?.setAttribute("hidden", "");
            document.getElementById("authHeading")?.setAttribute("hidden", "");
            document.getElementById("loginForm")?.setAttribute("hidden", "");
            document.getElementById("mfaLoginForm")?.setAttribute("hidden", "");
            document.getElementById("passwordResetToggle")?.setAttribute("hidden", "");
            resetForm?.setAttribute("hidden", "");
            resetToggle?.setAttribute("aria-expanded", "false");
            registerToggle.setAttribute("aria-expanded", "true");
            document.getElementById("smallBusinessToggle")?.focus();
        });
    }
    backToLogin?.addEventListener("click", () => {
        document.getElementById("registerSection")?.setAttribute("hidden", "");
        document.getElementById("registrationChoices")?.removeAttribute("hidden");
        setRegistrationChoice("");
        document.getElementById("authRegisterPrompt")?.removeAttribute("hidden");
        document.getElementById("authHeading")?.removeAttribute("hidden");
        document.getElementById("loginForm")?.removeAttribute("hidden");
        document.getElementById("passwordResetToggle")?.removeAttribute("hidden");
        registerToggle?.setAttribute("aria-expanded", "false");
        document.getElementById("email")?.focus();
    });
    document.getElementById("smallBusinessToggle")?.addEventListener("click", () =>
        setRegistrationChoice("smallBusinessRegistrationForm")
    );
    document.getElementById("fullCompanyToggle")?.addEventListener("click", () =>
        setRegistrationChoice("registrationForm")
    );
    document.getElementById("employeeToggle")?.addEventListener("click", () =>
        setRegistrationChoice("employeeRegistrationForm")
    );
    document.querySelectorAll(".registration-choice-back").forEach((button) => {
        button.addEventListener("click", () => {
            setRegistrationChoice("");
            document.getElementById("registrationChoices")?.removeAttribute("hidden");
        });
    });

    form?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (errorElement) {
            errorElement.hidden = true;
            errorElement.textContent = "";
        }

        const formData = new FormData(form);
        const email = String(formData.get("email") || "").trim();
        const password = String(formData.get("password") || "");
        if (!email || !password) {
            if (errorElement) {
                errorElement.textContent = "Saisissez votre nom d’utilisateur et votre mot de passe.";
                errorElement.hidden = false;
            }
            return;
        }

        if (submitButton) {
            submitButton.disabled = true;
            submitButton.setAttribute("aria-busy", "true");
        }

        try {
            const session = await login(email, password);
            if (session.mfa_required) {
                form.setAttribute("hidden", "");
                mfaForm?.removeAttribute("hidden");
                document.getElementById("loginOtp")?.focus();
                return;
            }
            const profile = session.user;
            if (!profile || !Array.isArray(profile.memberships)) {
                throw new Error("Le serveur n’a pas renvoyé le profil de connexion.");
            }
            if (isOrganizationManager(profile)) await loadDashboard();
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        } catch (error) {
            console.error("Erreur de connexion :", error);
            if (errorElement) {
                errorElement.textContent = error instanceof Error
                    ? error.message
                    : "Une erreur inattendue est survenue.";
                errorElement.hidden = false;
            }
        } finally {
            if (submitButton) {
                submitButton.disabled = false;
                submitButton.removeAttribute("aria-busy");
            }
        }
    });

    registrationForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (registerError) {
            registerError.hidden = true;
            registerError.textContent = "";
        }
        const button = registrationForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const account = await registerAccount(new FormData(registrationForm));
            await initializeCsrfToken();
            const profile = await apiRequest("/api/auth/me/");
            await loadDashboard();
            showAuthenticatedDashboard(
                account.organization?.name,
                profile,
                account.enrollment_code
            );
        } catch (error) {
            console.error("Erreur lors de la création du compte :", error);
            if (registerError) {
                registerError.textContent = error instanceof Error
                    ? error.message
                    : "Impossible de créer le compte.";
                registerError.hidden = false;
            }
        } finally {
            if (button) button.disabled = false;
        }
    });

    smallBusinessForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = document.getElementById("smallBusinessRegisterError");
        if (error) {
            error.hidden = true;
            error.textContent = "";
        }
        const button = smallBusinessForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const account = await registerSmallBusiness(new FormData(smallBusinessForm));
            await initializeCsrfToken();
            const profile = await apiRequest("/api/auth/me/");
            await loadDashboard();
            showAuthenticatedDashboard(
                account.organization?.name,
                profile,
                account.enrollment_code
            );
        } catch (error) {
            displayValidationErrors(
                document.getElementById("smallBusinessRegisterError"),
                error
            );
        } finally {
            if (button) button.disabled = false;
        }
    });

    employeeForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = document.getElementById("employeeRegisterError");
        if (error) {
            error.hidden = true;
            error.textContent = "";
        }
        const button = employeeForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const result = await registerEmployee(new FormData(employeeForm));
            document.getElementById("verificationEmail").value = result.email;
            setRegistrationChoice("employeeVerificationForm");
            document.getElementById("employeeVerificationMessage").textContent =
                result.detail;
            document.getElementById("verificationCode")?.focus();
        } catch (error) {
            displayValidationErrors(
                document.getElementById("employeeRegisterError"),
                error
            );
        } finally {
            if (button) button.disabled = false;
        }
    });

    employeeVerificationForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.getElementById("employeeVerificationMessage");
        if (message) message.textContent = "";
        const button = employeeVerificationForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            await verifyEmployeeEmail(new FormData(employeeVerificationForm));
            await initializeCsrfToken();
            const profile = await apiRequest("/api/auth/me/");
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        } catch (error) {
            if (message) {
                message.textContent = error instanceof Error
                    ? error.message
                    : "Impossible de valider votre compte.";
            }
        } finally {
            if (button) button.disabled = false;
        }
    });

    void initializeCsrfToken()
        .then(async () => {
            try {
                const profile = await apiRequest("/api/auth/me/");
                if (isOrganizationManager(profile)) await loadDashboard();
                showAuthenticatedDashboard(
                    profile.memberships?.[0]?.organization_name,
                    profile
                );
            } catch (error) {
                if (error instanceof APIError && [401, 403].includes(error.status)) {
                    return;
                }
                throw error;
            }
        })
        .catch((error) => {
            console.error("Initialisation de sécurité impossible :", error);
            displayValidationErrors(errorElement, error);
        });
});

function showAuthenticatedDashboard(organizationName = "", profile = {}, enrollmentCode = "") {
    document.getElementById("loginSection")?.setAttribute("hidden", "");
    document.getElementById("homeSection")?.setAttribute("hidden", "");
    document.getElementById("toolbarLogin")?.setAttribute("hidden", "");
    document.body.classList.remove("login-page-active");
    const brandLink = document.querySelector(".app-toolbar .brand-lockup");
    if (brandLink) brandLink.href = "#dashboardSection";
    window.history.replaceState({ page: "dashboard" }, "", "#dashboardSection");
    document.getElementById("registerSection")?.setAttribute("hidden", "");
    document.getElementById("registerToggle")?.setAttribute("hidden", "");
    document.getElementById("dashboardSection")?.removeAttribute("hidden");
    document.getElementById("logoutButton")?.removeAttribute("hidden");
    document.getElementById("moduleMenuToggle")?.removeAttribute("hidden");
    document.getElementById("securityHeading")?.closest("section")?.removeAttribute("hidden");
    const organizationDisplay = document.getElementById("organizationNameDisplay");
    if (organizationDisplay) organizationDisplay.textContent = organizationName;
    const membership = profile.memberships?.[0];
    const isManager = ["admin", "director"].includes(membership?.role);
    const isOwner = membership?.role === "admin";
    const serviceDomain = profile.service_domain || "";
    document.getElementById("employeeDomainDisplay")?.replaceChildren(
        document.createTextNode(serviceDomain.replaceAll("_", " "))
    );
    applyEmployeeModuleAccess(isManager, serviceDomain);
    const teamManagement = document.getElementById("teamManagementSection");
    if (teamManagement) teamManagement.hidden = !isOwner;
    if (isOwner) {
        showCompanyEnrollmentCode(enrollmentCode);
        void loadTeamProgress();
    }
    void refreshMfaStatus();
    if (isManager) void loadLegalRuleSets();
    void loadErpModules(membership?.role || "", serviceDomain);
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function applyEmployeeModuleAccess(isManager, serviceDomain) {
    const dashboard = document.getElementById("dashboardSection");
    const employeeHome = document.getElementById("employeeDomainHome");
    const domainDisplay = document.getElementById("employeeDomainDisplay");
    const domainLabels = {
        accounting: "Comptabilité et finances",
        human_resources: "Ressources humaines",
        sales: "Commerce et ventes",
        operations: "Opérations, stock et logistique",
    };
    if (dashboard) dashboard.dataset.accountType = isManager ? "manager" : "employee";
    if (employeeHome) employeeHome.hidden = isManager;
    if (domainDisplay) domainDisplay.hidden = isManager;
    const domainLabel = domainLabels[serviceDomain] || "Espace métier";
    const domainHeading = document.getElementById("employeeDomainHeading");
    const domainDescription = document.getElementById("employeeDomainDescription");
    if (domainHeading) domainHeading.textContent = domainLabel;
    if (domainDisplay) domainDisplay.textContent = domainLabel;
    if (domainDescription) {
        domainDescription.textContent =
            `Vous avez accès aux modules de votre domaine : ${domainLabel}.`;
    }

    for (const selector of [
        "#toolbarSearch", "#dashboardSection > .dashboard",
        "#dashboardSection > .dashboard-details",
    ]) {
        const element = document.querySelector(selector);
        if (element) element.hidden = !isManager;
    }

    const accessByDomain = {
        accounting: [
            "accountingSection", "payrollSection", "taxSection", "purchasesSection",
            "bankingSection", "documentsSection",
        ],
        human_resources: ["payrollSection", "recruitmentSection", "documentsSection"],
        sales: ["dataExchangeSection", "documentsSection"],
        operations: [
            "purchasesSection", "tendersSection", "maintenanceSection",
            "productionSection", "dataExchangeSection", "documentsSection",
        ],
    };
    const allowed = new Set(accessByDomain[serviceDomain] || []);
    for (const section of document.querySelectorAll("#dashboardSection .module[id]")) {
        if (section.id === "teamManagementSection" || section.id === "employeeDomainHome") continue;
        section.hidden = !isManager && !allowed.has(section.id);
    }
    for (const link of document.querySelectorAll(".module-navigation a[href^='#']")) {
        const target = document.querySelector(link.getAttribute("href"));
        link.hidden = !isManager && (!target || target.hidden);
    }
    if (!isManager) {
        const clientsAllowed = serviceDomain === "sales";
        const productsAllowed = serviceDomain === "operations";
        for (const element of document.querySelectorAll(
            "#dataExchangeSection a[href*='/clients/'], #clientImportForm"
        )) {
            element.hidden = !clientsAllowed;
        }
        for (const element of document.querySelectorAll(
            "#dataExchangeSection a[href*='/products/'], #productImportForm"
        )) {
            element.hidden = !productsAllowed;
        }
    }
}

function showCompanyEnrollmentCode(code = "") {
    const output = document.getElementById("companyEnrollmentCode");
    if (output) {
        output.textContent = code || "Le mot clé n’est visible qu’à sa création.";
    }
}

async function loadTeamProgress() {
    const rows = document.getElementById("teamProgressRows");
    const message = document.getElementById("teamManagementMessage");
    if (!rows) return;
    try {
        const data = await apiRequest("/api/auth/team-progress/");
        rows.replaceChildren();
        if (!Array.isArray(data.employees) || !data.employees.length) {
            const row = rows.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 4;
            cell.textContent = "Aucun employé n’a encore validé son compte.";
            return;
        }
        for (const employee of data.employees) {
            const row = rows.insertRow();
            row.insertCell().textContent =
                `${employee.first_name} ${employee.last_name} (${employee.email})`;
            row.insertCell().textContent = employee.job_title || "—";
            row.insertCell().textContent = employee.service_domain.replaceAll("_", " ");
            row.insertCell().textContent = employee.modules.length
                ? employee.modules.map((module) =>
                    `${module.object_type}: ${module.actions} action(s), dernière activité ${
                        new Intl.DateTimeFormat("fr-FR").format(
                            new Date(module.last_activity)
                        )
                    }`
                ).join("; ")
                : "Aucune activité enregistrée";
        }
        if (message) message.textContent = "";
    } catch (error) {
        if (message) message.textContent = error instanceof Error
            ? error.message
            : "Impossible de charger l’activité de l’équipe.";
    }
}

async function refreshMfaStatus() {
    const status = document.getElementById("mfaStatus");
    const setupButton = document.getElementById("mfaSetupButton");
    const disableForm = document.getElementById("mfaDisableForm");
    if (!status) return;
    try {
        const result = await apiRequest("/api/auth/mfa/status/");
        status.textContent = result.enabled
            ? "La double authentification est activée pour ce compte."
            : "La double authentification n’est pas activée.";
        if (setupButton) setupButton.hidden = result.enabled;
        if (disableForm) disableForm.hidden = !result.enabled;
    } catch (error) {
        status.textContent = error instanceof Error
            ? error.message
            : "Impossible de vérifier les paramètres de sécurité.";
    }
}
