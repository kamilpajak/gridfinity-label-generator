/**
 * The generated drawings the app can serve are the ones the catalog built.
 *
 * Catalog pytest does not run in CI, so this is the only check there that
 * `static/images/standards/*.svg` still matches `catalog/out/manifest.json`.
 */

import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

interface ManifestEntry {
	svg: string;
	sha256: string;
}

const MANIFEST_PATH = join(process.cwd(), 'catalog', 'out', 'manifest.json');
const SERVED_DIR = join(process.cwd(), 'static', 'images', 'standards');

const standards: Record<string, ManifestEntry> = JSON.parse(
	readFileSync(MANIFEST_PATH, 'utf8')
).standards;

describe('generated drawings served by the app', () => {
	it('has a manifest with drawings in it', () => {
		expect(Object.keys(standards).length).toBeGreaterThan(0);
	});

	it('serves every manifest drawing', () => {
		const missing = Object.entries(standards)
			.filter(([, entry]) => !existsSync(join(SERVED_DIR, entry.svg)))
			.map(([id, entry]) => `${id} -> ${entry.svg}`);

		expect(missing).toEqual([]);
	});

	it('serves each drawing byte-identical to the catalog build', () => {
		const stale = Object.entries(standards)
			.filter(([, entry]) => existsSync(join(SERVED_DIR, entry.svg)))
			.filter(([, entry]) => {
				const served = readFileSync(join(SERVED_DIR, entry.svg));
				return createHash('sha256').update(served).digest('hex') !== entry.sha256;
			})
			.map(([id, entry]) => `${id} -> ${entry.svg}`);

		expect(stale).toEqual([]);
	});
});
