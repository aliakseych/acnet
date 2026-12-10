// Renders the acnet.uz brand assets from brand/src/*.html via HyperFrames snapshot.
// Brand strings and colours come from config/botconfig.json; nothing is hardcoded here.
// Usage: node brand/build.mjs   (needs node 22+, ffmpeg, npx)
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, readdirSync, copyFileSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const BRAND = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(BRAND, '..');
const cfg = JSON.parse(readFileSync(join(ROOT, 'config/botconfig.json'), 'utf8'));
const HF = 'hyperframes@0.10.31';

const { brand, bot } = cfg;
const C = brand.colors;
const HEADING = brand.fonts.heading;
const BODY = brand.fonts.body;

const GOLD = C.gold;
const NAVY = C.navy;

// ---------- emblem: laurel wreath around an envelope (1024 viewBox) ----------
const CX = 512, CY = 540, R = 300;
const deg = (d) => (d * Math.PI) / 180;
const pt = (t) => [CX + R * Math.cos(deg(t)), CY + R * Math.sin(deg(t))];
const f1 = (n) => n.toFixed(1);

function laurelBranch() {
  const t0 = 118, t1 = 250, N = 9;
  const [x0, y0] = pt(t0);
  const [x1, y1] = pt(t1);
  let s = `<path d="M${f1(x0)} ${f1(y0)} A${R} ${R} 0 0 1 ${f1(x1)} ${f1(y1)}" fill="none" stroke="${GOLD}" stroke-width="9" stroke-linecap="round"/>`;
  for (let i = 0; i < N; i++) {
    const t = t0 + ((t1 - t0) * (i + 0.5)) / N;
    const [x, y] = pt(t);
    const phi = t + 90; // direction of travel along the branch
    for (const off of [-40, 40]) {
      const a = phi + off;
      const lx = x + 30 * Math.cos(deg(a));
      const ly = y + 30 * Math.sin(deg(a));
      s += `<ellipse cx="${f1(lx)}" cy="${f1(ly)}" rx="34" ry="12" transform="rotate(${f1(a)} ${f1(lx)} ${f1(ly)})" fill="${GOLD}"/>`;
    }
  }
  return s;
}

function emblem() {
  const branch = laurelBranch();
  return [
    `<g>${branch}</g>`,
    `<g transform="translate(1024 0) scale(-1 1)">${branch}</g>`,
    `<rect x="332" y="420" width="360" height="250" rx="16" fill="${C.parchment}"/>`,
    `<path d="M332 436 L512 572 L692 436" fill="none" stroke="${NAVY}" stroke-width="16" stroke-linejoin="round" stroke-linecap="round"/>`,
    `<path d="M336 666 L470 548 M688 666 L554 548" stroke="${NAVY}" stroke-width="7" opacity="0.3" fill="none"/>`,
  ].join('\n');
}

// Simplified mark for favicon / apple-touch: no laurel, bold envelope.
function simpleEmblem() {
  return [
    `<rect x="196" y="300" width="632" height="440" rx="48" fill="${C.parchment}"/>`,
    `<path d="M196 332 L512 592 L828 332" fill="none" stroke="${NAVY}" stroke-width="60" stroke-linejoin="round" stroke-linecap="round"/>`,
  ].join('\n');
}

// ---------- templating ----------
const fontFace = () => {
  const f = (fam, w, file) =>
    `@font-face{font-family:'${fam}';src:url('file://${join(BRAND, 'fonts', file)}') format('woff2');font-weight:${w};font-style:normal;}`;
  return [
    f(HEADING, 400, 'libertinus-serif-latin-400-normal.woff2'),
    f(HEADING, 700, 'libertinus-serif-latin-700-normal.woff2'),
    f(BODY, 400, 'inter-latin-400-normal.woff2'),
    f(BODY, 600, 'inter-latin-600-normal.woff2'),
  ].join('\n');
};

function fill(tpl, map) {
  let out = tpl;
  for (const [k, v] of Object.entries(map)) out = out.split(`{{${k}}}`).join(v);
  const left = out.match(/\{\{[A-Z_]+\}\}/g);
  if (left) throw new Error(`unfilled placeholders: ${left.join(' ')}`);
  return out;
}

const tmp = mkdtempSync(join(tmpdir(), 'acnet-brand-'));
const outDir = join(tmp, 'out');
mkdirSync(outDir, { recursive: true });

const base = {
  NAME: brand.name,
  SHORT_UZ: bot.short_description.uz,
  SHORT_EN: bot.short_description.en,
  HEADING_FONT: HEADING,
  BODY_FONT: BODY,
  NAVY: C.navy,
  INK: C.ink,
  PARCHMENT: C.parchment,
  GOLD: C.gold,
  BURGUNDY: C.burgundy,
  MUTED: C.muted,
  FONT_FACE: fontFace(),
};

// Render one HTML template to PNG via HyperFrames snapshot (single frame at t=0).
const DIMS = { banner: [1280, 400], og: [1200, 630], hero: [1200, 600] };
function snap(name, tpl, vars) {
  const dims = tpl === 'icon' ? [Number(vars.SIZE), Number(vars.SIZE)] : DIMS[tpl];
  const html = join(tmp, `${name}.html`);
  writeFileSync(html, fill(readFileSync(join(BRAND, 'src', `${tpl}.html`), 'utf8'), { ...base, ...vars }));
  const dir = join(outDir, name);
  mkdirSync(dir, { recursive: true });
  execFileSync('npx', ['-y', HF, 'snapshot', html, '--at', '0', '--no-end', '-o', dir, '--timeout', '60000'], {
    stdio: ['ignore', 'pipe', 'pipe'],
    timeout: 240000,
  });
  const png = readdirSync(dir).filter((f) => f.endsWith('.png')).sort()[0];
  if (!png) throw new Error(`no PNG produced for ${name}`);
  // snapshot captures the 1920x1080 stage; the page sits at the top-left, so crop to its size
  const cropped = join(tmp, `${name}.png`);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', join(dir, png), '-vf', `crop=${dims[0]}:${dims[1]}:0:0`,
    '-frames:v', '1', cropped], { stdio: 'inherit' });
  return cropped;
}

function ffmpegResize(src, w, h, dst) {
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', src, '-vf', `scale=${w}:${h}:flags=lanczos`,
    '-frames:v', '1', '-compression_level', '9', dst], { stdio: 'inherit' });
}

function place(src, dests) {
  for (const d of dests) {
    const abs = join(ROOT, d);
    mkdirSync(dirname(abs), { recursive: true });
    copyFileSync(src, abs);
    console.log('wrote', d);
  }
}

const WEB_BRAND = ['site/public/brand', 'webapp/public/brand'];
const webPaths = (name) => WEB_BRAND.map((d) => `${d}/${name}`);

// icon 1024 (square tile, full emblem; corners stay opaque because snapshot paints a white page)
const icon1024 = snap('icon-1024', 'icon', {
  SIZE: '1024', RADIUS: '0', INNER_RADIUS: '0', EMBLEM: emblem(),
});
place(icon1024, webPaths('icon.png'));
const icon512 = join(tmp, 'icon-512.png');
ffmpegResize(icon1024, 512, 512, icon512);
place(icon512, webPaths('icon-512.png'));

// bot profile photo 640 (square, full emblem; Telegram crops it to a circle)
const bot1024 = snap('bot-photo-1024', 'icon', {
  SIZE: '1024', RADIUS: '0', INNER_RADIUS: '0', EMBLEM: emblem(),
});
const bot640 = join(tmp, 'bot-photo.png');
ffmpegResize(bot1024, 640, 640, bot640);
place(bot640, ['backend/assets/bot-photo.png']);

// favicon 32 + apple-touch 180 from the simplified mark
const fav1024 = snap('favicon-1024', 'icon', {
  SIZE: '1024', RADIUS: '0', INNER_RADIUS: '0', EMBLEM: simpleEmblem(),
});
const fav32 = join(tmp, 'favicon-32.png');
ffmpegResize(fav1024, 32, 32, fav32);
place(fav32, webPaths('favicon-32.png'));
const apple1024 = snap('apple-1024', 'icon', {
  SIZE: '1024', RADIUS: '0', INNER_RADIUS: '0', EMBLEM: simpleEmblem(),
});
const apple180 = join(tmp, 'apple-touch-icon.png');
ffmpegResize(apple1024, 180, 180, apple180);
place(apple180, webPaths('apple-touch-icon.png'));

// favicon.svg (vector, same simplified mark)
const favSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">\n  <rect width="1024" height="1024" rx="200" fill="${NAVY}"/>\n  ${simpleEmblem()}\n</svg>\n`;
for (const d of WEB_BRAND) {
  writeFileSync(join(ROOT, d, 'favicon.svg'), favSvg);
  console.log('wrote', d, 'favicon.svg');
}

// banner 1280x400 (README + site)
const banner = snap('banner', 'banner', { EMBLEM: emblem() });
place(banner, ['misc/images/banner.png', 'site/public/brand/banner.png']);

// og 1200x630 (site + mini app share preview)
const og = snap('og', 'og', { EMBLEM: emblem() });
place(og, webPaths('og.png'));

// mini-app header/hero 1200x600
const hero = snap('hero', 'hero', { EMBLEM: emblem() });
place(hero, ['webapp/public/brand/hero.png']);

rmSync(tmp, { recursive: true, force: true });
console.log('done');
