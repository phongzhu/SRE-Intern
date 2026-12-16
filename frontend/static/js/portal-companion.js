(() => {
    const companion = document.querySelector('[data-mascot-companion]');
    if (!companion) return;
    const panel = companion.querySelector('[data-assistant-panel]');
    const toggle = companion.querySelector('[data-assistant-toggle]');
    const close = companion.querySelector('[data-assistant-close]');
    const mascotSvg = companion.querySelector('[data-mascot-pose-set]');
    const dismissedKey = 'sre-assistant-dismissed';
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const mascot = mascotSvg && globalThis.EtapChibiPoses
        ? globalThis.EtapChibiPoses.create(mascotSvg, { pose: 'idle' })
        : null;
    let poseTimer;
    let talkTimer;
    let poseCycleTimer;
    const poseSequence = globalThis.EtapChibiPoses?.poseNames || ['idle', 'wave', 'walk', 'think', 'alert', 'celebrate'];
    let poseSequenceIndex = 0;
    let dialogOwnsMascot = false;

    const speakBriefly = (speaking) => {
        if (!mascot) return;
        clearTimeout(talkTimer);
        mascot.setTalking(speaking);
        if (speaking) talkTimer = setTimeout(() => mascot.setTalking(false), 1200);
    };

    const setMascotPose = (pose, returnToIdleAfter = 0) => {
        if (!mascot) return;
        clearTimeout(poseTimer);
        const poseIndex = poseSequence.indexOf(pose);
        if (poseIndex >= 0) poseSequenceIndex = poseIndex;
        mascot.setPose(pose);
        if (returnToIdleAfter) {
            poseTimer = setTimeout(() => mascot.setPose('idle'), returnToIdleAfter);
        }
    };

    // Use the same six-pose sequence and 6.5 second timing as the Companion
    // Character preview. The vector controller animates each pose between changes.
    const stopPoseSequence = () => {
        clearInterval(poseCycleTimer);
        poseCycleTimer = undefined;
    };
    const startPoseSequence = () => {
        stopPoseSequence();
        if (!mascot || reducedMotion.matches || dialogOwnsMascot) return;
        poseCycleTimer = setInterval(() => {
            poseSequenceIndex = (poseSequenceIndex + 1) % poseSequence.length;
            mascot.setPose(poseSequence[poseSequenceIndex]);
        }, 6500);
    };

    const setOpen = (open, remember = false, focusToggle = false) => {
        panel.hidden = !open;
        toggle.setAttribute('aria-expanded', String(open));
        toggle.setAttribute('aria-label', open ? 'Close workspace assistant' : 'Open workspace assistant');
        if (remember) {
            try { sessionStorage.setItem(dismissedKey, open ? 'false' : 'true'); } catch (_) {}
        }
        if (!dialogOwnsMascot) speakBriefly(open);
        if (!dialogOwnsMascot) setMascotPose(open ? 'wave' : 'idle', open ? 1700 : 0);
        if (focusToggle) toggle.focus({ preventScroll: true });
    };

    const activeDialog = document.querySelector('[data-portal-dialog][open]');
    dialogOwnsMascot = Boolean(activeDialog);
    if (activeDialog) {
        const activeKind = activeDialog.querySelector('.portal-dialog-content')?.dataset.dialogKind;
        speakBriefly(true);
        setMascotPose(activeKind === 'success' ? 'celebrate' : activeKind === 'error' ? 'alert' : 'think');
    }
    document.addEventListener('portal:dialog-open', (event) => {
        dialogOwnsMascot = true;
        stopPoseSequence();
        clearTimeout(poseTimer);
        speakBriefly(true);
        setMascotPose(event.detail?.pose || 'think');
    });
    document.addEventListener('portal:dialog-close', () => {
        dialogOwnsMascot = false;
        speakBriefly(!panel.hidden);
        setMascotPose(panel.hidden ? 'idle' : 'wave', panel.hidden ? 0 : 1200);
        startPoseSequence();
    });
    document.addEventListener('click', (event) => {
        const link = event.target.closest('.mascot-assistant-shortcuts a');
        if (link) setMascotPose('walk', 650);
    });

    let dismissed = false;
    try { dismissed = sessionStorage.getItem(dismissedKey) === 'true'; } catch (_) {}
    setOpen(!dismissed && !document.querySelector('[data-assistant-collapsed]'));
    startPoseSequence();
    reducedMotion.addEventListener('change', startPoseSequence);
    toggle.addEventListener('click', () => setOpen(panel.hidden, true, true));
    close.addEventListener('click', () => setOpen(false, true, true));
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !panel.hidden) setOpen(false, true, true);
    });
    window.addEventListener('pagehide', () => {
        clearTimeout(poseTimer);
        clearTimeout(talkTimer);
        stopPoseSequence();
        reducedMotion.removeEventListener('change', startPoseSequence);
        if (mascot) mascot.destroy();
    }, { once: true });
})();
