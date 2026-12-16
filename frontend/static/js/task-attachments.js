(() => {
    const input = document.querySelector('#task-update input[name="attachments"]');
    if (!input || !window.DataTransfer) return;
    const list = document.getElementById('task-files');
    let files = Array.from(input.files);
    function render() {
        const selection = new DataTransfer();
        list.replaceChildren();
        let bytes = 0;
        for (const file of files) {
            selection.items.add(file);
            bytes += file.size;
            const row = document.createElement('div');
            const label = document.createElement('span');
            label.textContent = file.name + ' · ' + Math.ceil(file.size / 1024) + ' KB';
            const remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = 'Remove';
            remove.setAttribute('aria-label', 'Remove ' + file.name);
            remove.onclick = () => {
                files = files.filter(item => item !== file);
                render();
                input.focus();
            };
            row.append(label, remove);
            list.append(row);
        }
        input.files = selection.files;
        const error = bytes > 9 * 1024 * 1024 ? 'Remove files to keep the total at or below 9 MB.' : '';
        input.setCustomValidity(error);
        if (error) {
            const message = document.createElement('strong');
            message.textContent = error;
            list.append(message);
        }
    }
    input.addEventListener('change', () => {
        for (const file of input.files) {
            if (!files.some(item => item.name === file.name && item.size === file.size && item.lastModified === file.lastModified)) files.push(file);
        }
        render();
    });
})();
