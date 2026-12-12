import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { isDeepStrictEqual } from 'node:util';

export function checkSharpLock(before, after) {
  for (const [path, previous] of Object.entries(before.packages)) {
    if (!path.startsWith('node_modules/@img/sharp')) {
      continue;
    }

    const current = after.packages[path];
    if (!current) {
      throw new Error(`Missing native package: ${path}`);
    }

    for (const selector of ['cpu', 'os', 'libc', 'optional']) {
      if (!isDeepStrictEqual(previous[selector], current[selector])) {
        throw new Error(`Changed native selector ${selector}: ${path}`);
      }
    }
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , before, after] = process.argv;
  const readLock = (path) => JSON.parse(readFileSync(path, 'utf8'));
  checkSharpLock(readLock(before), readLock(after));
}
