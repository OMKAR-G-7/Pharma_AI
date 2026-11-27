App.page("profile", () => {

    const form = document.getElementById("profileForm");
    const saveButton = document.getElementById("saveProfile");

    let loaded = false;

    async function loadProfile() {

        try {

            const response = await fetch(
                "/user/api/profile",
                {
                    credentials: "same-origin",
                    cache: "no-store"
                }
            );

            if (response.status === 401) {
                window.location.href = "/user/login";
                return;
            }

            if (!response.ok) {
                throw new Error("Unable to load profile.");
            }

            const data = await response.json();

            document.getElementById("p_name").value =
                data.full_name || "";

            document.getElementById("p_email").value =
                data.email || "";

            document.getElementById("p_phone").value =
                data.phone || "";

            document.getElementById("p_line").value =
                data.address || "";

            document.getElementById("memberSince").textContent =
                data.created_at
                    ? data.created_at.split(" ")[0]
                    : "Unavailable";

            document.getElementById("pOrders").textContent =
                data.total_orders ?? 0;

            document.getElementById("pRx").textContent =
                data.total_prescriptions ?? 0;

            loaded = true;
            saveButton.disabled = false;

        } catch (error) {

            Toast.show(
                "Unable to load your profile.",
                "error"
            );

        }
    }

    form.addEventListener("submit", async (event) => {

        event.preventDefault();

        if (!loaded || saveButton.disabled) {
            return;
        }

        saveButton.disabled = true;

        try {

            const response = await fetch(
                "/user/api/profile",
                {
                    method: "PUT",
                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({

                        full_name: document
                            .getElementById("p_name")
                            .value.trim(),

                        phone: document
                            .getElementById("p_phone")
                            .value.trim(),

                        address: document
                            .getElementById("p_line")
                            .value.trim()

                    })
                }
            );

            if (response.status === 401) {
                window.location.href = "/user/login";
                return;
            }

            if (!response.ok) {
                throw new Error("Profile update failed.");
            }

            Toast.show(
                "Profile updated successfully.",
                "success"
            );

            await loadProfile();

        } catch (error) {

            Toast.show(
                "Unable to save profile. Check your details.",
                "error"
            );

        } finally {

            saveButton.disabled = !loaded;

        }

    });

    loadProfile();

});