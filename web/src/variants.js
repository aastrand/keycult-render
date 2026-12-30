import * as THREE from 'three';
import { SWITCH_PRESETS } from './sound.js';

const aluminum = {
  black: ['Ano Black', '#18191b'], gold: ['Ano Dark Gold', '#584227'],
  blue: ['Ano Blue', '#0d48c5'], red: ['Ano Red', '#c80819'],
  silver: ['Ano Silver', '#c8cbd0'], white: ['Coated White', '#e7e5df'],
  purple: ['Ano Purple', '#603283'], orange: ['Ano Orange', '#d96314'],
  teal: ['Ano Dark Teal', '#075c60'],
};
const bare = {
  steel: ['Stainless Steel · Mirror', '#ceced0', .065],
  brass: ['Brass · Clear Coat', '#c2a778', .53],
  copper: ['Copper · Clear Coat', '#c78266', .56],
};
const feetColours = { black: 'Black', grey: 'Grey', white: 'White' };

const options = {
  switch: SWITCH_PRESETS,
  kit: { noire: 'GMK Noire', foundation: 'GMK Foundation', dualshot2: 'GMK Dualshot 2',
    botanical: 'GMK Botanical 2', striker: 'GMK Striker 2',
    oblivion: 'GMK Oblivion v3.1 Git Base', '80082': 'GMK 8008 2 Standard',
    metropolis: 'GMK Metropolis R2', wob: 'GMK WoB', bow: 'GMK Minimal 2 (BoW)' },
  mat: { disintegration: 'Noire Disintegration', diffraction: 'Noire Diffraction',
    'git-branches': 'Git Branches', 'hilbert-dark': 'Hilbert Dark',
    'botanical-dark': 'Botanical Dark', 'botanical-light': 'Botanical Light',
    'dualshot-meka': 'Dualshot Meka', 'dualshot-console': 'Dualshot Console',
    'geo-8008': 'Geo 8008', 'geo-bl00': 'Geo BL00', 'hypno-8008': 'Hypno 8008', 'hypno-bl00': 'Hypno BL00',
    'metropolis-standard': 'Metropolis Standard', 'metropolis-midnight': 'Metropolis Midnight',
    'hexagon-light': 'Hexagon Light',
    godspeed: 'Godspeed v2 Dark', nasa: 'NASA White Logotype', mizu: 'Mizu Full Moon',
    'solid-black': 'Black', 'solid-white': 'White', 'solid-beige': 'Beige', 'solid-grey': 'Grey' },
  top: ['black', 'gold', 'blue', 'red', 'silver', 'white'],
  bottom: ['steel', 'brass', 'copper', 'black', 'blue', 'purple', 'orange', 'red', 'teal'],
  pattern: { plain: 'Plain', horizontal: 'Horizontal', vertical: 'Vertical', envelope: 'Envelope' },
  base: { walnut: 'Walnut', pc: 'Frosted Polycarbonate' },
  bar: ['black', 'red', 'purple', 'white', 'steel', 'brass', 'copper'],
  keyboardFeet: feetColours,
  restFeet: feetColours,
};
const matGroups = [
  ['Noire', ['disintegration', 'diffraction']],
  ['Oblivion', ['git-branches', 'hilbert-dark']],
  ['Botanical', ['botanical-dark', 'botanical-light']],
  ['Dualshot', ['dualshot-meka', 'dualshot-console']],
  ['80082', ['geo-8008', 'geo-bl00', 'hypno-8008', 'hypno-bl00']],
  ['Metropolis', ['metropolis-standard', 'metropolis-midnight']],
  ['Solids', ['solid-black', 'solid-white', 'solid-beige', 'solid-grey']],
  ['Other', ['hexagon-light', 'godspeed', 'nasa', 'mizu']],
];
const solidMats = {
  'solid-black': 0x171719, 'solid-white': 0xf5f5f5,
  'solid-beige': 0xcbbba1, 'solid-grey': 0x78797b,
};
const byMesh = object => object.userData.name ?? object.name;
const anodized = key => aluminum[key]?.[1];

function tuneFinish(material, value, original, environment, underside = false) {
  if (original.isMeshPhysicalMaterial) material.copy(original);
  else {
    THREE.MeshStandardMaterial.prototype.copy.call(material, original);
    material.defines = { STANDARD: '', PHYSICAL: '' };
  }
  material.clearcoat = 0;
  material.clearcoatRoughness = .33;
  if (value === 'black' && original.name.startsWith('Bar |')) return;
  if (value in bare) {
    const [, color, roughness] = bare[value];
    material.color.set(color);
    material.roughness = roughness;
    material.metalness = .92;
    material.envMap = environment;
    material.envMapIntensity = .94;
    if (value !== 'steel') {
      material.clearcoat = .18;
      material.clearcoatRoughness = .44;
    }
  } else {
    material.color.set(anodized(value));
    material.roughness = value === 'white' ? .61 : underside ? .67 : .42;
    material.metalness = value === 'white' ? .04 : underside ? .55 : .74;
    material.envMap = environment;
    material.envMapIntensity = underside ? .60 : .90;
  }
}

function augment(material, configure) {
  const prior = material.onBeforeCompile;
  material.onBeforeCompile = shader => {
    prior(shader);
    configure(shader);
  };
  material.customProgramCacheKey = () => 'keycult-' + material.name;
  material.needsUpdate = true;
}

function milling(material, pattern) {
  augment(material, shader => {
    shader.uniforms.millPattern = pattern;
    shader.vertexShader = 'varying vec3 millLocal;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\nmillLocal = position;');
    shader.fragmentShader = `
      varying vec3 millLocal;
      uniform int millPattern;

      // Wide cutter passes and much finer arced tool marks within each pass.
      vec2 cutPass(vec2 uv) {
        float pass = uv.x / 0.0176;
        float edge = fract(pass) - 0.5;
        float track = uv.y / 0.00155 + 3.4 * edge * edge;
        float filtered = 1.0 - smoothstep(0.28, 0.80, fwidth(track));
        float fine = cos(track * 6.2831853) * filtered * (0.25 + 0.75 * cos(edge * 3.1415927));
        float band = -cos(pass * 6.2831853);
        return vec2(0.000085 * band + 0.000016 * fine, 0.052 * band + 0.025 * fine);
      }
    ` +
      shader.fragmentShader.replace('#include <map_fragment>', `
        #include <map_fragment>
        vec2 p = vec2(millLocal.x, millLocal.z + 0.0715);
        vec2 mill = vec2(0.0);
        if (millPattern == 1) mill = cutPass(p.yx);
        else if (millPattern == 2) mill = cutPass(p);
        else if (millPattern == 3) {
          vec2 uv = vec2(p.x + p.y, p.x - p.y) * 0.7071068;
          vec2 diagonalA = cutPass(uv);
          vec2 diagonalB = cutPass(uv.yx);
          float blend = smoothstep(-0.002, 0.002, p.x + 0.16 * p.y);
          float overlap = 1.0 - smoothstep(0.94, 1.0, abs(p.x) / 0.089 + abs(p.y + 0.014) / 0.112);
          vec2 woven = 0.72 * (diagonalA + diagonalB);
          mill = mix(mix(diagonalA, diagonalB, blend), woven, overlap * 0.86);
        }
        diffuseColor.rgb *= 1.0 + mill.y;
      `).replace('#include <roughnessmap_fragment>', `
        #include <roughnessmap_fragment>
        if (millPattern != 0) roughnessFactor *= 0.94 + 0.95 * mill.y;
      `).replace('#include <normal_fragment_maps>', `
        #include <normal_fragment_maps>
        if (millPattern != 0) {
          vec3 q = -vViewPosition;
          vec3 a = cross(dFdy(q), normal), b = cross(normal, dFdx(q));
          float d = dot(dFdx(q), a);
          vec3 gradient = sign(d) * (dFdx(mill.x) * a + dFdy(mill.x) * b);
          normal = normalize(max(abs(d), 1e-12) * normal - gradient);
        }
      `);
  });
}

function meshesWith(root, name) {
  const result = [];
  root.traverse(mesh => { if (mesh.isMesh && mesh.material.name.includes(name)) result.push(mesh); });
  return result;
}

const keyPosition = mesh => `${Math.round(mesh.position.x * 100000)}:${Math.round(mesh.position.z * 100000)}`;
function keyedMeshes(scene) {
  const result = new Map();
  scene.traverse(mesh => {
    if (mesh.isMesh && /^Key[ _]/.test(byMesh(mesh))) result.set(keyPosition(mesh), mesh);
  });
  return result;
}

export function configureVariants({ panel, summary, status, model, records, mat, steel, scene, occlusion, sound,
  reflection, textureLoader, loadKit, asset, redraw, registerKeyChildren }) {
  const values = {};
  const fields = {};
  for (const select of panel.querySelectorAll('select')) {
    const key = select.name;
    fields[key] = select;
    if (key === 'mat') {
      for (const [label, ids] of matGroups) {
        const group = document.createElement('optgroup');
        group.label = label;
        group.append(...ids.map(id => new Option(options.mat[id], id)));
        select.append(group);
      }
      values[key] = select.value;
      continue;
    }
    const entries = Array.isArray(options[key])
      ? options[key].map(id => [id, (bare[id] ?? aluminum[id])[0] +
        (key === 'bottom' && id in aluminum ? ' · Aluminium' : '')])
      : Object.entries(options[key]);
    for (const [id, label] of entries) select.add(new Option(label, id));
    values[key] = select.value;
  }
  const caseMaterial = meshesWith(model, 'Case | satin')[0].material;
  const caseOriginal = caseMaterial.color.clone();
  const caseFinishes = {
    black: [caseMaterial.roughness, caseMaterial.metalness],
    white: [.55, .03],
    silver: [.32, .94],
  };

  const bottomMeshes = meshesWith(model, 'Baseplate |');
  const originals = new Map(bottomMeshes.map(mesh => [mesh, mesh.material]));
  const alternate = new Map(bottomMeshes.map(mesh => [mesh, new THREE.MeshPhysicalMaterial()]));
  const pattern = { value: 0 };
  const satinReflection = { value: 0 };
  for (const material of alternate.values()) {
    material.onBeforeCompile = shader => {
      steel.onBeforeCompile(shader);
      shader.uniforms.satinReflection = satinReflection;
    };
    milling(material, pattern);
  }

  const woodMeshes = meshesWith(records[1].mesh, 'Walnut |');
  const wood = woodMeshes[0].material;
  const pc = new THREE.MeshPhysicalMaterial({
    color: 0xe6e9ed, roughness: .34, transmission: .86, thickness: .018, ior: 1.585,
    attenuationColor: 0xe8ecf1, attenuationDistance: .35, envMapIntensity: .7
  });
  const bar = meshesWith(records[1].mesh, 'Bar |')[0].material;
  const barOriginal = bar.clone();
  const feetMaterials = records.map(record => {
    const pads = meshesWith(record.mesh, 'Feet | silicone');
    const material = pads[0].material.clone();
    for (const pad of pads) pad.material = material;
    return { material, black: material.color.clone() };
  });
  const nativeMat = mat.material.map;
  const matEdges = [
    ['black cloth binding', .86], ['black edge stitching', .95],
  ].flatMap(([name, brightness]) => [...new Set(meshesWith(model, name).map(mesh => mesh.material))]
    .map(material => ({ color: material.color, original: material.color.clone(), brightness })));
  const caps = keyedMeshes(records[0].mesh);
  const originalCaps = new Map([...caps].map(([key, mesh]) =>
    [key, { material: mesh.material, geometry: mesh.geometry, children: [...mesh.children] }]));

  const patterns = { plain: 0, horizontal: 1, vertical: 2, envelope: 3 };
  fields.pattern.disabled = true;

  const kits = new Map();
  const mats = new Map();
  function getKit(name) {
    if (!kits.has(name)) kits.set(name, loadKit(name).then(gltf => {
      const byPosition = keyedMeshes(gltf.scene);
      if (byPosition.size !== caps.size || [...caps.keys()].some(key => !byPosition.has(key))) {
        throw new Error('The keycap set does not match the ISO layout.');
      }
      const handled = new Set();
      for (const [key, mesh] of byPosition) {
        mesh.traverse(child => {
          if (!child.isMesh || handled.has(child.material)) return;
          handled.add(child.material);
          child.material.envMap = scene.environment;
          child.material.envMapIntensity = 1.05;
          child.material.roughness = .62;
          occlusion.shade(child.material, child === mesh ? .8 : .3, { openTops: true });
        });
        byPosition.set(key, { geometry: mesh.geometry, material: mesh.material, children: [...mesh.children] });
      }
      return byPosition;
    }).catch(error => { kits.delete(name); throw error; }));
    return kits.get(name);
  }
  function getMat(name) {
    if (!mats.has(name)) mats.set(name, loadMat(name).catch(error => { mats.delete(name); throw error; }));
    return mats.get(name);
  }
  async function loadMat(name) {
    const shade = solidMats[name];
    const texture = shade === undefined
      ? await textureLoader.loadAsync(asset(`mats/${name}.jpg`))
      : new THREE.DataTexture(Uint8Array.of(shade >> 16, (shade >> 8) & 255, shade & 255, 255), 1, 1);
    texture.colorSpace = THREE.SRGBColorSpace;
    if (shade === undefined) {
      texture.flipY = nativeMat.flipY;
      texture.anisotropy = nativeMat.anisotropy;
    }
    texture.needsUpdate = true;
    return texture;
  }
  async function applyMat(name) {
    const texture = name === 'disintegration' ? nativeMat : await getMat(name);
    mat.material.map = texture;
    reflection.setPrint(texture);
    const edgeShade = name === 'hexagon-light' ? 0xcccdd0 : solidMats[name];
    for (const { color, original, brightness } of matEdges) {
      if (edgeShade === undefined) color.copy(original);
      else color.setHex(edgeShade).multiplyScalar(brightness);
    }
  }

  function applyCaps(kit) {
    for (const [key, mesh] of caps) {
      const look = kit.get(key);
      mesh.geometry = look.geometry;
      mesh.material = look.material;
      mesh.clear();
      for (const child of look.children) mesh.add(child);
      mesh.traverse(child => {
        if (child.isMesh) child.castShadow = child.receiveShadow = true;
      });
      registerKeyChildren(mesh);
    }
  }

  function applyFinish() {
    records[0].plateSound = bare[values.bottom] ? values.bottom : 'aluminium';
    records[1].bodySound = values.base === 'pc' ? 'polycarbonate' : 'wood';
    const shade = values.top;
    if (shade === 'black') caseMaterial.color.copy(caseOriginal);
    else caseMaterial.color.set(anodized(shade));
    const [roughness, metalness] = caseFinishes[shade] ?? [.36, .86];
    caseMaterial.roughness = roughness;
    caseMaterial.metalness = metalness;
    occlusion.setDeckFinish(caseMaterial.color, metalness);
    fields.pattern.disabled = !anodized(values.bottom);
    pattern.value = fields.pattern.disabled ? 0 : patterns[values.pattern];
    satinReflection.value = Number(values.bottom === 'brass' || values.bottom === 'copper');
    for (const mesh of bottomMeshes) {
      if (values.bottom === 'steel') {
        mesh.material = originals.get(mesh);
        continue;
      }
      const material = alternate.get(mesh);
      // Keep the installed shaders while changing the BRDF and color.
      const saved = material.onBeforeCompile;
      tuneFinish(material, values.bottom, steel, scene.environment, true);
      material.onBeforeCompile = saved;
      if (originals.get(mesh).name.includes('engraving')) material.color.multiplyScalar(.72);
      material.needsUpdate = true;
      mesh.material = material;
    }
    const frosted = values.base === 'pc';
    for (const mesh of woodMeshes) mesh.material = frosted ? pc : wood;
    tuneFinish(bar, values.bar, barOriginal, scene.environment);
    reflection.setRestBase(frosted, pc.color);
    for (const [index, name] of ['keyboardFeet', 'restFeet'].entries()) {
      const { material, black } = feetMaterials[index];
      const colour = values[name];
      if (colour === 'black') material.color.copy(black);
      else material.color.set(colour === 'grey' ? '#818184' : '#e8e7e2');
    }
  }

  for (const [key, select] of Object.entries(fields)) {
    select.addEventListener('change', async () => {
      const target = select.value;
      status.textContent = '';
      if (key === 'kit' || key === 'mat' || key === 'switch') {
        select.disabled = true;
        status.textContent = 'Loading…';
        try {
          if (key === 'kit') applyCaps(target === 'noire' ? originalCaps : await getKit(target));
          else if (key === 'mat') await applyMat(target);
          else await sound.selectSwitch(target);
        } catch (error) {
          console.error(error);
          status.textContent = 'Could not load this option.';
          select.value = values[key];
          return;
        } finally {
          select.disabled = false;
          if (status.textContent === 'Loading…') status.textContent = '';
        }
      }
      values[key] = target;
      if (key !== 'mat' && key !== 'kit' && key !== 'switch') applyFinish();
      summary.textContent = `${options.kit[values.kit]} · ${values.mat === 'disintegration' ? 'Disintegration' : options.mat[values.mat]}`;
      redraw();
    });
  }
}
