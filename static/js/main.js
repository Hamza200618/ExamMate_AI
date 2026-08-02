/**
 * ExamMate AI — Global Frontend Enhancements
 * ===========================================
 * - Auto-dismiss flash messages
 * - Back-to-top button
 * - Smooth scroll
 * - Sidebar toggle
 * - Page exit animations
 * - Active nav highlighting
 */

document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    /* ---------- Flash Messages ---------- */
    const alerts = document.querySelectorAll(".flash-messages .alert");
    alerts.forEach((alert) => {
        setTimeout(() => {
            const instance = bootstrap.Alert.getOrCreateInstance(alert);
            if (instance) {
                instance.close();
            }
        }, 6000);
    });

    /* ---------- Back to Top ---------- */
    const backToTopBtn = document.getElementById("backToTop");
    if (backToTopBtn) {
        window.addEventListener("scroll", () => {
            if (window.scrollY > 300) {
                backToTopBtn.classList.remove("d-none");
                backToTopBtn.classList.add("d-inline-flex");
            } else {
                backToTopBtn.classList.add("d-none");
                backToTopBtn.classList.remove("d-inline-flex");
            }
        });

        backToTopBtn.addEventListener("click", () => {
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
    }

    /* ---------- Smooth Scroll for internal links ---------- */
    document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
        anchor.addEventListener("click", (e) => {
            const target = document.querySelector(anchor.getAttribute("href"));
            if (target) {
                e.preventDefault();
                target.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        });
    });

    /* ---------- Sidebar auto-toggle on mobile ---------- */
    const sidebar = document.querySelector(".sidebar");
    const sidebarToggles = document.querySelectorAll(
        '[data-bs-toggle="offcanvas"][data-bs-target="#sidebarOffcanvas"]'
    );
    if (sidebar && sidebarToggles.length) {
        sidebarToggles.forEach((btn) => {
            btn.addEventListener("click", () => {
                sidebar.classList.toggle("show");
            });
        });

        // Close sidebar on nav link click (mobile)
        sidebar.querySelectorAll(".sidebar-link").forEach((link) => {
            link.addEventListener("click", () => {
                if (window.innerWidth < 992) {
                    sidebar.classList.remove("show");
                }
            });
        });
    }

    /* ---------- Add .fade-in class on page load ---------- */
    document.querySelectorAll(".page-enter").forEach((el) => {
        el.style.opacity = "0";
        requestAnimationFrame(() => {
            el.style.transition = "opacity 0.4s ease, transform 0.4s ease";
            el.style.opacity = "1";
        });
    });

    /* ---------- Clipboard helper for code blocks ---------- */
    document.querySelectorAll(".copy-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const target = document.querySelector(btn.dataset.clipboardTarget);
            if (target) {
                navigator.clipboard.writeText(target.textContent).then(() => {
                    const orig = btn.innerHTML;
                    btn.innerHTML = '<i class="bi bi-check"></i> Copied!';
                    setTimeout(() => {
                        btn.innerHTML = orig;
                    }, 2000);
                });
            }
        });
    });

    /* ---------- Active nav highlight on scroll ---------- */
    const sections = document.querySelectorAll("section[id]");
    if (sections.length) {
        const observer = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        const id = entry.target.getAttribute("id");
                        document.querySelectorAll(`.nav-link[href="#${id}"]`).forEach((link) => {
                            link.classList.add("active");
                        });
                    }
                });
            },
            { threshold: 0.5 }
        );
        sections.forEach((section) => observer.observe(section));
    }

    /* ---------- Console branding ---------- */
    console.log(
        "%c📚 ExamMate AI %c v2.0.0 %c AI-Powered Learning Platform ",
        "background:#0a0e17; color:#22d3ee; font-size:14px; font-weight:bold; padding:4px 8px; border-radius:4px 0 0 4px;",
        "background:#22d3ee; color:#0a0e17; font-size:14px; font-weight:bold; padding:4px 8px;",
        "background:#a78bfa; color:#fff; font-size:14px; padding:4px 8px; border-radius:0 4px 4px 0;"
    );
});