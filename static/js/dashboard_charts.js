
"use strict";

const volumeCanvas = document.getElementById(
    "weeklyVolumeChart"
);

const strengthCanvas = document.getElementById(
    "strengthChart"
);

const errorMessage = document.getElementById(
    "charts-load-error"
);

if (typeof Chart === "undefined") {
    if (errorMessage) {
        errorMessage.hidden = false;
    }
} else {
    const orange = "#f97316";
    const white = "#f5f5f5";
    const muted = "#a3a3a3";
    const grid = "rgba(255, 255, 255, 0.08)";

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
                    color: grid,
                },
            },
        },
    };

    if (volumeCanvas) {
        const volumeData = JSON.parse(
            document.getElementById(
                "weekly-volume-data"
            ).textContent
        );

        new Chart(volumeCanvas, {
            type: "bar",

            data: {
                labels: volumeData.labels,

                datasets: [{
                    label: "Training Volume (kg)",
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
                "strength-data"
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
                    pointRadius: 4,
                    borderWidth: 3,
                    tension: 0.25,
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
