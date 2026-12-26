// Usage: node to-csv.mjs
// Converts participants.json to participants.csv
import { readFile, writeFile } from 'node:fs/promises';

// Nested values get a column each, such as user.address.city
function flatten(value, path = [], row = new Map()) {
	if (value !== null && typeof value === 'object') {
		for (const [key, child] of Object.entries(value)) flatten(child, [...path, key], row);
	} else {
		row.set(path.join('.'), value);
	}
	return row;
}
const quote = (value) => `"${String(value ?? '').replaceAll('"', '""')}"`;

const rows = JSON.parse(await readFile('participants.json', 'utf8')).map((row) => flatten(row));
const columns = [...new Set(rows.flatMap((row) => [...row.keys()]))];
const lines = [columns, ...rows.map((row) => columns.map((column) => row.get(column)))];

// The byte order mark (\uFEFF) tells Excel that the file is UTF-8
await writeFile('participants.csv', '\uFEFF' + lines.map((line) => line.map(quote).join(',') + '\r\n').join(''));
console.log(`Saved ${rows.length} rows to participants.csv`);
