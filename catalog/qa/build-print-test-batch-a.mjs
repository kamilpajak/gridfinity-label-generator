/**
 * Compose the batch A print-test cells into one 360 dpi PNG per strip, laid out
 * by print-strip.mjs: group n of a strip is introduced by n solid bars, and the
 * cells follow in the order index.json lists them.
 *
 * Run after catalog/qa/print_test_batch_a.py:
 *     node catalog/qa/build-print-test-batch-a.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { composeStrip } from './print-strip.mjs';

const SRC = 'catalog/out/print-test/batch-a';

const index = JSON.parse(readFileSync(join(SRC, 'index.json'), 'utf8'));
const report = [];

for (const strip of index.strips) {
	const groups = strip.groups.map((g) => ({
		bars: g.bars,
		svgs: g.cells.map((c) => readFileSync(join(SRC, c.svg), 'utf8'))
	}));
	const { html, summary } = await composeStrip(groups, join(SRC, strip.png));
	writeFileSync(join(SRC, strip.png.replace(/\.png$/, '.html')), html, 'utf8');
	report.push({
		strip: strip.id,
		title: strip.title,
		...summary,
		groups: strip.groups.map((g) => ({
			bars: g.bars,
			label: g.label,
			cells: g.cells.map((c) => c.drawing)
		}))
	});
}

console.log(JSON.stringify(report, null, 2));
