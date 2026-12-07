(() => {
    const form = document.querySelector('[data-resource-editor]');
    if (!form) return;

    const kind = form.elements.namedItem('kind');
    const sections = form.querySelectorAll('[data-resource-content]');

    function updateContentFields() {
        for (const section of sections) {
            const active = section.dataset.resourceContent === kind.value;
            section.hidden = !active;
            for (const input of section.querySelectorAll('input, textarea')) {
                input.disabled = !active;
            }
        }
    }

    kind.addEventListener('change', updateContentFields);
    window.addEventListener('pageshow', updateContentFields);
    updateContentFields();
})();
