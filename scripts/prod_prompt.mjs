// Build the production story-translation prompt, or parse a model reply the way
// production does, WITHOUT copying either into this repo.
//
//   AUDIOREL_BACKEND=~/Developer/cuentautor-full-stack/cuentautor-backend-unified \
//     node scripts/prod_prompt.mjs prompt < input.json   → {prompt, maxOutputTokens, sha}
//     node scripts/prod_prompt.mjs parse  < reply.txt    → parsed JSON, or {error}
//
// It loads src/genkit/literary-translation-flow.js from the backend checkout, swaps
// the Genkit client for a stub that refuses to call any model, and exports the
// functions production uses. The prompt text never touches this repo or its runs.
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const backend = process.env.AUDIOREL_BACKEND;
if (!backend) throw new Error('set AUDIOREL_BACKEND to cuentautor-backend-unified');
const flowPath = join(backend, 'src/genkit/literary-translation-flow.js');
const authorsPath = join(backend, 'src/config/literary-authors.json');
let src = readFileSync(flowPath, 'utf8');
const sha = createHash('sha256')
  .update(src).update(readFileSync(authorsPath)).digest('hex').slice(0, 12);

function swap(from, to) {  // every swap must hit exactly once, or the shim is lying
  const n = src.split(from).length - 1;
  if (n !== 1) throw new Error(`shim: expected 1 match, got ${n}: ${from}`);
  src = src.replace(from, to);
}
swap("import { z } from 'genkit';",
  `import { createRequire } from 'module';\nconst { z } = createRequire(${JSON.stringify(join(backend, 'package.json'))})('zod');`);
swap("import ai from './ai.js';",
  "const ai = { defineFlow: (_c, fn) => fn, generate: async () => { throw new Error('shim: no model calls'); } };");
swap('const __dirname = dirname(__filename);', `const __dirname = ${JSON.stringify(join(backend, 'src/genkit'))};`);
// Any other relative import (e.g. ../utils/translationLengthRatio.js, #3432) would
// resolve against the temp dir: point it at the backend file instead.
src = src.replace(/from '(\.{1,2}\/[^']+)'/g, (_m, rel) =>
  `from ${JSON.stringify(pathToFileURL(join(backend, 'src/genkit', rel)).href)}`);
if (/from '\.{1,2}\//.test(src)) throw new Error('shim: a relative import is left');
src += '\nexport { buildLiteraryPrompt, getAuthorForLanguage, getGlossaryForLanguage, parseGPTResponse };\n';

const tmp = join(mkdtempSync(join(tmpdir(), 'prodprompt-')), 'flow.mjs');
writeFileSync(tmp, src);
const m = await import(pathToFileURL(tmp).href);
const stdin = readFileSync(0, 'utf8');

if (process.argv[2] === 'prompt') {
  const input = JSON.parse(stdin);
  const prompt = m.buildLiteraryPrompt(input, m.getAuthorForLanguage(input.targetLang),
    m.getGlossaryForLanguage(input.targetLang));
  // Same max-token formula as the production flow.
  const chars = input.scenes.reduce((s, x) => s + (x.text?.length || 0), 0);
  const est = Math.ceil((Math.ceil(chars * 1.3) + input.scenes.length * 300 + 2000) / 4);
  process.stdout.write(JSON.stringify({ prompt, maxOutputTokens: Math.min(16000, Math.max(8000, est)), sha }));
} else if (process.argv[2] === 'parse') {
  try { process.stdout.write(JSON.stringify(m.parseGPTResponse(stdin))); }
  catch (e) { process.stdout.write(JSON.stringify({ error: String(e.message || e) })); }
} else {
  throw new Error('usage: prompt | parse');
}
