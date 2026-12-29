document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("loginForm");
const alertBox = document.getElementById("formAlert");

if (!form || !alertBox) {
    return;
}

const loginButton = form.querySelector('button[type="submit"]');

if (!loginButton) {
    return;
}

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        alertBox.hidden = true;

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;

        if (!email || !password) {
            alertBox.textContent = "Enter your email and password.";
            alertBox.hidden = false;
            return;
        }

        loginButton.disabled = true;
        loginButton.innerHTML = "Logging in...";

        try {
            const response = await fetch("/auth/login", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                credentials: "same-origin",
                body: JSON.stringify({
                    email: email,
                    password: password
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Login failed.");
            }

            alertBox.className = "alert alert-success mb-2";
            alertBox.textContent = "Login successful! Redirecting...";
            alertBox.hidden = false;

            const role = result.customer?.role;

const dashboardRoutes = {
    CUSTOMER: "/user/dashboard",
    PHARMACIST: "/pharmacist/dashboard",
    ADMIN: "/admin/dashboard"
};
const destination = dashboardRoutes[role];

if (!destination) {
    await fetch("/auth/logout", {
        method: "POST",
        credentials: "same-origin"
    });

    throw new Error("Unsupported account role.");
}

setTimeout(() => {
    window.location.href = destination;
}, 700);

        } catch (error) {
            alertBox.className = "alert alert-error mb-2";
            alertBox.textContent = error.message;
            alertBox.hidden = false;

        } finally {
            loginButton.disabled = false;
            loginButton.innerHTML =
                '<i class="fa-solid fa-right-to-bracket"></i> Log in';
        }
    });
});