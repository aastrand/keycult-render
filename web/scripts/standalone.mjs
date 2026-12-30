import { readdir, readFile, writeFile } from 'node:fs/promises';

const index = await readFile('dist/index.html', 'utf8');
let html = index;
const script = html.match(/<script type="module"[^>]+src="\/([^"]+)"><\/script>/);
const style = html.match(/<link rel="stylesheet"[^>]+href="\/([^"]+)">/);
if (!script || !style) throw new Error('Missing built JavaScript or stylesheet.');

const assets = {};
const sounds = (await readdir('dist/sounds')).filter(file => file.endsWith('.wav'));
const mats = (await readdir('dist/mats')).filter(file => file.endsWith('.jpg'));
for (const [file, type] of [
  ['noire.glb', 'model/gltf-binary'], ['weave.png', 'image/png'], ['scene.json', 'application/json'],
  ['caps-foundation.glb', 'model/gltf-binary'], ['caps-dualshot2.glb', 'model/gltf-binary'],
  ...mats.map(file => [`mats/${file}`, 'image/jpeg']),
  ...sounds.map(file => [`sounds/${file}`, 'audio/wav']),
]) {
  const data = await readFile(`dist/${file}`);
  assets[file] = `data:${type};base64,${data.toString('base64')}`;
}
const code = await readFile(`dist/${script[1]}`, 'utf8');
const css = await readFile(`dist/${style[1]}`, 'utf8');
html = html.replace(script[0], () => `<script type="module">
const studioAssetData = ${JSON.stringify(assets)};
globalThis.keycultAssets = Object.fromEntries(await Promise.all(
  Object.entries(studioAssetData).map(async ([name, data]) =>
    [name, URL.createObjectURL(await (await fetch(data)).blob())])
));
${code.replace(/<\/script/gi, '<\\/script')}
</script>`)
  .replace(style[0], () => `<style>${css}</style>`);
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
