(() => {

    const el = id => document.getElementById(id);

    const pageSize = 20;

    let offset = 0;
    let total = 0;
    let selectedOrder = null;
    let listVersion = 0;
    let detailVersion = 0;
    let saving = false;

    const dialog = el("order-dialog");


    async function loadOrders() {

        const version = ++listVersion;

        const params = new URLSearchParams({
            search: el("order-search").value.trim(),
            status: el("order-filter").value,
            limit: pageSize,
            offset
        });

        el("order-prev").disabled = true;
        el("order-next").disabled = true;

        try {

            const data = await apiRequest(
                `/admin/api/orders?${params}`
            );

            if (version !== listVersion) return;

            total = data.total;

            if (offset >= total && offset > 0) {

                offset = Math.max(
                    0,
                    Math.floor((total - 1) / pageSize) * pageSize
                );

                return loadOrders();
            }

            updateFilters(data.statuses);

            renderOrderTable(data.items);

            el("order-page-info").textContent =
                total === 0
                    ? "No orders found"
                    : `${offset + 1}–${Math.min(
                        offset + pageSize,
                        total
                    )} of ${total}`;

            el("order-prev").disabled = offset === 0;

            el("order-next").disabled =
                offset + pageSize >= total;

        } catch (error) {

            if (version !== listVersion) return;

            el("manage-orders-table").replaceChildren();

            el("order-page-info").textContent =
                "Orders unavailable";

            notify(error.message, true);
        }
    }


    function updateFilters(statuses) {

        const select = el("order-filter");

        const current = select.value;

        select.replaceChildren();

        const values = [...new Set([
            "ALL",
            ...statuses,
            current
        ])];

        values.forEach(status => {

            const option = document.createElement("option");

            option.value = status;

            option.textContent =
                status === "ALL"
                    ? "All Orders"
                    : status.replaceAll("_", " ");

            select.appendChild(option);
        });

        select.value = current;
    }


    function renderOrderTable(orders) {

        const tbody = el("manage-orders-table");

        tbody.replaceChildren();

        if (!orders.length) {

            emptyTable(tbody, 9, "No orders found.");

            return;
        }

        orders.forEach(order => {

            const row = document.createElement("tr");

            addCell(row, `#${order.order_id}`);

            addCell(row, order.customer_name);

            addCell(row, order.item_count);

            addCell(row, money(order.total_amount));

            addStatus(row, order.order_status);

            addStatus(row, order.payment_status);

            addStatus(row, order.refund_status);

            addCell(row, order.created_at);

            const actions = document.createElement("td");

            const button = document.createElement("button");

            button.className = "btn btn-secondary";

            button.type = "button";

            button.textContent = "View";

            button.addEventListener("click", () => {

                openOrder(order.order_id);
            });

            actions.appendChild(button);

            row.appendChild(actions);

            tbody.appendChild(row);
        });
    }


    function addDetailSection(title, records) {

        const section = document.createElement("section");

        section.className = "order-detail-section";

        const heading = document.createElement("h3");

        heading.textContent = title;

        section.appendChild(heading);

        if (!records.length) {

            const message = document.createElement("p");

            message.textContent = "No records available.";

            section.appendChild(message);
        }

        records.forEach(record => {

            const element = document.createElement("div");

            element.className = "order-detail-record";

            element.textContent = record;

            section.appendChild(element);
        });

        el("order-details").appendChild(section);
    }


    async function openOrder(orderId) {

        const version = ++detailVersion;

        selectedOrder = null;

        el("order-dialog-title").textContent =
            `Order #${orderId}`;

        el("order-details").textContent =
            "Loading order details...";

        el("order-error").textContent = "";

        el("order-status-form").hidden = true;

        el("order-notes").value = "";

        if (!dialog.open) {

            dialog.showModal();
        }

        try {

            const order = await apiRequest(
                `/admin/api/orders/${orderId}`
            );

            if (version !== detailVersion) return;

            selectedOrder = order;

            renderOrderDetails(order);

        } catch (error) {

            if (version !== detailVersion) return;

            el("order-details").textContent = "";

            el("order-error").textContent = error.message;
        }
    }


    function renderOrderDetails(order) {

        el("order-details").replaceChildren();

        addDetailSection("Order Information", [

            [
                `Order ID: #${order.order_id}`,
                `Status: ${order.order_status}`,
                `Total: ${money(order.total_amount)}`,
                `Created: ${order.created_at} UTC`
            ].join("\n")
        ]);

        addDetailSection("Customer Information", [

            [
                `Name: ${order.customer_name}`,
                `Customer ID: ${order.customer_id}`,
                `Email: ${order.email || "Unavailable"}`,
                `Phone: ${order.phone || "Unavailable"}`,
                `Current address: ${order.address || "Unavailable"}`
            ].join("\n")
        ]);

        addDetailSection(
            "Ordered Medicines",

            order.items.map(item => [

                item.product_name,

                `Product ID: ${item.product_id}`,

                `Quantity: ${item.quantity}`,

                `Unit price: ${money(item.unit_price)}`,

                `Subtotal: ${money(
                    item.quantity * item.unit_price
                )}`

            ].join("\n"))
        );

        addDetailSection(
            "Payment Information",

            order.payments.map(payment => [

                `Status: ${payment.payment_status}`,

                `Amount: ${money(payment.amount / 100)}`,

                `Payment record: #${payment.payment_record_id}`,

                `Created: ${payment.created_at} UTC`

            ].join("\n"))
        );

        addDetailSection(
            "Prescription Verification",

            order.prescriptions.map(prescription => [

                `Submission: #${prescription.submission_id}`,

                `Product ID: ${prescription.product_id}`,

                `Status: ${prescription.verification_status}`,

                `Valid until: ${prescription.valid_until || "Not set"}`,

                `Authorized quantity: ${prescription.authorized_quantity ?? "Not set"}`,

                `Total used quantity: ${prescription.used_quantity}`

            ].join("\n"))
        );

        addDetailSection(
            "Refund Information",

            order.refund
                ? [[

                    `Refund ID: #${order.refund.refund_id}`,

                    `Status: ${order.refund.refund_status}`,

                    `Amount: ${money(order.refund.amount / 100)}`,

                    `Reason: ${order.refund.reason}`

                ].join("\n")]
                : []
        );

        addDetailSection(
            "Manual Status History",

            order.history.map(record => [

                `${record.previous_status} → ${record.new_status}`,

                `Updated by: ${record.changed_by_name || "Administrator"}`,

                `Notes: ${record.notes}`,

                `Date: ${record.created_at} UTC`

            ].join("\n"))
        );

        const canAdvance = Boolean(order.next_status);

        el("order-status-form").hidden = !canAdvance;

        el("next-order-status").value =
            order.next_status || "";
    }


    el("order-status-form").addEventListener(
        "submit",

        async event => {

            event.preventDefault();

            if (
                saving ||
                !selectedOrder ||
                !selectedOrder.next_status
            ) return;

            const orderId = selectedOrder.order_id;

            const newStatus = selectedOrder.next_status;

            const notes = el("order-notes").value.trim();

            if (notes.length < 5 || notes.length > 500) {

                el("order-error").textContent =
                    "Enter notes containing 5–500 characters.";

                return;
            }

            if (!window.confirm(
                `Update order #${orderId} to ${newStatus}?`
            )) return;

            saving = true;

            const button = el("order-update-button");

            button.disabled = true;

            button.textContent = "Updating...";

            el("order-error").textContent = "";

            try {

                await apiRequest(
                    `/admin/api/orders/${orderId}/status`,
                    {
                        method: "PATCH",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify({
                            new_status: newStatus,
                            notes
                        })
                    }
                );

                await Promise.all([
                    loadOrders(),
                    loadDashboard()
                ]);

                await openOrder(orderId);

                notify("Order status updated successfully.");

            } catch (error) {

                el("order-error").textContent =
                    error.message +
                    " Refresh order details before retrying.";

            } finally {

                saving = false;

                button.disabled = false;

                button.textContent = "Update Status";
            }
        }
    );


    el("order-close").addEventListener("click", () => {

        if (!saving) {

            detailVersion++;

            selectedOrder = null;

            el("order-details").replaceChildren();

            dialog.close();
        }
    });


    dialog.addEventListener("cancel", event => {

        if (saving) {

            event.preventDefault();

        } else {

            detailVersion++;

            selectedOrder = null;

            el("order-details").replaceChildren();
        }
    });


    function resetAndLoad() {

        offset = 0;

        loadOrders();
    }


    el("order-search-button").addEventListener(
        "click",
        resetAndLoad
    );


    el("order-filter").addEventListener(
        "change",
        resetAndLoad
    );


    el("order-search").addEventListener(
        "keydown",
        event => {

            if (event.key === "Enter") {

                event.preventDefault();

                resetAndLoad();
            }
        }
    );


    el("order-prev").addEventListener("click", () => {

        offset = Math.max(0, offset - pageSize);

        loadOrders();
    });


    el("order-next").addEventListener("click", () => {

        if (offset + pageSize < total) {

            offset += pageSize;

            loadOrders();
        }
    });


    document.querySelector(
        '[data-section="orders"]'
    ).addEventListener("click", loadOrders);


    el("refresh-button").addEventListener("click", () => {

        if (!el("orders").hidden) {

            loadOrders();
        }
    });

})();