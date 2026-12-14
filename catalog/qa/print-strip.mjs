/**
 * Compose SVG drawings into one 360 dpi PNG strip for a label printer.
 *
 * The strip is 12mm tape: every drawing sits in an 11.4 x 10mm box fitted
 * contain-style, exactly the slot `calculateOptimalImageSize()` hands a drawing
 * on a 35mm label with no QR code, so the print is the real reproduction size.
 * Each group is introduced by a run of solid bars, one bar for the first group,
 * two for the second, and so on. Bars, not printed digits, because a digit small
 * enough to fit beside a 10mm drawing is exactly the thing under test.
 * With `stacked`, a group is columns of two cells, top and bottom, each at the
 * size above; a `trueSize` group places its SVGs at their own mm size instead.
 */
import { chromium } from 'playwright';
import sharp from 'sharp';

// Everything below is expressed in printer dots, with one CSS pixel standing for
// one dot, so the screenshot needs no rescaling. Laying the page out in CSS `mm`
// instead loses the tape height: 12mm is 45.35 CSS px, the viewport has to be a
// whole number, and the 12mm tape comes back 12.2mm tall.
export const DPI = 360;
const DOTS_PER_MM = DPI / 25.4;
const mm = (v) => v * DOTS_PER_MM;

// The image IS the printable area, with no white border of its own: the printer
// adds the tape margin itself, and a margin baked into the PNG would be added on
// top of that, shrinking every drawing below the size under test.
const SLOT_W_MM = 11.4; // what the app gives a drawing on a 35mm label
const SLOT_H_MM = 10; // printable height on 12mm tape, and the image height
const CELL_GAP_MM = 1.2;
const GROUP_GAP_MM = 3;
const BAR_W_MM = 0.7;
const BAR_H_MM = 4;
const BAR_GAP_MM = 0.6;
const PAIR_GAP_MM = 0.5; // least white between the two cells of a stacked column

/** Fit a drawing into the slot the same way the app does: contain, centred. */
function fitted(svgText) {
	const [, , w, h] = svgText
		.match(/viewBox="([^"]+)"/)[1]
		.trim()
		.split(/\s+/)
		.map(Number);
	const scale = Math.min(SLOT_W_MM / w, SLOT_H_MM / h);
	return { width: w * scale, height: h * scale };
}

/** An SVG sized in mm on its root element, placed unscaled. */
function trueSized(svgText) {
	const size = (attr) => {
		const m = svgText.match(new RegExp(`<svg[^>]*?\\s${attr}="([\\d.]+)mm"`));
		if (!m) throw new Error(`true-size cell has no ${attr} in mm`);
		return Number(m[1]);
	};
	return { width: size('width'), height: size('height') };
}

function inlined(svgText) {
	return svgText
		.replace(/<svg([^>]*?)width="[^"]*"/, '<svg$1')
		.replace(/<svg([^>]*?)height="[^"]*"/, '<svg$1');
}

/**
 * Top-left y in dots of the top and bottom cell of a column. The white left
 * over is split evenly, gap at least PAIR_GAP_MM; whole dots, so two equal
 * drawings land on the same dot phase in both rows.
 */
function stackedRows(top, bottom, heightDots, where) {
	const ht = mm(top.height);
	const hb = bottom ? mm(bottom.height) : 0;
	const minGap = bottom ? mm(PAIR_GAP_MM) : 0;
	const free = heightDots - ht - hb;
	if (free < minGap) {
		throw new Error(
			`${where}: cells ${top.height} + ${bottom?.height ?? 0} mm do not fit ` +
				`${SLOT_H_MM} mm with ${PAIR_GAP_MM} mm between them`
		);
	}
	const gap = bottom ? Math.max(minGap, free / 3) : 0;
	const margin = (free - gap) / 2;
	const topY = Math.floor(margin);
	const bottomY = Math.min(Math.ceil(heightDots - margin - hb), Math.floor(heightDots - hb));
	if (bottom && bottomY - topY - ht < minGap) {
		throw new Error(`${where}: less than ${PAIR_GAP_MM} mm between the cells`);
	}
	return [topY, bottomY];
}

/**
 * The stacked page: each group `{ bars, trueSize, columns: [{ top, bottom }] }`
 * holds SVG text per cell, `bottom` may be null. Placed absolutely, in dots.
 */
function stackedPage(groups) {
	const heightDots = Math.round(mm(SLOT_H_MM));
	const boxes = [];
	let x = 0;
	for (const [i, g] of groups.entries()) {
		for (let b = 0; b < g.bars; b++) {
			if (b) x += mm(BAR_GAP_MM);
			boxes.push({
				cls: 'bar',
				x,
				y: (heightDots - mm(BAR_H_MM)) / 2,
				w: mm(BAR_W_MM),
				h: mm(BAR_H_MM)
			});
			x += mm(BAR_W_MM);
		}
		for (const [j, col] of g.columns.entries()) {
			x += mm(j ? CELL_GAP_MM : GROUP_GAP_MM);
			const [top, bottom] = [col.top, col.bottom].map(
				(svg) => svg && { inline: inlined(svg), ...(g.trueSize ? trueSized(svg) : fitted(svg)) }
			);
			const colW = g.trueSize ? Math.max(top.width, bottom?.width ?? 0) : SLOT_W_MM;
			const ys = stackedRows(top, bottom, heightDots, `group ${i + 1} column ${j + 1}`);
			for (const [row, cell] of [top, bottom].entries()) {
				if (!cell) continue;
				boxes.push({
					cls: 'cell',
					x: x + (mm(colW) - mm(cell.width)) / 2,
					y: ys[row],
					w: mm(cell.width),
					h: mm(cell.height),
					inline: cell.inline,
					at: { group: i + 1, column: j + 1, row: row ? 'bottom' : 'top' }
				});
			}
			x += mm(colW);
		}
		if (i < groups.length - 1) x += mm(GROUP_GAP_MM);
	}

	const widthDots = Math.ceil(x);
	const html = `<style>
  html, body { margin: 0; padding: 0; background: #fff }
  body { position: relative; width: ${widthDots}px; height: ${heightDots}px; overflow: hidden }
  .bar, .cell { position: absolute }
  .bar { background: #000 }
  .cell svg { display: block; width: 100%; height: 100% }
</style>
<body>
${boxes
	.map(
		(b) =>
			`<div class="${b.cls}" style="left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px">${b.inline ?? ''}</div>`
	)
	.join('\n')}
</body>`;
	const round = (v) => Number(v.toFixed(2));
	const placed = boxes
		.filter((b) => b.at)
		.map((b) => ({ ...b.at, x: round(b.x), y: round(b.y), width: round(b.w), height: round(b.h) }));
	return { html, widthDots, heightDots, placed };
}

/**
 * Render `groups` (each `{ bars, svgs: [svgText, ...] }`, in order) into a PNG
 * at `out`; with `{ stacked: true }` the groups are as `stackedPage` takes them.
 * Returns the page HTML and what was written.
 */
export async function composeStrip(groups, out, { stacked = false } = {}) {
	if (stacked) {
		const { html, widthDots, heightDots, placed } = stackedPage(groups);
		const result = await renderPng(html, widthDots, heightDots, out);
		return { html, summary: { ...result, placed_dots: placed } };
	}
	let bodyWidthMm = 0;
	const laidOut = [];

	for (const [i, g] of groups.entries()) {
		const last = i === groups.length - 1;
		// One GROUP_GAP after the bars, one after the group — except the final group,
		// which ends flush with the image edge so the PNG carries no trailing white.
		let groupWidth =
			g.bars * BAR_W_MM + (g.bars - 1) * BAR_GAP_MM + GROUP_GAP_MM + (last ? 0 : GROUP_GAP_MM);
		const cells = [];
		for (const [j, svgText] of g.svgs.entries()) {
			const box = fitted(svgText);
			// Strip the outer width/height so CSS sizing wins; keep the viewBox.
			const inline = svgText
				.replace(/<svg([^>]*?)width="[^"]*"/, '<svg$1')
				.replace(/<svg([^>]*?)height="[^"]*"/, '<svg$1');
			cells.push({ inline, ...box });
			groupWidth += SLOT_W_MM + (j === g.svgs.length - 1 ? 0 : CELL_GAP_MM);
		}
		laidOut.push({ bars: g.bars, cells });
		bodyWidthMm += groupWidth;
	}

	const widthDots = Math.round(mm(bodyWidthMm));
	const heightDots = Math.round(mm(SLOT_H_MM));

	const html = `<style>
  html, body { margin: 0; padding: 0; background: #fff }
  body {
    width: ${widthDots}px;
    height: ${heightDots}px;
    display: flex;
    align-items: center;
    box-sizing: border-box;
  }
  .group { display: flex; align-items: center; margin-right: ${mm(GROUP_GAP_MM)}px }
  .group:last-child { margin-right: 0 }
  .bars { display: flex; align-items: center; margin-right: ${mm(GROUP_GAP_MM)}px }
  .bar {
    width: ${mm(BAR_W_MM)}px;
    height: ${mm(BAR_H_MM)}px;
    background: #000;
    margin-right: ${mm(BAR_GAP_MM)}px;
  }
  .bar:last-child { margin-right: 0 }
  .cell {
    width: ${mm(SLOT_W_MM)}px;
    height: ${mm(SLOT_H_MM)}px;
    margin-right: ${mm(CELL_GAP_MM)}px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .cell:last-child { margin-right: 0 }
  .cell svg { display: block }
</style>
<body>
${laidOut
	.map(
		(g) => `<div class="group">
  <div class="bars">${'<div class="bar"></div>'.repeat(g.bars)}</div>
  ${g.cells
		.map(
			(c) =>
				`<div class="cell"><div style="width:${mm(c.width)}px;height:${mm(c.height)}px">${c.inline}</div></div>`
		)
		.join('\n  ')}
</div>`
	)
	.join('\n')}
</body>`;

	return { html, summary: await renderPng(html, widthDots, heightDots, out) };
}

async function renderPng(html, widthDots, heightDots, out) {
	const browser = await chromium.launch();
	const page = await browser.newPage({
		viewport: { width: widthDots, height: heightDots },
		deviceScaleFactor: 1
	});
	await page.setContent(html);
	const shot = await page.screenshot({ omitBackground: false });
	await browser.close();

	// The layout ends flush, but a drawing whose aspect makes it height-bound sits
	// narrower than the 11.4mm cell, which would leave a white column at the right
	// edge. Crop to the ink so the image starts and ends on a printed dot.
	//
	// Columns only: the 10mm height is the app's slot, not padding, and a drawing
	// that does not fill it vertically is showing its own proportions.
	const { data, info } = await sharp(shot).raw().toBuffer({ resolveWithObject: true });
	let inkLeft = info.width;
	let inkRight = -1;
	for (let y = 0; y < info.height; y++) {
		for (let x = 0; x < info.width; x++) {
			if (data[(y * info.width + x) * info.channels] !== 255) {
				if (x < inkLeft) inkLeft = x;
				if (x > inkRight) inkRight = x;
			}
		}
	}
	if (inkRight < inkLeft) throw new Error('composed strip is blank');

	// Stamp the real resolution, so a print dialog places the strip at 1:1 instead
	// of assuming the PNG default of 72 dpi and blowing it up five times.
	await sharp(shot)
		.extract({ left: inkLeft, top: 0, width: inkRight - inkLeft + 1, height: info.height })
		.withMetadata({ density: DPI })
		.toFile(out);

	const meta = await sharp(out).metadata();
	return {
		out,
		dpi: meta.density,
		png_px: { width: meta.width, height: meta.height },
		png_mm: {
			width: Number(((meta.width / DPI) * 25.4).toFixed(1)),
			height: Number(((meta.height / DPI) * 25.4).toFixed(1))
		},
		trimmed_dots: { left: inkLeft, right: info.width - 1 - inkRight }
	};
}
