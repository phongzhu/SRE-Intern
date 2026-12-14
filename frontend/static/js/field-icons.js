(() => {
    const icons = {
        person: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z',
        email: 'M3 5h18v14H3z M3 6l9 7 9-7',
        lock: 'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
        role: 'M12 2l8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6z M8 12l3 3 5-6',
        file: 'M5 2h9l5 5v15H5z M14 2v6h5 M8 13h8 M8 17h8',
        calendar: 'M3 5h18v16H3z M7 2v6 M17 2v6 M3 10h18',
        search: 'M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14Z M15 15l6 6',
        link: 'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2 M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2',
        select: 'M4 5h16v14H4z M9 10l3 3 3-3',
        text: 'M4 6h16 M4 12h16 M4 18h10',
        check: 'M4 4h16v16H4z M8 12l3 3 5-6',
    };
    const ns = 'http://www.w3.org/2000/svg';

    function iconType(field) {
        const name = field.name.toLowerCase();
        if (name.includes('password')) return 'lock';
        if (name.includes('email')) return 'email';
        if (['role', 'groups', 'permissions'].includes(name)) return 'role';
        if (/(?:name|mentor|intern|recipient|actor|user)/.test(name)) return 'person';
        if (['date', 'datetime-local', 'month', 'time'].includes(field.type)) return 'calendar';
        if (field.type === 'search' || name === 'q') return 'search';
        if (field.type === 'url') return 'link';
        if (field.type === 'file') return 'file';
        if (field.type === 'checkbox' || field.type === 'radio') return 'check';
        return field.tagName === 'SELECT' ? 'select' : 'text';
    }

    function makeIcon(type) {
        const svg = document.createElementNS(ns, 'svg');
        svg.setAttribute('class', 'portal-field-icon');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('aria-hidden', 'true');
        svg.setAttribute('focusable', 'false');
        const path = document.createElementNS(ns, 'path');
        path.setAttribute('d', icons[type]);
        svg.append(path);
        return svg;
    }

    function addIcons() {
        for (const label of document.querySelectorAll('form label')) {
            const field = label.control;
            if (!field?.matches('input, select, textarea') || field.type === 'hidden' || label.classList.contains('visually-hidden') || label.querySelector('svg, .portal-field-caption')) continue;
            const text = [...label.childNodes].find(node => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
            if (!text) continue;
            const caption = document.createElement('span');
            caption.className = 'portal-field-caption';
            text.replaceWith(caption);
            caption.append(makeIcon(iconType(field)), text);
        }
        for (const filename of document.querySelectorAll('[data-file-label]:not(:has(.portal-field-icon))')) {
            filename.prepend(makeIcon('file'));
        }
    }

    addIcons();
    document.addEventListener('htmx:afterSwap', addIcons);
})();
