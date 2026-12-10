(function () {
    "use strict";

    let loading = false;
    let refreshPending = false;

    const money = new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR"
    });

    function initialize() {
        const productCount = document.getElementById(
            "assistantProductCount"
        );

        if (!productCount) return false;

        if (document.getElementById("assistantLiveCart")) {
            return true;
        }

        const panel = document.createElement("section");

        panel.id = "assistantLiveCart";
        panel.className = "assistant-live-cart";

        panel.innerHTML = `
            <div class="assistant-live-cart-heading">
                <span>Cart items</span>
                <span class="assistant-live-indicator">LIVE</span>
            </div>

            <div id="assistantLiveCartItems"
                 class="assistant-live-cart-items"
                 aria-live="polite">
                Loading your cart...
            </div>

            <div class="assistant-live-cart-total">
                <span>Estimated total</span>
                <strong id="assistantLiveCartTotal">—</strong>
            </div>

            <p class="assistant-live-cart-note">
                Prescription and availability checks
                apply before payment.
            </p>
        `;

        const container = productCount.closest(".card");

if (!container) return false;

const status = document.getElementById(
    "assistantCartStatus"
);

if (status) {
    status.before(panel);
} else {
    container.appendChild(panel);
}

const refreshButton = document.getElementById(
    "assistantRefreshCart"
);

if (refreshButton) {
    refreshButton.addEventListener(
        "click",
        refreshCart
    );
}

        refreshCart();

        return true;
    }

    async function request(url) {
        const response = await fetch(url, {
            credentials: "same-origin",
            cache: "no-store",
            headers: {
                Accept: "application/json"
            }
        });

        if (!response.ok) {
            throw new Error("Unable to retrieve cart");
        }

        return response.json();
    }

    function showMessage(message, total = "—") {
        const items = document.getElementById(
            "assistantLiveCartItems"
        );

        const totalElement = document.getElementById(
            "assistantLiveCartTotal"
        );

        if (!items || !totalElement) return;

        items.replaceChildren();

        const text = document.createElement("p");
        text.className = "assistant-cart-message";
        text.textContent = message;

        items.appendChild(text);

        totalElement.textContent = total;
    }

    function renderCart(cart) {
        const container = document.getElementById(
            "assistantLiveCartItems"
        );

        const totalElement = document.getElementById(
            "assistantLiveCartTotal"
        );

        if (!container || !totalElement) return;

        container.replaceChildren();

        if (!cart.items.length) {
            showMessage(
                "Your cart is empty. Ask the assistant to add a medicine.",
                money.format(0)
            );

            return;
        }

        for (const item of cart.items) {
            const row = document.createElement("div");
            row.className = "assistant-cart-item";

            const icon = document.createElement("div");
            icon.className = "assistant-cart-item-icon";
            icon.innerHTML =
                '<i class="fa-solid fa-pills" aria-hidden="true"></i>';

            const details = document.createElement("div");
            details.className = "assistant-cart-item-details";

            const name = document.createElement("strong");
            name.textContent = item.product_name;

            const quantity = document.createElement("span");

            quantity.textContent =
                `${item.quantity} × ${money.format(item.price)}`;

            details.append(name, quantity);

            const subtotal = document.createElement("strong");
            subtotal.className = "assistant-cart-item-price";

            subtotal.textContent = money.format(item.subtotal);

            row.append(icon, details, subtotal);

            container.appendChild(row);
        }

        totalElement.textContent = money.format(
            cart.total_amount
        );
    }

    async function refreshCart() {
        if (!document.getElementById("assistantLiveCart")) {
            return;
        }

        if (loading) {
            refreshPending = true;
            return;
        }

        loading = true;

        try {
            const summary = await request(
                "/user/api/cart/summary"
            );

            if (!summary.cart_id) {
                showMessage(
                    "Your cart is empty. Ask the assistant to add a medicine.",
                    money.format(0)
                );

                return;
            }

            const cart = await request(
                `/carts/${encodeURIComponent(summary.cart_id)}`
            );

            if (
                cart.status !== "ACTIVE" ||
                !Array.isArray(cart.items)
            ) {
                throw new Error("Invalid active cart");
            }

            renderCart(cart);

        } catch (error) {
            showMessage(
                "Cart unavailable. Refresh to try again."
            );

            console.warn("Live cart:", error);

        } finally {
            loading = false;

            if (refreshPending) {
                refreshPending = false;
                refreshCart();
            }
        }
    }

    function start() {
        if (!initialize()) {
            const observer = new MutationObserver(() => {
                if (initialize()) {
                    observer.disconnect();
                }
            });

            observer.observe(document.body, {
                childList: true,
                subtree: true
            });

            setTimeout(() => observer.disconnect(), 10000);
        }
    }

    window.addEventListener(
        "pharmagent:cart-updated",
        refreshCart
    );

    window.addEventListener("focus", refreshCart);

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            refreshCart();
        }
    });


    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }

})();