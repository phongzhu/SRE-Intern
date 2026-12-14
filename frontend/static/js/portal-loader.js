(() => {
    const loader = document.getElementById('portal-loader');
    if (!loader || typeof loader.showModal !== 'function') return;

    const status = loader.querySelector('[role="status"]');
    const loginKey = 'sre-portal-login-started';
    let justSignedIn = false;

    try {
        const elapsed = Date.now() - Number(sessionStorage.getItem(loginKey));
        justSignedIn = loader.hasAttribute('data-signed-in') && elapsed >= 0 && elapsed < 120_000;
        sessionStorage.removeItem(loginKey);
    } catch {
        // The loader still works when browser storage is unavailable.
    }

    function showLoader(message) {
        status.textContent = message;
        if (!loader.open) loader.showModal();
    }

    function hideLoader() {
        clearTimeout(timeout);
        loader.close();
    }

    let timeout;

    function startNavigation(message, duration) {
        window.removeEventListener('load', finishPageLoad);
        clearTimeout(timeout);
        showLoader(message);
        timeout = setTimeout(hideLoader, duration);
    }

    const shownAt = performance.now();
    function finishPageLoad() {
        clearTimeout(timeout);
        timeout = setTimeout(hideLoader, Math.max(0, 600 - (performance.now() - shownAt)));
    }

    if (justSignedIn) {
        showLoader('Opening your workspace…');
        timeout = setTimeout(hideLoader, 8000);
        window.addEventListener('load', finishPageLoad, { once: true });
    }

    window.addEventListener('click', (event) => {
        if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
            event.shiftKey || event.altKey) return;

        const link = event.target.closest('#portal-sidebar a.sidebar-link');
        if (!link || link.matches('.is-active, [download], [target]:not([target="_self"])')) return;

        startNavigation('Loading portal…', 8000);
    });

    loader.addEventListener('cancel', (event) => event.preventDefault());
    window.addEventListener('pageshow', (event) => {
        if (event.persisted) hideLoader();
    });

    document.addEventListener('submit', (event) => {
        if (event.defaultPrevented || !event.target.matches('[data-portal-login]')) return;

        try {
            sessionStorage.setItem(loginKey, String(Date.now()));
        } catch {
            // Sign-in can still continue without a cross-page loading message.
        }

        startNavigation('Signing in…', 15_000);
    });
})();
