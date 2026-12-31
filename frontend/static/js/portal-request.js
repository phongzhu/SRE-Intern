// Talks to the portal's JSON pages for the element's data-home. Throws an Error with a message fit to show.
window.portalRequest = root => async (path,body) => {
    // Read the cookie each time: signing in again from another tab replaces the token.
    const csrf = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || root.dataset.csrf;
    let response;
    try {
        response = await fetch(root.dataset.home+path,body ? {method:'POST',body,headers:{'X-CSRFToken':csrf}} : {});
    } catch { throw new Error('The portal could not be reached. Check your connection and try again.'); }
    if (response.redirected) throw new Error('Your session has ended. Sign in from another tab, then try again.');
    if (response.status === 404) throw new Error('This item is no longer available. Reload the page.');
    const result = await response.json().catch(() => null);
    if (!response.ok || !result) throw new Error(result?.error || 'Something went wrong. Reload the page and try again.');
    return result;
};
