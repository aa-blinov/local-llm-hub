// Draws the application icon and writes build/icon.icns, build/icon.png and a reference SVG.
//
//   npm run icons
//
// The palette and the rules are in DESIGN.md: the Gruvbox paper the panel paints itself on, one
// radius, the status line as the mark, no gradient, no shadow. The icon is code, not a picture:
// drawing it here keeps it in step with the palette. Node and zlib are enough, no dependency.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, '..');
const buildDir = path.join(repoRoot, 'build');

// Gruvbox light, as the panel uses it: the same four roles as the tokens the page paints with.
const GROUND = [0xfb, 0xf1, 0xc7, 255];
const LINE = [0xd5, 0xc4, 0xa1, 255];
const ACCENT = [0x45, 0x85, 0x88, 255];
const INK = [0x3c, 0x38, 0x36, 255];

// The macOS grid, in a 1024 canvas: the tile is 82.4 percent of it, the corner 22.4 percent of
// the tile. Every other number is measured from the tile, so the drawing scales.
const CANVAS = 1024;
const TILE = CANVAS * 0.824;
const LEFT = (CANVAS - TILE) / 2;
const CORNER = TILE * 0.2237;
const HAIRLINE = 2;

const DOT = TILE * 0.26;
const GAP = TILE * 0.085;
const WORD = TILE * 0.34;
const WORD_HEIGHT = TILE * 0.10;
const GROUP_LEFT = CANVAS / 2 - (DOT + GAP + WORD) / 2;
const CENTER = CANVAS / 2;

const clamp01 = (value) => Math.min(1, Math.max(0, value));

/** Signed distance to a rounded rectangle: negative inside. */
function tileDistance(x, y) {
  const half = TILE / 2;
  const qx = Math.abs(x - CENTER) - half + CORNER;
  const qy = Math.abs(y - CENTER) - half + CORNER;
  const outside = Math.hypot(Math.max(qx, 0), Math.max(qy, 0));
  const inside = Math.min(Math.max(qx, qy), 0);
  return outside + inside - CORNER;
}

/** Signed distance to the word bar, which is a capsule: a segment with rounded ends. */
function barDistance(x, y) {
  const halfWidth = WORD / 2 - WORD_HEIGHT / 2;
  const ax = GROUP_LEFT + DOT + GAP + WORD_HEIGHT / 2;
  const bx = ax + halfWidth * 2;
  const cy = CENTER;
  const t = clamp01((x - ax) / (bx - ax));
  const nearest = Math.hypot(x - (ax + (bx - ax) * t), y - cy);
  return nearest - WORD_HEIGHT / 2;
}

function blend(data, index, color, coverage) {
  if (coverage <= 0) return;
  const source = coverage;
  const target = (data[index + 3] / 255) * (1 - coverage);
  const out = source + target;
  if (out <= 0) return;
  for (let channel = 0; channel < 3; channel += 1) {
    data[index + channel] = Math.round((color[channel] * source + data[index + channel] * target) / out);
  }
  data[index + 3] = Math.round(out * 255);
}

function drawIcon(size) {
  const data = Buffer.alloc(size * size * 4);
  const scale = size / CANVAS;

  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const index = (y * size + x) * 4;
      const ux = x / scale;
      const uy = y / scale;

      const tile = tileDistance(ux, uy);
      blend(data, index, GROUND, clamp01(0.5 - tile * scale));

      // The hairline that separates panels, drawn inside the edge.
      const edge = clamp01((HAIRLINE - Math.abs(tile)) * scale * 0.5);
      blend(data, index, LINE, edge);

      // The mark: the panel's status line, a dot with the word beside it.
      const dot = Math.hypot(ux - (GROUP_LEFT + DOT / 2), uy - CENTER) - DOT / 2;
      blend(data, index, ACCENT, clamp01(0.5 - dot * scale));
      blend(data, index, INK, clamp01(0.5 - barDistance(ux, uy) * scale));
    }
  }
  return encodePng(size, size, data);
}

// The menu bar icon keeps the same status-line mark in monochrome template form: macOS recolours
// it for light and dark menu bars, so only the alpha channel carries the drawing.
function drawTrayIcon(size) {
  const data = Buffer.alloc(size * size * 4);
  const scale = size / 16;
  const dotX = 3.4;
  const dotY = 8;
  const dotRadius = 2.15;
  const halfHeight = 1.25;
  const barStart = 7.2 + halfHeight;
  const barEnd = 14.6 - halfHeight;
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const index = (y * size + x) * 4;
      const ux = (x + 0.5) / scale;
      const uy = (y + 0.5) / scale;
      const dot = Math.hypot(ux - dotX, uy - dotY) - dotRadius;
      const t = clamp01((ux - barStart) / (barEnd - barStart));
      const capsule = Math.hypot(ux - (barStart + (barEnd - barStart) * t), uy - dotY) - halfHeight;
      const coverage = clamp01(0.5 - Math.min(dot, capsule) * scale);
      data[index] = 0;
      data[index + 1] = 0;
      data[index + 2] = 0;
      data[index + 3] = Math.round(coverage * 255);
    }
  }
  return encodePng(size, size, data);
}

function encodePng(width, height, pixels) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8; // bit depth
  header[9] = 6; // RGBA
  const raw = Buffer.alloc((width * 4 + 1) * height);
  for (let y = 0; y < height; y += 1) {
    raw[y * (width * 4 + 1)] = 0; // no filter
    pixels.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4);
  }
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

function chunk(type, body) {
  const length = Buffer.alloc(4);
  length.writeUInt32BE(body.length, 0);
  const typed = Buffer.concat([Buffer.from(type, 'ascii'), body]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(typed) >>> 0, 0);
  return Buffer.concat([length, typed, crc]);
}

let table = null;
function crc32(buffer) {
  if (!table) {
    table = new Int32Array(256);
    for (let n = 0; n < 256; n += 1) {
      let c = n;
      for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c;
    }
  }
  let crc = -1;
  for (const byte of buffer) crc = (crc >>> 8) ^ table[(crc ^ byte) & 0xff];
  return crc ^ -1;
}

function createIcns(entries) {
  const parts = entries.map(({ type, data }) => {
    const head = Buffer.alloc(8);
    head.write(type, 0, 4, 'ascii');
    head.writeUInt32BE(data.length + 8, 4);
    return Buffer.concat([head, data]);
  });
  const body = Buffer.concat(parts);
  const head = Buffer.alloc(8);
  head.write('icns', 0, 4, 'ascii');
  head.writeUInt32BE(body.length + 8, 4);
  return Buffer.concat([head, body]);
}

// The SVG is a reference for whoever edits the drawing; the build uses the raster.
const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <rect x="${LEFT}" y="${LEFT}" width="${TILE}" height="${TILE}" rx="${CORNER}" fill="#fbf1c7" stroke="#d5c4a1" stroke-width="${HAIRLINE}"/>
  <circle cx="${GROUP_LEFT + DOT / 2}" cy="${CENTER}" r="${DOT / 2}" fill="#458588"/>
  <rect x="${GROUP_LEFT + DOT + GAP}" y="${CENTER - WORD_HEIGHT / 2}" width="${WORD}" height="${WORD_HEIGHT}" rx="${WORD_HEIGHT / 2}" fill="#3c3836"/>
</svg>
`;

const sizes = [16, 32, 64, 128, 256, 512, 1024];
const pngs = new Map(sizes.map((size) => [size, drawIcon(size)]));

fs.mkdirSync(buildDir, { recursive: true });
fs.writeFileSync(path.join(buildDir, 'icon.svg'), svg);
fs.writeFileSync(path.join(buildDir, 'icon.png'), pngs.get(1024));
fs.writeFileSync(path.join(buildDir, 'icon.icns'), createIcns([
  { type: 'icp4', data: pngs.get(16) },
  { type: 'icp5', data: pngs.get(32) },
  { type: 'icp6', data: pngs.get(64) },
  { type: 'ic07', data: pngs.get(128) },
  { type: 'ic08', data: pngs.get(256) },
  { type: 'ic09', data: pngs.get(512) },
  { type: 'ic10', data: pngs.get(1024) },
]));

// The menu bar template image: 16 px at 1x and 32 px at 2x beside it, read by electron/tray.cjs.
const electronDir = path.join(repoRoot, 'electron');
fs.writeFileSync(path.join(electronDir, 'trayTemplate.png'), drawTrayIcon(16));
fs.writeFileSync(path.join(electronDir, 'trayTemplate@2x.png'), drawTrayIcon(32));

console.log(`Generated build/icon.icns, build/icon.png, build/icon.svg and the menu bar template icons`);
