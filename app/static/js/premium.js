/* PharmAgent V4 — Interactive interface */

(() => {
    "use strict";

    const root = document.documentElement;

    function readPreference(key, fallback) {
        try {
            return localStorage.getItem(key) || fallback;
        } catch {
            return fallback;
        }
    }

    function savePreference(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch {
            // Continue if browser storage is unavailable.
        }
    }

    /* Persistent theme */

    function applyTheme(theme) {
        root.dataset.theme = theme;

        savePreference("pharmagent-theme", theme);

        const button = document.getElementById("themeToggle");

        if (button) {
            const dark = theme === "dark";

            button.innerHTML = dark
                ? '<i class="fa-solid fa-sun"></i>'
                : '<i class="fa-solid fa-moon"></i>';

            button.title = dark
                ? "Switch to light mode"
                : "Switch to dark mode";

            button.setAttribute("aria-label", button.title);
            button.setAttribute("aria-pressed", String(dark));
        }
    }

    applyTheme(
        readPreference("pharmagent-theme", "light") === "dark"
            ? "dark"
            : "light"
    );

    function initialize() {
        if (document.body.dataset.portal !== "user") {
            return;
        }

        const topbar = document.getElementById("topbar");

        if (!topbar) return;

        const observer = new MutationObserver(mountControls);

        function mountControls() {
            const actions = topbar.querySelector(".topbar-actions");

            if (!actions) return;

            if (document.getElementById("themeToggle")) {
                observer.disconnect();
                return;
            }

            observer.disconnect();

            const controls = document.createElement("div");

            controls.className = "premium-controls";

            controls.innerHTML = `
                <a href="/user/chat"
                   class="icon-btn premium-shortcut"
                   title="AI Chat"
                   aria-label="Open AI chat">
                    <i class="fa-solid fa-robot"></i>
                </a>

                <a href="/user/voice"
                   class="icon-btn premium-shortcut"
                   title="Voice Assistant"
                   aria-label="Open voice assistant">
                    <i class="fa-solid fa-microphone-lines"></i>
                </a>

                <a href="/user/cart"
                   class="icon-btn premium-cart"
                   title="My Cart"
                   aria-label="Open shopping cart">
                    <i class="fa-solid fa-cart-shopping"></i>
                    <span id="premiumCartCount" hidden></span>
                </a>

                <button type="button"
                        class="icon-btn"
                        id="themeToggle">
                </button>
            `;

            actions.prepend(controls);

            const collapse = document.createElement("button");

            collapse.type = "button";
            collapse.id = "sidebarCollapse";
            collapse.className = "icon-btn sidebar-collapse";

            collapse.innerHTML =
                '<i class="fa-solid fa-bars-staggered"></i>';

            topbar.prepend(collapse);

            function setCollapsed(value) {
                document.body.classList.toggle(
                    "sidebar-collapsed",
                    value
                );

                collapse.setAttribute(
                    "aria-expanded",
                    String(!value)
                );

                collapse.title = value
                    ? "Expand sidebar"
                    : "Collapse sidebar";

                collapse.setAttribute(
                    "aria-label",
                    collapse.title
                );

                savePreference(
                    "pharmagent-sidebar",
                    value ? "collapsed" : "expanded"
                );
            }

            setCollapsed(
                readPreference(
                    "pharmagent-sidebar",
                    "expanded"
                ) === "collapsed"
            );

            collapse.addEventListener("click", () => {
                setCollapsed(
                    !document.body.classList.contains(
                        "sidebar-collapsed"
                    )
                );
            });

            document.querySelectorAll(".sidebar .nav-link")
                .forEach(link => {
                    const label = link.querySelector("span");

                    if (label) {
                        link.title = label.textContent.trim();
                        link.setAttribute(
                            "aria-label",
                            label.textContent.trim()
                        );
                    }
                });

            document.getElementById("themeToggle")
                .addEventListener("click", () => {
                    applyTheme(
                        root.dataset.theme === "dark"
                            ? "light"
                            : "dark"
                    );
                });

            applyTheme(root.dataset.theme);

            /* Mirror the existing backend-connected cart badge. */

            const sidebar = document.getElementById("sidebar");

            function syncCartBadge() {
                const source = sidebar?.querySelector(
                    ".live-cart-badge"
                );

                const target = document.getElementById(
                    "premiumCartCount"
                );

                if (!target) return;

                target.hidden = !source || source.hidden;

                target.textContent = source
                    ? source.textContent
                    : "";
            }

            if (sidebar) {
                new MutationObserver(syncCartBadge).observe(
                    sidebar,
                    {
                        childList: true,
                        subtree: true,
                        characterData: true,
                        attributes: true,
                        attributeFilter: ["hidden"]
                    }
                );
            }

            syncCartBadge();

            /* Keyboard shortcuts */

            document.addEventListener("keydown", event => {
                if (
                    event.defaultPrevented ||
                    event.repeat ||
                    event.target.closest(
                        "input, textarea, select, [contenteditable]"
                    )
                ) return;

                if (!event.altKey ||
                    event.ctrlKey ||
                    event.metaKey ||
                    event.shiftKey
                ) return;

                const routes = {
                    "1": "/user/dashboard",
                    "2": "/user/chat",
                    "3": "/user/voice",
                    "4": "/user/cart"
                };

                if (routes[event.key]) {
                    event.preventDefault();
                    location.href = routes[event.key];
                }
            });
        }

        observer.observe(topbar, {
            childList: true,
            subtree: true
        });

        mountControls();
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initialize
        );
    } else {
        initialize();
    }
})();