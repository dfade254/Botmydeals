// Packages the always-on part for AWS Lambda → dist/lambda.zip
// Contents: lambda.mjs, src/, public/ (player script, livekit-client, test pages).
import { cpSync, mkdirSync, rmSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = join(root, 'dist', 'lambda');
rmSync(join(root, 'dist'), { recursive: true, force: true });
mkdirSync(out, { recursive: true });

const lk = join(root, 'node_modules', 'livekit-client');
if (!existsSync(lk)) throw new Error('run "npm install" first');
cpSync(join(root, 'lambda.mjs'), join(out, 'lambda.mjs'));
cpSync(join(root, 'src'), join(out, 'src'), { recursive: true });
cpSync(join(root, '..', 'public'), join(out, 'public'), { recursive: true });
mkdirSync(join(out, 'public', 'vendor'), { recursive: true });
cpSync(join(lk, 'dist', 'livekit-client.umd.js'), join(out, 'public', 'vendor', 'livekit-client.umd.js'));
writeFileSync(join(out, 'package.json'), JSON.stringify({ type: 'module' }));

execFileSync('zip', ['-qr', join(root, 'dist', 'lambda.zip'), '.'], { cwd: out });
const v = JSON.parse(readFileSync(join(lk, 'package.json'), 'utf8')).version;
console.log(`built dist/lambda.zip (livekit-client ${v})`);
