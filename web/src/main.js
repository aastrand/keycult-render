import './studio.css';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { makePhysics } from './physics.js';
import { bindHandling } from './handling.js';
import { lightStudio } from './lighting.js';
import { keyboardOcclusion } from './occlusion.js';
import { makeSound } from './sound.js';
import { reflectMat } from './reflection.js';
import { configureVariants } from './variants.js';

const asset = path => globalThis.keycultAsset?.(path) ??
  new URL(path, new URL(import.meta.env.BASE_URL, window.location.href)).href;
const ui = Object.fromEntries([...document.querySelectorAll('[id]')].map(element => [element.id, element]));
const query = new URLSearchParams(location.search);
const comparison = query.has('compare');
const compareOverhead = query.get('compare') === 'top';
document.documentElement.classList.toggle('comparison', comparison);

const PORTRAIT_FOV = 36;
const PORTRAIT_FILL = .84;
const SETTLE_MS = 2000;
const SETTLE_FRAMES = 60;
const PAN_MIN = new THREE.Vector3(-.45, 0, -.30);
const PAN_MAX = new THREE.Vector3(.45, .15, .15);
// An overloaded GPU can drop parts of a frame. Drawing a little later again
// keeps such a frame from staying on screen.
const REDRAWS = [150, 700];
const SCROLLING = new Set(['Space', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'PageUp', 'PageDown',
  'Home', 'End', 'Backspace', 'Quote', 'Slash']);
const HELP = {
  mouse: 'Type or click a key · drag an object to turn it, right-drag to move it, scroll while holding it to lift · drag the background to orbit · scroll to zoom',
  touch: 'Tap the keys · drag an object to turn it, use two fingers to move it, pinch while holding it to lift · drag the background to orbit, pinch to zoom',
};

// Some hosts won't serve .glb files to visitors, so the share build carries
// the same model as Base64 in a JSON file. See scripts/share.py.
async function loadModel(loader, name = 'noire') {
  if (!import.meta.env.VITE_MODEL_JSON) return loader.loadAsync(asset(`${name}.glb`));
  const response = await fetch(asset(name === 'noire' ? 'model.json' : `${name}.json`));
  if (!response.ok) throw new Error('Could not load the model.');
  const { glb } = await response.json();
  return loader.parseAsync(Uint8Array.from(atob(glb), c => c.charCodeAt(0)).buffer, '');
}

async function start() {
  const renderer = new THREE.WebGLRenderer({ canvas: ui.studio, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.32;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  // The lighting maps are drawn once at startup and die with the context.
  ui.studio.addEventListener('webglcontextrestored', () => location.reload());
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0);
  // Decode embedded textures as images. The default loader fetches blob URLs,
  // which hosts with a strict content security policy block.
  const models = new GLTFLoader().register(parser => {
    parser.textureLoader = new THREE.TextureLoader(parser.options.manager);
    return { name: 'image-textures' };
  });
  const [metadata, { scene: model }, normal] = await Promise.all([
    fetch(asset('scene.json')).then(response => {
      if (!response.ok) throw new Error('Could not load the scene data.');
      return response.json();
    }),
    loadModel(models),
    new THREE.TextureLoader().loadAsync(asset('weave.png')),
  ]);
  scene.add(model);
  const studio = lightStudio(scene, renderer, metadata.matCenterZ);

  function find(name) {
    let found;
    model.traverse(object => {
      if (object.userData.name === name || object.name === name) found = object;
    });
    if (!found) throw new Error(`Missing object ${name} in the Blender export.`);
    return found;
  }

  normal.wrapS = normal.wrapT = THREE.RepeatWrapping;
  normal.repeat.set(900 / .38, 400 / .38);
  normal.anisotropy = renderer.capabilities.getMaxAnisotropy();
  const occlusion = await keyboardOcclusion(renderer, find('Keyboard'));
  let steel;
  let mat;
  const tunedMaterials = new Set();
  model.traverse(mesh => {
    if (!mesh.isMesh) return;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    if (mesh.name.includes('stitching')) mesh.castShadow = false;
    for (const material of [mesh.material].flat()) {
      if (tunedMaterials.has(material)) continue;
      tunedMaterials.add(material);
      if (material.map) material.map.anisotropy = normal.anisotropy;
      if (material.name.includes('Disintegration printed textile')) {
        mat = mesh;
        material.normalMap = normal;
        material.normalScale.set(.66, .66);
        material.sheen = .10;
        material.sheenColor.setRGB(.24, .24, .24);
        material.color.multiplyScalar(.98);
        material.onBeforeCompile = shader => {
          shader.uniforms.rearView = studio.rearView;
          shader.fragmentShader = 'uniform float rearView;\n' + shader.fragmentShader.replace('#include <map_fragment>', `
            #include <map_fragment>
            diffuseColor.rgb += (0.0065 + 0.011 * rearView) * (1.0 - diffuseColor.rgb);
          `).replace('#include <opaque_fragment>', `
            outgoingLight *= 1.0 + 0.38 * rearView;
            #include <opaque_fragment>
          `);
        };
        material.needsUpdate = true;
      } else if (material.name.includes('CR-style black ABS')) {
        material.color.multiplyScalar(1.35);
        occlusion.shade(material, .8, { openTops: true });
        material.roughness = .62;
        material.envMap = scene.environment;
        material.envMapIntensity = 1.05;
      } else if (material.name.includes('satin black anodized')) {
        // Bead-blasted anodizing scatters more than the renderer's area lights imply.
        material.color.multiplyScalar(1.3);
        occlusion.shade(material, 1.2);
        material.roughness = .6;
        material.envMap = scene.environment;
        material.envMapIntensity = .84;
        material.specularIntensity = .62;
        occlusion.setDeckFinish(material.color, material.metalness);
      } else if (material.name.includes('Interior |')) {
        occlusion.shade(material, 2);
      } else if (material.name.includes('muted warm legends')) {
        material.color.multiplyScalar(1.22);
        material.emissive.copy(material.color);
        material.emissiveIntensity = .042;
      } else if (material.name.includes('Walnut |')) {
        material.color.setRGB(1.13, 1.22, 1.40);
      } else if (material.name.includes('mirror-polished stainless steel')) {
        steel = material;
      }
    }
  });
  if (!steel || !mat) throw new Error('The steel base or desk mat is missing from the Blender export.');
  const reflection = reflectMat(steel, mat.material.map, mat, studio, metadata, find('Wrist rest'));

  const records = [
    { mesh: find('Keyboard'), id: 'keyboard', label: 'Keyboard', ...metadata.keyboard },
    { mesh: find('Wrist rest'), id: 'rest', label: 'Wrist rest', ...metadata.rest },
  ];
  // Phones and tablets start silent, until the speaker is tapped.
  const sound = makeSound(asset, !matchMedia('(pointer: coarse)').matches);
  const heard = new THREE.Vector3();
  // Left and right follow the screen, whichever way the board is turned.
  const panOf = object => THREE.MathUtils.clamp(object.getWorldPosition(heard).project(camera).x * .6, -.8, .8);
  const physics = await makePhysics(records, metadata, {
    key: (kind, key, force, crowd) => sound.key(kind, key, force, panOf(key.object), crowd),
    impact: (kind, force, record, plate) =>
      sound.impact(kind, force, panOf(record.mesh), record.id, plate, record.bodySound),
    slide: (kind, strength, speed) => sound.slide(kind, strength, speed),
  });
  const view = compareOverhead ? metadata.overhead :
    query.get('compare') === 'rear' ? metadata.rear : metadata.camera;
  const camera = compareOverhead ? new THREE.OrthographicCamera(-1, 1, 1, -1, .018, 18) :
    new THREE.PerspectiveCamera(view.fov, 1, .018, 18);
  camera.position.fromArray(view.position);
  const orbit = new OrbitControls(camera, ui.studio);
  orbit.target.fromArray(view.target);
  orbit.enableDamping = true;
  orbit.zoomToCursor = false;
  orbit.minDistance = .18;
  orbit.maxDistance = 1.8;
  orbit.maxPolarAngle = Math.PI / 2 - .025;
  if (!comparison) camera.position.lerp(orbit.target, -.09);
  let dolly = 1;
  frameScreen();
  orbit.update();
  orbit.saveState();
  if (compareOverhead) {
    camera.position.fromArray(view.position);
    camera.up.set(0, 0, -1);
    camera.lookAt(...view.target);
  }

  // Narrow screens need a wider horizontal view. Widen the lens a little, then
  // step back, so a portrait phone doesn't get wide-angle distortion.
  function frameScreen() {
    if (compareOverhead) return;
    const aspect = ui.studio.clientWidth / ui.studio.clientHeight;
    const vertical = Math.tan(THREE.MathUtils.degToRad(view.fov / 2));
    const needed = vertical * Math.max(1, view.aspect / aspect);
    const lens = comparison ? needed : Math.min(needed, Math.tan(THREE.MathUtils.degToRad(PORTRAIT_FOV / 2)));
    camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(lens));
    const next = Math.max(1, needed / lens * PORTRAIT_FILL);
    orbit.maxDistance = 1.8 * next;
    const ratio = next / dolly;
    dolly = next;
    camera.position.sub(orbit.target).multiplyScalar(ratio).add(orbit.target);
    orbit.position0.sub(orbit.target0).multiplyScalar(ratio).add(orbit.target0);
  }

  function resize() {
    const { clientWidth: width, clientHeight: height } = ui.studio;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    if (compareOverhead) {
      camera.left = -view.width / 2;
      camera.right = -camera.left;
      camera.top = camera.right / camera.aspect;
      camera.bottom = -camera.top;
    } else {
      frameScreen();
    }
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();

  let flight = null;
  function flyTo(position, target) {
    flight = { now: performance.now(), from: camera.position.clone(), fromTarget: orbit.target.clone(), position, target };
  }
  orbit.addEventListener('start', () => { flight = null; });
  const heldKeys = new Set();
  const capOf = new Map(physics.keys.map(key => [key.code, key]));
  const jog = new THREE.Spherical();
  const offset = new THREE.Vector3();
  const handling = bindHandling(ui.studio, orbit, camera, records, physics, {
    begin: () => { flight = null; },
    // Double tap an object to look closer at that spot, or empty space to go home.
    focus: spot => {
      if (!spot) {
        flyTo(orbit.position0.clone(), orbit.target0.clone());
        return;
      }
      offset.copy(camera.position).sub(orbit.target);
      offset.setLength(Math.max(orbit.minDistance, Math.min(offset.length(), .36 * dolly)));
      flyTo(spot.clone().add(offset), spot.clone());
    },
  });

  const touch = matchMedia('(pointer: coarse)');
  const showHelp = () => { ui.help.textContent = touch.matches ? HELP.touch : HELP.mouse; };
  touch.addEventListener('change', showHelp);
  showHelp();
  ui.reset.onclick = event => {
    if (event.detail) ui.reset.blur();
    handling.clear();
    const now = performance.now();
    physics.beginReset(now);
    flyTo(orbit.position0.clone(), orbit.target0.clone());
  };

  window.addEventListener('keydown', event => {
    if (event.target.closest?.('#configuration')) return;
    // Shift with the arrows steers the camera. Everything else is typing.
    if (event.shiftKey && event.key.startsWith('Arrow')) {
      event.preventDefault();
      heldKeys.add(event.key);
      return;
    }
    const key = capOf.get(event.code);
    const onButton = event.target instanceof HTMLButtonElement;
    if (!key || (onButton && ['Space', 'Enter'].includes(event.code))) return;
    if (SCROLLING.has(event.code) && !event.ctrlKey && !event.metaKey) event.preventDefault();
    if (!event.repeat) physics.press(key, .42 + Math.random() * .26);
  });
  window.addEventListener('keyup', event => {
    heldKeys.delete(event.key);
    if (event.key === 'Shift') heldKeys.clear();
    if (capOf.has(event.code)) physics.lift(capOf.get(event.code));
  });
  window.addEventListener('blur', () => {
    heldKeys.clear();
    for (const key of physics.keys) physics.lift(key);
  });
  if (query.has('soundinfo') || query.has('ljudinfo')) {
    ui.help.hidden = true;
    ui.soundinfo.hidden = false;
    setInterval(() => { ui.soundinfo.textContent = sound.describe(); }, 300);
  }
  ui.sound.onclick = event => {
    if (event.detail) ui.sound.blur();
    sound.enabled = !sound.enabled;
    showSound();
  };
  function showSound() {
    ui.sound.title = sound.enabled ? 'Sound is on' : 'Sound is off';
    ui.sound.setAttribute('aria-pressed', sound.enabled);
  }
  showSound();

  let last = performance.now();
  const lastCamera = new THREE.Vector3(Infinity, Infinity, Infinity);
  let cameraChanged = true;
  if (!comparison) {
    configureVariants({
      panel: ui.configuration, summary: ui['build-summary'], status: ui['configuration-status'],
      model, records, mat, steel, scene, occlusion, reflection, sound,
      textureLoader: new THREE.TextureLoader(), loadKit: name => loadModel(models, `caps-${name}`),
      asset, redraw: () => { cameraChanged = true; }, registerKeyChildren: handling.registerKeyChildren,
    });
    ui.configuration.hidden = false;
  }
  let redraws = [];
  const lastPose = records.map(() => [new THREE.Vector3(Infinity, Infinity, Infinity), new THREE.Quaternion()]);
  window.addEventListener('resize', () => { cameraChanged = true; });
  function frame(now) {
    const dt = Math.min((now - last) / 1000, .05);
    last = now;
    if (heldKeys.size) flight = null;
    if (flight) {
      const t = THREE.MathUtils.smoothstep((now - flight.now) / 740, 0, 1);
      camera.position.copy(flight.from).lerp(flight.position, t);
      orbit.target.copy(flight.fromTarget).lerp(flight.target, t);
      if (t === 1) flight = null;
    } else if (!handling.held && heldKeys.size) {
      jog.setFromVector3(offset.copy(camera.position).sub(orbit.target));
      jog.theta += (Number(heldKeys.has('ArrowLeft')) - Number(heldKeys.has('ArrowRight'))) * dt * 1.65;
      jog.phi = THREE.MathUtils.clamp(jog.phi + (Number(heldKeys.has('ArrowDown')) -
        Number(heldKeys.has('ArrowUp'))) * dt * 1.45, .012, orbit.maxPolarAngle);
      camera.position.copy(orbit.target).add(offset.setFromSpherical(jog));
    }
    if (!compareOverhead && !handling.held) {
      // Panning stops at the edge of the mat, so the scene can't get lost.
      offset.copy(orbit.target).clamp(PAN_MIN, PAN_MAX).sub(orbit.target);
      orbit.target.add(offset);
      camera.position.add(offset);
      orbit.update();
    }
    const keysMoved = physics.update(dt, now);
    const motion = records.map(({mesh}, index) => {
      const [position, rotation] = lastPose[index];
      const moved = position.distanceToSquared(mesh.position) > 1e-12 ||
        1 - Math.abs(rotation.dot(mesh.quaternion)) > 1e-9;
      if (moved) {
        position.copy(mesh.position);
        rotation.copy(mesh.quaternion);
      }
      return moved;
    }).some(Boolean) || keysMoved;
    settleUntil ??= now + SETTLE_MS;
    const settling = now < settleUntil || settleFrames++ < SETTLE_FRAMES;
    const again = now > redraws[0];
    if (again) redraws.shift();
    if (again || settling || cameraChanged || motion || lastCamera.distanceToSquared(camera.position) > 1e-11) {
      if (cameraChanged || motion) redraws = REDRAWS.map(delay => now + delay);
      studio.follow(camera);
      scene.updateMatrixWorld();
      occlusion.update();
      reflection.update();
      renderer.render(scene, camera);
      lastCamera.copy(camera.position);
      cameraChanged = false;
    }
    if (!settling) document.documentElement.dataset.ready = 'true';
    if (!comparison || settling) requestAnimationFrame(frame);
  }

  // Some GPU drivers drop draws while shaders are still compiling. Because the
  // loop only draws on change, that would leave holes until the camera moved.
  await renderer.compileAsync(scene, camera);
  let settleUntil;
  let settleFrames = 0;
  if (import.meta.env.DEV) window.studio = { physics, camera, orbit, records, handling };
  ui.status.hidden = true;
  ui.controls.hidden = false;
  requestAnimationFrame(frame);
}

start().catch(error => {
  console.error(error);
  ui.status.textContent = error.message || 'Could not start the viewer.';
  document.documentElement.dataset.ready = 'error';
});
