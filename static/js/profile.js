/**
 * Student Profile Interactions — Avatar Preview, Resume Preview, Skill Counter
 */
document.addEventListener("DOMContentLoaded", () => {
    // Live avatar preview
    const photoInput = document.getElementById("profilePhotoInput");
    const avatarPreview = document.getElementById("avatarPreviewImg");
    if (photoInput && avatarPreview) {
        photoInput.addEventListener("change", (e) => {
            const file = e.target.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                if (avatarPreview.tagName === "IMG") {
                    avatarPreview.src = ev.target.result;
                } else {
                    const img = document.createElement("img");
                    img.id = "avatarPreviewImg";
                    img.className = "profile-avatar-xl";
                    img.src = ev.target.result;
                    img.alt = "Profile Preview";
                    avatarPreview.replaceWith(img);
                }
            };
            reader.readAsDataURL(file);
        });
    }

    // Live resume filename indicator
    const resumeInput = document.getElementById("resumeFileInput");
    const resumeLabel = document.getElementById("selectedResumeName");
    if (resumeInput && resumeLabel) {
        resumeInput.addEventListener("change", (e) => {
            const file = e.target.files[0];
            if (!file) {
                resumeLabel.textContent = "PDF, DOC, or DOCX (max 5 MB)";
                return;
            }
            const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
            resumeLabel.textContent = `Selected: ${file.name} (${sizeMb} MB)`;
        });
    }

    // Live selected skill counter & search filter
    const skillSearch = document.getElementById("skillSearchInput");
    const skillCheckboxes = document.querySelectorAll("input[name='skills']");
    const skillCountBadge = document.getElementById("selectedSkillCount");

    function updateSkillCount() {
        if (!skillCountBadge) return;
        const checked = document.querySelectorAll("input[name='skills']:checked").length;
        skillCountBadge.textContent = `${checked} selected`;
    }
    skillCheckboxes.forEach((cb) => cb.addEventListener("change", updateSkillCount));
    updateSkillCount();

    if (skillSearch) {
        skillSearch.addEventListener("input", (e) => {
            const query = e.target.value.trim().toLowerCase();
            document.querySelectorAll(".skill-picker-chip").forEach((chip) => {
                const name = chip.textContent.trim().toLowerCase();
                chip.style.display = name.includes(query) ? "" : "none";
            });
        });
    }
});
