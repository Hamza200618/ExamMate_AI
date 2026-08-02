/**
 * ExamMate AI — Gemini AI page
 *
 * Controls the loading overlay + animated step indicators during generation.
 */
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("aiForm");
    const overlay = document.getElementById("loadingOverlay");
    const btn = document.getElementById("btnGenerate");
    const steps = document.querySelectorAll(".step");

    if (!form) return;

    form.addEventListener("submit", (e) => {
        // Show the loading overlay
        if (overlay) {
            overlay.classList.remove("d-none");
            animateSteps();
        }

        // Disable the button to prevent double-submit
        if (btn) {
            const text = btn.querySelector(".btn-text");
            const loading = btn.querySelector(".btn-loading");
            if (text) text.classList.add("d-none");
            if (loading) loading.classList.remove("d-none");
            btn.disabled = true;
        }

        // If form is valid, the browser will POST naturally.
        // In case of validation failure, re-hide the overlay.
        // Since we have no client-side validators here, the POST goes through.
    });

    function animateSteps() {
        if (!steps.length) return;

        // Re-set all steps
        steps.forEach((s) => {
            s.classList.remove("active", "complete");
        });

        let index = 0;
        const tick = () => {
            if (index > 0 && index - 1 < steps.length) {
                steps[index - 1].classList.remove("active");
                steps[index - 1].classList.add("complete");
            }
            if (index < steps.length) {
                steps[index].classList.add("active");
                index++;
                setTimeout(tick, 800 + Math.random() * 600);
            }
        };
        tick();
    }

    // Hide overlay on back/forward navigation (bfcache)
    window.addEventListener("pageshow", () => {
        if (overlay) overlay.classList.add("d-none");
    });
});