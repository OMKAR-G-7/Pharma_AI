(() => {

    const el = id => document.getElementById(id);

    const base = "/admin/api/agent-activity";

    const limit = 25;

    let offset = 0;
    let total = 0;
    let requestVersion = 0;

    const summaryFields = {

        "aa-total": "total_executions",

        "aa-success": "successful",

        "aa-failed": "failed",

        "aa-review": "review_required",

        "aa-skipped": "skipped",

        "aa-agents": "active_agents"

    };


    function formatLabel(value) {

        return String(value ?? "Unknown")
            .replaceAll("_", " ");

    }


    function formatAgent(value) {

        return String(value)
            .replace(/([a-z])([A-Z])/g, "$1 $2");

    }


    function renderStatistics(data) {

        const summary = data.summary;

        Object.entries(summaryFields)
            .forEach(([id, key]) => {

                setText(id, summary[key]);

            });

        setText(
            "aa-duration",
            `${summary.average_duration_ms} ms`
        );

        const tbody = el("aa-performance-table");

        tbody.replaceChildren();

        const filter = el("aa-agent-filter");

        const selected = filter.value;

        filter.replaceChildren(
            new Option("All Agents", "ALL")
        );

        data.agents.forEach(agent => {

            filter.add(
                new Option(
                    formatAgent(agent.agent_name),
                    agent.agent_name
                )
            );

            const row = document.createElement("tr");

            addCell(row, formatAgent(agent.agent_name));

            addCell(row, agent.executions);

            addCell(row, agent.successful);

            addCell(row, agent.failed);

            addCell(
                row,
                `${agent.average_duration_ms} ms`
            );

            addCell(row, agent.last_execution);

            tbody.appendChild(row);

        });

        filter.value = selected;

        if (!filter.value) {

            filter.value = "ALL";

        }

        if (!data.agents.length) {

            emptyTable(
                tbody,
                6,
                "No agent executions recorded yet."
            );

        }

    }


    function renderMetadata(metadata) {

        const entries = Object.entries(metadata || {});

        if (!entries.length) return "—";

        return entries.map(([key, value]) => {

            return `${formatLabel(key)}: ${value}`;

        }).join(" | ");

    }


    function renderHistory(data) {

        total = data.total;

        const tbody = el("aa-history-table");

        tbody.replaceChildren();

        data.activities.forEach(item => {

            const row = document.createElement("tr");

            addCell(row, `#${item.activity_id}`);

            addCell(
                row,
                formatAgent(item.agent_name)
            );

            addCell(row, formatLabel(item.action));

            addStatus(row, item.status);

            addCell(row, formatLabel(item.decision));

            addCell(row, item.explanation);

            addCell(row, `${item.duration_ms} ms`);

            addCell(
                row,
                renderMetadata(item.metadata)
            );

            addCell(row, item.created_at);

            tbody.appendChild(row);

        });

        if (!data.activities.length) {

            emptyTable(
                tbody,
                9,
                "No matching agent activity."
            );

        }

        const start = total ? offset + 1 : 0;

        const end = Math.min(offset + limit, total);

        setText(
            "aa-page-info",
            `${start}–${end} of ${total} executions`
        );

        el("aa-prev").disabled = offset === 0;

        el("aa-next").disabled =
            offset + limit >= total;

    }


    async function loadActivity() {

        const version = ++requestVersion;

        el("aa-refresh").disabled = true;

        el("aa-prev").disabled = true;

        el("aa-next").disabled = true;

        setText("aa-message", "Loading agent activity...");

        const params = new URLSearchParams({

            agent_name: el("aa-agent-filter").value,

            status: el("aa-status-filter").value,

            limit: String(limit),

            offset: String(offset)

        });

        try {

            const [statistics, history] =
                await Promise.all([

                    apiRequest(`${base}/statistics`),

                    apiRequest(`${base}?${params}`)

                ]);

            if (version !== requestVersion) return;

            renderStatistics(statistics);

            renderHistory(history);

            setText("aa-message", "");

        } catch (error) {

            if (version !== requestVersion) return;

            Object.keys(summaryFields)
                .forEach(id => setText(id, "—"));

            setText("aa-duration", "—");

            setText("aa-page-info", "");

            el("aa-performance-table").replaceChildren();

            el("aa-history-table").replaceChildren();

            emptyTable(
                el("aa-history-table"),
                9,
                "Agent activity could not be loaded."
            );

            setText("aa-message", error.message);

        } finally {

            if (version === requestVersion) {

                el("aa-refresh").disabled = false;

            }

        }

    }


    document.querySelector(
        '[data-section="agent-activity"]'
    ).addEventListener("click", () => {

        offset = 0;

        loadActivity();

    });


    el("aa-refresh").addEventListener(
        "click",
        loadActivity
    );


    el("refresh-button").addEventListener(
        "click",
        () => {

            if (!el("agent-activity").hidden) {

                loadActivity();

            }

        }
    );


    [
        "aa-agent-filter",
        "aa-status-filter"
    ].forEach(id => {

        el(id).addEventListener("change", () => {

            offset = 0;

            loadActivity();

        });

    });


    el("aa-prev").addEventListener("click", () => {

        offset = Math.max(0, offset - limit);

        loadActivity();

    });


    el("aa-next").addEventListener("click", () => {

        if (offset + limit < total) {

            offset += limit;

            loadActivity();

        }

    });

})();