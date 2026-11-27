(() => {

    const el = id => document.getElementById(id);

    const pageSize = 20;

    let offset = 0;
    let total = 0;
    let selectedItem = null;
    let dialogMode = null;
    let requestVersion = 0;
    let historyVersion = 0;

    const dialog = el("inventory-dialog");


    async function loadInventory() {

        const version = ++requestVersion;

        const params = new URLSearchParams({
            search: el("inventory-search").value.trim(),
            stock_filter: el("inventory-filter").value,
            limit: pageSize,
            offset
        });

        el("inventory-prev").disabled = true;
        el("inventory-next").disabled = true;

        try {

            const data = await apiRequest(
                `/admin/api/inventory?${params}`
            );

            if (version !== requestVersion) return;

            total = data.total;

            if (offset >= total && offset > 0) {

                offset = Math.max(
                    0,
                    Math.floor((total - 1) / pageSize) * pageSize
                );

                return loadInventory();
            }

            renderInventory(data.items);

            el("inventory-page-info").textContent =
                total === 0
                    ? "No medicines found"
                    : `${offset + 1}–${Math.min(
                        offset + pageSize,
                        total
                    )} of ${total}`;

            el("inventory-prev").disabled = offset === 0;

            el("inventory-next").disabled =
                offset + pageSize >= total;

        } catch (error) {

            if (version !== requestVersion) return;

            el("inventory-table").replaceChildren();

            el("inventory-page-info").textContent =
                "Inventory unavailable";

            notify(error.message, true);
        }
    }


    function createAction(label, callback, disabled = false) {

        const button = document.createElement("button");

        button.type = "button";
        button.className = "btn btn-secondary";
        button.textContent = label;
        button.disabled = disabled;

        button.addEventListener("click", callback);

        return button;
    }


    function renderInventory(items) {

        const tbody = el("inventory-table");

        tbody.replaceChildren();

        if (!items.length) {

            emptyTable(tbody, 9, "No medicines found.");

            return;
        }

        items.forEach(item => {

            const row = document.createElement("tr");

            addCell(row, item.product_id);
            addCell(row, item.product_name);
            addCell(row, money(item.price_inr));

            addCell(
                row,
                item.unit_cost_paise === null
                    ? "Not set"
                    : money(item.unit_cost_paise / 100)
            );

            addCell(row, item.stock_quantity);
            addCell(row, item.inventory_source);
            addCell(row, item.prescription_required);

            addStatus(row, item.stock_status);

            const actions = document.createElement("td");

            const wrapper = document.createElement("div");

            wrapper.className = "inventory-actions";

            wrapper.append(

                createAction(
                    "Stock",
                    () => openDialog(item, "STOCK"),
                    item.stock_status === "UNKNOWN"
                ),

                createAction(
                    "Cost",
                    () => openDialog(item, "COST")
                ),

                createAction(
                    "History",
                    () => openDialog(item, "HISTORY")
                )
            );

            actions.appendChild(wrapper);

            row.appendChild(actions);

            tbody.appendChild(row);
        });
    }


    async function openDialog(item, mode) {

        const version = ++historyVersion;

        selectedItem = item;
        dialogMode = mode;

        el("inventory-form").reset();

        el("inventory-error").textContent = "";

        el("inventory-item-details").textContent = [
            `Product ID: ${item.product_id}`,
            `Medicine: ${item.product_name}`,
            `Current stock: ${item.stock_quantity ?? "Unknown"}`,
            `Inventory source: ${item.inventory_source}`,
            `Selling price: ${money(item.price_inr)}`,
            `Purchase cost: ${
                item.unit_cost_paise === null
                    ? "Not set"
                    : money(item.unit_cost_paise / 100)
            }`
        ].join("\n");

        el("inventory-adjustment-fields").hidden =
            mode !== "STOCK";

        el("purchase-cost-fields").hidden =
            mode !== "COST";

        el("inventory-history").hidden =
            mode !== "HISTORY";

        el("inventory-save").hidden =
            mode === "HISTORY";

        el("adjustment-quantity").required =
            mode === "STOCK";

        el("adjustment-reason").required =
            mode === "STOCK";

        el("purchase-cost").required =
            mode === "COST";

        el("inventory-dialog-title").textContent = {
            STOCK: "Adjust Inventory",
            COST: "Update Purchase Cost",
            HISTORY: "Adjustment History"
        }[mode];

        if (mode === "COST") {

            el("purchase-cost").value =
                item.unit_cost_paise === null
                    ? ""
                    : (item.unit_cost_paise / 100).toFixed(2);
        }

        updatePreview();

        dialog.showModal();

        if (mode === "HISTORY") {

            const container = el("inventory-history");

            container.textContent = "Loading history...";

            try {

                const data = await apiRequest(
                    `/admin/api/inventory/${item.product_id}/history`
                );

                if (version !== historyVersion) return;

                container.replaceChildren();

                if (!data.adjustments.length) {

                    container.textContent =
                        "No manual adjustments recorded.";

                    return;
                }

                data.adjustments.forEach(record => {

                    const element = document.createElement("div");

                    element.className = "history-record";

                    element.textContent = [
                        `Type: ${record.adjustment_type}`,
                        `Stock: ${record.previous_quantity} → ${record.new_quantity}`,
                        `Change: ${record.quantity_change}`,
                        `Admin: ${record.admin_name}`,
                        `Reason: ${record.reason}`,
                        `Date: ${record.created_at} UTC`
                    ].join("\n");

                    container.appendChild(element);
                });

            } catch (error) {

                if (version === historyVersion) {
                    container.textContent = error.message;
                }
            }
        }
    }


    function updatePreview() {

        if (!selectedItem || dialogMode !== "STOCK") return;

        const raw = el("adjustment-quantity").value;

        if (raw === "") {

            el("adjustment-preview").textContent = "";

            return;
        }

        const quantity = Number(raw);

        const type = el("adjustment-type").value;

        const newQuantity =
            type === "RESTOCK"
                ? selectedItem.stock_quantity + quantity
                : quantity;

        el("adjustment-preview").textContent =
            `Estimated new stock: ${newQuantity}`;
    }


    el("inventory-form").addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            if (!selectedItem || dialogMode === "HISTORY") return;

            const productId = selectedItem.product_id;

            let url;
            let method;
            let payload;

            if (dialogMode === "STOCK") {

                const raw = el("adjustment-quantity").value;

                const quantity = Number(raw);

                const adjustmentType =
                    el("adjustment-type").value;

                const reason =
                    el("adjustment-reason").value.trim();

                if (
                    raw === "" ||
                    !Number.isSafeInteger(quantity) ||
                    quantity < 0 ||
                    quantity > 2147483647 ||
                    (adjustmentType === "RESTOCK" && quantity === 0)
                ) {

                    el("inventory-error").textContent =
                        "Enter a valid stock quantity.";

                    return;
                }

                if (reason.length < 5) {

                    el("inventory-error").textContent =
                        "Enter a reason of at least five characters.";

                    return;
                }

                url = `/admin/api/inventory/${productId}/adjust`;

                method = "POST";

                payload = {
                    adjustment_type: adjustmentType,
                    quantity,
                    reason
                };

            } else {

                const raw = el("purchase-cost").value.trim();

                if (!/^\d+(\.\d{1,2})?$/.test(raw)) {

                    el("inventory-error").textContent =
                        "Enter a valid amount with up to two decimal places.";

                    return;
                }

                const [whole, fraction = ""] = raw.split(".");

                const paise =
                    Number(whole) * 100 +
                    Number(fraction.padEnd(2, "0"));

                if (
                    !Number.isSafeInteger(paise) ||
                    paise < 0 ||
                    paise > 100000000
                ) {

                    el("inventory-error").textContent =
                        "Purchase cost is outside the allowed range.";

                    return;
                }

                url =
                    `/admin/api/inventory/${productId}/purchase-cost`;

                method = "PUT";

                payload = {
                    unit_cost_paise: paise
                };
            }

            if (!window.confirm(
                "Save these inventory changes?"
            )) return;

            const button = el("inventory-save");

            button.disabled = true;

            button.textContent = "Saving...";

            el("inventory-error").textContent = "";

            try {

                await apiRequest(url, {
                    method,
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                });

                dialog.close();

                await Promise.all([
                    loadInventory(),
                    loadDashboard()
                ]);

                notify("Inventory updated successfully.");

            } catch (error) {

                el("inventory-error").textContent =
                    error.message +
                    " Check current stock before retrying.";

            } finally {

                button.disabled = false;
                button.textContent = "Save Changes";
            }
        }
    );


    el("inventory-close").addEventListener("click", () => {

        if (!el("inventory-save").disabled) {

            historyVersion++;

            dialog.close();
        }
    });


    dialog.addEventListener("cancel", event => {

        if (el("inventory-save").disabled) {

            event.preventDefault();

        } else {

            historyVersion++;
        }
    });


    el("adjustment-type").addEventListener(
        "change",
        updatePreview
    );

    el("adjustment-quantity").addEventListener(
        "input",
        updatePreview
    );


    function resetAndLoad() {

        offset = 0;

        loadInventory();
    }


    el("inventory-search-button").addEventListener(
        "click",
        resetAndLoad
    );

    el("inventory-filter").addEventListener(
        "change",
        resetAndLoad
    );

    el("inventory-search").addEventListener(
        "keydown",
        event => {

            if (event.key === "Enter") {

                event.preventDefault();

                resetAndLoad();
            }
        }
    );


    el("inventory-prev").addEventListener("click", () => {

        offset = Math.max(0, offset - pageSize);

        loadInventory();
    });


    el("inventory-next").addEventListener("click", () => {

        if (offset + pageSize < total) {

            offset += pageSize;

            loadInventory();
        }
    });


    document.querySelector(
        '[data-section="inventory"]'
    ).addEventListener("click", loadInventory);


    el("refresh-button").addEventListener("click", () => {

        if (!el("inventory").hidden) {

            loadInventory();
        }
    });

})();