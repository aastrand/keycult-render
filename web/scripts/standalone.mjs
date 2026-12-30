import { readdir, readFile, writeFile } from 'node:fs/promises';
import { sep } from 'node:path';

const index = await readFile('dist/index.html', 'utf8');
let html = index;
const script = html.match(/<script type="module"[^>]+src="\/([^"]+)"><\/script>/);
const style = html.match(/<link rel="stylesheet"[^>]+href="\/([^"]+)">/);
if (!script || !style) throw new Error('Missing built JavaScript or stylesheet.');

const assets = [];
const kits = (await readdir('dist')).filter(file => /^caps-.*\.glb$/.test(file));
const sounds = (await readdir('dist/sounds', { recursive: true }))
  .filter(file => /\.(wav|mp3)$/.test(file)).map(file => file.split(sep).join('/'));
const mats = (await readdir('dist/mats')).filter(file => file.endsWith('.jpg'));
for (const [file, type] of [
  ['noire.glb', 'model/gltf-binary'], ['weave.png', 'image/png'], ['scene.json', 'application/json'],
  ...kits.map(file => [file, 'model/gltf-binary']),
  ...mats.map(file => [`mats/${file}`, 'image/jpeg']),
  ...sounds.map(file => [`sounds/${file}`, file.endsWith('.mp3') ? 'audio/mpeg' : 'audio/wav']),
]) {
  const data = await readFile(`dist/${file}`);
  assets.push(`<script type="application/octet-stream" data-asset="${file}" data-type="${type}">${data.toString('base64')}</script>`);
}
const code = await readFile(`dist/${script[1]}`, 'utf8');
const css = await readFile(`dist/${style[1]}`, 'utf8');
const notices = await readFile('dist/THIRD_PARTY_NOTICES.txt', 'utf8');
const soundNotices = await readFile('dist/sounds/LICENSE.txt', 'utf8');
const licenseText = `${notices}\n\n${soundNotices}`.replace(/<\/script/gi, '<\\/script');
html = html.replace(script[0], () => `<script type="module">
const studioAssetData = new Map(Array.from(document.querySelectorAll('script[data-asset]'),
  element => [element.dataset.asset, element]));
const studioAssetURLs = new Map();
globalThis.keycultAsset = name => {
  if (studioAssetURLs.has(name)) return studioAssetURLs.get(name);
  const element = studioAssetData.get(name);
  if (!element) return;
  const base64 = element.textContent;
  const bytes = Uint8Array.fromBase64?.(base64) ?? Uint8Array.from(atob(base64), c => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: element.dataset.type }));
  studioAssetURLs.set(name, url);
  studioAssetData.delete(name);
  element.remove();
  return url;
};
${code.replace(/<\/script/gi, '<\\/script')}
</script>`)
  .replace(style[0], () => `<style>${css}</style>`)
  .replace('</body>', () => `${assets.join('\n')}\n<script type="text/plain" id="third-party-notices">${licenseText}</script>\n</body>`);
await writeFile('dist/keycult-studio.html', html);

const localRedirect = `<script>
if (location.protocol === 'file:') {
  const offline = new URL('./keycult-studio.html', location.href);
  offline.search = location.search;
  offline.hash = location.hash;
  location.replace(offline);
}
</script>`;
await writeFile('dist/index.html', index.replace('<head>', `<head>\n    ${localRedirect}`));
