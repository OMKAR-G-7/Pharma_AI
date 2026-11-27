document.addEventListener("DOMContentLoaded", () => {

    const forms = document.querySelectorAll(".prescription-upload-form");

    const MAX_FILE_SIZE = 5 * 1024 * 1024;

    const ALLOWED_TYPES = [
        "application/pdf",
        "image/jpeg",
        "image/png"
    ];

    forms.forEach((form) => {

        const fileInput = form.querySelector(".rx-file-input");
        const dropzone = form.querySelector(".rx-dropzone");

        const selectedFile = form.querySelector(".rx-selected-file");
        const fileName = form.querySelector(".rx-file-name");
        const fileSize = form.querySelector(".rx-file-size");

        const progress = form.querySelector(".rx-progress");
        const progressBar = form.querySelector(".rx-progress-bar");

        const button = form.querySelector(".rx-upload-button");
        const buttonText = button.querySelector("span");

        const message = form.querySelector(".prescription-upload-message");

        let uploading = false;

        function showMessage(text, type = "info") {
            message.textContent = text;
            message.dataset.type = type;
        }

        function formatSize(bytes) {
            return (bytes / (1024 * 1024)).toFixed(2) + " MB";
        }

        function validateFile(file) {

            if (!file) {
                return "Please select a prescription file.";
            }

            if (!ALLOWED_TYPES.includes(file.type)) {
                return "Only PDF, JPG, and PNG files are allowed.";
            }

            if (file.size > MAX_FILE_SIZE) {
                return "File size must not exceed 5 MB.";
            }

            if (file.size === 0) {
                return "The selected file is empty.";
            }

            return null;
        }

        function updateFilePreview(file) {

            if (!file) {
                selectedFile.hidden = true;
                return;
            }

            const error = validateFile(file);

            if (error) {
                selectedFile.hidden = true;
                showMessage(error, "error");
                fileInput.value = "";
                return;
            }

            fileName.textContent = file.name;
            fileSize.textContent = formatSize(file.size);

            selectedFile.hidden = false;

            showMessage("File ready to upload.", "success");
        }

        fileInput.addEventListener("change", () => {
            updateFilePreview(fileInput.files[0]);
        });

        // DRAG AND DROP

        ["dragenter", "dragover"].forEach((eventName) => {

            dropzone.addEventListener(eventName, (event) => {
                event.preventDefault();
                event.stopPropagation();

                if (!uploading) {
                    dropzone.classList.add("drag-active");
                }
            });

        });

        ["dragleave", "drop"].forEach((eventName) => {

            dropzone.addEventListener(eventName, (event) => {
                event.preventDefault();
                event.stopPropagation();

                dropzone.classList.remove("drag-active");
            });

        });

        dropzone.addEventListener("drop", (event) => {

            if (uploading) return;

            const files = event.dataTransfer.files;

            if (!files.length) return;

            const file = files[0];

            const transfer = new DataTransfer();
            transfer.items.add(file);

            fileInput.files = transfer.files;

            updateFilePreview(file);
        });

        // UPLOAD PRESCRIPTION

        form.addEventListener("submit", async (event) => {

            event.preventDefault();

            if (uploading) return;

            const file = fileInput.files[0];

            const error = validateFile(file);

            if (error) {
                showMessage(error, "error");
                return;
            }

            uploading = true;

            button.disabled = true;
            buttonText.textContent = "Uploading...";

            progress.hidden = false;
            progressBar.style.width = "0%";

            showMessage("Uploading prescription...", "info");

            const formData = new FormData(form);

            const xhr = new XMLHttpRequest();

            xhr.open("POST", "/prescriptions/upload");

            xhr.withCredentials = true;

            xhr.upload.addEventListener("progress", (event) => {

                if (event.lengthComputable) {

                    const percent = Math.round(
                        (event.loaded / event.total) * 100
                    );

                    progressBar.style.width = percent + "%";
                }

            });

            xhr.onload = () => {

                let result = {};

                try {
                    result = JSON.parse(xhr.responseText);
                } catch {
                    result = {};
                }

                if (xhr.status >= 200 && xhr.status < 300) {

                    progressBar.style.width = "100%";

                    showMessage(
                        "Prescription submitted successfully. Awaiting pharmacist review.",
                        "success"
                    );

                    buttonText.textContent = "Submitted";

                    setTimeout(() => {
                        window.location.href =
                            "/checkout/payment?cart_id=" +
                            encodeURIComponent(
                                form.querySelector(
                                    'input[name="cart_id"]'
                                ).value
                            );
                    }, 1500);

                } else {

                    uploading = false;

                    button.disabled = false;
                    buttonText.textContent = "Submit Prescription";

                    progress.hidden = true;

                    const errorMessage =
                        typeof result.detail === "string"
                            ? result.detail
                            : "Prescription upload failed.";

                    showMessage(errorMessage, "error");
                }
            };

            xhr.onerror = () => {

                uploading = false;

                button.disabled = false;
                buttonText.textContent = "Submit Prescription";

                progress.hidden = true;

                showMessage(
                    "Network error. Please try again.",
                    "error"
                );
            };

            xhr.send(formData);

        });

    });

});