(() => {
    const period = document.getElementById("id_period");
    const customDates = document.querySelectorAll("[data-custom-date]");
    if (period) {
        const updateDates = () => {
            const isCustom = period.value === "custom";
            customDates.forEach((field) => {
                field.hidden = !isCustom;
                const input = field.querySelector("input");
                input.disabled = !isCustom;
                input.required = isCustom;
            });
        };
        period.addEventListener("change", updateDates);
        updateDates();
    }

    const charts = document.querySelectorAll("[data-chart]");
    if (!window.Chart || !charts.length) return;

    const root = document.documentElement;
    const dashboard = document.querySelector(".dashboard");
    const number = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });
    const discreteTicks = { precision: 0 };
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    function renderChart(container) {
        const data = JSON.parse(document.getElementById(container.dataset.chart).textContent);
        const canvas = container.querySelector("canvas");
        const theme = getComputedStyle(dashboard);
        const dark = root.classList.contains("dark");
        const foreground = theme.getPropertyValue("--dashboard-muted").trim();
        const gridColor = theme.getPropertyValue("--dashboard-border").trim();
        const palette = [
            theme.getPropertyValue("--dashboard-focus").trim(),
            dark ? "#38bdf8" : "#0369a1",
            dark ? "#34d399" : "#047857",
            dark ? "#fbbf24" : "#b45309",
        ];
        const isPie = data.type === "doughnut";
        const isLine = data.type === "line";
        const horizontal = Boolean(data.horizontal);

        Chart.getChart(canvas)?.destroy();
        new Chart(canvas, {
            type: data.type,
            data: {
                labels: data.labels,
                datasets: data.datasets.map((dataset) => ({
                    label: dataset.label,
                    data: dataset.data,
                    backgroundColor: isPie ? dataset.colors.map((index) => palette[index])
                        : palette[dataset.color ?? 0],
                    borderColor: isPie ? theme.getPropertyValue("--dashboard-surface").trim()
                        : palette[dataset.color ?? 0],
                    borderWidth: isPie ? 2 : 1.5,
                    pointRadius: data.labels.length > 35 ? 0 : 2,
                    pointHoverRadius: 4,
                    borderRadius: data.type === "bar" ? 4 : 0,
                    tension: 0,
                })),
            },
            options: {
                locale: "ru-RU",
                color: foreground,
                responsive: true,
                maintainAspectRatio: false,
                animation: !reduceMotion.matches,
                indexAxis: horizontal ? "y" : "x",
                interaction: { mode: isLine ? "index" : "nearest", intersect: !isLine },
                scales: isPie ? {} : {
                    x: {
                        beginAtZero: horizontal,
                        grid: { color: gridColor, display: horizontal },
                        ticks: { color: foreground, ...(horizontal ? discreteTicks : { autoSkip: true, maxRotation: 0 }) },
                        title: { display: Boolean(data.x_title), text: data.x_title, color: foreground },
                    },
                    y: {
                        beginAtZero: !horizontal,
                        grid: { color: gridColor, display: !horizontal },
                        ticks: { color: foreground, ...(horizontal ? { autoSkip: false } : discreteTicks) },
                        title: { display: Boolean(data.y_title), text: data.y_title, color: foreground },
                    },
                },
                plugins: {
                    legend: { display: isPie || data.datasets.length > 1, position: "bottom" },
                    tooltip: {
                        callbacks: {
                            label(context) {
                                if (!isPie) return context.formattedValue + " · " + context.dataset.label;
                                const total = context.dataset.data.reduce((sum, count) => sum + count, 0);
                                return `${context.label} · ${number.format(context.raw)} (${number.format(100 * context.raw / total)}%)`;
                            },
                        },
                    },
                },
            },
        });
    }

    let currentTheme;
    function updateCharts() {
        const dark = root.classList.contains("dark");
        if (dark === currentTheme) return;
        currentTheme = dark;
        charts.forEach(renderChart);
    }
    updateCharts();
    new MutationObserver(updateCharts).observe(root, { attributes: true, attributeFilter: ["class"] });
})();
