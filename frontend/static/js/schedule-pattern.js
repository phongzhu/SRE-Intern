(() => {
    const section = document.querySelector('[data-schedule-pattern]');
    if (!section) return;
    const total = section.querySelector('[name="days-TOTAL_FORMS"]');
    const rows = section.querySelector('[data-pattern-rows]');
    const template = section.querySelector('[data-pattern-template]');
    const add = section.querySelector('[data-add-pattern]');
    add.addEventListener('click', () => {
        const index = Number(total.value);
        if (index >= 84) return;
        const row = template.content.cloneNode(true);
        for (const element of row.querySelectorAll('[id], [name], [for]')) {
            for (const attribute of ['id', 'name', 'for']) {
                if (element.hasAttribute(attribute)) {
                    element.setAttribute(attribute, element.getAttribute(attribute).replace('__prefix__', index));
                }
            }
        }
        const week = row.querySelector('input[type=number]');
        week.value = 1;
        rows.append(row);
        total.value = index + 1;
        add.disabled = Number(total.value) >= 84;
        week.focus();
    });
})();
