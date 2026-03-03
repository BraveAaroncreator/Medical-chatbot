document.addEventListener("DOMContentLoaded", () => {
    const themeToggle = document.getElementById("themeToggle");
    const settingsBtn = document.getElementById("settingsBtn");
    const settingsModal = document.getElementById("settingsModal");
    const closeSettings = document.getElementById("closeSettings");
    const chatWindow = document.getElementById("chatWindow");

    // Scroll chat to bottom
    if (chatWindow) {
        chatWindow.scrollTop = chatWindow.scrollHeight;
    }

    // Theme toggle
    themeToggle.addEventListener("click", () => {
        const html = document.documentElement;
        const newTheme = html.dataset.theme === "dark" ? "light" : "dark";
        html.dataset.theme = newTheme;

        fetch("/set-theme", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ theme: newTheme }),
        });
    });

    // Settings modal
    settingsBtn.addEventListener("click", () => settingsModal.classList.add("show"));
    closeSettings.addEventListener("click", () => settingsModal.classList.remove("show"));
});
