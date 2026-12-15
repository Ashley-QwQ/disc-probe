// A name used twice in one language's text lets the later entry replace the earlier one without any error:
// the "Choose file" button once showed the "No presets to export yet" message this way.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';

const source = readFileSync(new URL('../discprobe/web/home/presetio.js', import.meta.url), 'utf8');

test('each language uses every text name once', () => {
  const blocks = [...source.matchAll(/^  (zh|en): \{([\s\S]*?)^  \},?$/gm)];
  assert.deepEqual(blocks.map(m => m[1]), ['zh', 'en']);
  const names = blocks.map(([, , body]) => {
    const plain = body.replace(/`[^`]*`|'(?:\\.|[^'\\])*'|"[^"]*"/g, "''").replace(/\(\{[^}]*\}\)/g, '()').replace(/\?[^,:]*:/g, '?');
    return [...plain.matchAll(/(?:^|[,{])\s*([A-Za-z]\w*):/gm)].map(m => m[1]);
  });
  for (const list of names) {
    assert.ok(list.length > 40);
    assert.deepEqual(list.filter((name, i) => list.indexOf(name) !== i), []);
  }
});
