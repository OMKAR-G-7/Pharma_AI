(() => {

    const el = id => document.getElementById(id);

    let forecasts = [];
    let busy = false;

    const base = "/admin/api/inventory-intelligence";

    function renderForecasts() {

        const tbody = el("ii-forecast-table");

        tbody.replaceChildren();

        const search = el("ii-search").value
            .trim().toLowerCase();

        const filter = el("ii-filter").value;

        const items = forecasts.filter(item => {

            const matchesSearch =
                item.product_name.toLowerCase().includes(search)
                || String(item.product_id).includes(search);

            const matchesFilter =
                filter === "ALL"
                || (filter === "REVIEW" && item.requires_review)
                || item.forecast_status === filter;

            return matchesSearch && matchesFilter;
        });

        if (!items.length) {

            emptyTable(
                tbody, 9, "No matching forecasts."
            );

            return;
        }

        items.forEach(item => {

            const row = document.createElement("tr");

            addCell(row, item.product_name);
            addCell(row, item.live_stock);
            addCell(row, item.average_daily_demand);
            addCell(row, item.forecast_demand);
            addCell(row, item.estimated_days_remaining);
            addCell(row, item.reorder_point);

            addCell(
                row,
                item.suggested_restock_quantity
            );

            addStatus(row, item.confidence);

            addStatus(
                row,
                item.is_stale
                    ? "STALE"
                    : item.forecast_status
            );

            tbody.appendChild(row);
        });
    }

    function createButton(label, callback) {

        const button = document.createElement("button");

        button.type = "button";
        button.className = "btn btn-secondary";
        button.textContent = label;

        button.addEventListener("click", callback);

        return button;
    }

    function renderProposals(proposals) {

        const tbody = el("ii-proposal-table");

        tbody.replaceChildren();

        if (!proposals.length) {

            emptyTable(
                tbody,
                8,
                "No eligible restocking proposals."
            );

            return;
        }

        proposals.forEach(item => {

            const row = document.createElement("tr");

            addCell(row, item.proposal_id);
            addCell(row, item.product_name);
            addCell(row, item.current_stock);
            addCell(row, item.proposed_quantity);
            addStatus(row, item.confidence);
            addCell(row, item.reason);
            addStatus(row, item.status);

            const actions = document.createElement("td");

            if (item.status === "PENDING") {

                actions.append(
                    createButton(
                        "Approve",
                        () => resolveProposal(item, "approve")
                    ),
                    createButton(
                        "Reject",
                        () => resolveProposal(item, "reject")
                    )
                );

            } else {

                actions.textContent = "Resolved";
            }

            row.appendChild(actions);

            tbody.appendChild(row);
        });
    }

    async function loadIntelligence() {

        try {

            const data = await apiRequest(base);

            const summary = data.summary;

            setText("ii-analyzed", summary.products_analyzed);
            setText("ii-review", summary.review_required);
            setText("ii-insufficient", summary.insufficient_data);
            setText("ii-restock", summary.restock_required);
            setText("ii-pending", summary.pending_proposals);
            setText("ii-stale", summary.stale_forecasts);

            forecasts = data.forecasts;

            renderForecasts();

            renderProposals(data.proposals);

            el("ii-disclaimer").textContent =
                data.disclaimer;

        } catch (error) {

            forecasts = [];

            renderForecasts();
            renderProposals([]);

            el("ii-message").textContent =
                error.message;
        }
    }

    async function runAgents() {

        if (busy) return;

        busy = true;

        const button = el("ii-run");

        button.disabled = true;
        button.textContent = "Analyzing...";

        try {

            const result = await apiRequest(
                `${base}/run`,
                {method: "POST"}
            );

            el("ii-message").textContent =
                `${result.forecasting.products_analyzed} products analyzed. ` +
                `${result.restocking.proposals_created ?? 0} proposals created.`;

            await loadIntelligence();

        } catch (error) {

            el("ii-message").textContent = error.message;

        } finally {

            busy = false;

            button.disabled = false;
            button.textContent = "Run Intelligence Agents";
        }
    }

    async function resolveProposal(item, action) {

        if (busy) return;

        if (!window.confirm(
            `${action.toUpperCase()} proposal #${item.proposal_id} ` +
            `for ${item.product_name}?`
        )) return;

        busy = true;

        try {

            const result = await apiRequest(
                `/admin/api/restocking/${item.proposal_id}/${action}`,
                {method: "POST"}
            );

            el("ii-message").textContent =
                `Proposal ${result.decision}.`;

            await loadIntelligence();
            await loadDashboard();

        } catch (error) {

            el("ii-message").textContent =
                error.message;

            await loadIntelligence();

        } finally {

            busy = false;
        }
    }

    el("ii-run").addEventListener("click", runAgents);

    el("ii-search").addEventListener(
        "input", renderForecasts
    );

    el("ii-filter").addEventListener(
        "change", renderForecasts
    );

    document.querySelector(
        '[data-section="inventory-intelligence"]'
    ).addEventListener("click", loadIntelligence);

    el("refresh-button").addEventListener("click", () => {

        if (!el("inventory-intelligence").hidden) {

            loadIntelligence();
        }
    });

})();