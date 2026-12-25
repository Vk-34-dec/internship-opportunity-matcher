/**
 * Chart.js Dark Navy / Purple / Electric Blue Theme Builders
 */
window.MatcherCharts = (function () {
    const gridColor = "rgba(148, 163, 184, 0.14)";
    const textColor = "#cbd5e1";

    const palette = [
        "#7c3aed",
        "#3b82f6",
        "#10b981",
        "#f59e0b",
        "#f43f5e",
        "#38bdf8",
        "#a855f7",
        "#14b8a6",
    ];

    function baseFont() {
        return { family: "'Plus Jakarta Sans', 'Inter', sans-serif", size: 12 };
    }

    function createBarChart(canvasId, labels, values, label = "Count", horizontal = false) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || typeof Chart === "undefined") return null;

        return new Chart(ctx, {
            type: "bar",
            data: {
                labels,
                datasets: [{
                    label,
                    data: values,
                    backgroundColor: labels.map((_, idx) => palette[idx % palette.length]),
                    borderRadius: 8,
                    borderSkipped: false,
                    maxBarThickness: 38,
                }],
            },
            options: {
                indexAxis: horizontal ? "y" : "x",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: "rgba(9, 13, 38, 0.95)",
                        borderColor: "rgba(139, 92, 246, 0.5)",
                        borderWidth: 1,
                        padding: 10,
                        titleFont: baseFont(),
                        bodyFont: baseFont(),
                    },
                },
                scales: {
                    x: {
                        grid: { color: horizontal ? gridColor : "transparent" },
                        ticks: { color: textColor, font: baseFont() },
                        beginAtZero: true,
                    },
                    y: {
                        grid: { color: horizontal ? "transparent" : gridColor },
                        ticks: { color: textColor, font: baseFont(), precision: 0 },
                        beginAtZero: true,
                    },
                },
            },
        });
    }

    function createLineChart(canvasId, labels, values, label = "Registrations") {
        const ctx = document.getElementById(canvasId);
        if (!ctx || typeof Chart === "undefined") return null;

        const g = ctx.getContext("2d").createLinearGradient(0, 0, 0, 260);
        g.addColorStop(0, "rgba(124, 58, 237, 0.45)");
        g.addColorStop(1, "rgba(59, 130, 246, 0.02)");

        return new Chart(ctx, {
            type: "line",
            data: {
                labels,
                datasets: [{
                    label,
                    data: values,
                    fill: true,
                    backgroundColor: g,
                    borderColor: "#8b5cf6",
                    borderWidth: 3,
                    pointBackgroundColor: "#38bdf8",
                    pointBorderColor: "#0b1132",
                    pointBorderWidth: 2,
                    pointRadius: 5,
                    tension: 0.38,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: "rgba(9, 13, 38, 0.95)",
                        borderColor: "rgba(56, 189, 248, 0.45)",
                        borderWidth: 1,
                        padding: 10,
                    },
                },
                scales: {
                    x: { grid: { color: "transparent" }, ticks: { color: textColor, font: baseFont() } },
                    y: { grid: { color: gridColor }, ticks: { color: textColor, font: baseFont(), precision: 0 }, beginAtZero: true },
                },
            },
        });
    }

    function createDoughnutChart(canvasId, labels, values) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || typeof Chart === "undefined") return null;

        return new Chart(ctx, {
            type: "doughnut",
            data: {
                labels,
                datasets: [{
                    data: values,
                    backgroundColor: ["#3b82f6", "#8b5cf6", "#f59e0b", "#f43f5e", "#10b981", "#38bdf8"],
                    borderColor: "#0d1338",
                    borderWidth: 3,
                    hoverOffset: 8,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { color: textColor, font: baseFont(), padding: 14, usePointStyle: true },
                    },
                    tooltip: {
                        backgroundColor: "rgba(9, 13, 38, 0.95)",
                        borderColor: "rgba(139, 92, 246, 0.5)",
                        borderWidth: 1,
                        padding: 10,
                    },
                },
            },
        });
    }

    return { createBarChart, createLineChart, createDoughnutChart };
})();
