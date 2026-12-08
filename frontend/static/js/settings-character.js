(() => {
    const preview = document.querySelector('[data-character-preview]');
    if (!preview) return;

    const panel = preview.closest('[data-settings-panel]');
    const host = preview.querySelector('[data-character-sprite-host]');
    const fallbackSprite = host.querySelector('[data-character-sprite]');
    const caption = preview.querySelector('[data-character-caption]');
    const autoplayButton = preview.querySelector('[data-character-autoplay]');
    const poseButtons = [...preview.querySelectorAll('[data-character-pose]')];
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const poses = [
        ['idle', 'Ready when you are'],
        ['wave', 'A friendly greeting'],
        ['walk', 'Heading to a shortcut'],
        ['think', 'Reviewing a confirmation'],
        ['alert', 'Something needs attention'],
        ['celebrate', 'A successful action']
    ];
    const poseCopy = Object.fromEntries(poses);
    let currentIndex = 0;
    let playing = !reducedMotion.matches;
    let intervalId;

    const sourceSprite = document.querySelector('[data-mascot-companion] [data-mascot-pose-set]');
    const controller = globalThis.EtapChibiPoses;
    let mascot = null;
    if (sourceSprite && controller) {
        const previewSvg = controller.clone(sourceSprite, 'settings-character-');
        previewSvg.classList.add('character-preview-sprite');
        previewSvg.setAttribute('aria-label', 'Animated eTap SRE chibi preview');
        previewSvg.removeAttribute('focusable');
        host.replaceChildren(previewSvg);
        mascot = controller.create(previewSvg, { pose: 'idle' });
    }

    const setPose = (name) => {
        const nextIndex = poses.findIndex(([pose]) => pose === name);
        if (nextIndex < 0) return;
        currentIndex = nextIndex;
        if (mascot) mascot.setPose(name);
        else if (fallbackSprite) fallbackSprite.src = `${preview.dataset.poseBase}etap-chibi-${name}.svg?v=20261209-pose-set`;
        caption.textContent = `${name[0].toUpperCase()}${name.slice(1)} · ${poseCopy[name]}`;
        poseButtons.forEach((button) => {
            button.setAttribute('aria-pressed', String(button.dataset.characterPose === name));
        });
    };

    const stop = () => {
        clearInterval(intervalId);
        intervalId = undefined;
    };
    const start = () => {
        stop();
        if (!playing || reducedMotion.matches || panel?.hidden) return;
        intervalId = setInterval(() => {
            currentIndex = (currentIndex + 1) % poses.length;
            setPose(poses[currentIndex][0]);
        }, 6500);
    };
    const syncPlayback = () => {
        if (reducedMotion.matches) playing = false;
        autoplayButton.disabled = reducedMotion.matches;
        autoplayButton.setAttribute('aria-pressed', String(playing));
        autoplayButton.textContent = reducedMotion.matches
            ? 'Animation paused by device setting'
            : playing ? 'Pause preview' : 'Play preview';
        start();
    };

    poseButtons.forEach((button) => button.addEventListener('click', () => {
        setPose(button.dataset.characterPose);
        start();
    }));
    autoplayButton.addEventListener('click', () => {
        playing = !playing;
        syncPlayback();
    });
    reducedMotion.addEventListener('change', () => {
        if (reducedMotion.matches) playing = false;
        syncPlayback();
    });
    if (panel) new MutationObserver(start).observe(panel, { attributes: true, attributeFilter: ['hidden'] });
    window.addEventListener('pagehide', () => {
        stop();
        if (mascot) mascot.destroy();
    }, { once: true });

    setPose('idle');
    syncPlayback();
})();
