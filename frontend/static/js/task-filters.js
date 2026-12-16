(() => {
    const dialog = document.getElementById('task-type-dialog');
    if (!dialog) return;
    const form = dialog.querySelector('form');
    const filters = document.getElementById('task-filters');
    const types = filters.elements.kind;
    const list = document.getElementById('type-list');
    const field = document.getElementById('type-field');
    const input = form.elements.namedItem('name');
    const confirm = document.getElementById('type-confirm');
    const heading = document.getElementById('task-type-heading');
    const back = document.getElementById('type-back');
    const error = form.querySelector('[role="alert"]');
    const save = form.querySelector('[type="submit"]');
    let mode, selected;

    function show(action = 'list', option = null) {
        mode = action;
        dialog.dataset.mode = mode;
        back.hidden = mode === 'list';
        selected = option;
        list.hidden = mode !== 'list';
        error.hidden = true;
        confirm.hidden = !selected;
        field.hidden = input.disabled = mode === 'list' || mode === 'delete';
        input.value = selected?.value || '';
        heading.textContent = {list:'Task types', create:'Add task type', edit:'Edit task type', delete:'Delete task type'}[mode];
        save.textContent = {list:'+ Add type', create:'Save type', edit:'Save changes', delete:'Delete type'}[mode];
        back.textContent = mode === 'list' ? 'Close' : 'Cancel';
        if (selected) confirm.textContent = mode === 'delete'
            ? 'Delete “' + selected.text + '”? This cannot be undone.'
            : 'Renaming this type updates all tasks that use it.';
        if (!list.hidden) {
            list.replaceChildren();
            for (const item of types.options) {
                if (!item.value) continue;
                const row = document.getElementById('task-type-row').content.firstElementChild.cloneNode(true);
                row.querySelector('strong').textContent = item.text;
                for (const button of row.querySelectorAll('button')) {
                    button.setAttribute('aria-label', button.textContent + ' ' + item.text);
                    button.onclick = () => show(button.dataset.action, item);
                }
                list.append(row);
            }
            if (!list.childElementCount) {
                const empty = document.createElement('li');
                empty.className = 'type-empty';
                empty.textContent = 'No task types yet. Add a type to organize your tasks.';
                list.append(empty);
            }
        }
        if (dialog.open) (mode === 'list' ? save : input.disabled ? back : input).focus();
    }

    document.getElementById('view-task-types').onclick = () => { show(); dialog.showModal(); };
    form.querySelector('.resource-type-dialog-close').onclick = () => dialog.close();
    back.onclick = () => mode === 'list' ? dialog.close() : show();
    form.onsubmit = async event => {
        event.preventDefault();
        if (mode === 'list') return show('create');
        if (save.disabled) return;
        const action = mode, option = selected;
        const data = new FormData(form);
        if (option) data.set('original', option.value);
        save.disabled = back.disabled = true;
        error.hidden = true;
        try {
            const response = await fetch(form.dataset[action] || form.action, {method:'POST', body:data});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Unable to update task types.');
            if (action === 'create') types.add(new Option(result.name, result.name));
            else if (action === 'delete') {
                if (option.selected) types.value = '';
                option.remove();
            } else {
                option.text = option.value = result.name;
            }
            types.dispatchEvent(new Event('change', {bubbles:true}));
            save.disabled = false;
            show();
        } catch (failure) {
            error.textContent = failure instanceof SyntaxError || failure instanceof TypeError
                ? 'Could not save changes. Refresh the page and try again.' : failure.message;
            error.hidden = false;
        } finally {
            save.disabled = back.disabled = false;
        }
    };
})();
