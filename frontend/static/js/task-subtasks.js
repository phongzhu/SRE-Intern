(() => {
    // Delegate events because filtering replaces the task rows.
    document.addEventListener('click', event => {
        const toggle = event.target.closest('.subtask-toggle');
        if (!toggle) return;
        const panel = document.getElementById(toggle.getAttribute('aria-controls'));
        panel.hidden = !panel.hidden;
        toggle.setAttribute('aria-expanded', String(!panel.hidden));
    });

    const dialog = document.getElementById('delete-task-dialog');
    if (dialog) {
        document.getElementById('delete-task').onclick = () => dialog.showModal();
        dialog.querySelector('button[type="button"]').onclick = () => dialog.close();
    }

    const source = document.querySelector('.assignment-subtasks textarea');
    if (!source) return;
    const field = source.closest('.assignment-subtasks');
    const label = field.querySelector('label');
    const list = document.createElement('div');
    list.className = 'subtask-editor-list';
    const add = document.createElement('button');
    add.type = 'button';
    add.className = 'button button-quiet';
    add.textContent = '+ Add subtask';
    source.hidden = field.querySelector('small').hidden = true;
    source.after(list, add);

    function sync() {
        const inputs = Array.from(list.querySelectorAll('input'));
        source.value = inputs.map(input => input.value).join('\n');
        inputs.forEach((input, index) => {
            input.id = 'subtask-' + (index + 1);
            input.setAttribute('aria-label', 'Subtask ' + (index + 1));
            input.previousElementSibling.textContent = index + 1 + '.';
            input.nextElementSibling.setAttribute('aria-label', 'Remove subtask ' + (index + 1));
        });
        label.htmlFor = inputs[0].id;
        add.disabled = inputs.length >= 50;
    }

    function append(value = '') {
        const row = document.createElement('div');
        row.className = 'subtask-input';
        const input = document.createElement('input');
        input.type = 'text';
        input.value = value;
        input.maxLength = 160;
        input.placeholder = 'Enter a subtask (optional)';
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'button button-quiet';
        remove.textContent = '×';
        remove.onclick = () => {
            const next = row.nextElementSibling || row.previousElementSibling;
            if (next) row.remove();
            else input.value = '';
            sync();
            (next || row).querySelector('input').focus();
        };
        input.onkeydown = event => {
            if (event.key === 'Enter' && !event.isComposing) {
                event.preventDefault();
                if (row.nextElementSibling) row.nextElementSibling.querySelector('input').focus();
                else add.click();
            }
        };
        row.append(document.createElement('span'), input, remove);
        list.append(row);
        return input;
    }

    source.value.split('\n').forEach(append);
    sync();
    add.onclick = () => {
        const input = append();
        sync();
        list.scrollTop = list.scrollHeight;
        input.focus();
    };
    list.addEventListener('input', sync);
    source.form.addEventListener('submit', sync);
})();
