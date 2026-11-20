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
    document.getElementById("loginSection")?.removeAttribute("hidden");
    document.getElementById("dashboardSection")?.setAttribute("hidden", "");
    document.getElementById("logoutButton")?.setAttribute("hidden", "");
    document.getElementById("registerToggle")?.removeAttribute("hidden");
    document.getElementById("registerSection")?.setAttribute("hidden", "");
    document.getElementById("authRegisterPrompt")?.removeAttribute("hidden");
    document.getElementById("loginForm")?.removeAttribute("hidden");
    document.getElementById("authHeading")?.removeAttribute("hidden");
    document.getElementById("passwordResetToggle")?.removeAttribute("hidden");
    document.getElementById("passwordResetRequestSection")?.setAttribute("hidden", "");
    document.getElementById("passwordResetToggle")?.setAttribute("aria-expanded", "false");
    document.getElementById("mfaLoginForm")?.setAttribute("hidden", "");
    document.getElementById("securityHeading")?.closest("section")?.setAttribute("hidden", "");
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
    }
}

function displayValidationErrors(target, error) {
    if (!target) return;
    target.textContent = error instanceof Error
        ? error.message
        : "Une erreur inattendue est survenue.";
    target.hidden = false;
}

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("loginForm");
    const mfaForm = document.getElementById("mfaLoginForm");
    const registrationForm = document.getElementById("registrationForm");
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
            await apiRequest("/api/auth/mfa/verify/", {
                method: "POST",
                body: JSON.stringify({ otp: new FormData(mfaForm).get("otp") }),
            });
            await initializeCsrfToken();
            const profile = await apiRequest("/api/auth/me/");
            const loaded = await loadDashboard();
            if (loaded) showAuthenticatedDashboard(profile.memberships?.[0]?.organization_name);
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
            document.getElementById("registerFirstName")?.focus();
        });
    }
    backToLogin?.addEventListener("click", () => {
        document.getElementById("registerSection")?.setAttribute("hidden", "");
        document.getElementById("authRegisterPrompt")?.removeAttribute("hidden");
        document.getElementById("authHeading")?.removeAttribute("hidden");
        document.getElementById("loginForm")?.removeAttribute("hidden");
        document.getElementById("passwordResetToggle")?.removeAttribute("hidden");
        registerToggle?.setAttribute("aria-expanded", "false");
        document.getElementById("email")?.focus();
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
            const loaded = await loadDashboard();
            if (loaded) {
                showAuthenticatedDashboard(
                    session.user?.memberships?.[0]?.organization_name
                );
            }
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
            showAuthenticatedDashboard(account.organization?.name);
            try {
                await initializeCsrfToken();
                await loadDashboard();
            } catch (error) {
                console.error("Compte créé, mais initialisation du tableau de bord impossible :", error);
                const dashboardError = document.getElementById("dashboardError");
                if (dashboardError) {
                    dashboardError.textContent =
                        "Votre compte a été créé, mais le tableau de bord n’a pas pu être initialisé. Actualisez la page pour réessayer.";
                    dashboardError.hidden = false;
                }
            }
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

    void initializeCsrfToken()
        .then(async () => {
            try {
                const profile = await apiRequest("/api/auth/me/");
                const loaded = await loadDashboard();
                if (loaded) {
                    showAuthenticatedDashboard(
                        profile.memberships?.[0]?.organization_name
                    );
                }
            } catch (error) {
                if (error instanceof APIError && [401, 403].includes(error.status)) {
                    document.getElementById("loginSection")?.removeAttribute("hidden");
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

function showAuthenticatedDashboard(organizationName = "") {
    document.getElementById("loginSection")?.setAttribute("hidden", "");
    document.getElementById("registerSection")?.setAttribute("hidden", "");
    document.getElementById("registerToggle")?.setAttribute("hidden", "");
    document.getElementById("dashboardSection")?.removeAttribute("hidden");
    document.getElementById("logoutButton")?.removeAttribute("hidden");
    document.getElementById("securityHeading")?.closest("section")?.removeAttribute("hidden");
    const organizationDisplay = document.getElementById("organizationNameDisplay");
    if (organizationDisplay) organizationDisplay.textContent = organizationName;
    void refreshMfaStatus();
    void loadLegalRuleSets();
    void loadErpModules();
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
