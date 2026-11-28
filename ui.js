function setTheme(theme) {
    const selectedTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = selectedTheme;
    const toggle = document.getElementById("themeToggle");
    const label = toggle?.querySelector(".theme-label");
    const icon = toggle?.querySelector(".theme-icon");
    const nextTheme = selectedTheme === "dark" ? "light" : "dark";
    const nextLabel = nextTheme === "dark" ? "Activer le mode sombre" : "Activer le mode clair";
    if (toggle) toggle.setAttribute("aria-label", nextLabel);
    if (label) label.textContent = nextTheme === "dark" ? "Mode sombre" : "Mode clair";
    if (icon) icon.textContent = nextTheme === "dark" ? "☾" : "☀";
    document.querySelector("meta[name='theme-color']")?.setAttribute(
        "content",
        selectedTheme === "dark" ? "#070b16" : "#f1f6fc"
    );
    try {
        localStorage.setItem("gmep-theme", selectedTheme);
    } catch {
        // The current selection still applies when storage is unavailable.
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const root = document.documentElement;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const currentTheme = root.dataset.theme === "dark" ? "dark" : "light";
    setTheme(currentTheme);

    const languageSelect = document.getElementById("languageSelect");
    const registrationLanguage = document.getElementById("preferredLanguage");
    let currentLanguage = "fr";
    try {
        const savedLanguage = localStorage.getItem("gmep-language");
        if (savedLanguage === "fr" || savedLanguage === "en") {
            currentLanguage = savedLanguage;
        }
    } catch {
        // The current selection still applies when storage is unavailable.
    }
    root.lang = currentLanguage;
    if (languageSelect) languageSelect.value = currentLanguage;
    if (registrationLanguage) registrationLanguage.value = currentLanguage;
    languageSelect?.addEventListener("change", () => {
        currentLanguage = languageSelect.value === "en" ? "en" : "fr";
        root.lang = currentLanguage;
        if (registrationLanguage) registrationLanguage.value = currentLanguage;
        try {
            localStorage.setItem("gmep-language", currentLanguage);
        } catch {
            // The current selection still applies when storage is unavailable.
        }
    });

    document.getElementById("themeToggle")?.addEventListener("click", () => {
        setTheme(root.dataset.theme === "dark" ? "light" : "dark");
    });

    const menuToggle = document.getElementById("moduleMenuToggle");
    const moduleNavigation = document.getElementById("moduleNavigation");
    const closeModuleMenu = () => {
        if (moduleNavigation) moduleNavigation.hidden = true;
        menuToggle?.setAttribute("aria-expanded", "false");
    };
    menuToggle?.addEventListener("click", () => {
        const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
        if (moduleNavigation) moduleNavigation.hidden = isExpanded;
        menuToggle.setAttribute("aria-expanded", String(!isExpanded));
    });
    moduleNavigation?.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", closeModuleMenu);
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeModuleMenu();
    });
    document.addEventListener("click", (event) => {
        if (!event.target.closest(".toolbar-menu")) closeModuleMenu();
    });

    const showLoginPage = (updateHistory = false) => {
        const home = document.getElementById("homeSection");
        const modules = document.getElementById("modulesSection");
        const login = document.getElementById("loginSection");
        if (!home || !modules || !login) return;
        home.hidden = true;
        modules.hidden = true;
        login.hidden = false;
        document.body.classList.add("login-page-active");
        document.getElementById("toolbarLogin")?.setAttribute("hidden", "");
        const brand = document.querySelector(".app-toolbar .brand-lockup");
        if (brand) brand.href = "#homeSection";
        if (updateHistory && window.location.hash !== "#loginSection") {
            window.history.pushState({ page: "login" }, "", "#loginSection");
        }
        window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
        window.setTimeout(() => {
            document.getElementById("email")?.focus({ preventScroll: true });
        }, reduceMotion ? 0 : 180);
    };
    const showHomePage = (updateHistory = false) => {
        const home = document.getElementById("homeSection");
        const modules = document.getElementById("modulesSection");
        const login = document.getElementById("loginSection");
        if (!home || !modules || !login) return;
        login.hidden = true;
        modules.hidden = true;
        home.hidden = false;
        document.body.classList.remove("login-page-active");
        document.getElementById("toolbarLogin")?.removeAttribute("hidden");
        const brand = document.querySelector(".app-toolbar .brand-lockup");
        if (brand) brand.href = "#homeSection";
        if (updateHistory && window.location.hash !== "#homeSection") {
            window.history.pushState({ page: "home" }, "", "#homeSection");
        }
        window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    };
    const showModulesPage = (updateHistory = false) => {
        const home = document.getElementById("homeSection");
        const modules = document.getElementById("modulesSection");
        const login = document.getElementById("loginSection");
        if (!home || !modules || !login) return;
        home.hidden = true;
        login.hidden = true;
        modules.hidden = false;
        document.body.classList.remove("login-page-active");
        document.getElementById("toolbarLogin")?.removeAttribute("hidden");
        const brand = document.querySelector(".app-toolbar .brand-lockup");
        if (brand) brand.href = "#homeSection";
        if (updateHistory && window.location.hash !== "#modulesSection") {
            window.history.pushState({ page: "modules" }, "", "#modulesSection");
        }
        window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    };

    document.querySelectorAll('a[href="#loginSection"]').forEach((link) => {
        link.addEventListener("click", (event) => {
            event.preventDefault();
            showLoginPage(true);
        });
    });
    document.querySelectorAll('a[href="#homeSection"]').forEach((link) => {
        link.addEventListener("click", (event) => {
            const modulesPage = document.getElementById("modulesSection");
            if (
                !document.body.classList.contains("login-page-active")
                && modulesPage?.hidden !== false
            ) return;
            event.preventDefault();
            showHomePage(true);
        });
    });
    document.querySelectorAll('a[href="#modulesSection"]').forEach((link) => {
        link.addEventListener("click", (event) => {
            event.preventDefault();
            showModulesPage(true);
        });
    });
    const syncPageWithLocation = () => {
        if (window.location.hash === "#loginSection") showLoginPage();
        else if (window.location.hash === "#modulesSection") showModulesPage();
        else if (
            window.location.hash === "#homeSection"
            && (
                document.body.classList.contains("login-page-active")
                || document.getElementById("modulesSection")?.hidden === false
            )
        ) showHomePage();
    };
    window.addEventListener("popstate", syncPageWithLocation);
    window.addEventListener("hashchange", syncPageWithLocation);
    if (window.location.hash === "#loginSection") showLoginPage();
    else if (window.location.hash === "#modulesSection") showModulesPage();

    const dashboard = document.getElementById("dashboardSection");
    if (dashboard && !reduceMotion && "IntersectionObserver" in window) {
        const modules = dashboard.querySelectorAll(".module");
        const observer = new IntersectionObserver((entries, currentObserver) => {
            for (const entry of entries) {
                if (!entry.isIntersecting) continue;
                entry.target.classList.add("is-visible");
                currentObserver.unobserve(entry.target);
            }
        }, { threshold: 0.12 });
        dashboard.classList.add("dashboard-motion");
        modules.forEach((module) => observer.observe(module));
    }

    const welcome = document.getElementById("welcomeScreen");
    const continueButton = document.getElementById("welcomeContinue");
    if (!welcome || document.getElementById("homeSection")) return;
    welcome.hidden = false;
    const main = document.querySelector("main");
    if (main) main.inert = true;
    let dismissed = false;
    const handleWelcomeKey = (event) => {
        if (event.key === "Escape") dismissWelcome();
    };
    const dismissWelcome = () => {
        if (dismissed) return;
        dismissed = true;
        document.removeEventListener("keydown", handleWelcomeKey);
        welcome.classList.add("welcome-screen-leaving");
        const transitionDuration = reduceMotion ? 0 : 500;
        window.setTimeout(() => {
            welcome.hidden = true;
            welcome.classList.remove("welcome-screen-leaving");
            if (main) main.inert = false;
            document.getElementById("themeToggle")?.focus({ preventScroll: true });
        }, transitionDuration);
    };
    continueButton?.addEventListener("click", dismissWelcome, { once: true });
    continueButton?.focus({ preventScroll: true });
    document.addEventListener("keydown", handleWelcomeKey);
    const welcomeDuration = reduceMotion ? 0 : 1600;
    window.setTimeout(dismissWelcome, welcomeDuration);
});
