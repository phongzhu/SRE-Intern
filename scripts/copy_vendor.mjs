import { copyFile, mkdir } from 'node:fs/promises';
await mkdir('frontend/static/vendor', { recursive: true });
await copyFile('node_modules/htmx.org/dist/htmx.min.js', 'frontend/static/vendor/htmx.min.js');
await copyFile('node_modules/chart.js/dist/chart.umd.js', 'frontend/static/vendor/chart.umd.js');
console.log('HTMX and Chart.js copied to local static assets.');
