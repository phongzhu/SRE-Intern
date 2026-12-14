(() => {
    const website = document.querySelector('[data-resource-website]');
    const dialog = document.querySelector('[data-website-dialog]');
    if (website && dialog) {
        const frame = dialog.querySelector('iframe');
        const directLink = dialog.querySelector('[data-website-direct]');

        website.addEventListener('click', () => {
            const field = document.querySelector('[data-resource-editor] input[name=link]');
            if (field && !field.reportValidity()) return;
            let url;
            try {
                url = new URL((field?.value || website.dataset.url || '').trim());
            } catch {
                field?.focus();
                return;
            }
            if (!['https:', 'http:'].includes(url.protocol)) return;
            directLink.href = url.href;
            dialog.showModal();
            frame.src = url.href;
        });
        dialog.addEventListener('close', () => {
            frame.removeAttribute('src');
            website.focus();
        });
    }

    const file = document.querySelector('[data-resource-editor] input[type=file]');
    if (file) {
        const status = document.querySelector('[data-selected-resource-file]');
        file.addEventListener('change', () => {
            status.textContent = file.files[0] ? `Selected: ${file.files[0].name}` : '';
        });
    }
})();
