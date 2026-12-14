/**
 * Compose the batch A print-test cells into one 360 dpi PNG, laid out by
 * print-strip.mjs in stacked columns: group n is introduced by n solid bars, and
 * each column holds the top and bottom cell index.json lists for it.
 *
 * Run after catalog/qa/print_test_batch_a.py:
 *     node catalog/qa/build-print-test-batch-a.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { composeStrip } from './print-strip.mjs';

const SRC = 'catalog/out/print-test/batch-a';

const index = JSON.parse(readFileSync(join(SRC, 'index.json'), 'utf8'));
const read = (cell) => cell && readFileSync(join(SRC, cell.svg), 'utf8');

const groups = index.groups.map((g) => ({
	bars: g.bars,
	trueSize: g.layout === 'true size',
	columns: g.columns.map((c) => ({ top: read(c.top), bottom: read(c.bottom) }))
}));
const { html, summary } = await composeStrip(groups, join(SRC, index.png), { stacked: true });
writeFileSync(join(SRC, index.png.replace(/\.png$/, '.html')), html, 'utf8');

const name = (cell) =>
	cell &&
	`${cell.drawing} (${cell.variant}${cell.shift_dots ? `, ${cell.shift_dots} dot down` : ''})`;
console.log(
	JSON.stringify(
		{
			...summary,
			groups: index.groups.map((g) => ({
				bars: g.bars,
				label: g.label,
				columns: g.columns.map((c) => [name(c.top), name(c.bottom)])
			}))
		},
		null,
		2
	)
);
