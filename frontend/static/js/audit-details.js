(() => {
    const dialog = document.getElementById('audit-details');
    if (!dialog || typeof dialog.showModal !== 'function') return;
    const content = dialog.querySelector('[data-audit-content]');
    let trigger;

    document.addEventListener('click', (event) => {
        if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        const link = event.target.closest('[data-audit-detail]');
        if (!link) return;
        const entry = document.getElementById(`audit-entry-${link.dataset.auditDetail}`);
        if (!entry) return;
        event.preventDefault();
        trigger = link;
        content.replaceChildren(entry.content.cloneNode(true));
        dialog.showModal();
    });
    dialog.addEventListener('close', () => trigger?.focus());

    const exportTrigger = document.getElementById('audit-export-trigger');
    const exportDialog = document.getElementById('audit-export');
    if (!exportTrigger || !exportDialog) return;
    exportTrigger.addEventListener('click', (event) => {
        if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        event.preventDefault();
        exportDialog.showModal();
    });
    exportDialog.addEventListener('close', () => exportTrigger.focus());
})();
