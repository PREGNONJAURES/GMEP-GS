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

    document.querySelectorAll('a[href="#loginSection"]').forEach((link) => {
        link.addEventListener("click", (event) => {
            const loginSection = document.getElementById("loginSection");
            if (!loginSection) return;
            event.preventDefault();
            loginSection.hidden = false;
            loginSection.scrollIntoView({
                behavior: reduceMotion ? "auto" : "smooth",
                block: "start",
            });
            document.getElementById("email")?.focus({ preventScroll: true });
        });
    });

    const dashboard = document.getElementById("dashboardSection");
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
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
