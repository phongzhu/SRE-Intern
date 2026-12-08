(() => {
    const dialog = document.querySelector('[data-portal-dialog]');
    if (!dialog) return;

    const content = dialog.querySelector('.portal-dialog-content');
    const title = dialog.querySelector('[data-dialog-title]');
    const message = dialog.querySelector('[data-dialog-message]');
    const actions = dialog.querySelector('[data-dialog-actions]');
    const closeButton = dialog.querySelector('[data-dialog-close]');
    const cancelButton = dialog.querySelector('[data-dialog-cancel]');
    const confirmButton = dialog.querySelector('[data-dialog-confirm]');
    const timer = dialog.querySelector('[data-dialog-timer]');
    const avatar = dialog.querySelector('[data-dialog-avatar]');
    const mascotHost = dialog.querySelector('[data-dialog-mascot-host]');
    let dialogMascot = null;
    const companionSprite = document.querySelector('[data-mascot-companion] [data-mascot-pose-set]');
    if (companionSprite && globalThis.EtapChibiPoses) {
        const dialogSprite = globalThis.EtapChibiPoses.clone(companionSprite, 'portal-dialog-');
        dialogSprite.classList.add('portal-dialog-mascot');
        dialogSprite.setAttribute('aria-hidden', 'true');
        mascotHost.replaceChildren(dialogSprite);
        dialogMascot = globalThis.EtapChibiPoses.create(dialogSprite, { pose: 'idle' });
    }
    const queue = [];
    let timeout;
    let currentResolve;
    let restoreFocus;

    const resetTimer = () => {
        clearTimeout(timeout);
        timer.hidden = true;
        timer.classList.remove('is-running');
    };

    const show = ({ kind = 'info', heading = 'Notice', text = '', choices = false, autoClose = false }) => {
        restoreFocus = document.activeElement;
        content.dataset.dialogKind = kind;
        const pose = kind === 'success' ? 'celebrate' : kind === 'error' ? 'alert' : kind === 'info' ? 'idle' : 'think';
        if (dialogMascot) {
            dialogMascot.setPose(pose);
            dialogMascot.setTalking(true);
        } else if (avatar) {
            const image = avatar.querySelector('img');
            image.src = `${avatar.dataset.poseBase}etap-chibi-${pose}.svg?v=20261209-pose-set`;
        }
        title.textContent = heading;
        message.textContent = text;
        actions.hidden = !choices;
        closeButton.hidden = choices;
        timer.hidden = !autoClose;
        if (autoClose) {
            timer.classList.remove('is-running');
            void timer.offsetWidth;
            timer.classList.add('is-running');
            timeout = setTimeout(() => dialog.close('dismiss'), 5000);
        }
        dialog.returnValue = '';
        dialog.showModal();
        document.dispatchEvent(new CustomEvent('portal:dialog-open', { detail: { kind, pose } }));
        (choices ? cancelButton : closeButton).focus();
    };

    const showNext = () => {
        if (!dialog.open && queue.length) {
            const next = queue.shift();
            if (next.onOpen) next.onOpen();
            else show(next);
        }
    };

    dialog.addEventListener('close', () => {
        resetTimer();
        if (dialogMascot) dialogMascot.setTalking(false);
        document.dispatchEvent(new CustomEvent('portal:dialog-close'));
        if (currentResolve) {
            currentResolve(dialog.returnValue === 'confirm');
            currentResolve = null;
        }
        if (restoreFocus instanceof HTMLElement && restoreFocus.isConnected) restoreFocus.focus();
        setTimeout(showNext, 80);
    });
    closeButton.addEventListener('click', () => dialog.close('dismiss'));
    cancelButton.addEventListener('click', () => dialog.close('cancel'));
    confirmButton.addEventListener('click', () => dialog.close('confirm'));
    const notify = (options = {}) => {
        const notice = { ...options, choices: false, autoClose: options.autoClose !== false };
        if (dialog.open) queue.push(notice);
        else show(notice);
    };

    const confirm = (options = {}) => new Promise((resolve) => {
        const item = { kind: 'confirmation', heading: 'Please confirm', text: '', ...options, choices: true, autoClose: false };
        const openConfirmation = () => {
            currentResolve = resolve;
            show(item);
        };
        if (dialog.open || queue.length) queue.push({ ...item, onOpen: openConfirmation });
        else openConfirmation();
    });

    // Support confirmations without coupling feature scripts to this dialog's markup.
    document.addEventListener('submit', async (event) => {
        const form = event.target.closest('form[data-portal-confirm]');
        if (!form || form.dataset.confirmed === 'true') return;
        event.preventDefault();
        const accepted = await confirm({
            heading: form.dataset.confirmTitle || 'Please confirm',
            text: form.dataset.portalConfirm || 'Do you want to continue?'
        });
        if (accepted) {
            form.dataset.confirmed = 'true';
            form.requestSubmit(event.submitter);
        }
    });

    // Revert a destructive option unless the user confirms it.
    document.addEventListener('change', async (event) => {
        const input = event.target.closest('input[type="checkbox"]');
        if (!input) return;
        if (!input.checked) { delete input.dataset.confirmed; return; }
        const option = input.closest('[data-confirm-change]');
        if (!option || input.dataset.confirmed === 'true') return;
        input.checked = false;
        const accepted = await confirm({
            heading: option.dataset.confirmTitle || 'Please confirm',
            text: option.dataset.confirmChange
        });
        if (accepted) {
            input.dataset.confirmed = 'true';
            input.checked = true;
            input.dispatchEvent(new Event('change', { bubbles: true }));
        }
    });

    document.querySelectorAll('[data-portal-message]').forEach((node) => {
        const level = node.dataset.messageLevel || 'info';
        const kind = level.includes('error') ? 'error' : level.includes('success') ? 'success' : level.includes('warning') ? 'warning' : 'info';
        queue.push({ kind, heading: kind === 'success' ? "You're all set!" : kind === 'error' ? 'Something needs attention' : kind === 'warning' ? 'Please note' : 'Workspace update', text: node.dataset.messageText, autoClose: true });
    });

    document.querySelectorAll('[data-dialog-trigger]').forEach((node) => {
        queue.push({
            kind: node.dataset.dialogKind || 'error',
            heading: node.dataset.dialogTitle || 'Please review this form',
            text: node.dataset.dialogMessage || node.textContent.trim(),
            autoClose: false
        });
    });

    if (!dialog.open && queue.length) show(queue.shift());

    window.addEventListener('pagehide', () => {
        if (dialogMascot) dialogMascot.destroy();
    }, { once: true });

    window.PortalDialogs = Object.freeze({ notify, confirm });
})();
