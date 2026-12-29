(() => {

    "use strict";

    const base = "/user/api/refill";

    async function request(path, method = "GET", body = null) {

        const options = {
            method,
            credentials: "same-origin",
            cache: "no-store",
            headers: {
                "Accept": "application/json"
            }
        };

        if (body !== null) {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }

        const response = await fetch(base + path, options);

        if (response.status === 401) {
            location.replace("/user/login");
            throw new Error("Session expired.");
        }

        if (!response.ok) {
            throw new Error(`Request failed: ${response.status}`);
        }

        return response.json();
    }


    function element(tag, text, className = "") {

        const node = document.createElement(tag);

        node.textContent = text;

        if (className) {
            node.className = className;
        }

        return node;
    }


    function createRow(title, details) {

        const row = element("div", "", "row-item");

        const content = element("div", "", "grow");

        content.appendChild(
            element("strong", title)
        );

        for (const detail of details) {

            content.appendChild(
                element("small", detail)
            );

        }

        row.appendChild(content);

        return row;
    }


    async function loadPredictions() {

        const box = document.getElementById("refillPredictions");

        try {

            const data = await request("/predictions");

            box.replaceChildren();

            if (!data.predictions.length) {

                box.textContent =
                    "At least three distinct purchase dates " +
                    "are required to estimate a repurchase date.";

                return;
            }

            for (const item of data.predictions) {

                box.appendChild(createRow(
                    item.product_name,
                    [
                        `Estimated date: ${item.predicted_refill_date}`,
                        `Pattern confidence: ${item.confidence_level}`,
                        `Purchase observations: ${item.observation_count}`
                    ]
                ));

            }

        } catch (error) {

            box.textContent = "Unable to load refill predictions.";

        }
    }


    async function loadRecommendations() {

        const box = document.getElementById(
            "reorderRecommendations"
        );

        try {

            const data = await request("/recommendations");

            box.replaceChildren();

            if (!data.recommendations.length) {

                box.textContent =
                    "No eligible completed purchases yet.";

                return;
            }

            for (const item of data.recommendations) {

                box.appendChild(createRow(
                    item.product_name,
                    [
                        `Previous orders: ${item.purchase_count}`,
                        `Last purchase: ${item.last_purchase_date}`,
                        `Previous quantity: ${item.previous_quantity}`,
                        `Prescription policy: ${item.prescription_required}`
                    ]
                ));

            }

        } catch (error) {

            box.textContent =
                "Unable to load personalized recommendations.";

        }
    }


    async function loadReminders() {

        const box = document.getElementById("refillReminders");

        try {

            const data = await request("/reminders");

            box.replaceChildren();

            if (!data.reminders.length) {

                box.textContent =
                    "No available refill reminders.";

                return;
            }

            for (const item of data.reminders) {

                const row = createRow(
                    item.product_name,
                    [
                        `Estimated repurchase: ${item.predicted_refill_date}`
                    ]
                );

                const button = element(
                    "button",
                    "Dismiss",
                    "btn btn-ghost btn-sm"
                );

                button.type = "button";

                button.addEventListener("click", async () => {

                    button.disabled = true;

                    try {

                        await request(
                            `/reminders/${encodeURIComponent(
                                item.reminder_id
                            )}/dismiss`,
                            "POST"
                        );

                        await loadReminders();

                    } catch (error) {

                        button.disabled = false;

                        Toast.show(
                            "Unable to dismiss reminder.",
                            "error"
                        );

                    }

                });

                row.appendChild(button);

                box.appendChild(row);

            }

        } catch (error) {

            box.textContent = "Unable to load reminders.";

        }
    }


    async function initializePreferences() {

        const form = document.getElementById(
            "refillPreferencesForm"
        );

        const enabled = document.getElementById(
            "refillEnabled"
        );

        const days = document.getElementById(
            "refillDays"
        );

        const save = document.getElementById(
            "saveRefillPreferences"
        );

        try {

            const data = await request("/preferences");

            enabled.checked = data.reminders_enabled;
            days.value = data.reminder_days_before;

            enabled.disabled = false;
            days.disabled = false;
            save.disabled = false;

        } catch (error) {

            Toast.show(
                "Unable to load reminder preferences.",
                "error"
            );

            return;
        }

        form.addEventListener("submit", async event => {

            event.preventDefault();

            const value = Number(days.value);

            if (
                days.value.trim() === "" ||
                !Number.isInteger(value) ||
                value < 0 ||
                value > 30
            ) {

                Toast.show(
                    "Enter a reminder period from 0 to 30 days.",
                    "warning"
                );

                return;
            }

            save.disabled = true;
            enabled.disabled = true;
            days.disabled = true;

            try {

                await request("/preferences", "PUT", {
                    reminders_enabled: enabled.checked,
                    reminder_days_before: value
                });

                Toast.show(
                    "Reminder preferences saved.",
                    "success"
                );

                await loadReminders();

            } catch (error) {

                Toast.show(
                    "Unable to save preferences.",
                    "error"
                );

            } finally {

                save.disabled = false;
                enabled.disabled = false;
                days.disabled = false;

            }

        });

    }


    async function initialize() {

        if (!document.getElementById("refillPredictions")) {
            return;
        }

        await Promise.allSettled([
            loadPredictions(),
            loadRecommendations(),
            loadReminders(),
            initializePreferences()
        ]);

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