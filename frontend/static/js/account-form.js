(() => {
    const form = document.querySelector('[data-account-form]');
    if (!form) return;

    const role = form.elements.namedItem('groups');
    const mentor = form.querySelector('[data-account-mentor]');
    if (role && mentor) {
        const field = mentor.querySelector('select');
        const syncMentor = () => {
            const visible = Boolean(role.value) && role.value === form.dataset.internRole;
            mentor.hidden = !visible;
            field.disabled = !visible;
        };
        role.addEventListener('change', syncMentor);
        window.addEventListener('pageshow', syncMentor);
        syncMentor();
    }

    for (const button of form.querySelectorAll('[data-account-password]')) {
        const field = document.getElementById(button.getAttribute('aria-controls'));
        const showLabel = button.getAttribute('aria-label');
        button.hidden = false;
        button.addEventListener('click', () => {
            const show = field.type === 'password';
            field.type = show ? 'text' : 'password';
            button.setAttribute('aria-label', show ? showLabel.replace(/^Show/, 'Hide') : showLabel);
        });
    }
})();
