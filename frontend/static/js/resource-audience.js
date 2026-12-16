// Local UI preview only. The existing resource form still handles its own save.
(() => {
    const key = 'etap.resource-audience.v1';
    const pendingKey = key + '.pending';
    const rules = JSON.parse(localStorage.getItem(key) || '{}');
    const pending = JSON.parse(sessionStorage.getItem(pendingKey) || 'null');
    const form = document.querySelector('[data-resource-editor]');
    const preference = (id, title) => rules['id:' + id] || rules['title:' + title] || 'everyone';

    if (form) {
        const select = form.querySelector('#resource-audience');
        if (!select) return;
        const id = form.dataset.resourceId;
        const title = form.elements.namedItem('title');
        if (id) select.value = preference(id, title.value.trim());
        if (pending && pending.id === id && pending.title === title.value.trim()) {
            select.value = pending.role;
        }
        form.addEventListener('submit', event => {
            if (event.defaultPrevented) return;
            sessionStorage.setItem(pendingKey, JSON.stringify({id, title: title.value.trim(), role: select.value}));
        });
        return;
    }

    const page = document.querySelector('[data-library-role]');
    if (!page) return;
    const items = [...document.querySelectorAll('[data-library-item]')];
    const saved = [...document.querySelectorAll('[data-portal-message][data-message-level~="success"]')];
    if (pending && saved.some(message => message.dataset.messageText === pending.title + ' was saved.')) {
        const match = items.find(item => item.dataset.libraryTitle === pending.title);
        const id = pending.id || match?.dataset.libraryItem;
        rules[id ? 'id:' + id : 'title:' + pending.title] = pending.role;
        localStorage.setItem(key, JSON.stringify(rules));
        sessionStorage.removeItem(pendingKey);
    }
    let removed = 0;
    for (const item of items) {
        if (item.hasAttribute('data-mentor-resource')) continue;
        const {libraryItem: id, libraryTitle: title} = item.dataset;
        const audience = preference(id, title);
        if (rules['title:' + title]) {
            rules['id:' + id] = audience;
            delete rules['title:' + title];
            localStorage.setItem(key, JSON.stringify(rules));
        }
        if (page.dataset.libraryRole === 'admin' || audience === 'everyone' || audience === page.dataset.libraryRole) continue;
        if (item === page) {
            page.hidden = true;
            location.replace(page.dataset.libraryHome);
            return;
        }
        item.remove();
        removed++;
    }
    if (removed) {
        const count = items.length - removed;
        page.querySelector('.resource-library-heading p').textContent =
            count + ' resource' + (count === 1 ? '' : 's') + ' on this page';
        if (!count) page.querySelector('tbody').innerHTML =
            '<tr><td class="report-empty" colspan="4">No resources available on this page.</td></tr>';
    }
})();
