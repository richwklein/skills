import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { checkSharpLock } from '../../.github/scripts/check-sharp-lock.mjs';

const before = JSON.parse(readFileSync(new URL('../../package-lock.json', import.meta.url)));
const nativePath = 'node_modules/@img/sharp-linuxmusl-x64';

test('accepts new versions and integrities across the native platform entries', () => {
  const after = structuredClone(before);
  for (const [path, entry] of Object.entries(after.packages)) {
    if (path.startsWith('node_modules/@img/sharp')) {
      entry.version = '100.0.0';
      entry.integrity = 'sha512-new';
    }
  }

  checkSharpLock(before, after);
});

test('rejects a dropped native platform entry', () => {
  const after = structuredClone(before);
  delete after.packages[nativePath];
  assert.throws(() => checkSharpLock(before, after), /Missing native package: .*sharp-linuxmusl-x64/);
});

test('rejects the npm 10 regression that strips libc from native entries', () => {
  const after = structuredClone(before);
  for (const entry of Object.values(after.packages)) {
    delete entry.libc;
  }

  assert.throws(() => checkSharpLock(before, after), /Changed native selector libc: .*sharp/);
});

for (const [selector, replacement] of Object.entries({
  cpu: ['arm64'],
  os: ['darwin'],
  libc: ['glibc'],
  optional: false,
})) {
  test(`rejects a changed ${selector} selector`, () => {
    const after = structuredClone(before);
    after.packages[nativePath][selector] = replacement;
    assert.throws(
      () => checkSharpLock(before, after),
      { message: `Changed native selector ${selector}: ${nativePath}` },
    );
  });
}
