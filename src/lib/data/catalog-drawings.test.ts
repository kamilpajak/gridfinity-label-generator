/**
 * The generated drawings sit in `static/` but the app must not show them yet.
 *
 * Catalog pytest does not run in CI, so these are the only checks there that the
 * served SVGs are the ones the catalog built, and that no label can pick one up.
 */

import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { standards as shippedStandards } from './standards';

interface ManifestEntry {
	svg: string;
	sha256: string;
	family: string;
	ready: boolean;
}

const CATALOG_OUT_DIR = join(process.cwd(), 'catalog', 'out');
const DIMENSIONS_DIR = join(process.cwd(), 'catalog', 'dimensions');
const SERVED_DIR = join(process.cwd(), 'static', 'images', 'standards');
const STATIC_DIR = join(process.cwd(), 'static');
const IMAGE_MAPPINGS_PATH = join(process.cwd(), 'data', 'image-mappings.json');

// Hand copy of what `catalog/models/_registry.py` makes ready: CI runs no catalog pytest.
// Extend it in the change that adds a family to READY_THREADED_FAMILIES there.
const READY_FAMILIES = new Set([
	'countersunk_toothed_washer',
	'curved_washer',
	'flat_washer',
	'helical_spring_washer',
	'retaining_ring',
	'spherical_seating_washer',
	'square_hole_washer',
	'square_washer',
	'tab_washer',
	'toothed_lock_washer',
	'toothed_lock_washer_internal',
	'wave_washer',
	'wedge_lock_washer'
]);

const manifest: Record<string, ManifestEntry> = JSON.parse(
	readFileSync(join(CATALOG_OUT_DIR, 'manifest.json'), 'utf8')
).standards;

function sha256(path: string): string {
	return createHash('sha256').update(readFileSync(path)).digest('hex');
}

function staleEntries(directory: string): string[] {
	return Object.entries(manifest)
		.filter(([, entry]) => existsSync(join(directory, entry.svg)))
		.filter(([, entry]) => sha256(join(directory, entry.svg)) !== entry.sha256)
		.map(([id, entry]) => `${id} -> ${entry.svg}`);
}

describe('generated drawings served by the app', () => {
	it('lists every standard the catalog has dimensions for', () => {
		const dimensioned = readdirSync(DIMENSIONS_DIR)
			.filter((name) => name.endsWith('.json') && !name.startsWith('_'))
			.flatMap((name) => Object.keys(JSON.parse(readFileSync(join(DIMENSIONS_DIR, name), 'utf8'))))
			.sort();

		expect(Object.keys(manifest).sort()).toEqual(dimensioned);
	});

	it('serves exactly the drawings the manifest lists', () => {
		const listed = [...new Set(Object.values(manifest).map((entry) => entry.svg))].sort();
		const served = readdirSync(SERVED_DIR)
			.filter((name) => name.endsWith('.svg'))
			.sort();

		expect(listed.length).toBeGreaterThan(0);
		expect(served).toEqual(listed);
	});

	it('serves each drawing byte-identical to the manifest', () => {
		expect(staleEntries(SERVED_DIR)).toEqual([]);
	});

	it('keeps the catalog build output byte-identical to the manifest', () => {
		expect(staleEntries(CATALOG_OUT_DIR)).toEqual([]);
	});

	it('marks exactly the entries of the ready families as ready', () => {
		const wrong = Object.entries(manifest)
			.filter(([, entry]) => entry.ready !== READY_FAMILIES.has(entry.family))
			.map(([id, entry]) => `${id} (${entry.family}): ${entry.ready}`);

		expect(Object.keys(manifest).length).toBeGreaterThan(0);
		expect(wrong).toEqual([]);
	});

	it('has a drawing for every family it expects to be ready', () => {
		const drawn = new Set(Object.values(manifest).map((entry) => entry.family));

		expect([...READY_FAMILIES].filter((family) => !drawn.has(family))).toEqual([]);
	});
});

describe('generated drawings stay out of the labels', () => {
	// label-renderer.ts and standard-image.svelte swap `x.png` for `x.svg` when that file is served.
	it('has no served SVG named like a shipped standard image', () => {
		const shadowed = shippedStandards
			.map((standard) => standard.image)
			.filter((image): image is string => image !== undefined)
			.filter((image) => existsSync(join(STATIC_DIR, image.replace(/\.[^.]+$/, '.svg'))));

		expect(shadowed).toEqual([]);
	});

	// Nothing in the catalog tooling writes this file any more. The test stays as the guard:
	// `pnpm standards:build` would ship an SVG that reached it.
	it('has no SVG in the image mappings the standards are built from', () => {
		const mappings: Record<string, { image?: string }> = JSON.parse(
			readFileSync(IMAGE_MAPPINGS_PATH, 'utf8')
		);
		const repointed = Object.entries(mappings)
			.filter(([, entry]) => entry.image?.endsWith('.svg'))
			.map(([id]) => id);

		expect(repointed).toEqual([]);
	});
});
