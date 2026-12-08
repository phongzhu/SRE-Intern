((global) => {
    'use strict';

    const poseNames = ['idle', 'wave', 'walk', 'think', 'alert', 'celebrate'];

    function clone(svg, prefix = 'etap-chibi-copy-') {
        const copy = svg.cloneNode(true);
        const elements = [copy, ...copy.querySelectorAll('*')];
        const ids = new Map();
        elements.forEach((element) => {
            if (!element.id) return;
            const oldId = element.id;
            const newId = `${prefix}${oldId}`;
            ids.set(oldId, newId);
            element.id = newId;
        });
        elements.forEach((element) => {
            [...element.attributes].forEach((attribute) => {
                let value = attribute.value.replace(/url\(#([^)]+)\)/g, (match, id) => `url(#${ids.get(id) || id})`);
                if (value.startsWith('#')) value = `#${ids.get(value.slice(1)) || value.slice(1)}`;
                else if (['aria-labelledby', 'aria-describedby'].includes(attribute.name)) {
                    value = value.split(/\s+/).map((id) => ids.get(id) || id).join(' ');
                }
                element.setAttribute(attribute.name, value);
            });
        });
        return copy;
    }

    function createVector(svg, options = {}) {
        const byId = (name) => svg.querySelector(`#${name}`) || svg.querySelector(`[id$="-${name}"]`);
        const root = svg.querySelector('[data-vector-root]');
        if (!root) throw new Error('The vector mascot needs a data-vector-root group.');

        const parts = {
            root,
            body: byId('body-motion'),
            tail: byId('tail'),
            legLeft: byId('leg-left'),
            legRight: byId('leg-right'),
            badge: byId('badge'),
            head: byId('head'),
            armLeft: byId('arm-left'),
            armRight: byId('arm-right'),
            forearmLeft: byId('forearm-left'),
            forearmRight: byId('forearm-right'),
            eyesOpen: byId('eyes-open'),
            eyesJoy: byId('eyes-joy'),
            mouthOpen: byId('mouth-open'),
            mouthSmile: byId('mouth-smile'),
            mouthAlert: byId('mouth-alert'),
            pawDefault: byId('paw-right-default'),
            pawPoint: byId('paw-right-point')
        };
        const media = global.matchMedia('(prefers-reduced-motion: reduce)');
        let enabled = options.motion !== false;
        let current = 'idle';
        let talking = false;
        let destroyed = false;
        let animations = [];
        let blinkTimer;
        let blinkRestoreTimer;
        let talkTimer;

        Object.values(parts).forEach((element) => {
            if (element?.classList.contains('joint')) {
                element.style.transformBox = 'view-box';
                element.style.transformOrigin = '0px 0px';
            }
        });
        if (parts.mouthOpen) {
            parts.mouthOpen.style.transformBox = 'view-box';
            parts.mouthOpen.style.transformOrigin = '632px 650px';
        }

        const stopAnimations = () => {
            animations.forEach((animation) => animation.cancel());
            animations = [];
        };
        const animate = (element, keyframes, duration) => {
            if (!element || typeof element.animate !== 'function') return;
            const animation = element.animate(keyframes, {
                duration,
                iterations: Infinity,
                easing: 'ease-in-out'
            });
            animations.push(animation);
        };
        const rotationFrames = (angles) => angles.map((angle, index) => ({
            transform: `rotate(${angle}deg)`,
            offset: index / (angles.length - 1),
            easing: 'ease-in-out'
        }));
        const rotate = (element, angles, duration) => animate(element, rotationFrames(angles), duration);

        const show = (element, visible) => {
            if (element) element.style.display = visible ? '' : 'none';
        };
        const applyExpression = () => {
            show(parts.eyesOpen, current !== 'celebrate');
            show(parts.eyesJoy, current === 'celebrate');
            show(parts.mouthAlert, current === 'alert');
            show(parts.mouthOpen, talking || ['wave', 'walk', 'celebrate'].includes(current));
            show(parts.mouthSmile, !talking && !['alert', 'wave', 'walk', 'celebrate'].includes(current));
            show(parts.pawPoint, current === 'alert');
            show(parts.pawDefault, current !== 'alert');
        };

        const scheduleBlink = () => {
            clearTimeout(blinkTimer);
            clearTimeout(blinkRestoreTimer);
            if (!enabled || media.matches || current === 'celebrate' || destroyed) return;
            blinkTimer = setTimeout(() => {
                show(parts.eyesOpen, false);
                show(parts.eyesJoy, true);
                blinkRestoreTimer = setTimeout(() => {
                    applyExpression();
                    scheduleBlink();
                }, 145);
            }, 3600 + Math.random() * 2500);
        };

        const startMotion = () => {
            stopAnimations();
            if (!enabled || media.matches || destroyed) return;

            const walking = current === 'walk';
            const celebratory = current === 'celebrate';
            const alerting = current === 'alert';
            // Animate the separate vector groups. Their overlapping joint masks keep
            // these more readable motions joined at the hand-drawn pivots.
            const bounce = celebratory ? 8 : walking ? 4 : alerting ? 2 : 3;
            animate(parts.root, [
                { transform: 'translateY(0px) scale(1, 1)', offset: 0 },
                { transform: `translateY(${-bounce * .45}px) scale(1.008, 1.012)`, offset: .25 },
                { transform: `translateY(${-bounce}px) scale(1.014, 1.025)`, offset: .5 },
                { transform: `translateY(${-bounce * .4}px) scale(1.008, 1.012)`, offset: .75 },
                { transform: 'translateY(0px) scale(1, 1)', offset: 1 }
            ], walking ? 1050 : celebratory ? 1450 : alerting ? 2400 : current === 'think' ? 3300 : 2900);

            rotate(parts.body, [-.35, 0, .42, .08, -.35], walking ? 1050 : 3900);
            rotate(parts.tail, [-6, -2, 6.5, 2, -6], walking ? 1150 : current === 'wave' ? 1550 : 1900);
            rotate(parts.head, current === 'think'
                ? [-2.1, -.7, 1.6, .2, -2.1]
                : current === 'alert' ? [-1.2, -.3, .7, -.3, -1.2] : [-1, -.3, 1.1, .3, -1], current === 'alert' ? 2100 : current === 'think' ? 3100 : 3600);
            rotate(parts.badge, [-.4, 0, .5, 0, -.4], 3700);

            if (['wave', 'walk', 'celebrate'].includes(current) || talking) {
                animate(parts.mouthOpen, [
                    { transform: 'scaleY(.94)', offset: 0 },
                    { transform: 'scaleY(1.08)', offset: .35 },
                    { transform: 'scaleY(.98)', offset: .68 },
                    { transform: 'scaleY(1.04)', offset: 1 }
                ], current === 'celebrate' ? 520 : 760);
            }

            if (current === 'wave') {
                rotate(parts.armRight, [-2, 0, 4, 7, 4, 0, -2], 1250);
                rotate(parts.forearmRight, [0, -2, -5, -2, 0], 1250);
                rotate(parts.armLeft, [-1.2, 0, 1.3, 0, -1.2], 2400);
            } else if (walking) {
                rotate(parts.armLeft, [-4, -1, 3, 5, 2, -4], 1050);
                rotate(parts.armRight, [4, 1, -3, -5, -2, 4], 1050);
                rotate(parts.forearmLeft, [0, 2, 0, -2, 0], 1050);
                rotate(parts.forearmRight, [0, -2, 0, 2, 0], 1050);
                rotate(parts.legLeft, [-4, -1, 3, 5, 2, -4], 1050);
                rotate(parts.legRight, [4, 1, -3, -5, -2, 4], 1050);
            } else if (celebratory) {
                rotate(parts.armLeft, [-5, -2, 4, 6, 3, -5], 950);
                rotate(parts.armRight, [5, 2, -4, -6, -3, 5], 950);
                rotate(parts.forearmLeft, [0, -3, 0, 3, 0], 950);
                rotate(parts.forearmRight, [0, 3, 0, -3, 0], 950);
                rotate(parts.legLeft, [-2, 0, 3, 1, -2], 1250);
                rotate(parts.legRight, [2, 0, -3, -1, 2], 1250);
            } else if (current === 'think') {
                rotate(parts.armRight, [0, -1.5, -2.8, -1.2, 0], 2500);
                rotate(parts.forearmRight, [0, -1.5, .5, 1.5, 0], 2500);
            } else if (alerting) {
                rotate(parts.armRight, [0, -1.2, -2.5, -1.2, 0], 1800);
                rotate(parts.forearmRight, [0, -1.5, -3, -1.5, 0], 1800);
            } else {
                rotate(parts.armLeft, [-1.8, -.7, 1.5, 2, .3, -1.8], 2700);
                rotate(parts.armRight, [1.8, .7, -1.5, -2, -.3, 1.8], 2700);
                rotate(parts.legLeft, [-.8, 0, 1, .2, -.8], 3500);
                rotate(parts.legRight, [.8, 0, -1, -.2, .8], 3500);
            }
        };

        function setPose(name) {
            if (destroyed) throw new Error('The pose controller was destroyed.');
            if (!poseNames.includes(name)) throw new Error(`Unknown pose: ${name}`);
            current = name;
            svg.dataset.currentPose = name;
            svg.setAttribute('aria-label', `eTap SRE chibi meerkat: ${name}`);
            applyExpression();
            startMotion();
            scheduleBlink();
            return api;
        }

        const changed = () => setPose(current);
        media.addEventListener('change', changed);
        const api = {
            setPose,
            getPose: () => current,
            setTalking(value) {
                talking = Boolean(value);
                applyExpression();
                startMotion();
                return api;
            },
            setMotion(value) {
                enabled = Boolean(value);
                startMotion();
                scheduleBlink();
                return api;
            },
            destroy() {
                if (destroyed) return;
                stopAnimations();
                clearTimeout(blinkTimer);
                clearTimeout(blinkRestoreTimer);
                clearInterval(talkTimer);
                media.removeEventListener('change', changed);
                destroyed = true;
            }
        };

        setPose(options.pose || 'idle');
        return api;
    }

    function create(svg, options = {}) {
        if (!svg) throw new Error('Pass the inline six-pose SVG.');
        if (svg.dataset.vectorMascot === 'true') return createVector(svg, options);
        const poses = Object.fromEntries(poseNames.map((name) => [name, svg.querySelector(`[data-pose="${name}"]`)]));
        if (Object.values(poses).some((pose) => !pose)) throw new Error('Pass the inline six-pose SVG.');

        const media = global.matchMedia('(prefers-reduced-motion: reduce)');
        let enabled = options.motion !== false;
        let talking = false;
        let current = 'idle';
        let destroyed = false;
        let animations = [];
        let blinkTimer;

        const stopAnimations = () => {
            animations.forEach((animation) => animation.cancel());
            animations = [];
            clearTimeout(blinkTimer);
        };

        const track = (animation) => {
            animations.push(animation);
            animation.onfinish = () => {
                animations = animations.filter((active) => active !== animation);
            };
            return animation;
        };

        const animate = (element, keyframes, timing) => {
            if (!element || typeof element.animate !== 'function') return;
            track(element.animate(keyframes, timing));
        };

        const part = (pose, name) => pose.querySelector(`[data-pivot][id$="-${name}"]`);
        const rotationFrames = (angles) => angles.map((angle, index) => ({
            transform: `rotate(${angle}deg)`,
            offset: index / (angles.length - 1),
            easing: 'ease-in-out'
        }));

        const startBlinking = (pose) => {
            const overlay = pose.querySelector('[data-blink-overlay]');
            if (!overlay) return;
            const blink = () => {
                if (destroyed || !enabled || media.matches || poses[current] !== pose) return;
                track(overlay.animate(
                    [{ opacity: 0 }, { opacity: 1, offset: 0.48 }, { opacity: 0 }],
                    { duration: 190, easing: 'ease-in-out' }
                ));
                blinkTimer = setTimeout(blink, 3400 + Math.random() * 2400);
            };
            blinkTimer = setTimeout(blink, 1600 + Math.random() * 1600);
        };

        const startMouth = (pose, name) => {
            // Keep the hand-drawn open expressions intact. Only animate the closed-mouth poses.
            if (!['idle', 'think'].includes(name)) return;
            const mouth = pose.querySelector('[data-mouth-overlay]');
            if (!mouth) return;
            mouth.setAttribute('opacity', '1');
            const path = mouth.querySelector('path');
            animate(path, [
                { transform: 'scaleY(.35)' },
                { transform: 'scaleY(.78)' },
                { transform: 'scaleY(.35)' }
            ], { duration: 520, iterations: Infinity, easing: 'ease-in-out' });
        };

        const startMotion = (pose, name) => {
            const root = pose.querySelector('[data-pose-root]');
            const head = part(pose, 'head');
            const tail = part(pose, 'tail');
            const armLeft = part(pose, 'arm-left');
            const armRight = part(pose, 'arm-right');
            const legLeft = part(pose, 'leg-left');
            const legRight = part(pose, 'leg-right');
            if (!root) return;

            const timing = { iterations: Infinity, easing: 'ease-in-out' };
            const rootLift = name === 'celebrate' ? 7 : name === 'walk' ? 3.5 : name === 'alert' ? 2 : 1.6;
            const rootDuration = name === 'walk' ? 900 : name === 'celebrate' ? 1250 : name === 'alert' ? 1700 : 4200;
            animate(root, [
                { transform: 'translateY(0px) scale(1, 1)', offset: 0 },
                { transform: `translateY(${-rootLift * .45}px) scale(1.006, 1.004)`, offset: .25 },
                { transform: `translateY(${-rootLift}px) scale(1.012, 1.008)`, offset: .5 },
                { transform: `translateY(${-rootLift * .45}px) scale(1.006, 1.004)`, offset: .75 },
                { transform: 'translateY(0px) scale(1, 1)', offset: 1 }
            ], { ...timing, duration: rootDuration });

            // The body and ID badge stay on the intact base art. The head, tail, arms,
            // and feet pivot independently; extra in-between poses soften each swing.
            const headTilt = name === 'think' ? 1.25 : name === 'alert' ? .7 : .9;
            animate(head, rotationFrames([-headTilt, -headTilt * .45, headTilt, headTilt * .35, -headTilt]), {
                ...timing,
                duration: name === 'alert' ? 1900 : name === 'think' ? 3700 : 4300
            });
            animate(tail, rotationFrames([-3, 0, 4.5, 1, -3]), {
                ...timing,
                duration: name === 'walk' ? 1050 : name === 'wave' ? 1250 : 1900
            });

            if (name === 'wave') {
                animate(armRight, rotationFrames([-4, 0, 5, 8, 5, 0, -4]), { ...timing, duration: 1250 });
                animate(armLeft, rotationFrames([-1.2, 0, 1.2, 0, -1.2]), { ...timing, duration: 2400 });
            } else if (name === 'walk') {
                animate(armLeft, rotationFrames([-4, -1, 3, 5, 2, -4]), { ...timing, duration: 900 });
                animate(armRight, rotationFrames([4, 1, -3, -5, -2, 4]), { ...timing, duration: 900 });
                animate(legLeft, rotationFrames([-5, -2, 3, 6, 2, -5]), { ...timing, duration: 900 });
                animate(legRight, rotationFrames([5, 2, -3, -6, -2, 5]), { ...timing, duration: 900 });
            } else if (name === 'celebrate') {
                animate(armLeft, rotationFrames([-5, -2, 4, 6, 3, -5]), { ...timing, duration: 900 });
                animate(armRight, rotationFrames([5, 2, -4, -6, -3, 5]), { ...timing, duration: 900 });
                animate(legLeft, rotationFrames([-2, 0, 3, 1, -2]), { ...timing, duration: 1250 });
                animate(legRight, rotationFrames([2, 0, -3, -1, 2]), { ...timing, duration: 1250 });
            } else if (name === 'think') {
                animate(armRight, rotationFrames([0, -1, -2, -1, 0]), { ...timing, duration: 2800 });
            } else if (name === 'alert') {
                animate(armRight, rotationFrames([0, -1, -2.5, -1, 0]), { ...timing, duration: 1500 });
            } else {
                animate(armLeft, rotationFrames([-1.4, -.5, 1, 1.4, 0, -1.4]), { ...timing, duration: 2600 });
                animate(armRight, rotationFrames([1.2, .4, -1, -1.2, 0, 1.2]), { ...timing, duration: 2600 });
                animate(legLeft, rotationFrames([-.6, 0, .6, 0, -.6]), { ...timing, duration: 3600 });
                animate(legRight, rotationFrames([.6, 0, -.6, 0, .6]), { ...timing, duration: 3600 });
            }
        };

        function setPose(name) {
            if (destroyed) throw new Error('The pose controller was destroyed.');
            if (!poseNames.includes(name)) throw new Error(`Unknown pose: ${name}`);
            const previousName = current;
            const previousPose = poses[previousName];
            stopAnimations();
            current = name;
            poseNames.forEach((poseName) => {
                poses[poseName].style.display = poseName === name || poseName === previousName ? '' : 'none';
                poses[poseName].style.opacity = '';
            });
            const pose = poses[name];
            if (name !== previousName && enabled && !media.matches && typeof pose.animate === 'function') {
                pose.style.opacity = '0';
                const fadeIn = pose.animate([{ opacity: 0 }, { opacity: 1 }], {
                    duration: 360,
                    easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
                    fill: 'forwards'
                });
                track(fadeIn);
                if (previousPose && previousPose !== pose && typeof previousPose.animate === 'function') {
                    const fadeOut = previousPose.animate([{ opacity: 1 }, { opacity: 0 }], {
                        duration: 360,
                        easing: 'cubic-bezier(0.4, 0, 1, 1)',
                        fill: 'forwards'
                    });
                    fadeOut.onfinish = () => {
                        previousPose.style.display = 'none';
                        previousPose.style.opacity = '';
                        fadeOut.cancel();
                        animations = animations.filter((animation) => animation !== fadeOut);
                    };
                    animations.push(fadeOut);
                }
                fadeIn.onfinish = () => {
                    pose.style.opacity = '';
                    fadeIn.cancel();
                    animations = animations.filter((animation) => animation !== fadeIn);
                };
            } else if (name !== previousName && previousPose) {
                previousPose.style.display = 'none';
            }
            svg.dataset.currentPose = name;
            svg.setAttribute('aria-label', `eTap SRE chibi meerkat: ${name}`);
            const mouth = pose.querySelector('[data-mouth-overlay]');
            if (mouth) mouth.setAttribute('opacity', '0');

            if (enabled && !media.matches) {
                startMotion(pose, name);
                startBlinking(pose);
                if (talking) startMouth(pose, name);
            }
            return api;
        }

        const changed = () => setPose(current);
        media.addEventListener('change', changed);
        const api = {
            setPose,
            getPose: () => current,
            setTalking(value) {
                talking = Boolean(value);
                return setPose(current);
            },
            setMotion(value) {
                enabled = Boolean(value);
                return setPose(current);
            },
            destroy() {
                if (destroyed) return;
                stopAnimations();
                media.removeEventListener('change', changed);
                destroyed = true;
            }
        };

        setPose(options.pose || 'idle');
        return api;
    }

    global.EtapChibiPoses = Object.freeze({ create, clone, poseNames: Object.freeze([...poseNames]) });
})(window);
