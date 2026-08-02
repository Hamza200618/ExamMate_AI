/**
 * ExamMate AI — Analytics Page Charts
 * Uses Chart.js for visualizations.
 */
(function () {
    "use strict";

    /* ── Shared chart defaults ──────────────────────────────────── */
    const textColor = "#94a3b8";
    const gridColor = "rgba(148,163,184,0.12)";
    const fontFamily = "'Inter', system-ui, -apple-system, sans-serif";

    Chart.defaults.font.family = fontFamily;
    Chart.defaults.font.color = textColor;

    const baseOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
        },
        scales: {
            x: {
                grid: { color: gridColor },
                ticks: { color: textColor, font: { size: 11 } },
            },
            y: {
                grid: { color: gridColor },
                ticks: { color: textColor, font: { size: 11 } },
                beginAtZero: true,
            },
        },
    };

    /* ── Readiness Gauge (doughnut with needle) ─────────────────── */
    const gaugeCtx = document.getElementById("readinessGauge");
    if (gaugeCtx) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(gaugeCtx);
        if (existing) existing.destroy();

        const score = parseFloat(gaugeCtx.closest(".readiness-gauge-wrap").querySelector(".readiness-score-value").textContent) || 0;
        const remainder = 100 - score;

        // Color based on score
        let gaugeColor = "#fb7185"; // red for low
        if (score >= 80) gaugeColor = "#22c55e";
        else if (score >= 60) gaugeColor = "#22d3ee";
        else if (score >= 35) gaugeColor = "#fbbf24";

        new Chart(gaugeCtx, {
            type: "doughnut",
            data: {
                datasets: [{
                    data: [score, remainder],
                    backgroundColor: [gaugeColor, "rgba(255,255,255,0.06)"],
                    borderWidth: 0,
                    circumference: 270,
                    rotation: 225,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "75%",
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false },
                },
            },
        });
    }

    /* ── Score Trend (line) ─────────────────────────────────────── */
    const trendCtx = document.getElementById("scoreTrendChart");
    if (trendCtx && window.scoreTrendLabels) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(trendCtx);
        if (existing) existing.destroy();

        new Chart(trendCtx, {
            type: "line",
            data: {
                labels: JSON.parse(window.scoreTrendLabels),
                datasets: [{
                    label: "Score %",
                    data: JSON.parse(window.scoreTrendData),
                    borderColor: "#22d3ee",
                    backgroundColor: "rgba(34,211,238,0.12)",
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: "#22d3ee",
                    pointBorderWidth: 0,
                    pointRadius: 4,
                }],
            },
            options: { ...baseOptions, scales: { ...baseOptions.scales, y: { ...baseOptions.scales.y, min: 0, max: 100 } } },
        });
    }

    /* ── Weekly Activity (bar) ──────────────────────────────────── */
    const weeklyCtx = document.getElementById("weeklyActivityChart");
    if (weeklyCtx && window.weeklyLabels) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(weeklyCtx);
        if (existing) existing.destroy();

        new Chart(weeklyCtx, {
            type: "bar",
            data: {
                labels: JSON.parse(window.weeklyLabels),
                datasets: [{
                    label: "Quizzes",
                    data: JSON.parse(window.weeklyActivity),
                    backgroundColor: "rgba(167,139,250,0.6)",
                    borderColor: "#a78bfa",
                    borderWidth: 1,
                    borderRadius: 6,
                }],
            },
            options: baseOptions,
        });
    }

    /* ── Cumulative Progress (line, dual dataset) ───────────────── */
    const cumCtx = document.getElementById("cumulativeChart");
    if (cumCtx && window.cumulativeLabels) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(cumCtx);
        if (existing) existing.destroy();

        new Chart(cumCtx, {
            type: "line",
            data: {
                labels: JSON.parse(window.cumulativeLabels),
                datasets: [
                    {
                        label: "Correct",
                        data: JSON.parse(window.cumulativeCorrect),
                        borderColor: "#22c55e",
                        backgroundColor: "rgba(34,197,94,0.08)",
                        fill: true,
                        tension: 0.3,
                        pointRadius: 3,
                    },
                    {
                        label: "Total Questions",
                        data: JSON.parse(window.cumulativeTotal),
                        borderColor: "#a78bfa",
                        backgroundColor: "transparent",
                        borderDash: [5, 5],
                        tension: 0.3,
                        pointRadius: 3,
                    },
                ],
            },
            options: {
                ...baseOptions,
                plugins: {
                    legend: {
                        display: true,
                        labels: { color: textColor, font: { family: fontFamily, size: 11 } },
                    },
                },
            },
        });
    }

    /* ── Topic Radar (radar) ───────────────────────────────────── */
    const radarCtx = document.getElementById("radarChart");
    if (radarCtx && window.radarLabels && window.radarScores) {
        const rLabels = JSON.parse(window.radarLabels);
        const rScores = JSON.parse(window.radarScores);
        if (rLabels.length > 0) {
            // Destroy existing chart using Chart.getChart()
            const existing = Chart.getChart(radarCtx);
            if (existing) existing.destroy();

            new Chart(radarCtx, {
                type: "radar",
                data: {
                    labels: rLabels,
                    datasets: [{
                        label: "Score %",
                        data: rScores,
                        backgroundColor: "rgba(34,211,238,0.15)",
                        borderColor: "#22d3ee",
                        borderWidth: 2,
                        pointBackgroundColor: "#22d3ee",
                        pointBorderColor: "#fff",
                        pointBorderWidth: 1,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                    }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        r: {
                            min: 0,
                            max: 100,
                            ticks: {
                                stepSize: 25,
                                color: textColor,
                                backdropColor: "transparent",
                                font: { family: fontFamily, size: 10 },
                            },
                            grid: { color: gridColor },
                            angleLines: { color: gridColor },
                            pointLabels: {
                                color: textColor,
                                font: { family: fontFamily, size: 11 },
                            },
                        },
                    },
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: function (ctx) {
                                    return ctx.parsed.r + "%";
                                },
                            },
                        },
                    },
                },
            });
        }
    }

    /* ── Score Distribution (doughnut) ──────────────────────────── */
    const distCtx = document.getElementById("distributionChart");
    if (distCtx && window.scoreBrackets) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(distCtx);
        if (existing) existing.destroy();

        const brackets = JSON.parse(window.scoreBrackets);
        new Chart(distCtx, {
            type: "doughnut",
            data: {
                labels: Object.keys(brackets),
                datasets: [{
                    data: Object.values(brackets),
                    backgroundColor: ["#fb7185", "#fbbf24", "#22d3ee", "#22c55e"],
                    borderWidth: 0,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { color: textColor, font: { family: fontFamily, size: 10 }, padding: 8 },
                    },
                },
            },
        });
    }
})();