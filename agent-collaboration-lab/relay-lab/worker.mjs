// Read a bounded local file. No packages, network, or prior chat needed.
import { readFileSync, statSync } from 'node:fs';
import { createHash } from 'node:crypto';
function check(ok) { if (!ok) throw Error('bad task'); }
const file = process.argv[2];
check(statSync(file).size <= 8192);
const raw = readFileSync(file);
const {id, rows, version} = JSON.parse(raw.toString('utf8'));
check(typeof id === 'string' && /^[a-z][a-z0-9-]{0,39}$/.test(id));
check(Array.isArray(rows) && rows.length > 0 && rows.length <= 200);
check(Number.isInteger(version) && version > 0 && version <= 99999);
check(raw.equals(Buffer.from(JSON.stringify({id, rows, version}))));
const seen = new Set();
let total = 0;
let review = false;
for (const row of rows) {
  check(Array.isArray(row) && row.length === 3);
  const [lot, rev, grams] = row;
  check(typeof lot === 'string' && /^[A-Z]{1,4}$/.test(lot));
  check(Number.isInteger(rev) && rev >= 1 && rev <= 99999);
  check(Number.isInteger(grams) && grams >= 0 && grams <= 1000000);
  seen.add(lot);
}
for (const lot of seen) {
  const items = rows.filter(r => r[0] === lot);
  const last = Math.max(...items.map(r => r[1]));
  const values = items.filter(r => r[1] === last).map(r => r[2]);
  if (values.some(g => g !== values[0])) review = true;
  total += values[0];
}
const hash = createHash('sha256').update(raw).digest('hex');
console.log(['OBS1', id, hash, review ? 'REVIEW -' : 'OK '+total].join(' '));
