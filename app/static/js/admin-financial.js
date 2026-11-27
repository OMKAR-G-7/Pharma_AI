(() => {

    const PAGE_SIZE = 20;

    let offset = 0;
    let total = 0;
    let saving = false;
    let summaryVersion = 0;
    let expenseVersion = 0;

    const section = $("finance");

    function localDate() {

        const now = new Date();

        const year = now.getFullYear();

        const month = String(
            now.getMonth() + 1
        ).padStart(2, "0");

        const day = String(
            now.getDate()
        ).padStart(2, "0");

        return `${year}-${month}-${day}`;
    }

    function showMessage(message, error = false) {

        const element = $("expense-message");

        element.textContent = message;

        element.classList.toggle("error", error);
    }

    function setProfit(id, value) {

        const element = $(id);

        element.textContent = money(value);

        element.classList.toggle(
            "finance-positive",
            value !== null && value > 0
        );

        element.classList.toggle(
            "finance-negative",
            value !== null && value < 0
        );
    }

    // AUTOMATIC FINANCIAL SUMMARY

    async function loadFinancialSummary() {

        const version = ++summaryVersion;

        try {

            const data = await apiRequest(
                "/admin/api/financials"
            );

            if (version !== summaryVersion) return;

            setText(
                "gross-payments",
                money(data.gross_payments)
            );

            setText(
                "processed-refunds",
                money(data.processed_refunds)
            );

            setText(
                "pending-refunds",
                money(data.pending_refunds)
            );

            setText(
                "net-collections",
                money(data.net_collections)
            );

            setText(
                "recognized-revenue",
                money(data.recognized_revenue)
            );

            setText(
                "cost-of-goods",
                money(data.cost_of_goods_sold)
            );

            setText(
                "operating-expenses",
                money(data.operating_expenses)
            );

            setText(
                "inventory-value",
                money(data.known_inventory_value)
            );

            setText(
                "expense-count",
                data.expense_count
            );

            setProfit(
                "gross-profit",
                data.gross_profit
            );

            setProfit(
                "net-profit",
                data.profit
            );

            setText(
                "profit-margin",
                data.profit_margin_percent === null
                    ? "Unavailable"
                    : `${data.profit_margin_percent}%`
            );

            const warnings = [
                "Demonstration financial data only."
            ];

            if (data.missing_cost_items > 0) {

                warnings.push(
                    `${data.missing_cost_items} delivered order items ` +
                    `are missing historical purchase costs. ` +
                    `Complete profit calculation is unavailable.`
                );
            }

            if (data.inventory_products_missing_cost > 0) {

                warnings.push(
                    `${data.inventory_products_missing_cost} ` +
                    `inventory products have no purchase cost. ` +
                    `Inventory valuation is partial.`
                );
            }

            if (data.profit_status === "NO_RECOGNIZED_REVENUE") {

                warnings.push(
                    "No delivered sales have been recognized."
                );
            }

            if (data.profit_status === "ORDER_DATA_REQUIRED") {

                warnings.push(
                    "Additional order information is required."
                );
            }

            if (data.profit_status === "ESTIMATED") {

                warnings.push(
                    "Profit is an estimate based on recorded costs and expenses."
                );
            }

            if (data.expense_count === 0) {

                warnings.push(
                    "No operating expenses have been recorded."
                );
            }

            setText(
                "financial-warning",
                warnings.join(" ")
            );

            setText(
                "financial-updated",
                `Last updated: ${new Date().toLocaleString("en-IN")}`
            );

        } catch (error) {

            if (version !== summaryVersion) return;

            setText(
                "financial-warning",
                `${error.message} Financial information may be outdated.`
            );
        }
    }

    // EXPENSE HISTORY

    async function loadExpenses() {

        const version = ++expenseVersion;

        const tbody = $("expense-table");

        try {

            const data = await apiRequest(
                `/admin/api/expenses?limit=${PAGE_SIZE}&offset=${offset}`
            );

            if (version !== expenseVersion) return;

            total = data.total;

            tbody.replaceChildren();

            if (!data.items.length) {

                emptyTable(
                    tbody,
                    8,
                    "No operating expenses recorded."
                );
            }

            data.items.forEach(expense => {

                const row = document.createElement("tr");

                addCell(row, `#${expense.expense_id}`);

                addCell(row, expense.expense_date);

                addCell(row, expense.category);

                const description = addCell(
                    row,
                    expense.description
                );

                if (expense.void_reason) {

                    description.title =
                        `Void reason: ${expense.void_reason}`;
                }

                addCell(
                    row,
                    money(expense.amount_paise / 100)
                );

                addCell(
                    row,
                    expense.recorded_by_name
                        || expense.recorded_by
                );

                addStatus(
                    row,
                    expense.expense_status
                );

                const action = addCell(row, "");

                if (expense.expense_status === "ACTIVE") {

                    const button = document.createElement("button");

                    button.className = "expense-void-button";

                    button.textContent = "Void";

                    button.disabled = saving;

                    button.addEventListener(
                        "click",
                        () => voidExpense(expense.expense_id)
                    );

                    action.appendChild(button);

                } else {

                    action.textContent = "Voided";
                }

                tbody.appendChild(row);
            });

            const currentPage =
                Math.floor(offset / PAGE_SIZE) + 1;

            const totalPages = Math.max(
                1,
                Math.ceil(total / PAGE_SIZE)
            );

            setText(
                "expense-page-info",
                `Page ${currentPage} of ${totalPages} | ${total} records`
            );

            $("expense-prev").disabled = offset === 0;

            $("expense-next").disabled =
                offset + PAGE_SIZE >= total;

        } catch (error) {

            if (version !== expenseVersion) return;

            showMessage(error.message, true);
        }
    }

    // CREATE EXPENSE

    $("expense-form").addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            if (saving) return;

            const amountText =
                $("expense-amount").value.trim();

            if (!/^\d+(\.\d{1,2})?$/.test(amountText)) {

                showMessage(
                    "Enter a valid amount with up to two decimal places.",
                    true
                );

                return;
            }

            const [whole, fraction = ""] =
                amountText.split(".");

            const amountPaise =
                Number(whole) * 100
                + Number(fraction.padEnd(2, "0"));

            if (
                !Number.isSafeInteger(amountPaise)
                || amountPaise <= 0
                || amountPaise > 100000000000
            ) {

                showMessage("Invalid expense amount.", true);

                return;
            }

            const description =
                $("expense-description").value.trim();

            if (description.length < 5) {

                showMessage(
                    "Enter at least five description characters.",
                    true
                );

                return;
            }

            const payload = {

                category: $("expense-category").value,

                description: description,

                amount_paise: amountPaise,

                expense_date: $("expense-date").value
            };

            saving = true;

            $("expense-submit").disabled = true;

            showMessage("Recording expense...");

            try {

                const result = await apiRequest(
                    "/admin/api/expenses",
                    {
                        method: "POST",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify(payload)
                    }
                );

                $("expense-form").reset();

                $("expense-date").value = localDate();

                offset = 0;

                showMessage(
                    `Expense #${result.expense_id} recorded successfully.`
                );

                await Promise.all([
                    loadFinancialSummary(),
                    loadExpenses()
                ]);

            } catch (error) {

                showMessage(error.message, true);

            } finally {

                saving = false;

                $("expense-submit").disabled = false;

                document.querySelectorAll(
                    ".expense-void-button"
                ).forEach(button => {
                    button.disabled = false;
                });
            }
        }
    );

    // VOID EXPENSE

    async function voidExpense(expenseId) {

        if (saving) return;

        const reason = window.prompt(
            `Enter the reason for voiding expense #${expenseId}:`
        );

        if (reason === null) return;

        const cleanedReason = reason.trim();

        if (
            cleanedReason.length < 5
            || cleanedReason.length > 500
        ) {

            showMessage(
                "Void reason must contain 5–500 characters.",
                true
            );

            return;
        }

        if (!window.confirm(
            "Void this expense? Its audit record will be preserved."
        )) return;

        saving = true;

        $("expense-submit").disabled = true;

        document.querySelectorAll(
            ".expense-void-button"
        ).forEach(button => {
            button.disabled = true;
        });

        try {

            await apiRequest(
                `/admin/api/expenses/${expenseId}/void`,
                {
                    method: "PATCH",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        reason: cleanedReason
                    })
                }
            );

            showMessage(
                `Expense #${expenseId} voided successfully.`
            );

            await Promise.all([
                loadFinancialSummary(),
                loadExpenses()
            ]);

        } catch (error) {

            showMessage(error.message, true);

        } finally {

            saving = false;

            $("expense-submit").disabled = false;

            document.querySelectorAll(
                ".expense-void-button"
            ).forEach(button => {
                button.disabled = false;
            });
        }
    }

    // PAGINATION

    $("expense-prev").addEventListener("click", () => {

        offset = Math.max(
            0,
            offset - PAGE_SIZE
        );

        loadExpenses();
    });

    $("expense-next").addEventListener("click", () => {

        if (offset + PAGE_SIZE < total) {

            offset += PAGE_SIZE;

            loadExpenses();
        }
    });

    function refreshFinancials() {

        return Promise.all([
            loadFinancialSummary(),
            loadExpenses()
        ]);
    }

    $("expense-refresh").addEventListener(
        "click",
        refreshFinancials
    );

    document.querySelector(
        '[data-section="finance"]'
    ).addEventListener(
        "click",
        refreshFinancials
    );

    $("refresh-button").addEventListener(
        "click",
        () => {

            if (!section.hidden) {

                refreshFinancials();
            }
        }
    );

    // AUTOMATIC REFRESH EVERY 30 SECONDS

    setInterval(() => {

        if (
            !section.hidden
            && !document.hidden
            && !saving
        ) {

            loadFinancialSummary();
        }

    }, 30000);

    $("expense-date").value = localDate();

    $("expense-date").max = localDate();

})();