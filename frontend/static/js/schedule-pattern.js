(() => {
    const form = document.querySelector('.rotation-editor');
    if (!form) return;
    const {repetition, weeks, starts_on: start, ends_on: end} = form.elements;
    const body = form.querySelector('[data-pattern-rows]');
    const tabs = form.querySelector('[data-week-tabs]');
    const copy = form.querySelector('[data-copy-week]');
    const rows = Array.from(body.rows);
    const field = (row, key) => row.querySelector('[name$="-' + key + '"]');
    const shifts = ['availability', 'starts_at', 'ends_at', 'split_at'];
    let active = Math.max(0, Math.floor(rows.findIndex(row => row.querySelector('.errorlist')) / 7));
    let savedEnd = repetition.value === 'once' ? '' : end.value;

    function displayShift(row) {
        const shift = field(row, 'availability').value;
        const off = !shift || shift === 'off';
        for (const key of ['starts_at', 'split_at', 'ends_at']) {
            const input = field(row, key);
            input.hidden = input.disabled = key === 'split_at' ? shift !== 'full' : off;
            input.nextElementSibling.hidden = !input.hidden;
        }
    }

    function selectWeek(index) {
        active = index;
        Array.from(tabs.children).forEach((button, i) => button.setAttribute('aria-pressed', i === index));
        Array.from(body.rows).forEach((row, i) => row.hidden = Math.floor(i / 7) !== index);
        copy.hidden = tabs.children.length === 1;
        copy.disabled = index === 0;
        body.closest('.schedule-pattern-scroll').scrollTop = 0;
        copy.textContent = 'Copy previous week';
    }

    function newRow(index) {
        const day = index % 7;
        const row = rows[day].cloneNode(true);
        row.querySelectorAll('.errorlist').forEach(error => error.remove());
        for (const node of row.querySelectorAll('[name], [id], [for], [aria-describedby]')) {
            for (const attr of ['name', 'id', 'for', 'aria-describedby']) {
                if (node.hasAttribute(attr)) node.setAttribute(attr, node.getAttribute(attr).replace(/days-\d+-/, 'days-' + index + '-'));
            }
            node.removeAttribute('aria-invalid');
        }
        field(row, 'week').value = Math.floor(index / 7) + 1;
        field(row, 'availability').value = day < 5 ? 'morning' : 'off';
        field(row, 'starts_at').value = day < 5 ? '06:00' : '';
        field(row, 'ends_at').value = day < 5 ? '14:00' : '';
        field(row, 'split_at').value = '';
        return row;
    }

    function updateCycle() {
        const custom = repetition.value === 'custom';
        weeks.closest('.report-field').hidden = weeks.disabled = !custom;
        weeks.required = custom;
        const count = custom ? weeks.valueAsNumber : Number(repetition.value) || 1;
        if (!Number.isInteger(count) || count < 1 || count > 12 || rows.length < 7) return;
        while (rows.length < count * 7) rows.push(newRow(rows.length));
        body.replaceChildren(...rows.slice(0, count * 7));
        form.elements['days-TOTAL_FORMS'].value = body.rows.length;
        form.elements['days-INITIAL_FORMS'].value = body.rows.length;
        tabs.replaceChildren();
        for (let i = 0; i < count; i++) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = 'Week ' + (i + 1);
            button.addEventListener('click', () => selectWeek(i));
            tabs.append(button);
        }
        Array.from(body.rows).forEach(displayShift);
        selectWeek(Math.min(count - 1, active));
    }

    function updateEnd() {
        if (repetition.value === 'once') {
            if (!end.readOnly) savedEnd = end.value;
            end.readOnly = true;
            end.value = '';
            if (start.value) end.valueAsNumber = start.valueAsNumber + 6 * 86400000;
        } else if (end.readOnly) {
            end.readOnly = false;
            end.value = savedEnd;
        }
        end.dispatchEvent(new Event('input'));
    }

    copy.addEventListener('click', () => {
        for (let i = active * 7; i < (active + 1) * 7; i++) {
            for (const key of shifts) field(rows[i], key).value = field(rows[i - 7], key).value;
            displayShift(rows[i]);
        }
        copy.textContent = 'Week ' + active + ' copied';
    });
    body.addEventListener('change', event => {
        displayShift(event.target.closest('tr'));
        copy.textContent = 'Copy previous week';
    });
    repetition.addEventListener('change', () => {
        if (repetition.value === 'custom' && Number(weeks.value) <= 3) weeks.value = 4;
        updateCycle();
        updateEnd();
    });
    weeks.addEventListener('input', updateCycle);
    start.addEventListener('input', updateEnd);
    updateCycle();
    updateEnd();
})();

(() => {
    const picker = document.querySelector('[data-excluded-dates]');
    if (!picker) return;
    const list = picker.querySelector('.excluded-date-list');
    const {starts_on: start, ends_on: end} = picker.closest('form').elements;

    function updateDates() {
        Array.from(list.children).forEach((row, index) => {
            const input = row.querySelector('input');
            const remove = row.querySelector('button');
            input.min = start.value;
            input.max = end.value;
            input.setAttribute('aria-label', 'Excluded date ' + (index + 1));
            remove.setAttribute('aria-label', 'Remove date ' + (index + 1));
            remove.hidden = list.children.length === 1 && !input.value;
        });
    }

    picker.querySelector('[data-add-date]').addEventListener('click', () => {
        const row = list.firstElementChild.cloneNode(true);
        const input = row.querySelector('input');
        input.removeAttribute('id');
        input.value = '';
        list.append(row);
        updateDates();
        input.focus();
    });
    list.addEventListener('click', event => {
        const remove = event.target.closest('[data-remove-date]');
        if (!remove) return;
        const row = remove.parentElement;
        const target = row.nextElementSibling || row.previousElementSibling || row;
        if (row === target) row.querySelector('input').value = '';
        else row.remove();
        list.firstElementChild.querySelector('input').id = 'id_exclusions';
        updateDates();
        target.querySelector('input').focus();
    });
    for (const element of [start, end, list]) element.addEventListener('input', updateDates);
    updateDates();
})();

(() => {
    const form = document.querySelector('.rotation-editor');
    if (!form) return;
    const preview = form.querySelector('.rotation-preview');
    const save = form.querySelector('button[value="save"]');
    if (preview && save) {
        preview.focus({preventScroll: true});
        preview.scrollIntoView({block: 'start'});
        function invalidatePreview() {
            preview.hidden = true;
            save.hidden = save.disabled = true;
            form.querySelector('button[value="preview"]').classList.remove('button-quiet');
        }
        form.addEventListener('input', invalidatePreview);
        form.addEventListener('change', invalidatePreview);
        form.addEventListener('click', event => {
            if (event.target.closest('[data-copy-week], [data-remove-date]')) invalidatePreview();
        });
    }
    let saving = false;
    form.addEventListener('submit', event => {
        if (saving) {
            event.preventDefault();
        } else if (event.submitter === save && save) {
            saving = true;
            save.textContent = 'Saving…';
            save.setAttribute('aria-busy', 'true');
        }
    });
    window.addEventListener('pageshow', () => {
        if (saving) {
            saving = false;
            save.textContent = 'Save rotation';
            save.removeAttribute('aria-busy');
        }
    });
})();
