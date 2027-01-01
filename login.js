async function login(email, password) {
    return apiRequest("/api/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
    });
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

async function resendEmployeeVerification(email) {
    return apiRequest("/api/auth/resend-verification/", {
        method: "POST",
        body: JSON.stringify({ email }),
    });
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
    document.body.classList.remove("dashboard-page-active");
    const brandLink = document.querySelector(".app-toolbar .brand-lockup");
    if (brandLink) brandLink.href = "#homeSection";
    window.history.replaceState({ page: "home" }, "", "#homeSection");
    document.getElementById("dashboardSection")?.setAttribute("hidden", "");
    document.getElementById("logoutButton")?.setAttribute("hidden", "");
    document.getElementById("toolbarSearch")?.setAttribute("hidden", "");
    document.getElementById("moduleMenuToggle")?.setAttribute("hidden", "");
    document.getElementById("moduleNavigation")?.setAttribute("hidden", "");
    document.getElementById("moduleMenuToggle")?.setAttribute("aria-expanded", "false");
    document.querySelectorAll("#moduleNavigation a[aria-current]").forEach((link) => {
        link.removeAttribute("aria-current");
    });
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
    const mfaEnrollmentForm = document.getElementById("mfaEnrollmentForm");
    const startMfaEnrollmentButton = document.getElementById("startMfaEnrollment");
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
    const moduleAccessForm = document.getElementById("moduleAccessForm");
    const setMfaMessage = (message, state = "") => {
        if (!mfaSettingsMessage) return;
        mfaSettingsMessage.textContent = message;
        if (state) mfaSettingsMessage.dataset.state = state;
        else delete mfaSettingsMessage.dataset.state;
    };

    moduleAccessForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.getElementById("moduleAccessMessage");
        const values = new FormData(moduleAccessForm);
        const button = moduleAccessForm.querySelector("button[type='submit']");
        if (message) message.textContent = "";
        if (button) button.disabled = true;
        try {
            await apiRequest("/api/auth/module-access/", {
                method: "POST",
                body: JSON.stringify({
                    module: values.get("module"),
                    reason: values.get("reason"),
                }),
            });
            moduleAccessForm.reset();
            if (message) message.textContent =
                "Votre demande a été envoyée au directeur pour validation.";
            await loadModuleAccess(false);
        } catch (error) {
            if (message) message.textContent = error instanceof Error
                ? error.message
                : "Impossible d’envoyer la demande d’accès.";
        } finally {
            if (button) button.disabled = false;
        }
    });

    if (registrationButton) registrationButton.disabled = true;
    void loadRegistrationCountries().finally(() => {
        if (registrationButton) registrationButton.disabled = false;
    });

    mfaSetupButton?.addEventListener("click", async () => {
        setMfaMessage("");
        mfaSetupButton.disabled = true;
        mfaSetupButton.setAttribute("aria-busy", "true");
        try {
            const setup = await apiRequest("/api/auth/mfa/setup/", { method: "POST" });
            if (mfaSecret) mfaSecret.textContent = setup.secret;
            mfaInstructions?.removeAttribute("hidden");
            mfaSetupButton.setAttribute("hidden", "");
            setMfaMessage(
                "Clé créée. Ajoutez-la dans votre application, puis saisissez le code à 6 chiffres.",
                "success"
            );
        } catch (error) {
            setMfaMessage(
                error instanceof Error
                    ? error.message
                    : "Impossible de préparer la double authentification.",
                "error"
            );
        } finally {
            mfaSetupButton.disabled = false;
            mfaSetupButton.removeAttribute("aria-busy");
        }
    });

    startMfaEnrollmentButton?.addEventListener("click", async () => {
        const message = document.getElementById("mfaEnrollmentError");
        const secret = document.getElementById("mfaEnrollmentSecret");
        if (message) {
            message.hidden = true;
            message.textContent = "";
        }
        startMfaEnrollmentButton.disabled = true;
        try {
            const setup = await apiRequest("/api/auth/mfa/enroll/start/", {
                method: "POST",
            });
            if (secret) {
                secret.textContent =
                    `Ajoutez cette clé à votre application d’authentification : ${setup.secret}`;
            }
            document.getElementById("mfaEnrollmentOtp")?.focus();
        } catch (error) {
            displayValidationErrors(message, error);
        } finally {
            startMfaEnrollmentButton.disabled = false;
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
        setMfaMessage("");
        const values = new FormData(event.currentTarget);
        const confirmButton = event.currentTarget.querySelector("button[type='submit']");
        if (confirmButton) {
            confirmButton.disabled = true;
            confirmButton.setAttribute("aria-busy", "true");
        }
        try {
            const result = await apiRequest("/api/auth/mfa/confirm/", {
                method: "POST",
                body: JSON.stringify({ otp: values.get("otp") }),
            });
            setMfaMessage(result.detail, "success");
            if (mfaRecoveryCodes && Array.isArray(result.recovery_codes)) {
                mfaRecoveryCodes.textContent = result.recovery_codes.join("\n");
                mfaRecoveryCodes.hidden = false;
            }
            mfaInstructions?.setAttribute("hidden", "");
            await refreshMfaStatus();
            const profile = await apiRequest("/api/auth/me/");
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        } catch (error) {
            setMfaMessage(
                error instanceof Error
                    ? error.message
                    : "Impossible d’activer la double authentification.",
                "error"
            );
        } finally {
            if (confirmButton) {
                confirmButton.disabled = false;
                confirmButton.removeAttribute("aria-busy");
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
            const profile = session.user;
            if (!profile || !Array.isArray(profile.memberships)) {
                throw new Error("Le serveur n’a pas renvoyé le profil de connexion.");
            }
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        } catch (error) {
            displayValidationErrors(mfaLoginError, error);
        }
    });

    mfaEnrollmentForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const errorElement = document.getElementById("mfaEnrollmentError");
        if (errorElement) {
            errorElement.hidden = true;
            errorElement.textContent = "";
        }
        const button = mfaEnrollmentForm.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const result = await apiRequest("/api/auth/mfa/enroll/finish/", {
                method: "POST",
                body: JSON.stringify({
                    otp: new FormData(mfaEnrollmentForm).get("otp"),
                }),
            });
            const profile = result.user;
            if (!profile || !Array.isArray(profile.memberships)) {
                throw new Error("Le serveur n’a pas renvoyé le profil sécurisé.");
            }
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
            if (mfaRecoveryCodes && Array.isArray(result.recovery_codes)) {
                mfaRecoveryCodes.textContent =
                    `Codes de secours — conservez-les en lieu sûr :\n${result.recovery_codes.join("\n")}`;
                mfaRecoveryCodes.hidden = false;
            }
        } catch (caught) {
            displayValidationErrors(errorElement, caught);
        } finally {
            if (button) button.disabled = false;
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
            if (session.mfa_setup_required) {
                form.setAttribute("hidden", "");
                mfaEnrollmentForm?.removeAttribute("hidden");
                startMfaEnrollmentButton?.click();
                return;
            }
            const profile = session.user;
            if (!profile || !Array.isArray(profile.memberships)) {
                throw new Error("Le serveur n’a pas renvoyé le profil de connexion.");
            }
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
            const profile = await apiRequest("/api/auth/me/");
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
            const profile = await apiRequest("/api/auth/me/");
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

    document.getElementById("resendVerificationButton")?.addEventListener(
        "click",
        async (event) => {
            const button = event.currentTarget;
            const message = document.getElementById("employeeVerificationMessage");
            const email = document.getElementById("verificationEmail")?.value.trim();
            if (!email) {
                if (message) message.textContent = "Saisissez votre adresse e-mail.";
                document.getElementById("verificationEmail")?.focus();
                return;
            }
            button.disabled = true;
            if (message) message.textContent = "";
            try {
                const result = await resendEmployeeVerification(email);
                if (message) message.textContent = result.detail;
                document.getElementById("verificationCode")?.focus();
            } catch (error) {
                if (message) {
                    message.textContent = error instanceof Error
                        ? error.message
                        : "L’e-mail de validation n’a pas pu être envoyé.";
                }
            } finally {
                window.setTimeout(() => {
                    button.disabled = false;
                }, 1000);
            }
        }
    );

    void apiRequest("/api/auth/me/")
        .then((profile) => {
            showAuthenticatedDashboard(
                profile.memberships?.[0]?.organization_name,
                profile
            );
        })
        .catch((error) => {
            if (error instanceof APIError && [401, 403].includes(error.status)) {
                return;
            }
            console.error("Initialisation de sécurité impossible :", error);
            displayValidationErrors(errorElement, error);
        });
});

function showAuthenticatedDashboard(organizationName = "", profile = {}, enrollmentCode = "") {
    document.getElementById("loginSection")?.setAttribute("hidden", "");
    document.getElementById("homeSection")?.setAttribute("hidden", "");
    document.getElementById("toolbarLogin")?.setAttribute("hidden", "");
    document.body.classList.remove("login-page-active");
    document.body.classList.add("dashboard-page-active");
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
    decorateServicePages();
    const membership = profile.memberships?.[0];
    const isManager = ["admin", "director"].includes(membership?.role);
    const isOwner = membership?.role === "admin";
    const serviceDomain = profile.service_domain || "";
    const availableModules = new Set([
        ...(membership?.default_modules || []),
        ...(membership?.approved_modules || []),
    ]);
    applySectorWorkspace(membership, availableModules);
    document.getElementById("employeeDomainDisplay")?.replaceChildren(
        document.createTextNode(serviceDomain.replaceAll("_", " "))
    );
    applyEmployeeModuleAccess(isManager, serviceDomain, availableModules);
    const teamManagement = document.getElementById("teamManagementSection");
    if (teamManagement) teamManagement.hidden = !isOwner;
    void refreshMfaStatus();
    if (isOwner) {
        showCompanyEnrollmentCode(enrollmentCode);
        void loadTeamProgress();
    }
    void loadModuleAccess(isManager);
    if (isManager || availableModules.has("legal_rules")) {
        void loadLegalRuleSets();
    }
    if (isManager) void loadDashboard();
    void loadErpModules(membership?.role || "", [...availableModules]);
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function decorateServicePages() {
    const servicePages = {
        clientsSection: ["CRM · RELATIONS CLIENTS", "#0d9f93"],
        accountingSection: ["FINANCE · COMPTABILITÉ", "#6578ee"],
        payrollSection: ["ÉQUIPE · PAIE", "#a06ee8"],
        taxSection: ["CONFORMITÉ · FISCALITÉ", "#df9a3c"],
        purchasesSection: ["OPÉRATIONS · ACHATS", "#d68142"],
        maintenanceSection: ["OPÉRATIONS · MAINTENANCE", "#318aa8"],
        productionSection: ["OPÉRATIONS · PRODUCTION", "#3a9b70"],
        recruitmentSection: ["ÉQUIPE · RECRUTEMENT", "#c96d91"],
        tendersSection: ["FOURNISSEURS · APPELS D’OFFRES", "#9270d1"],
        bankingSection: ["FINANCE · TRÉSORERIE", "#3986c7"],
        documentsSection: ["ESPACE DE TRAVAIL · DOCUMENTS", "#68849f"],
        dataExchangeSection: ["ESPACE DE TRAVAIL · DONNÉES", "#5684ad"],
        reportingSection: ["PILOTAGE · ANALYSE", "#248c91"],
        assistantSection: ["PILOTAGE · ASSISTANT", "#6e71c9"],
        legalRulesSection: ["CONFORMITÉ · RÈGLES LÉGALES", "#b78336"],
    };

    for (const [sectionId, [label, accent]] of Object.entries(servicePages)) {
        const section = document.getElementById(sectionId);
        const heading = section?.querySelector(":scope > h2");
        if (!section || !heading) continue;
        section.style.setProperty("--service-accent", accent);
        if (section.querySelector(":scope > .service-page-kicker")) continue;
        const kicker = document.createElement("span");
        kicker.className = "service-page-kicker";
        kicker.textContent = label;
        heading.before(kicker);
    }
}

function applySectorWorkspace(membership, availableModules) {
    const dashboard = document.getElementById("dashboardSection");
    if (!dashboard) return;
    dashboard._workspaceMembership = membership;
    dashboard._workspaceModules = availableModules;
    if (!dashboard.dataset.languageListener) {
        dashboard.dataset.languageListener = "true";
        document.getElementById("languageSelect")?.addEventListener("change", () => {
            applySectorWorkspace(dashboard._workspaceMembership, dashboard._workspaceModules);
        });
    }
    const dashboardHeading = dashboard.querySelector(".page-heading h1");

    const isSmall = membership?.organization_type === "small";
    if (!isSmall) {
        if (dashboardHeading) dashboardHeading.textContent = "Tableau de bord";
        dashboard.dataset.workspace = "full";
        dashboard.dataset.sector = "";
        dashboard.style.removeProperty("--sector-accent");
        document.getElementById("sectorWorkspaceBanner")?.remove();
        for (const article of dashboard.querySelectorAll(".dashboard > article.module")) {
            article.hidden = false;
        }
        return;
    }

    const sector = membership?.sector || "other";
    const workspace = window.GMEP_SECTOR_WORKSPACES?.[sector]
        || window.GMEP_SECTOR_WORKSPACES?.other;
    if (!workspace) return;
    let isEnglish = false;
    try {
        isEnglish = localStorage.getItem("gmep-language") === "en";
    } catch {
        isEnglish = document.documentElement.lang === "en";
    }
    const workspaceLabel = isEnglish ? (workspace.labelEn || workspace.label) : workspace.label;

    if (dashboardHeading) dashboardHeading.textContent = `Pilotage · ${workspace.label}`;
    dashboard.dataset.workspace = "small";
    dashboard.dataset.sector = sector;
    dashboard.style.setProperty("--sector-accent", workspace.accent);
    document.getElementById("sectorWorkspaceBanner")?.remove();

    const banner = document.createElement("section");
    banner.id = "sectorWorkspaceBanner";
    banner.className = "sector-workspace-banner";
    banner.setAttribute("aria-label", `Espace petite entreprise ${workspace.label}`);
    const processItems = workspace.process.map((step) =>
        `<li><span aria-hidden="true">${workspace.process.indexOf(step) + 1}</span>${step}</li>`
    ).join("");
    const englishProcess = {
        "Prospecter et enregistrer": "Prospect and register",
        "Confirmer la commande": "Confirm the order",
        "Livrer et encaisser": "Deliver and collect",
        "Suivre les stocks": "Track inventory",
        "Renseigner les journaux": "Prepare ledgers",
        "Saisir les écritures": "Enter transactions",
        "Rapprocher la banque": "Reconcile banking",
        "Préparer les déclarations": "Prepare filings",
        "Collecter les données financières": "Collect financial data",
        "Analyser la trésorerie": "Analyze cash flow",
        "Valider la paie": "Validate payroll",
        "Produire le reporting": "Produce reports",
        "Qualifier le besoin": "Qualify the need",
        "Planifier la mission": "Plan the assignment",
        "Exécuter et documenter": "Execute and document",
        "Facturer et clôturer": "Invoice and close",
        "Cadrer la mission": "Frame the assignment",
        "Planifier les livrables": "Plan deliverables",
        "Suivre les interventions": "Track interventions",
        "Remettre le rapport": "Submit the report",
        "Ouvrir la demande": "Open the request",
        "Diagnostiquer": "Diagnose",
        "Maintenir l’équipement": "Maintain the equipment",
        "Clôturer l’intervention": "Close the intervention",
        "Acquérir le client": "Acquire the customer",
        "Activer le service": "Activate the service",
        "Gérer les équipements": "Manage equipment",
        "Planifier l’expédition": "Plan the shipment",
        "Recevoir ou expédier": "Receive or ship",
        "Contrôler les stocks": "Control inventory",
        "Rapprocher les mouvements": "Reconcile movements",
        "Planifier le trajet": "Plan the route",
        "Affecter le véhicule": "Assign the vehicle",
        "Exécuter la livraison": "Complete the delivery",
        "Clôturer et facturer": "Close and invoice",
        "Planifier la campagne": "Plan the season",
        "Approvisionner": "Source supplies",
        "Suivre la production": "Track production",
        "Valoriser la récolte": "Sell the harvest",
        "Planifier les lots": "Plan batches",
        "Préparer les matières": "Prepare materials",
        "Produire": "Produce",
        "Contrôler et vendre": "Check and sell",
        "Suivre les troupeaux": "Track the herd",
        "Planifier l’alimentation": "Plan feeding",
        "Suivre les intrants": "Track inputs",
        "Chiffrer le chantier": "Estimate the project",
        "Planifier les équipes": "Schedule teams",
        "Préparer les composants": "Prepare components",
        "Contrôler la qualité": "Check quality",
        "Recevoir la demande": "Receive the request",
        "Établir le devis": "Prepare the quote",
        "Intervenir": "Perform intervention",
        "Finaliser la facturation": "Finalize invoicing",
        "Étudier le site": "Assess the site",
        "Concevoir l’installation": "Design the system",
        "Installer": "Install",
        "Assurer la maintenance": "Provide maintenance",
        "Référencer le bien": "List the property",
        "Qualifier le prospect": "Qualify the prospect",
        "Visiter": "Arrange a visit",
        "Finaliser le dossier": "Finalize the file",
        "Accueil du patient": "Patient reception",
        "Créer le dossier": "Create the file",
        "Suivre les soins": "Track care",
        "Clôturer les documents": "Complete documents",
        "Inscrire": "Enroll",
        "Affecter les classes": "Assign classes",
        "Suivre les apprenants": "Track learners",
        "Préparer les paiements": "Prepare payments",
        "Recevoir la commande": "Receive the order",
        "Préparer les matières": "Prepare materials",
        "Fabriquer": "Manufacture",
        "Livrer": "Deliver",
        "Cadrer l’événement": "Frame the event",
        "Sélectionner les fournisseurs": "Select suppliers",
        "Planifier": "Plan",
        "Clôturer": "Close",
        "Prendre rendez-vous": "Book an appointment",
        "Accueillir": "Welcome",
        "Réaliser la prestation": "Perform the service",
        "Encaisser": "Collect payment",
        "Configurer l’activité": "Configure the activity",
        "Enregistrer les opérations": "Record operations",
        "Suivre les indicateurs": "Track indicators",
        "Analyser": "Analyze",
    };
    const translatedProcessItems = workspace.process.map((step) =>
        isEnglish ? (englishProcess[step] || step) : step
    );
    const bannerProcessItems = translatedProcessItems.map((step) =>
        `<li><span aria-hidden="true">${translatedProcessItems.indexOf(step) + 1}</span>${step}</li>`
    ).join("");
    banner.innerHTML =
        `<div><span class="sector-workspace-kicker">${isEnglish ? "Small business" : "Petite entreprise"} · ${workspaceLabel}</span>` +
        `<h2>${isEnglish ? "Dedicated workspace for" : "Espace dédié à"} ${workspaceLabel}</h2>` +
        `<p>${isEnglish ? "Features, dashboard and processes configured for this sector." : "Fonctionnalités, tableau de bord et processus configurés pour ce secteur."}</p></div>` +
        `<ol class="sector-workspace-process">${bannerProcessItems}</ol>`;

    const pageHeading = dashboard.querySelector(":scope > .page-heading");
    pageHeading?.after(banner);

    const kpiModules = {
        clientsCount: "clients",
        productsCount: "products",
        ordersCount: "sales",
        employeesCount: "payroll",
        revenusCount: "reporting",
        lowStockCount: "products",
        tasksCount: "documents",
        notificationsCount: "documents",
    };
    for (const [elementId, module] of Object.entries(kpiModules)) {
        const element = document.getElementById(elementId);
        if (element?.closest("article")) {
            element.closest("article").hidden = !availableModules.has(module);
        }
    }
}

function applyEmployeeModuleAccess(isManager, serviceDomain, availableModules) {
    const dashboard = document.getElementById("dashboardSection");
    const employeeHome = document.getElementById("employeeDomainHome");
    const domainDisplay = document.getElementById("employeeDomainDisplay");
    if (dashboard) dashboard.dataset.accountType = isManager ? "manager" : "employee";
    if (employeeHome) employeeHome.hidden = isManager;
    if (domainDisplay) domainDisplay.hidden = isManager;
    const domainHeading = document.getElementById("employeeDomainHeading");
    const domainDescription = document.getElementById("employeeDomainDescription");
    const domainLabel = {
        accounting: "Comptabilité et finances",
        human_resources: "Ressources humaines",
        sales: "Clients et ventes",
        operations: "Opérations, stocks et logistique",
    }[serviceDomain] || "Votre domaine métier";
    if (domainHeading) domainHeading.textContent = domainLabel;
    if (domainDisplay) domainDisplay.textContent = domainLabel;
    if (domainDescription) {
        domainDescription.textContent =
            "Les modules disponibles correspondent à votre fonction et aux accès approuvés par le directeur.";
    }
    const moduleList = document.getElementById("employeeDomainModules");
    if (moduleList) {
        const moduleLabels = {
            accounting: "Comptabilité",
            payroll: "Paie",
            tax: "Fiscalité",
            purchases: "Achats et fournisseurs",
            tenders: "Appels d’offres",
            banking: "Banque",
            documents: "Documents et échanges",
            clients: "Gestion des clients",
            sales: "Ventes",
            products: "Gestion des stocks",
            maintenance: "Maintenance",
            production: "Production",
            recruitment: "Ressources humaines et recrutement",
            reporting: "Reporting",
            legal_rules: "Barèmes légaux",
        };
        moduleList.replaceChildren();
        for (const module of [...availableModules].sort()) {
            const item = document.createElement("li");
            item.textContent = moduleLabels[module] || module;
            moduleList.append(item);
        }
        if (!moduleList.children.length) {
            const empty = document.createElement("li");
            empty.textContent = "Aucun module métier n’est encore attribué.";
            moduleList.append(empty);
        }
    }

    for (const selector of [
        "#toolbarSearch", "#dashboardSection > .dashboard",
        "#dashboardSection > .dashboard-details",
    ]) {
        const element = document.querySelector(selector);
        if (element) element.hidden = !isManager;
    }

    const sectionModules = {
        clientsSection: "clients",
        accountingSection: "accounting",
        payrollSection: "payroll",
        taxSection: "tax",
        purchasesSection: "purchases",
        tendersSection: "tenders",
        bankingSection: "banking",
        documentsSection: "documents",
        maintenanceSection: "maintenance",
        legalRulesSection: "legal_rules",
        productionSection: "production",
        recruitmentSection: "recruitment",
        reportingSection: "reporting",
        assistantSection: "reporting",
    };
    for (const section of document.querySelectorAll("#dashboardSection .module[id]")) {
        if ([
            "teamManagementSection", "employeeDomainHome", "moduleAccessSection",
        ].includes(section.id)) continue;
        const module = sectionModules[section.id];
        const dataExchangeAllowed = section.id === "dataExchangeSection"
            && (availableModules.has("clients") || availableModules.has("products"));
        section.hidden = !(dataExchangeAllowed || (module && availableModules.has(module)));
    }
    for (const link of document.querySelectorAll(".module-navigation a[href^='#']")) {
        const target = document.querySelector(link.getAttribute("href"));
        link.hidden = !target || target.hidden;
    }
    if (!isManager) {
        const clientsAllowed = availableModules.has("clients");
        const productsAllowed = availableModules.has("products");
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

async function loadModuleAccess(isManager) {
    const form = document.getElementById("moduleAccessForm");
    const select = document.getElementById("moduleAccessSelect");
    const ownRequests = document.getElementById("moduleAccessRequests");
    const pendingList = document.getElementById("moduleAccessPending");
    const approvalPanel = document.getElementById("moduleAccessApprovalPanel");
    const heading = document.getElementById("moduleAccessRequestsHeading");
    const message = document.getElementById("moduleAccessMessage");
    if (!select || !ownRequests || !pendingList) return;
    if (form) form.hidden = isManager;
    if (approvalPanel) approvalPanel.hidden = !isManager;
    if (heading) heading.hidden = isManager;
    try {
        const data = await apiRequest("/api/auth/module-access/");
        const available = new Set(data.available);
        const pending = new Set(
            (data.requests || [])
                .filter((item) => item.status === "pending")
                .map((item) => item.module)
        );
        select.replaceChildren(new Option("Choisir un module", ""));
        for (const module of data.modules || []) {
            if (available.has(module.key) || pending.has(module.key)) continue;
            select.add(new Option(module.label, module.key));
        }

        ownRequests.replaceChildren();
        if (!data.requests?.length) {
            const empty = document.createElement("li");
            empty.textContent = "Aucune demande envoyée.";
            ownRequests.append(empty);
        } else {
            for (const item of data.requests) {
                const row = document.createElement("li");
                const status = {
                    pending: "En attente du directeur",
                    approved: "Accès approuvé",
                    rejected: "Demande refusée",
                }[item.status] || item.status;
                row.textContent = `${item.module_label} — ${status}`;
                ownRequests.append(row);
            }
        }

        pendingList.replaceChildren();
        if (!data.pending?.length) {
            const empty = document.createElement("li");
            empty.textContent = "Aucune demande à valider.";
            pendingList.append(empty);
        } else {
            for (const item of data.pending) {
                const row = document.createElement("li");
                const detail = document.createElement("p");
                detail.textContent =
                    `${item.employee} (${item.email}) demande « ${item.module_label} » : ${item.reason}`;
                row.append(detail);
                for (const [decision, label] of [
                    ["approve", "Approuver"],
                    ["reject", "Refuser"],
                ]) {
                    const button = document.createElement("button");
                    button.type = "button";
                    button.textContent = label;
                    button.addEventListener("click", async () => {
                        button.disabled = true;
                        if (message) message.textContent = "";
                        try {
                            await apiRequest(
                                `/api/auth/module-access/${item.id}/decision/`,
                                {
                                    method: "POST",
                                    body: JSON.stringify({ decision }),
                                }
                            );
                            if (message) message.textContent =
                                decision === "approve"
                                    ? "Accès au module approuvé."
                                    : "Demande refusée.";
                            await loadModuleAccess(true);
                        } catch (error) {
                            if (message) message.textContent =
                                error instanceof Error
                                    ? error.message
                                    : "Impossible de traiter la demande.";
                            button.disabled = false;
                        }
                    });
                    row.append(" ", button);
                }
                pendingList.append(row);
            }
        }
    } catch (error) {
        if (message) message.textContent = error instanceof Error
            ? error.message
            : "Impossible de charger les demandes d’accès.";
    }
}

async function refreshMfaStatus() {
    const status = document.getElementById("mfaStatus");
    const setupButton = document.getElementById("mfaSetupButton");
    const disableForm = document.getElementById("mfaDisableForm");
    if (status) {
        status.textContent =
            "La double authentification est désactivée pour cette application.";
        status.dataset.state = "info";
    }
    if (setupButton) setupButton.hidden = true;
    if (disableForm) disableForm.hidden = true;
    return true;
}
