/* ==========================================================
   CART PAGE
   Backend: FastAPI + SQLite
   ========================================================== */

const CartPage = {

    customerId: null,
    cartId: null,
    cart: null,

    async request(url, method = "GET", body = null) {

        const options = {
            method,
            credentials: "same-origin",
            headers: {
                "Accept": "application/json"
            }
        };

        if (body !== null) {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }

        const response = await fetch(url, options);

        if (response.status === 401) {
            window.location.href = "/user/login";
            throw new Error("Please log in again.");
        }

        if (!response.ok) {
            throw new Error(await response.text());
        }

        return response.json();
    },

    money(amount) {
        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            minimumFractionDigits: 2
        }).format(Number(amount) || 0);
    },

    async initialize() {

        const customer = await this.request("/auth/me");

        this.customerId = customer.customer_id;

        const result = await this.request(
            `/customers/${encodeURIComponent(this.customerId)}/carts`
        );

        const carts = Array.isArray(result)
            ? result
            : (result.carts || result.data || []);

        const activeCart = carts.find(
            cart => cart.status === "ACTIVE"
        );

        if (!activeCart) {
            this.cartId = null;
            this.cart = null;
            this.render();
            return;
        }

        this.cartId = activeCart.cart_id;

        this.cart = await this.request(
            `/carts/${this.cartId}`
        );

        this.render();
    },

    async refresh() {

        this.cart = await this.request(
            `/carts/${this.cartId}`
        );

        this.render();
    },

    async updateQuantity(productId, quantity) {

        if (quantity < 1) return;

        await this.request(
            `/carts/${this.cartId}/items/${productId}`,
            "PUT",
            {
                quantity: quantity
            }
        );

        await this.refresh();

        Toast.show("Cart updated successfully.", "success");

        Layout.refreshBadges();
    },

    async removeItem(productId) {

        if (!confirm("Remove this medicine from your cart?")) {
            return;
        }

        await this.request(
            `/carts/${this.cartId}/items/${productId}`,
            "DELETE"
        );

        await this.refresh();

        Toast.show("Medicine removed from cart.", "success");

        Layout.refreshBadges();
    },


        async clearCart() {

        if (!this.cart?.items?.length) {
            return;
        }

        if (!confirm(
            "Are you sure you want to remove all medicines from your cart?"
        )) {
            return;
        }

        await this.request(
            `/carts/${this.cartId}/items`,
            "DELETE"
        );

        await this.refresh();

        Toast.show(
            "Cart cleared successfully.",
            "success"
        );

        Layout.refreshBadges();
    },

    render() {

        const container = document.getElementById("cartContent");

        if (!this.cart || !this.cart.items || this.cart.items.length === 0) {

            container.innerHTML = `
                <div class="empty-state" style="padding:60px 20px">

                    <i class="fa-solid fa-cart-shopping"
                       style="font-size:3rem"></i>

                    <h2>Your cart is empty</h2>

                    <p class="text-muted">
                        You haven't added any medicines yet.
                    </p>

                    <a href="/medicines-page"
                       class="btn btn-primary mt-2">

                        Browse Medicines

                    </a>

                </div>
            `;

            return;
        }

        const items = this.cart.items;

        const total = Number(this.cart.total_amount || 0);

        container.innerHTML = `

            <div class="grid gap-2"
                 style="grid-template-columns:minmax(0, 1fr) 320px">

                <section>

                    <div class="card" style="padding:20px">

                        <div class="flex between center mb-2">
                            <h2>Cart Items</h2>

                            <div class="flex center gap-1">

    <span class="badge badge-primary">
        ${items.length} items
    </span>

    <button
        class="btn btn-outline btn-sm"
        style="color:#dc2626"
        data-action="clear">

        <i class="fa-solid fa-trash"></i>
        Clear Cart

    </button>

</div>
                        </div>

                        ${items.map(item => `

                            <div class="flex between center wrap gap-2"
                                 style="padding:18px 0;
                                        border-bottom:1px solid #e5e7eb">

                                <div class="flex gap-2 center grow">

                                    <div class="med-visual cat-well"
                                         style="width:65px;height:65px;
                                                border-radius:12px">

                                        <i class="fa-solid fa-pills"></i>

                                    </div>

                                    <div class="grow">

                                        <h3>
                                            ${esc(item.product_name)}
                                        </h3>

                                        <p class="text-sm text-muted">
                                            Product ID: ${esc(item.product_id)}
                                        </p>

                                        <p class="text-sm">
                                            ${this.money(item.price)} each
                                        </p>

                                    </div>

                                </div>

                                <div class="flex center gap-1">

                                    <button class="btn btn-outline btn-sm"
                                            data-action="decrease"
                                            data-id="${item.product_id}"
                                            aria-label="Decrease quantity">
                                        −
                                    </button>

                                    <strong style="min-width:25px;text-align:center">
                                        ${item.quantity}
                                    </strong>

                                    <button class="btn btn-outline btn-sm"
                                            data-action="increase"
                                            data-id="${item.product_id}"
                                            aria-label="Increase quantity">
                                        +
                                    </button>

                                </div>

                                <div style="min-width:120px;text-align:right">

                                    <strong>
                                        ${this.money(item.subtotal)}
                                    </strong>

                                    <br>

                                    <button class="btn btn-sm"
                                            style="color:#dc2626"
                                            data-action="remove"
                                            data-id="${item.product_id}">

                                        <i class="fa-solid fa-trash"></i>
                                        Remove

                                    </button>

                                </div>

                            </div>

                        `).join("")}

                    </div>

                </section>

                <aside>

                    <div class="card" style="padding:22px">

                        <h2>Order Summary</h2>

                        <div class="flex between mt-2">
                            <span>Items</span>
                            <strong>${items.length}</strong>
                        </div>

                        <div class="flex between mt-2">
                            <span>Total quantity</span>
                            <strong>
                                ${items.reduce(
                                    (sum, item) => sum + Number(item.quantity),
                                    0
                                )}
                            </strong>
                        </div>

                        <div class="divider"></div>

                        <div class="flex between center">
                            <strong>Total</strong>

                            <strong class="price">
                                ${this.money(total)}
                            </strong>
                        </div>

                        <button
                            class="btn btn-primary mt-2"
                            style="width:100%"
                            data-action="checkout">

                            Proceed to Checkout

                        </button>

                        <p class="text-xs text-muted mt-2">
                            Inventory and prescription verification
                            must be completed before checkout.
                        </p>

                    </div>

                </aside>

            </div>
        `;
    },

    bindEvents() {

        document.getElementById("cartContent")
            .addEventListener("click", async event => {

                const button = event.target.closest("[data-action]");

                if (!button) return;

                const action = button.dataset.action;

                if (action === "clear") {

    try {

        button.disabled = true;

        await this.clearCart();

    } catch (error) {

        Toast.show(
            error.message || "Unable to clear cart.",
            "error"
        );

    } finally {

        button.disabled = false;
    }

    return;
}

// Handle checkout separately from item actions.
if (action === "checkout") {

    const cartId = Number(this.cart?.cart_id);

    if (!Number.isInteger(cartId) || cartId <= 0) {
        alert("Unable to identify your cart. Please refresh the page.");
        return;
    }

    if (!this.cart?.items?.length) {
        alert("Your cart is empty.");
        return;
    }

    // Navigate to the server-side checkout page.
    // Backend validation remains mandatory.
    window.location.href = `/checkout?cart_id=${encodeURIComponent(cartId)}`;

    return;
}

const productId = button.dataset.id;

const item = this.cart?.items?.find(
    item => String(item.product_id) === String(productId)
);

if (!item) return;

                try {

                    button.disabled = true;

                    if (action === "increase") {

                        await this.updateQuantity(
                            productId,
                            Number(item.quantity) + 1
                        );

                    } else if (action === "decrease") {

                        if (Number(item.quantity) === 1) {
                            Toast.show(
                                "Minimum quantity is 1. Remove the item instead.",
                                "warning"
                            );
                            return;
                        }

                        await this.updateQuantity(
                            productId,
                            Number(item.quantity) - 1
                        );

                    } else if (action === "remove") {

                        await this.removeItem(productId);

                    }

                } catch (error) {

                    console.error("Cart operation failed:", error);

                    Toast.show(
                        error.message || "Cart operation failed.",
                        "error"
                    );

                } finally {

                    button.disabled = false;

                }
            });
    }
};


/* ==========================================================
   PAGE INITIALIZATION
   ========================================================== */

App.page("cart", async () => {

    const container = document.getElementById("cartContent");

    CartPage.bindEvents();

    try {

        await CartPage.initialize();

    } catch (error) {

        console.error("Cart loading failed:", error);

        container.innerHTML = `
            <div class="alert alert-error">
                Unable to load your cart.
                Please refresh the page.
            </div>
        `;
    }

});