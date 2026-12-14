/**
 * Compose the pen-weight variants into one 360 dpi strip for a label printer,
 * laid out by print-strip.mjs. Each weight group is introduced by a run of solid
 * bars: one bar for the thinnest variant, one more for each heavier one.
 *
 * Run after catalog/qa/print_test_variants.py:
 *     node catalog/qa/build-print-test.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { composeStrip } from './print-strip.mjs';

const SRC = 'catalog/out/print-test';
const OUT = 'catalog/out/print-test/print-test-360dpi.png';

// Which of the rendered variants actually reach the tape. Everything the Python
// step produced stays on disk, so widening this costs no re-render.
//
// The 1.0-dot variant is left out: thin is the failure being walked away from,
// so testing thinner than today only confirms a direction already known.
const USE_FACTORS = [1.0, 1.33, 1.67, 2.0];
const USE_STANDARDS = ['din125', 'din127', 'din316', 'din7991', 'din936'];

const index = JSON.parse(readFileSync(join(SRC, 'index.json'), 'utf8'));
const factors = index.factors.filter((f) => USE_FACTORS.includes(f.factor));
const standards = index.standards.filter((s) => USE_STANDARDS.includes(s));

if (factors.length !== USE_FACTORS.length || standards.length !== USE_STANDARDS.length) {
	throw new Error(
		`index.json does not hold every requested variant: ` +
			`factors ${factors.length}/${USE_FACTORS.length}, ` +
			`standards ${standards.length}/${USE_STANDARDS.length}`
	);
}

const groups = factors.map((f, i) => ({
	bars: i + 1,
	dots: f.visible_dots,
	svgs: standards.map((sid) => readFileSync(join(SRC, `${sid}__${f.tag}.svg`), 'utf8'))
}));

const { html, summary } = await composeStrip(groups, OUT);
writeFileSync(join(SRC, 'print-test.html'), html, 'utf8');

console.log(
	JSON.stringify(
		{ ...summary, groups: groups.map((g) => ({ bars: g.bars, visible_dots: g.dots })) },
		null,
		2
	)
);
