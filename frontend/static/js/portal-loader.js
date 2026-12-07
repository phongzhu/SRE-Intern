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

    showLoader(justSignedIn ? 'Opening your workspace…' : 'Loading portal…');
    const shownAt = performance.now();
    let timeout = setTimeout(hideLoader, 8000);

    function finishPageLoad() {
        clearTimeout(timeout);
        const remaining = justSignedIn ? Math.max(0, 600 - (performance.now() - shownAt)) : 0;
        timeout = setTimeout(hideLoader, remaining);
    }

    window.addEventListener('load', finishPageLoad, { once: true });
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

        window.removeEventListener('load', finishPageLoad);
        clearTimeout(timeout);
        showLoader('Signing in…');
        timeout = setTimeout(hideLoader, 15_000);
    });
})();
