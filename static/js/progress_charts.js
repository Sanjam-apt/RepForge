
"use strict";

const volumeCanvas = document.getElementById(
    "progressVolumeChart"
);

const strengthCanvas = document.getElementById(
    "progressStrengthChart"
);

const errorMessage = document.getElementById(
    "progress-charts-error"
);

if (typeof Chart === "undefined") {

    if (errorMessage) {
        errorMessage.hidden = false;
    }

} else {

    const orange = "#f97316";
    const white = "#f5f5f5";
    const muted = "#a3a3a3";
    const gridColor = "rgba(255, 255, 255, 0.08)";

    const commonOptions = {
        responsive: true,
        maintainAspectRatio: false,

        plugins: {
            legend: {
                display: false,
            },

            tooltip: {
                backgroundColor: "#26282c",
                titleColor: white,
                bodyColor: white,
                padding: 12,
            },
        },

        scales: {
            x: {
                ticks: {
                    color: muted,
                    maxRotation: 45,
                },

                grid: {
                    display: false,
                },
            },

            y: {
                beginAtZero: true,

                ticks: {
                    color: muted,
                },

                grid: {
                    color: gridColor,
                },
            },
        },
    };

    if (volumeCanvas) {

        const volumeData = JSON.parse(
            document.getElementById(
                "progress-volume-data"
            ).textContent
        );

        new Chart(volumeCanvas, {
            type: "bar",

            data: {
                labels: volumeData.labels,

                datasets: [{
                    label: "Working Volume (kg)",
                    data: volumeData.values,
                    backgroundColor: orange,
                    borderRadius: 6,
                    maxBarThickness: 45,
                }],
            },

            options: commonOptions,
        });
    }

    if (strengthCanvas) {

        const strengthData = JSON.parse(
            document.getElementById(
                "progress-strength-data"
            ).textContent
        );

        new Chart(strengthCanvas, {
            type: "line",

            data: {
                labels: strengthData.labels,

                datasets: [{
                    label: "Estimated 1RM (kg)",
                    data: strengthData.values,
                    borderColor: orange,
                    backgroundColor: "rgba(249, 115, 22, 0.12)",
                    pointBackgroundColor: orange,
                    borderWidth: 3,
                    pointRadius: 4,
                    tension: 0.25,
                    spanGaps: false,
                    fill: true,
                }],
            },

            options: {
                ...commonOptions,

                scales: {
                    ...commonOptions.scales,

                    y: {
                        ...commonOptions.scales.y,
                        beginAtZero: false,
                    },
                },
            },
        });
    }
}
