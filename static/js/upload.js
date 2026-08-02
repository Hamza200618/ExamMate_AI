/**
 * ExamMate AI — Upload page (drag-and-drop + file validation)
 */
document.addEventListener("DOMContentLoaded", () => {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("fileInput");
    const filePreview = document.getElementById("filePreview");
    const fileName = document.getElementById("fileName");
    const fileSize = document.getElementById("fileSize");
    const fileIcon = document.getElementById("fileIcon");
    const fileRemove = document.getElementById("fileRemove");
    const uploadForm = document.getElementById("uploadForm");
    const toggleBtn = document.getElementById("togglePreviewText");

    const ALLOWED_EXTS = ["pdf", "txt"];
    const MAX_SIZE_MB = parseInt(
        document.querySelector(".badge-glass")?.textContent?.match(/(\d+)\s*MB/)?.[1] ?? "16",
        10
    );

    /* ---------- drag-and-drop ---------- */
    if (dropZone && fileInput) {
        // Open file picker on dropzone click (ignore clicks on inner buttons)
        dropZone.addEventListener("click", (e) => {
            if (e.target.closest(".file-remove") || e.target.closest(".btn-glow")) return;
            fileInput.click();
        });

        fileInput.addEventListener("change", () => {
            if (fileInput.files.length > 0) {
                showFilePreview(fileInput.files[0]);
            }
        });

        // Drag events
        ["dragenter", "dragover"].forEach((evt) => {
            dropZone.addEventListener(evt, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.add("drag-over");
            });
        });

        ["dragleave", "drop"].forEach((evt) => {
            dropZone.addEventListener(evt, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.remove("drag-over");
            });
        });

        dropZone.addEventListener("drop", (e) => {
            const files = e.dataTransfer?.files;
            if (files && files.length > 0) {
                const file = files[0];
                const error = validateFile(file);
                if (error) {
                    showToast(error, "error");
                    return;
                }
                // Manually set the file input's FileList (readonly, so we use DataTransfer)
                const dt = new DataTransfer();
                dt.items.add(file);
                fileInput.files = dt.files;
                showFilePreview(file);
            }
        });
    }

    /* ---------- file validation ---------- */
    function validateFile(file) {
        if (!file) return "No file selected.";

        const ext = file.name.split(".").pop()?.toLowerCase();
        if (!ext || !ALLOWED_EXTS.includes(ext)) {
            return "Invalid file type. Only PDF and TXT files are allowed.";
        }

        const sizeMB = file.size / (1024 * 1024);
        if (sizeMB > MAX_SIZE_MB) {
            return `File too large. Maximum size is ${MAX_SIZE_MB} MB.`;
        }

        if (file.size === 0) {
            return "The uploaded file is empty.";
        }

        return null;
    }

    /* ---------- preview helpers ---------- */
    function showFilePreview(file) {
        const error = validateFile(file);
        if (error) {
            showToast(error, "error");
            resetFileInput();
            return;
        }

        const ext = file.name.split(".").pop()?.toLowerCase();
        const icon = ext === "pdf" ? "bi-file-earmark-pdf" : "bi-file-earmark-text";
        fileIcon.className = `bi ${icon}`;

        fileName.textContent = file.name;
        fileSize.textContent = formatSize(file.size);

        // Hide initial drop content, show preview
        document.querySelector(".dropzone-content").classList.add("d-none");
        filePreview.classList.remove("d-none");
    }

    function resetFileInput() {
        fileInput.value = "";
        document.querySelector(".dropzone-content").classList.remove("d-none");
        filePreview.classList.add("d-none");
    }

    if (fileRemove) {
        fileRemove.addEventListener("click", resetFileInput);
    }

    function formatSize(bytes) {
        if (bytes === 0) return "0 B";
        const units = ["B", "KB", "MB"];
        const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), 2);
        const val = bytes / Math.pow(1024, i);
        return `${val.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
    }

    /* ---------- form submit guard ---------- */
    if (uploadForm) {
        uploadForm.addEventListener("submit", (e) => {
            const hasFile = fileInput?.files?.length > 0;
            if (!hasFile) {
                e.preventDefault();
                showToast("Please select a file first.", "error");
            }
        });
    }

    /* ---------- toggle full text ---------- */
    if (toggleBtn) {
        toggleBtn.addEventListener("click", () => {
            const wrap = document.querySelector(".preview-text-wrap");
            const pre = wrap?.querySelector(".preview-text");
            if (!wrap || !pre) return;

            const expanded = wrap.style.maxHeight === "none";
            if (expanded) {
                wrap.style.maxHeight = "480px";
                toggleBtn.innerHTML = '<i class="bi bi-arrows-expand me-1"></i>Show full text';
            } else {
                wrap.style.maxHeight = "none";
                toggleBtn.innerHTML = '<i class="bi bi-arrows-collapse me-1"></i>Collapse';
            }
        });
    }

    /* ---------- toast notifications ---------- */
    function showToast(message, type) {
        const existing = document.querySelector(".upload-toast");
        if (existing) existing.remove();

        const toast = document.createElement("div");
        toast.className = `upload-toast ${type}`;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = "0";
            toast.style.transition = "opacity 0.3s ease";
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    }
});