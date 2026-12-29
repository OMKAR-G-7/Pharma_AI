/* PharmAgent — Interactive assistant workspace */

(() => {
    "use strict";

    function initialize() {
        if (document.body.dataset.page !== "chat") {
            return;
        }

        const chat = document.querySelector(".chat-card");

        if (!chat || document.querySelector(".chat-workspace")) {
            return;
        }

        const workspace = document.createElement("div");

        workspace.className = "chat-workspace";

        chat.before(workspace);
        workspace.append(chat);

        const panel = document.createElement("aside");

        panel.className = "assistant-panel";

        panel.innerHTML = `
            <section class="card">

                <h3>
                    <i class="fa-solid fa-cart-shopping"></i>
                    Your shopping cart
                </h3>

                <div class="assistant-cart-stat">
                    <strong id="assistantProductCount">—</strong>
                    <small>Different products</small>
                </div>

                <div class="assistant-cart-stat">
                    <strong id="assistantQuantity">—</strong>
                    <small>Total quantity</small>
                </div>

                <p id="assistantCartStatus"
                   role="status"
                   aria-live="polite">
                    Loading your cart...
                </p>

                <a href="/user/cart"
                   class="btn btn-primary">
                    <i class="fa-solid fa-cart-shopping"></i>
                    Review cart
                </a>

                <button type="button"
                        class="btn btn-outline"
                        id="assistantRefreshCart">
                    <i class="fa-solid fa-rotate"></i>
                    Refresh cart
                </button>

            </section>

            <section class="card">

                <h3>
                    <i class="fa-solid fa-robot"></i>
                    Assistant workspace
                </h3>

                <span class="session-indicator">
                    Current login session
                </span>

                <p id="assistantRequestStatus"
                   role="status"
                   aria-live="polite"
                   style="margin-top:14px">
                    Ready for your request.
                </p>

                <a href="/user/voice"
                   class="btn btn-outline">
                    <i class="fa-solid fa-microphone"></i>
                    Switch to voice
                </a>

                <a href="/user/orders"
                   class="btn btn-outline">
                    <i class="fa-solid fa-box"></i>
                    Track orders
                </a>

                <a href="/user/upload-prescription"
                   class="btn btn-outline">
                    <i class="fa-solid fa-file-medical"></i>
                    Prescriptions
                </a>

                <p style="margin-top:16px">
                    Medicine availability and prescription
                    requirements are verified during checkout.
                </p>

            </section>
        `;

        workspace.append(panel);

        const products = document.getElementById(
            "assistantProductCount"
        );

        const quantity = document.getElementById(
            "assistantQuantity"
        );

        const status = document.getElementById(
            "assistantCartStatus"
        );

        const refreshButton = document.getElementById(
            "assistantRefreshCart"
        );

        let loading = false;
        let refreshPending = false;

        async function refreshCart() {

            if (loading) {
                refreshPending = true;
                return;
            }

            loading = true;
            refreshButton.disabled = true;

            try {

                const response = await fetch(
                    "/user/api/cart/summary",
                    {
                        credentials: "same-origin",
                        cache: "no-store"
                    }
                );

                if (!response.ok) {
                    throw new Error("Cart unavailable");
                }

                const data = await response.json();

                products.textContent = data.item_count;
                quantity.textContent = data.total_quantity;

                status.textContent = data.item_count > 0
                    ? "Your cart is synchronized."
                    : "Your cart is currently empty.";

            } catch {

                products.textContent = "—";
                quantity.textContent = "—";

                status.textContent =
                    "Unable to refresh your cart.";

            } finally {

                loading = false;
                refreshButton.disabled = false;

                if (refreshPending) {
                    refreshPending = false;
                    refreshCart();
                }
            }
        }

        refreshButton.addEventListener(
            "click",
            refreshCart
        );

        window.addEventListener(
            "pharmagent:cart-updated",
            refreshCart
        );

        window.addEventListener(
            "focus",
            refreshCart
        );

        const sendButton = document.getElementById(
            "sendBtn"
        );

        const requestStatus = document.getElementById(
            "assistantRequestStatus"
        );

        if (sendButton) {

            function updateRequestStatus() {

                requestStatus.textContent =
                    sendButton.disabled
                        ? "Processing your request..."
                        : "Ready for your request.";
            }

            new MutationObserver(
                updateRequestStatus
            ).observe(sendButton, {
                attributes: true,
                attributeFilter: ["disabled"]
            });

            updateRequestStatus();
        }

        refreshCart();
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