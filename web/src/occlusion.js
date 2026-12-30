import * as THREE from 'three';

// The softboxes and the studio environment cast no shadows in WebGL, which
// leaves the gaps between the keys gray. The keyboard is rigid, so its height
// seen from above is drawn once, turned into a map of how open each spot is to the
// sky, and looked up by every pixel wherever the keyboard ends up.
const MARGIN = .004;
const WIDTH = 1024;
const TOP = .08;
// The deck climbs from 27 mm at the front to 48 mm at the back.
const DECK = `
  const vec4 LEVELS = vec4(-0.005, 0.0004, 0.005, 0.0095);
  vec4 deck(float z) { return vec4(0.027 - z * 0.14685); }
`;

export async function keyboardOcclusion(renderer, keyboard) {
  keyboard.updateWorldMatrix(true, true);
  const toLocal = keyboard.matrixWorld.clone().invert();
  const box = new THREE.Box3();
  const copies = new THREE.Scene();
  const height = new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    vertexShader: `varying float h;
      void main() { vec4 p = modelMatrix * vec4(position, 1.0); h = p.y; gl_Position = projectionMatrix * viewMatrix * p; }`,
    fragmentShader: 'varying float h; void main() { gl_FragColor = vec4(h * 1000.0, 0.0, 0.0, 1.0); }',
  });
  keyboard.traverse(mesh => {
    if (!mesh.isMesh) return;
    const copy = new THREE.Mesh(mesh.geometry, height);
    copy.matrixAutoUpdate = false;
    copy.matrix.multiplyMatrices(toLocal, mesh.matrixWorld);
    copies.add(copy);
    mesh.geometry.computeBoundingBox();
    box.union(mesh.geometry.boundingBox.clone().applyMatrix4(copy.matrix));
  });
  box.expandByScalar(MARGIN);
  const size = box.getSize(new THREE.Vector3());
  const middle = box.getCenter(new THREE.Vector3());
  const camera = new THREE.OrthographicCamera(-size.x / 2, size.x / 2, size.z / 2, -size.z / 2, .001, .2);
  camera.position.set(middle.x, TOP, middle.z);
  camera.up.set(0, 0, -1);
  camera.lookAt(middle.x, 0, middle.z);
  const target = new THREE.WebGLRenderTarget(WIDTH, Math.round(WIDTH * size.z / size.x), { type: THREE.HalfFloatType });
  // Both maps are drawn once, so wait for drivers that skip unfinished shaders.
  await renderer.compileAsync(copies, camera);
  renderer.setRenderTarget(target);
  renderer.render(copies, camera);
  renderer.setRenderTarget(null);

  // Openness to the sky at four heights above the sloping deck, one per channel.
  const sky = new THREE.WebGLRenderTarget(target.width, target.height, { type: THREE.HalfFloatType });
  const area = new THREE.Vector4(box.min.x, box.max.z, size.x, size.z);
  const bake = new THREE.ShaderMaterial({
    uniforms: { heights: { value: target.texture }, area: { value: area } },
    vertexShader: 'varying vec2 spot; void main() { spot = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: `
      varying vec2 spot;
      uniform sampler2D heights;
      uniform vec4 area;
      ${DECK}
      void main() {
        vec2 place = vec2(area.x + spot.x * area.z, area.y - spot.y * area.w);
        vec4 level = deck(place.y) + LEVELS;
        vec4 open = vec4(0.0);
        for (int i = 0; i < 48; i++) {
          float angle = 6.2831853 * (float(i) + 0.5) / 48.0;
          vec2 way = vec2(cos(angle), sin(angle));
          vec4 horizon = vec4(0.0);
          for (int j = 0; j < 20; j++) {
            float reach = 0.0004 + 0.022 * pow(float(j) / 19.0, 1.6);
            vec2 uv = spot + vec2(way.x, -way.y) * reach / area.zw;
            if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) break;
            vec4 rise = max(texture2D(heights, uv).r * 0.001 - level, 0.0);
            horizon = max(horizon, rise * rise / (rise * rise + reach * reach));
          }
          open += 1.0 - horizon;
        }
        gl_FragColor = open / 48.0;
      }`,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bake);
  quad.frustumCulled = false;
  const stage = new THREE.Scene();
  stage.add(quad);
  await renderer.compileAsync(stage, camera);
  renderer.setRenderTarget(sky);
  renderer.render(stage, camera);
  renderer.setRenderTarget(null);
  for (const item of [height, bake, quad.geometry, target]) item.dispose();

  const uniforms = {
    openSky: { value: sky.texture },
    keyArea: { value: area },
    toKeyboard: { value: toLocal },
    deckBounce: { value: new THREE.Color(0) },
  };
  return {
    update() { uniforms.toKeyboard.value.copy(keyboard.matrixWorld).invert(); },
    setDeckFinish(color, metalness) {
      uniforms.deckBounce.value.copy(color).multiplyScalar(.30 * (1 - .55 * metalness));
    },
    shade(material, strength, { openTops = false } = {}) {
      material.onBeforeCompile = shader => {
        Object.assign(shader.uniforms, uniforms, { occlusionStrength: { value: strength }, openTops: { value: Number(openTops) } });
        shader.vertexShader = 'uniform mat4 toKeyboard;\nvarying vec3 keyPlace;\n' + shader.vertexShader.replace(
          '#include <project_vertex>', `#include <project_vertex>
          keyPlace = (toKeyboard * modelMatrix * vec4(transformed, 1.0)).xyz;`);
        shader.fragmentShader = `
          uniform sampler2D openSky;
          uniform vec4 keyArea;
          uniform mat4 toKeyboard;
          uniform float occlusionStrength;
          uniform float openTops;
          uniform vec3 deckBounce;
          varying vec3 keyPlace;
          ${DECK}
          float openToLight(vec3 n) {
            vec3 at = keyPlace + n * 0.0007;
            vec4 open = texture2D(openSky, vec2(at.x - keyArea.x, keyArea.y - at.z) / keyArea.zw);
            float level = at.y - deck(at.z).x;
            float sky = mix(open.x, open.y, smoothstep(LEVELS.x, LEVELS.y, level));
            sky = mix(sky, open.z, smoothstep(LEVELS.y, LEVELS.z, level));
            sky = mix(sky, open.w, smoothstep(LEVELS.z, LEVELS.w, level));
            // Key tops see the whole sky. Shading their dish would look like gloss.
            sky = mix(sky, 1.0, openTops * smoothstep(0.55, 0.85, n.y));
            // The outer walls and everything beyond them face open space.
            vec2 inside = min(at.xz - vec2(keyArea.x, keyArea.y - keyArea.w),
              vec2(keyArea.x + keyArea.z, keyArea.y) - at.xz) - ${MARGIN.toFixed(4)};
            sky = mix(1.0, sky, smoothstep(0.0002, 0.0015, min(inside.x, inside.y)) * step(LEVELS.x - 0.008, level));
            return pow(clamp(sky, 0.02, 1.0), occlusionStrength);
          }
        ` + shader.fragmentShader.replace('#include <opaque_fragment>', `
          vec3 localNormal = normalize(mat3(toKeyboard) * inverseTransformDirection(normal, viewMatrix));
          float visibility = openToLight(localNormal);
          outgoingLight *= visibility;
          // A moving cap can lose sky light as it sinks into the keywell, but
          // its sides still receive light reflected from the deck and nearby walls.
          float bounce = openTops * (1.0 - visibility) * (1.0 - smoothstep(0.35, 0.85, localNormal.y));
          outgoingLight += diffuseColor.rgb * deckBounce * bounce;
          #include <opaque_fragment>
        `);
      };
      material.needsUpdate = true;
    },
  };
}
