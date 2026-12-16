import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../src/llm_hub/static/app/', import.meta.url));
const textExtensions = new Set(['.js', '.css', '.html', '.svg', '.json']);

function normalize(folder) {
  for (const entry of readdirSync(folder, { withFileTypes: true })) {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) {
      normalize(path);
      continue;
    }
    if (!textExtensions.has(extname(entry.name))) continue;
    const before = readFileSync(path, 'utf8');
    const trimmed = before.replace(/[\t ]+$/gm, '').replace(/\n*$/, '');
    const after = trimmed + '\n';
    if (after !== before) writeFileSync(path, after);
  }
}

normalize(root);
