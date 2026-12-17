/**
 * Compose the batch A print-test cells into one 360 dpi PNG, laid out by
 * print-strip.mjs in one row: group n is introduced by n solid bars, and each
 * column holds one cell, at the size and top index.json gives it.
 *
 * Run after catalog/qa/print_test_batch_a.py:
 *     node catalog/qa/build-print-test-batch-a.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { composeStrip } from './print-strip.mjs';

const SRC = 'catalog/out/print-test/batch-a';

const index = JSON.parse(readFileSync(join(SRC, 'index.json'), 'utf8'));

const groups = index.groups.map((g) => ({
	bars: g.bars,
	trueSize: g.layout === 'true size',
	cells: g.cells.map((c) => ({
		svg: readFileSync(join(SRC, c.svg), 'utf8'),
		sizeMm: c.size_mm,
		topDots: c.top_dots
	}))
}));
const { html, summary } = await composeStrip(groups, join(SRC, index.png), { placed: true });
writeFileSync(join(SRC, index.png.replace(/\.png$/, '.html')), html, 'utf8');

const name = (cell) =>
	`${cell.drawing} (${cell.variant}${cell.shift_dots ? `, ${cell.shift_dots} dot down` : ''})`;
console.log(
	JSON.stringify(
		{
			...summary,
			groups: index.groups.map((g) => ({
				bars: g.bars,
				label: g.label,
				cells: g.cells.map(name)
			}))
		},
		null,
		2
	)
);
