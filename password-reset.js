document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("passwordResetForm");
    const message = document.getElementById("passwordResetMessage");
    if (!form || !message) return;

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        message.textContent = "";
        const values = new FormData(form);
        const password = String(values.get("password") || "");
        if (password !== values.get("password_confirm")) {
            message.textContent = "Les mots de passe ne correspondent pas.";
            return;
        }

        const button = form.querySelector("button[type='submit']");
        if (button) button.disabled = true;
        try {
            const result = await apiRequest("/api/auth/password-reset/confirm/", {
                method: "POST",
                body: JSON.stringify({
                    uid: form.dataset.uid,
                    token: form.dataset.token,
                    password,
                }),
            });
            message.textContent = result.detail;
            form.reset();
        } catch (error) {
            message.textContent = error instanceof Error
                ? error.message
                : "Impossible de réinitialiser le mot de passe.";
        } finally {
            if (button) button.disabled = false;
        }
    });
});
