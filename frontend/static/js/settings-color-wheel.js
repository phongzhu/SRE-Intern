(() => {
    const root = document.documentElement;
    const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

    function hslToRgb(hue, saturation, lightness) {
        const chroma = (1 - Math.abs(2 * lightness - 1)) * saturation;
        const segment = hue / 60;
        const secondary = chroma * (1 - Math.abs(segment % 2 - 1));
        const offset = lightness - chroma / 2;
        let rgb;
        if (segment < 1) rgb = [chroma, secondary, 0];
        else if (segment < 2) rgb = [secondary, chroma, 0];
        else if (segment < 3) rgb = [0, chroma, secondary];
        else if (segment < 4) rgb = [0, secondary, chroma];
        else if (segment < 5) rgb = [secondary, 0, chroma];
        else rgb = [chroma, 0, secondary];
        return rgb.map((part) => Math.round((part + offset) * 255));
    }

    function rgbToHsl(red, green, blue) {
        red /= 255; green /= 255; blue /= 255;
        const max = Math.max(red, green, blue);
        const min = Math.min(red, green, blue);
        const delta = max - min;
        let hue = 0;
        if (delta) {
            if (max === red) hue = 60 * (((green - blue) / delta) % 6);
            else if (max === green) hue = 60 * ((blue - red) / delta + 2);
            else hue = 60 * ((red - green) / delta + 4);
        }
        if (hue < 0) hue += 360;
        const lightness = (max + min) / 2;
        const saturation = delta ? delta / (1 - Math.abs(2 * lightness - 1)) : 0;
        return { hue, saturation, lightness };
    }

    const toHex = (rgb) => `#${rgb.map((part) => part.toString(16).padStart(2, '0')).join('')}`;
    const fromHex = (hex) => {
        if (!/^#[0-9a-f]{6}$/i.test(hex)) return null;
        return [1, 3, 5].map((index) => parseInt(hex.slice(index, index + 2), 16));
    };

    function drawWheel(canvas, hue, saturation) {
        const context = canvas.getContext('2d', { willReadFrequently: true });
        const size = canvas.width;
        const center = (size - 1) / 2;
        const radius = center - 2;
        const pixels = context.createImageData(size, size);
        for (let y = 0; y < size; y += 1) {
            for (let x = 0; x < size; x += 1) {
                const dx = x - center;
                const dy = y - center;
                const distance = Math.hypot(dx, dy);
                if (distance > radius) continue;
                const angle = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360;
                const sat = clamp(distance / radius, 0, 1);
                const rgb = hslToRgb(angle, sat, 0.5);
                const offset = (y * size + x) * 4;
                pixels.data[offset] = rgb[0];
                pixels.data[offset + 1] = rgb[1];
                pixels.data[offset + 2] = rgb[2];
                pixels.data[offset + 3] = 255;
            }
        }
        context.putImageData(pixels, 0, 0);
        const angle = hue * Math.PI / 180;
        const markerRadius = saturation * radius;
        const markerX = center + Math.cos(angle) * markerRadius;
        const markerY = center + Math.sin(angle) * markerRadius;
        context.beginPath();
        context.arc(markerX, markerY, 7, 0, Math.PI * 2);
        context.fillStyle = toHex(hslToRgb(hue, saturation, 0.5));
        context.fill();
        context.lineWidth = 3;
        context.strokeStyle = '#ffffff';
        context.stroke();
        context.lineWidth = 1;
        context.strokeStyle = '#293766';
        context.stroke();
        canvas.setAttribute('aria-valuenow', String(Math.round(hue)));
        canvas.setAttribute('aria-valuetext', `${Math.round(hue)} degrees hue, ${Math.round(saturation * 100)} percent saturation`);
    }

    document.querySelectorAll('[data-color-picker]').forEach((picker) => {
        const field = picker.dataset.colorField;
        const colorField = document.getElementById(`id_${field}`);
        const canvas = picker.querySelector('[data-color-wheel], canvas');
        const hexInput = picker.querySelector('[data-color-hex]');
        const lightnessInput = picker.querySelector('[data-color-lightness]');
        if (!field || !colorField || !canvas || !hexInput || !lightnessInput) return;
        const properties = {
            primary_color: '--brand-primary',
            secondary_color: '--brand-secondary',
            background_color: '--page-background',
        };
        const property = properties[field];
        if (!property) return;
        const initial = fromHex(colorField.value) || [41, 55, 102];
        const initialHsl = rgbToHsl(...initial);
        const state = { hue: initialHsl.hue, saturation: initialHsl.saturation, lightness: initialHsl.lightness };
        lightnessInput.value = String(Math.round(state.lightness * 100));

        const apply = () => {
            const color = toHex(hslToRgb(state.hue, state.saturation, state.lightness));
            colorField.value = color;
            hexInput.value = color;
            root.style.setProperty(property, color);
            colorField.dispatchEvent(new Event('input', { bubbles: true }));
            drawWheel(canvas, state.hue, state.saturation);
        };

        const setFromHex = () => {
            const rgb = fromHex(hexInput.value.trim());
            hexInput.setAttribute('aria-invalid', String(!rgb));
            if (!rgb) return;
            const hsl = rgbToHsl(...rgb);
            state.hue = hsl.hue;
            state.saturation = hsl.saturation;
            state.lightness = hsl.lightness;
            lightnessInput.value = String(Math.round(state.lightness * 100));
            colorField.value = toHex(rgb);
            root.style.setProperty(property, colorField.value);
            colorField.dispatchEvent(new Event('input', { bubbles: true }));
            drawWheel(canvas, state.hue, state.saturation);
        };

        const pickAt = (event) => {
            const bounds = canvas.getBoundingClientRect();
            const scaleX = canvas.width / bounds.width;
            const scaleY = canvas.height / bounds.height;
            const x = (event.clientX - bounds.left) * scaleX - canvas.width / 2;
            const y = (event.clientY - bounds.top) * scaleY - canvas.height / 2;
            const radius = canvas.width / 2 - 3;
            const distance = Math.min(Math.hypot(x, y), radius);
            if (state.lightness > 0.82 || state.lightness < 0.18) {
                state.lightness = 0.5;
                lightnessInput.value = '50';
            }
            state.hue = (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
            state.saturation = distance / radius;
            apply();
        };

        canvas.addEventListener('pointerdown', (event) => {
            canvas.setPointerCapture(event.pointerId);
            pickAt(event);
        });
        canvas.addEventListener('pointermove', (event) => {
            if (canvas.hasPointerCapture(event.pointerId)) pickAt(event);
        });
        canvas.addEventListener('keydown', (event) => {
            const step = event.shiftKey ? 10 : 2;
            if (['ArrowRight', 'ArrowLeft', 'ArrowUp', 'ArrowDown'].includes(event.key) && (state.lightness > 0.82 || state.lightness < 0.18)) {
                state.lightness = 0.5;
                lightnessInput.value = '50';
            }
            if (event.key === 'ArrowRight') state.hue = (state.hue + step) % 360;
            else if (event.key === 'ArrowLeft') state.hue = (state.hue - step + 360) % 360;
            else if (event.key === 'ArrowUp') state.saturation = clamp(state.saturation + 0.03, 0, 1);
            else if (event.key === 'ArrowDown') state.saturation = clamp(state.saturation - 0.03, 0, 1);
            else return;
            event.preventDefault();
            apply();
        });
        hexInput.addEventListener('input', setFromHex);
        lightnessInput.addEventListener('input', () => {
            state.lightness = Number(lightnessInput.value) / 100;
            apply();
        });
        drawWheel(canvas, state.hue, state.saturation);
        root.style.setProperty(property, colorField.value);
    });

    const themeMode = document.getElementById('id_theme_mode');
    if (themeMode) {
        const applyTheme = () => {
            root.dataset.theme = themeMode.value;
            document.body.dataset.theme = themeMode.value;
        };
        themeMode.addEventListener('input', applyTheme);
        themeMode.addEventListener('change', applyTheme);
        applyTheme();
    }
})();
