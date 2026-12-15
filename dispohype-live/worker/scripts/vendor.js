// Copies the pinned livekit-client browser build into public/vendor so the SDK
// is served from your own Worker (no third-party CDN at runtime).
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const pkgDir = join(here, '..', 'node_modules', 'livekit-client');
const version = JSON.parse(readFileSync(join(pkgDir, 'package.json'), 'utf8')).version;
const out = join(here, '..', '..', 'public', 'vendor');
mkdirSync(out, { recursive: true });
copyFileSync(join(pkgDir, 'dist', 'livekit-client.umd.js'), join(out, 'livekit-client.umd.js'));
console.log(`vendored livekit-client ${version} → public/vendor/livekit-client.umd.js`);
