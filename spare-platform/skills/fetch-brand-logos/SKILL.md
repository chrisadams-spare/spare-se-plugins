---
name: fetch-brand-logos
description: >-
  Collect official company/brand logos and save them into a Google Drive folder
  as Spare-compatible image files (PNG or JPG — never SVG, which Spare does not
  accept). Use when the user says "get me the logo(s) for X", "download the
  <company> logo", "grab logos for these partners", "put these brand logos in my
  Drive folder", "build a demo logos folder", or is assembling brand/partner
  assets for a demo, deck, or the Spare platform. Handles finding the official
  source, downloading, converting/optimizing to PNG/JPG, uploading to Drive, and
  optionally replacing existing files.
---

# Fetch Brand Logos

Gather official brand logos and land them in a Google Drive folder as clean
PNG/JPG files ready for use in Spare (Spare does **not** accept SVG).

## Before starting — confirm scope
1. Which brands/companies and how many.
2. Destination Drive folder URL (or save locally if no Drive access).
3. Format/appearance — PNG (transparency) vs JPG (solid bg); light vs reverse.
4. Replace or add — should existing files be removed first.

## 1. Find the official source
Prefer: official press/media kit page -> Wikimedia Commons original file ->
company site header/footer image. Note brand colors (e.g. Uber Black #000000,
Lyft Pink #FF00BF).

## 2. Download via the browser (not curl)
Use the Claude-in-Chrome tools; fetch the asset inside the page with fetch().
Do not use shell curl/wget/python for URLs. Verify SVG byte length/SHA and
PNG signature (89 50 4E 47) / decode with PIL. If the user attaches their own
images, use those (they may be embedded in the transcript if the uploads
folder is empty).

## 3. Convert to PNG/JPG (Spare rejects SVG)
Rasterize SVG with cairosvg. Two-tone logos -> small palette PNG
(PIL quantize, optimize=True), keeps transparency and stays a few KB.
Gradients/photos -> JPG on a solid background. Name clearly: Uber-logo.png etc.

## 4. Upload to Drive — browser, not raw base64
Large base64 via the Drive connector gets truncated and fails. Preferred:
open the Drive folder in the browser, inject a hidden <input type="file">,
use file_upload to load the file(s) from the outputs folder, then dispatch
dragenter/dragover/drop with a DataTransfer onto Drive's drop zone.
Fallback (small files only): connector create_file with base64Content,
contentMimeType, disableConversionToGoogleType: true.

## 5. Replace existing files (only if asked)
Move old files to trash (recoverable 30 days); never hard-delete; only on
explicit instruction.

## 6. Verify
List the folder; confirm each file's name, type, and size; report the link
and anything trashed.

## Notes
Logos are trademarks — official/public sources only, cite each. This skill
packages the workflow; it doesn't change connector limits, so keep images
optimized and prefer the browser upload path.
