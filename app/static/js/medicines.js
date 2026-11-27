/* ==========================================================
   medicines.js
   Backend-connected medicine catalogue.
   Data source: FastAPI GET /medicines
   ========================================================== */

const Meds = {
    medicines: [],

    async load() {
        const response = await fetch("/medicines", {
            credentials: "same-origin",
            headers: {
                "Accept": "application/json"
            }
        });

        if (response.status === 401) {
            window.location.href = "/user/login";
            throw new Error("Please log in again.");
        }

        if (!response.ok) {
            throw new Error("Unable to fetch medicines.");
        }

        this.medicines = await response.json();

        return this.medicines;
    },

    all() {
        return this.medicines;
    },

    get(id) {
        return this.medicines.find(
            m => String(m.product_id) === String(id)
        );
    },

    money(price) {
        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 2
        }).format(Number(price) || 0);
    },

    cardHTML(m) {
        const price = Number(m.price_inr ?? 0);

        return `
            <article class="med-card"
                     data-id="${esc(m.product_id)}">

                <div class="med-visual cat-well">
                    <span class="tag badge badge-muted">
                        Medicine
                    </span>

                    <i class="fa-solid fa-pills"
                       aria-hidden="true"></i>
                </div>

                <div class="med-body">

                    <h3>${esc(m.product_name)}</h3>

                    <span class="generic">
                        PZN: ${esc(m.pzn || "Not available")}
                    </span>

                    <span class="text-sm text-muted">
                        Pack size: ${esc(m.package_size || "Not available")}
                    </span>

                    <div class="med-meta">
                        <span class="price">
                            ${Meds.money(price)}
                        </span>
                    </div>

                    <span class="demo-pill">
                        Inventory verification pending
                    </span>

                </div>

                <div class="med-actions">

                    <button type="button"
                            class="btn btn-primary btn-sm"
                            data-action="add"
                            data-id="${esc(m.product_id)}">

                        <i class="fa-solid fa-cart-plus"></i>
                        Add to cart

                    </button>

                    <button type="button"
                            class="btn btn-outline btn-sm"
                            data-action="details"
                            data-id="${esc(m.product_id)}">

                        <i class="fa-solid fa-circle-info"></i>
                        Details

                    </button>

                </div>

            </article>
        `;
    },

    openDetails(id) {
        const m = Meds.get(id);

        if (!m) return;

        const body = document.createElement("div");

        body.innerHTML = `
            <div class="flex gap-2 wrap"
                 style="align-items:center">

                <div class="med-visual cat-well"
                     style="width:100px;height:100px;
                            border-radius:20px;font-size:2.5rem">

                    <i class="fa-solid fa-pills"></i>

                </div>

                <div class="grow">

                    <h3>${esc(m.product_name)}</h3>

                    <div class="text-muted">
                        Product ID: ${esc(m.product_id)}
                    </div>

                </div>

            </div>

            <dl class="kv mt-2">

                <dt>Product ID</dt>
                <dd>${esc(m.product_id)}</dd>

                <dt>PZN</dt>
                <dd>${esc(m.pzn || "Not available")}</dd>

                <dt>Pack size</dt>
                <dd>${esc(m.package_size || "Not available")}</dd>

                <dt>Original price</dt>
                <dd>€${Number(m.price || 0).toFixed(2)}</dd>

                <dt>Price in INR</dt>
                <dd>${Meds.money(m.price_inr)}</dd>

                <dt>Stock</dt>
                <dd>Not verified</dd>

                <dt>Prescription status</dt>
                <dd>Not verified</dd>

            </dl>

            <div class="divider"></div>

            <p class="text-sm">
                ${esc(m.description || "No description available.")}
            </p>

            <p class="text-xs text-muted mt-2">
                Product information is sourced from the
                pharmacy database. Stock and prescription
                status require separate verification.
            </p>
        `;

        Modal.open({
            title: "Medicine details",
            body,
            size: "md",
            buttons: [
                {
                    text: "Close",
                    cls: "btn-outline"
                }
            ]
        });
    },

    bindCardActions(container) {

    container.addEventListener("click", async event => {

        const button = event.target.closest("[data-action]");

        if (!button) return;

        const action = button.dataset.action;
        const productId = button.dataset.id;

        if (action === "details") {
            Meds.openDetails(productId);
            return;
        }

        if (action === "add") {

            try {

                button.disabled = true;
                button.innerHTML = "Adding...";

                await MedicineCart.add(productId, 1);

                Toast.show(
                    "Medicine added to your cart successfully.",
                    "success"
                );

            } catch (error) {

                console.error("Cart error:", error);

                Toast.show(
                    error.message || "Unable to add medicine.",
                    "error"
                );

            } finally {

                button.disabled = false;

                button.innerHTML =
                    '<i class="fa-solid fa-cart-plus"></i> Add to cart';
            }
        }
    });
}
};


/* ==========================================================
   FIND MEDICINES PAGE
   ========================================================== */

App.page("medicine-search", async () => {

    const grid = $("#medGrid");

    const qEl = $("#q");
    const priceEl = $("#price");
    const sortEl = $("#sort");

    const resultCount = $("#resultCount");

    // Unsupported filters: don't display misleading options.
    ["catChips", "cat", "avail", "rxf"].forEach(id => {
        const element = document.getElementById(id);

        if (element) {
            element.style.display = "none";
        }
    });

    grid.innerHTML = `
        <div class="text-muted">
            Loading medicines...
        </div>
    `;

    try {

        await Meds.load();
        await MedicineCart.initialize();

        const params = new URLSearchParams(location.search);

        if (params.get("q")) {
            qEl.value = params.get("q");
        }

        const ranges = {
            low: [0, 500],
            mid: [500, 1000],
            high: [1000, 2000],
            top: [2000, Infinity]
        };

        function render() {

            const query = qEl.value.trim().toLowerCase();

            let medicines = Meds.all().filter(m => {

                const searchable = [
                    m.product_name,
                    m.pzn,
                    m.description,
                    m.package_size
                ].join(" ").toLowerCase();

                if (
                    query &&
                    !searchable.includes(query)
                ) {
                    return false;
                }

                const price = Number(m.price_inr ?? 0);

                if (priceEl.value) {

                    const [min, max] = ranges[priceEl.value];

                    if (!(price >= min && price < max)) {
                        return false;
                    }
                }

                return true;
            });

            const [key, direction] = sortEl.value.split("-");

            medicines.sort((a, b) => {

                let comparison;

                if (key === "price") {

                    comparison =
                        Number(a.price_inr ?? 0) -
                        Number(b.price_inr ?? 0);

                } else {

                    comparison = String(a.product_name)
                        .localeCompare(String(b.product_name));
                }

                return direction === "desc"
                    ? -comparison
                    : comparison;
            });

            resultCount.textContent =
                `${medicines.length} medicines found`;

            grid.innerHTML = medicines.length
                ? medicines.map(Meds.cardHTML).join("")
                : `
                    <div class="empty-state">
                        <h3>No medicines found</h3>
                        <p>Try another search or change your filters.</p>
                    </div>
                `;
        }

        qEl.addEventListener(
            "input",
            Util.debounce(render, 200)
        );

        priceEl.addEventListener("change", render);
        sortEl.addEventListener("change", render);

        Meds.bindCardActions(grid);

        render();

        if (params.get("id")) {
            Meds.openDetails(params.get("id"));
        }

    } catch (error) {

        console.error("Medicine catalogue error:", error);

        grid.innerHTML = `
            <div class="alert alert-error">
                <strong>Unable to load medicines.</strong>
                <p>${esc(error.message)}</p>
                <button class="btn btn-primary"
                        onclick="location.reload()">
                    Retry
                </button>
            </div>
        `;
    }

});


/* ==========================================================
   BACKEND CART INTEGRATION
   ========================================================== */

const MedicineCart = {

    customerId: null,
    cartId: null,

    async request(url, method = "GET", body = null) {

        const options = {
            method,
            credentials: "same-origin",
            headers: {
                "Accept": "application/json"
            }
        };

        if (body) {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }

        const response = await fetch(url, options);

        if (response.status === 401) {
            window.location.href = "/user/login";
            throw new Error("Please log in again.");
        }

        if (!response.ok) {
            const error = await response.text();
            throw new Error(error);
        }

        return response.json();
    },

    async initialize() {

        const customer = await this.request("/auth/me");

        this.customerId = customer.customer_id;

        const result = await this.request(
            `/customers/${encodeURIComponent(this.customerId)}/carts`
        );

        // Support either a direct array or a wrapped response.
        const carts = Array.isArray(result)
            ? result
            : (result.carts || result.data || []);

        const activeCart = carts.find(
            cart => String(cart.status).toUpperCase() === "ACTIVE"
        );

        if (activeCart) {

            this.cartId = activeCart.cart_id;

        } else {

            const created = await this.request(
                `/customers/${encodeURIComponent(this.customerId)}/carts`,
                "POST",
                {
                    cart_name: "My Shopping Cart"
                }
            );

            this.cartId = created.cart_id;
        }

        if (!this.cartId) {
            throw new Error("Unable to initialize your shopping cart.");
        }

        console.log("Active cart initialized:", this.cartId);
    },

    async add(productId, quantity = 1) {

        if (!this.cartId) {
            await this.initialize();
        }

        const result = await this.request(
            `/carts/${this.cartId}/items`,
            "POST",
            {
                product_id: Number(productId),
                quantity: Number(quantity)
            }
        );

        return result;
    }
};