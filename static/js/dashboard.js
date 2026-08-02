/**
 * ExamMate AI — Dashboard charts & interactions
 */
(function () {
    const data = window.dashboardChartData;
    if (!data || typeof Chart === "undefined") return;

    const gridColor = "rgba(148, 163, 184, 0.15)";
    const textColor = "#94a3b8";
    const fontFamily = "Inter, system-ui, sans-serif";

    const baseOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
        },
        scales: {
            x: {
                grid: { color: gridColor },
                ticks: { color: textColor, font: { family: fontFamily, size: 11 } },
            },
            y: {
                grid: { color: gridColor },
                ticks: { color: textColor, font: { family: fontFamily, size: 11 } },
            },
        },
    };

    const accuracyCtx = document.getElementById("accuracyChart");
    if (accuracyCtx) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(accuracyCtx);
        if (existing) existing.destroy();

        new Chart(accuracyCtx, {
            type: "line",
            data: {
                labels: data.labels,
                datasets: [
                    {
                        label: "Accuracy %",
                        data: data.accuracy,
                        borderColor: "#22d3ee",
                        backgroundColor: "rgba(34, 211, 238, 0.12)",
                        fill: true,
                        tension: 0.4,
                        pointBackgroundColor: "#22d3ee",
                        pointBorderWidth: 0,
                        pointRadius: 4,
                    },
                ],
            },
            options: {
                ...baseOptions,
                scales: {
                    ...baseOptions.scales,
                    y: { ...baseOptions.scales.y, min: 0, max: 100 },
                },
            },
        });
    }

    const activityCtx = document.getElementById("activityChart");
    if (activityCtx) {
        // Destroy existing chart using Chart.getChart()
        const existing = Chart.getChart(activityCtx);
        if (existing) existing.destroy();

        new Chart(activityCtx, {
            type: "bar",
            data: {
                labels: data.labels,
                datasets: [
                    {
                        label: "Sessions",
                        data: data.activity,
                        backgroundColor: "rgba(167, 139, 250, 0.6)",
                        borderColor: "#a78bfa",
                        borderWidth: 1,
                        borderRadius: 6,
                    },
                ],
            },
            options: baseOptions,
        });
    }

})();