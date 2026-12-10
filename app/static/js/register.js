const form = document.getElementById("register-form");
const message = document.getElementById("register-message");
const button = document.getElementById("register-button");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    message.hidden = true;

    button.disabled = true;
    button.innerHTML = "Registering...";

    const customerData = {
        customer_id: "PAT" + crypto.randomUUID().replaceAll("-", "").slice(0, 16),
        full_name: document.getElementById("full_name").value.trim(),
        email: document.getElementById("email").value.trim().toLowerCase(),
        phone: document.getElementById("phone").value.trim(),
        password: document.getElementById("password").value,
        address: document.getElementById("address").value.trim()
    };

    try {
        const response = await fetch("/customers/register", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(customerData)
        });

        const result = await response.json();

        if (!response.ok) {
            if (response.status === 409) {
                throw new Error(
                    "This email or customer ID is already registered. Please log in or use another email."
                );
            }

            throw new Error(
                result.detail || "Registration failed. Please try again."
            );
        }

        message.hidden = false;
        message.className = "alert alert-success mb-2";

        message.textContent =
            "Registration successful! Your Customer ID: " +
            result.customer_id +
            ". Redirecting to login...";

        form.reset();

        setTimeout(() => {
            window.location.href = "/user/login";
        }, 2500);

    } catch (error) {
        message.hidden = false;
        message.className = "alert alert-error mb-2";
        message.textContent = error.message;

    } finally {
        button.disabled = false;
        button.innerHTML =
            '<i class="fa-solid fa-user-plus"></i> Create Account';
    }
});