document.addEventListener('click', event => {
    const trigger = event.target.closest('button.rotation-delete-link');
    if (trigger) document.getElementById(trigger.getAttribute('aria-controls')).showModal();
    if (event.target.closest('[data-dismiss-rotation]')) event.target.closest('dialog').close();
});
