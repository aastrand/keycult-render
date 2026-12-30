import * as THREE from 'three';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';

const REAR_INTENSITY = 1.6;

function rectangle(scene, { position, target, size, intensity }) {
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(...size), new THREE.MeshBasicMaterial({
    color: new THREE.Color().setScalar(intensity)
  }));
  panel.position.set(...position);
  panel.lookAt(...target);
  scene.add(panel);
}

// Shared by the floor and its reflection in the steel baseplate.
export const floorFalloff = `
  float floorFalloff(vec2 place) {
    float reach = length((place - vec2(-0.15, -0.07)) * vec2(0.82, 1.40));
    return mix(1.04, 0.135, smoothstep(0.22, 0.83, reach)) *
      (1.0 - smoothstep(0.43, 1.65, length(place)));
  }
`;

export function lightStudio(scene, renderer, matCenterZ) {
  RectAreaLightUniformsLib.init();
  const panels = [
    { position: [-.27, .32, .14], target: [0, 0, -.02], size: [.33, .24], intensity: 3.2 },
    { position: [.30, .275, -.03], target: [0, .018, -.025], size: [.44, .40], intensity: .65 },
    { position: [.06, .235, -.31], target: [0, .025, -.05], size: [.37, .13], intensity: 1.15 },
    { position: [-.34, .09, -.62], target: [0, .02, 0], size: [.63, .34], intensity: 1.05 },
    { position: [.44, .12, .43], target: [0, .025, 0], size: [.55, .15], intensity: 1.10 }
  ];
  const booth = new THREE.Scene();
  booth.background = new THREE.Color(.055, .055, .055);
  for (const panel of panels) rectangle(booth, panel);
  const generator = new THREE.PMREMGenerator(renderer);
  scene.environment = generator.fromScene(booth, .025, .02, 8).texture;
  scene.environmentIntensity = .68;
  generator.dispose();

  const key = new THREE.DirectionalLight(0xfffaf3, .96);
  key.position.set(-.27, .41, .15);
  key.target.position.set(0, 0, -.025);
  key.castShadow = true;
  Object.assign(key.shadow.camera, { left: -.53, right: .53, top: .48, bottom: -.48, near: .025, far: 1.55 });
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.normalBias = .00026;
  key.shadow.bias = -.00012;
  key.shadow.radius = 7;
  scene.add(key, key.target);

  const fill = new THREE.RectAreaLight(0xffffff, .52, .44, .40);
  fill.position.set(.30, .275, -.03);
  fill.lookAt(0, .018, -.025);
  const rim = new THREE.RectAreaLight(0xf8f8ff, .56, .37, .13);
  rim.position.set(.06, .235, -.31);
  rim.lookAt(0, .025, -.05);
  // Blender lights the rear wall only for the rear views. Fade the same softbox
  // in as the camera moves behind the board.
  const rear = new THREE.RectAreaLight(0xffffff, 0, .33, .19);
  rear.position.set(.035, .16, -.43);
  rear.lookAt(.01, .019, -.13);
  const rearView = { value: 0 };
  scene.add(fill, rim, rear);
  scene.add(new THREE.HemisphereLight(0xdcdce2, 0x746e64, .16));

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 24), new THREE.MeshStandardMaterial({
    color: new THREE.Color(.039, .039, .039), roughness: .9
  }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(0, -.0041, matCenterZ);
  floor.receiveShadow = true;
  floor.material.onBeforeCompile = shader => {
    shader.vertexShader = 'varying vec3 floorPosition;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\nfloorPosition = position;');
    shader.fragmentShader = `varying vec3 floorPosition;\n${floorFalloff}` + shader.fragmentShader.replace(
      '#include <opaque_fragment>', `
        outgoingLight *= floorFalloff(floorPosition.xy);
        #include <opaque_fragment>
      `);
  };
  scene.add(floor);

  return {
    key,
    rearView,
    follow(camera) {
      rearView.value = THREE.MathUtils.smoothstep(-camera.position.z, .12, .40);
      rear.intensity = REAR_INTENSITY * rearView.value;
    },
  };
}
