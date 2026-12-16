(() => {
    const {user, url} = document.currentScript.dataset;
    const preview = document.getElementById('task-preview');
    const enable = document.getElementById('enable-task-alerts');
    const desktop = window.isSecureContext && 'Notification' in window;
    const key = 'portal.task-alerts.' + user;
    let seen = 0;
    let busy = false;
    let stopped = false;

    if (enable && desktop && Notification.permission === 'default') {
        enable.hidden = false;
        enable.onclick = async () => {
            const permission = await Notification.requestPermission();
            enable.textContent = permission === 'granted' ? 'Desktop alerts enabled' : 'Desktop alerts off';
            enable.disabled = permission !== 'default';
        };
    }

    function announce(items) {
        const latest = items[0];
        if (!latest) return;
        try { seen = Math.max(seen, Number(localStorage.getItem(key)) || 0); } catch {}
        if (latest.id <= seen) return;
        const count = items.filter(item => item.id > seen).length;
        seen = latest.id;
        try { localStorage.setItem(key, String(seen)); } catch {}
        const title = count > 1 ? 'New task assignments' : latest.title;
        const target = count > 1 ? new URL('../', new URL(url, location.href)).href : latest.url;
        const body = count > 1 ? 'View your new tasks' : latest.message;
        const toast = document.createElement('aside');
        toast.className = 'task-alert';
        toast.setAttribute('role', 'status');
        const link = document.createElement('a');
        link.href = target;
        const heading = document.createElement('strong');
        heading.textContent = title;
        link.append(heading, body);
        const close = document.createElement('button');
        close.type = 'button';
        close.setAttribute('aria-label', 'Dismiss task notification');
        close.textContent = '×';
        close.onclick = () => toast.remove();
        toast.append(link, close);
        document.querySelector('.task-alert')?.remove();
        document.body.append(toast);
        setTimeout(() => { if (!toast.matches(':focus-within')) toast.remove(); }, 12000);
        if (desktop && Notification.permission === 'granted') {
            try {
                const notice = new Notification(title, {body, tag: key + '.' + seen});
                notice.onclick = () => { window.focus(); location.assign(target); notice.close(); };
            } catch { /* The in-page alert remains available on mobile. */ }
        }
    }

    async function refresh() {
        if (busy || stopped) return;
        busy = true;
        try {
            const response = await fetch(url + (preview ? '?dashboard=1' : ''), {cache: 'no-store'});
            if (response.redirected || response.status === 403) { stopped = true; return; }
            if (!response.ok) return;
            const data = await response.json();
            if (data.user !== user) { stopped = true; return; }
            const bell = document.querySelector('.notification-bell');
            if (bell && !bell.open && !bell.matches(':focus-within') && bell.outerHTML !== data.bell.trim()) {
                bell.outerHTML = data.bell;
            }
            if (preview && !preview.matches(':focus-within') && preview.innerHTML !== data.preview) {
                preview.innerHTML = data.preview;
            }
            announce(data.alerts);
        } catch { /* Retry on the next refresh after a connection failure. */ }
        finally { busy = false; }
    }
    refresh();
    window.addEventListener('focus', refresh);
    setInterval(refresh, 15000);
})();
