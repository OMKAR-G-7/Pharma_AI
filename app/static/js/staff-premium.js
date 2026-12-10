(function () {
    "use strict";

    const root = document.documentElement;
    const body = document.body;

    if (!body.classList.contains("staff-portal")) return;

    const sidebar = document.querySelector(".sidebar");
    const refresh = document.getElementById("refresh-button");

    if (!sidebar || !refresh) return;

    let theme = "light";

    try {
        theme = localStorage.getItem("pharmagent-staff-theme")
            || "light";
    } catch {}

    root.dataset.staffTheme =
        theme === "dark" ? "dark" : "light";

    const controls = document.createElement("div");
    controls.className = "staff-header-actions";

    refresh.before(controls);
    controls.appendChild(refresh);

    const themeButton = document.createElement("button");

    themeButton.type = "button";
    themeButton.className = "staff-control";

    function updateThemeButton() {

        const dark = root.dataset.staffTheme === "dark";

        themeButton.textContent =
            dark ? "Light mode" : "Dark mode";

        themeButton.setAttribute(
            "aria-pressed",
            String(dark)
        );
    }

    themeButton.addEventListener("click", () => {

        root.dataset.staffTheme =
            root.dataset.staffTheme === "dark"
                ? "light"
                : "dark";

        try {
            localStorage.setItem(
                "pharmagent-staff-theme",
                root.dataset.staffTheme
            );
        } catch {}

        updateThemeButton();
    });

    updateThemeButton();

    controls.prepend(themeButton);

    sidebar.id = "staff-sidebar";

    const menu = document.createElement("button");

    menu.type = "button";
    menu.className = "staff-control staff-menu-toggle";
    menu.textContent = "Menu";

    menu.setAttribute("aria-controls", sidebar.id);
    menu.setAttribute("aria-expanded", "false");

    function setMenu(open) {

        body.classList.toggle("staff-menu-open", open);

        menu.setAttribute(
            "aria-expanded",
            String(open)
        );
    }

    menu.addEventListener("click", () => {

        setMenu(
            !body.classList.contains("staff-menu-open")
        );
    });

    controls.prepend(menu);

    document.querySelectorAll(".nav-item").forEach(button => {

        button.addEventListener("click", () => {

            setMenu(false);

            document.querySelectorAll(".nav-item")
                .forEach(item => {
                    item.removeAttribute("aria-current");
                });

            button.setAttribute("aria-current", "page");
        });

        if (button.classList.contains("active")) {
            button.setAttribute("aria-current", "page");
        }
    });

    document.addEventListener("keydown", event => {

        if (event.key === "Escape") {
            setMenu(false);
        }
    });

    document.addEventListener("click", event => {

        if (
            body.classList.contains("staff-menu-open") &&
            !sidebar.contains(event.target) &&
            !menu.contains(event.target)
        ) {
            setMenu(false);
        }
    });

})();
