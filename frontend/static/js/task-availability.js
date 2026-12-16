(() => {
    const form = document.querySelector('[data-task-availability]');
    if (!form) return;
    const results = form.querySelector('[data-task-availability-results]');
    const date = form.elements.namedItem('start_date');
    const interns = form.querySelector('.assignment-interns');
    let pending;

    async function refresh() {
        pending?.abort();
        const params = new URLSearchParams({work_date: date.value});
        const selected = interns.querySelectorAll('input:checked');
        for (const option of selected) params.append('intern', option.value);
        results.hidden = true;
        results.replaceChildren();
        if (!date.value || !selected.length) return;

        pending = new AbortController();
        try {
            const response = await fetch(`${form.dataset.taskAvailability}?${params}`, {signal: pending.signal});
            if (!response.ok) throw new Error('Availability unavailable');
            const {rows} = await response.json();
            for (const row of rows) {
                const item = document.createElement('li');
                item.textContent = `${row.intern} · ${row.availability}${row.hours ? ` · ${row.hours}` : ''}`;
                results.append(item);
            }
        } catch (error) {
            if (error.name === 'AbortError') return;
            const item = document.createElement('li');
            item.textContent = 'Availability could not load. Use Check availability to try again.';
            results.append(item);
        }
        results.hidden = !results.children.length;
    }

    date.addEventListener('change', refresh);
    interns.addEventListener('change', refresh);
    if (!form.querySelector('[name=confirm_unscheduled]')) refresh();
})();
