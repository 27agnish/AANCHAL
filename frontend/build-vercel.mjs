import { execSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.dirname(frontendDir);
const outDir = path.join(repoRoot, '.vercel_public');

const PORTALS = [
  'aanchal_landing_role_portal',
  'asha_worker',
  'booking',
  'hospital_operation_portal',
  'mother',
  'phc_doctor',
];

execSync('npm --prefix frontend run build', { cwd: repoRoot, stdio: 'inherit' });
execSync('npm --prefix maps run build', { cwd: repoRoot, stdio: 'inherit' });

fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(path.join(outDir, 'maps'), { recursive: true });

for (const portal of PORTALS) {
  fs.cpSync(path.join(frontendDir, portal), path.join(outDir, portal), { recursive: true });
}
fs.cpSync(path.join(frontendDir, 'shared'), path.join(outDir, 'shared'), { recursive: true });
for (const file of ['favicon.ico', 'favicon.svg']) {
  fs.cpSync(path.join(frontendDir, file), path.join(outDir, file));
}
fs.cpSync(path.join(repoRoot, 'maps', 'dist'), path.join(outDir, 'maps'), { recursive: true });
