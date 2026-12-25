/**
 * Internship Opportunity Matcher — Global Interactive Helpers
 */
document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile sidebar drawer toggle
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const openBtn = document.getElementById("mobileMenuBtn");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("open");
        if (backdrop) backdrop.classList.remove("show");
    }

    if (openBtn && sidebar && backdrop) {
        openBtn.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            backdrop.classList.toggle("show");
        });
        backdrop.addEventListener("click", closeSidebar);
    }

    // 2. Password visibility toggles
    document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-toggle-password");
            const input = document.getElementById(targetId);
            if (!input) return;
            const isHidden = input.type === "password";
            input.type = isHidden ? "text" : "password";
            const icon = btn.querySelector("i");
            if (icon) {
                icon.classList.toggle("fa-eye", !isHidden);
                icon.classList.toggle("fa-eye-slash", isHidden);
            }
        });
    });

    // 3. Mark notifications as read
    const markReadBtn = document.getElementById("markAllReadBtn");
    if (markReadBtn) {
        markReadBtn.addEventListener("click", async (e) => {
            e.preventDefault();
            e.stopPropagation();
            try {
                const res = await fetch("/api/notifications/mark-read", {
                    method: "POST",
                    headers: { "X-Requested-With": "XMLHttpRequest" },
                });
                if (res.ok) {
                    document.querySelectorAll(".notif-item.unread").forEach((el) => el.classList.remove("unread"));
                    const badge = document.getElementById("notifBadge");
                    if (badge) badge.remove();
                    markReadBtn.textContent = "All caught up!";
                    markReadBtn.classList.add("disabled");
                }
            } catch (err) {
                console.error("Failed to mark notifications read:", err);
            }
        });
    }

    // 4. Auto-dismiss flash alerts after 5.5s
    document.querySelectorAll(".alert-dismissible[data-auto-dismiss]").forEach((alertEl) => {
        setTimeout(() => {
            if (window.bootstrap && window.bootstrap.Alert) {
                const instance = bootstrap.Alert.getOrCreateInstance(alertEl);
                instance.close();
            } else {
                alertEl.remove();
            }
        }, 5500);
    });

    // 5. Bootstrap form validation helper
    document.querySelectorAll("form.needs-validation").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add("was-validated");
        });
    });

    // 6. Confirm dialog for destructive actions
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
        form.addEventListener("submit", (e) => {
            const msg = form.getAttribute("data-confirm") || "Are you sure?";
            if (!window.confirm(msg)) {
                e.preventDefault();
            }
        });
    });
});
