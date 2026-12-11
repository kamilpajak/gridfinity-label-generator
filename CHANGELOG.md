# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Sharper hardware drawings: 117 standards now use generated vector (SVG) technical drawings instead of the legacy raster images, so labels and thumbnails stay crisp at any print resolution. 21 of them get an illustration for the first time, among them the hexagon socket set screws ISO 4026–4029, the high hexagon nut ISO 4033, the prevailing torque nuts ISO 7041 and ISO 10512, and the hexalobular cheese head screw ISO 14579.
- Print-friendly drawings: all lines are pure black, since a label printer cannot reproduce the gray that hidden edges used to be drawn in, and the image is cropped to the drawing so it is not shrunk by a built-in margin. Line thickness is now set so that every fastener prints at the same weight, instead of large parts coming out hairline-thin.
- Label layout for 26 standards: the new drawings are narrower than the pictures they replace, so these labels no longer put the drawing across the top as a full-width band with both lines of text side by side underneath. The drawing now sits next to the text, the same way it does for every other standard. Affected are mostly long fasteners such as ISO 4014, DIN 609 and DIN 444.

## [3.1.1] - 2026-09-19

### Fixed

- Batch mode: adding a nut, washer or ring to the batch right after a screw no longer prints the screw's old length on the label. The preview already dropped it; the batch chip, the label list and the exported strip now do too.
- Exporting a nut, washer or ring PNG right after a screw no longer adds the screw's old length to the file name, for example `DIN125_M6.png` instead of `DIN125_M6x20mm.png`.
- Switching to a washer right after a fine-pitch screw no longer prints the old pitch on the label, in the preview and in the batch.

## [3.1.0] - 2026-08-04

### Fixed

- Searching for a standard works again. The production image was rebuilding the standards data without the maintainer data, which replaced every description with the bare standard number. Searching for words such as "wood", "countersunk" or "slotted" returned nothing, so the only way to find a fastener was to know its number. The image now ships the committed dataset.
- Hardware types are correct again. The same rebuild gave 90 of 235 standards a wrong type, so the form asked for a length for nuts, washers and rings such as the DIN 315 wing nut.
- Machine screws that were listed as self-tapping, and the type of DIN 2510, are corrected in the image mappings.

## [3.0.0] - 2026-07-04

This is the open-source debut of Gridfinity Label Generator, alongside a full visual redesign.

### Added

- Open source: the project is now open source under AGPL-3.0. Issues, ideas, and pull requests are welcome on GitHub.
- Feedback: the Feedback button now opens GitHub Discussions, where you can share ideas and see what others suggest.

### Changed

- Redesigned interface: a refreshed dark, two-pane layout with a live label preview as you type.
- Clearer export buttons: "Export Print-Ready PNG" for a single label, and "Export Batch (N) as a Single Strip" with a note that batch mode produces one continuous strip.

### Fixed

- Inputs no longer trigger the browser's autofill or autocomplete, so the Length, Note, and QR fields keep the dark theme (no white background or history dropdown).
- Batch mode: labels can be removed reliably after reordering them with the mouse.
- Batch mode: a general-item label can no longer be added while the form is empty.
- Accessibility and polish: keyboard focus is trapped inside dialogs and returns to the trigger on close, and animations respect the "reduce motion" system setting.

## [2.9.1] - 2026-02-18

### Fixed

- Text Clipping: Fixed an issue where text was cut off on the right side when exporting small labels with long text.

## [2.9.0] - 2026-01-21

### Added

- Smart Search: Find hardware standards using common terms like "hex nut", "allen", "torx", or "phillips" - the search automatically expands to official terminology (hexagon, socket, hexalobular, cross-recessed).
- Typo Tolerance: Search now handles minor spelling mistakes, so "hexagn" still finds "hexagon" and "philips" finds "phillips".

## [2.8.0] - 2026-01-09

### Improved

- Mobile Experience: Redesigned responsive layout with collapsible settings panel on mobile devices for better usability on smaller screens.

## [2.7.0] - 2026-01-08

### Improved

- Thread Size Selection: Automatically shows correct thread sizes based on hardware type - M-series for metric bolts, ST-series for sheet metal screws, and nominal diameters for wood screws.

## [2.6.0] - 2026-01-07

### Improved

- Standard Descriptions: More accurate and consistent descriptions sourced from official DIN Media database.

## [2.5.4] - 2026-01-06

### Fixed

- DIN 917: Corrected from "pipe plugs" to "hexagon cap nuts".
- DIN 6917: Corrected from "screws" to "square taper washers for I-sections".

## [2.5.3] - 2026-01-06

### Fixed

- Hardware Classifications: Corrected categories for DIN 444 (eye bolts), DIN 1478 (turnbuckles), and separated ISO 10509 (tapping screws) from DIN 6923 (flange nuts).

## [2.5.2] - 2026-01-06

### Fixed

- DIN 7997 Form Fields: Corrected internal classification to show wood screw fields instead of machine screw fields.

## [2.5.1] - 2026-01-06

### Added

- Standard Images: 49 new hardware images including DIN 7997 (wood screws), improving visual reference coverage.

### Fixed

- DIN 6916 Classification: Corrected from "screw" to "washer" (HV washer for structural bolting).

## [2.5.0] - 2026-01-06

### Added

- Small Imperial Sizes: Added #0 and #2 thread sizes for electronics and miniature hardware (Arduino, Raspberry Pi, sensors).

### Fixed

- Imperial Fractions: Batch mode now correctly handles fractional lengths like 1/4", 3/8", 1-1/2" instead of rounding to whole numbers.

## [2.4.0] - 2026-01-05

### Added

- What's New Section: Interactive changelog display showing recent updates with timeline visualization.

## [2.3.0] - 2026-01-05

### Added

- Custom Image Upload: Add your own logos or product images directly to labels. Supports PNG, JPG, and SVG formats with automatic compression.

## [2.2.0] - 2025-10-26

### Added

- Descriptive Filenames: Exported labels now use meaningful names based on content instead of generic labels.

## [2.1.0] - 2025-10-21

### Added

- Wood Screw Support: New hardware type with specialized field logic for wood screws and ring fasteners.
- Hardware Image Auto-Detection: Automatically fetch product images from supported suppliers with validation.

### Fixed

- Batch Mode Fields: Fixed mutual exclusion issues and field handling in batch mode.
- Placeholder Styling: Improved select field placeholder visibility across all modes.
- Infinite Loop: Fixed issue when clicking active ToggleGroup button.
- Browser Performance: Optimized rendering for Firefox and Safari.

## [2.0.1] - 2025-10-10

### Added

- Batch Processing: Generate multiple labels at once for organizing entire drawers quickly.
- Label Readability: Improved label layout and text rendering.

### Fixed

- Input Validation: Smoother and more responsive field validation.
- UI Consistency: Improved batch mode toggle behavior and visual feedback.

## [2.0.0] - 2025-08-25

### Added

- Hardware Types: Support for screws, bolts, nuts, washers, and more.
- QR Code Support: Add scannable QR codes to your labels for quick reference.
- Standards Database: Searchable ISO/DIN standard database with automatic field population.
- Real-time Preview: Instant label preview as you configure options.

### Improved

- Performance: Faster and more responsive interface.
