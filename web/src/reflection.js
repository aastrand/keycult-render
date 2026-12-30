import * as THREE from 'three';
import { floorFalloff } from './lighting.js';
import { REST_HALF_WIDTH, restProfile } from './rest.js';

// The baseplate reflects the mat, floor and wrist rest. Tracing against
// their current shapes lets the reflections follow any pose.
// Softboxes above the horizon come from the prefiltered studio environment.
export function reflectMat(steel, print, matMesh, { key, rearView }, { matCenterZ, restGap }, rest) {
  const { position, uv } = matMesh.geometry.attributes;
  matMesh.geometry.computeBoundingBox();
  const { min, max } = matMesh.geometry.boundingBox;
  // The print is mapped linearly across the mat. Recover that mapping from
  // the vertices closest to two opposite corners.
  const nearest = (x, z) => {
    let best = 0;
    let distance = Infinity;
    for (let i = 0; i < position.count; i++) {
      const d = Math.hypot(position.getX(i) - x, position.getZ(i) - z);
      if (d < distance) [best, distance] = [i, d];
    }
    return best;
  };
  const a = nearest(min.x, min.z);
  const b = nearest(max.x, max.z);
  const scale = new THREE.Vector2(
    (uv.getX(b) - uv.getX(a)) / (position.getX(b) - position.getX(a)),
    (uv.getY(b) - uv.getY(a)) / (position.getZ(b) - position.getZ(a)));
  // The rest is convex: its profile edges and two ends bound it completely.
  const profile = restProfile(restGap);
  const restPlanes = profile.map(([z, y], i) => {
    const [z2, y2] = profile[(i + 1) % profile.length];
    const normal = new THREE.Vector3(0, z2 - z, y - y2).normalize();
    return new THREE.Vector4(0, normal.y, normal.z, normal.y * y + normal.z * z);
  });
  restPlanes.push(new THREE.Vector4(1, 0, 0, REST_HALF_WIDTH), new THREE.Vector4(-1, 0, 0, REST_HALF_WIDTH));
  let wood;
  let bar;
  rest.traverse(({ material }) => {
    if (material?.name.includes('Walnut |')) wood = material;
    if (material?.name.includes('Bar |')) bar = material;
  });
  const uniforms = {
    restPlanes: { value: restPlanes },
    restMatrix: { value: new THREE.Matrix4() },
    restInverse: { value: new THREE.Matrix4() },
    restGap: { value: restGap },
    woodPrint: { value: wood.map },
    woodColor: { value: wood.color },
    barColor: { value: bar.color },
    restIsPC: { value: false },
    pcTint: { value: new THREE.Color() },
    keyDirection: { value: key.position.clone().sub(key.target.position).normalize() },
    matPrint: { value: print },
    matUv: { value: new THREE.Vector4(scale.x, scale.y,
      uv.getX(a) - scale.x * position.getX(a), uv.getY(a) - scale.y * position.getZ(a)) },
    matBounds: { value: new THREE.Vector4(min.x, min.z, max.x, max.z) },
    rearView,
    matCenterZ: { value: matCenterZ },
    keyShadowMatrix: { value: key.shadow.matrix },
    // Reflected light per unit albedo: direct key light and the soft remainder.
    matKeyLight: { value: .48 },
    matSoftLight: { value: .46 },
    satinReflection: { value: 0 },
  };

  steel.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = 'varying vec3 steelPosition;\n' + shader.vertexShader.replace(
      '#include <project_vertex>',
      '#include <project_vertex>\nsteelPosition = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', `
      varying vec3 steelPosition;
      uniform sampler2D matPrint;
      uniform vec4 matUv;
      uniform vec4 matBounds;
      uniform float matCenterZ;
      uniform mat4 keyShadowMatrix;
      uniform float matKeyLight;
      uniform float matSoftLight;
      uniform float satinReflection;
      uniform float rearView;
      uniform vec4 restPlanes[10];
      uniform mat4 restMatrix;
      uniform mat4 restInverse;
      uniform float restGap;
      uniform sampler2D woodPrint;
      uniform vec3 woodColor;
      uniform vec3 barColor;
      uniform bool restIsPC;
      uniform vec3 pcTint;
      uniform vec3 keyDirection;
      ${floorFalloff}

      float keyShadow(vec3 place) {
        // The broad satin lobe averages small shadows. Sample that average
        // directly instead of filtering the shadow map for each scattered ray.
        if (satinReflection > 0.5) return 0.82;
        #if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
          DirectionalLightShadow s = directionalLightShadows[0];
          return getShadow(directionalShadowMap[0], s.shadowMapSize, s.shadowIntensity,
            s.shadowBias, s.shadowRadius, keyShadowMatrix * vec4(place, 1.0));
        #else
          return 1.0;
        #endif
      }

      // Distance to the rest along the ray, or -1. The entry plane is its normal.
      float hitRest(vec3 from, vec3 along, out vec3 normal) {
        float enter = 0.0;
        float leave = 10.0;
        normal = vec3(0.0);
        for (int i = 0; i < 10; i++) {
          vec4 side = restPlanes[i];
          float toward = dot(side.xyz, along);
          float gap = side.w - dot(side.xyz, from);
          if (abs(toward) < 1e-6) {
            if (gap < 0.0) return -1.0;
          } else if (toward < 0.0) {
            if (gap / toward > enter) { enter = gap / toward; normal = side.xyz; }
          } else {
            leave = min(leave, gap / toward);
          }
        }
        return enter > 0.0 && enter < leave ? enter : -1.0;
      }

      vec3 shadeRest(vec3 place, vec3 normal, float footprint) {
        float z = place.z - restGap;
        float seam = 0.0685 - (place.y < 0.0096 ? 0.01555 : 0.0231);
        // Same grain mapping as map_wrist_grain in build_scene.py.
        vec2 grain = vec2(0.5 + place.x / 0.364, 1.0 - (0.0685 - place.z) / 0.091);
        if (abs(normal.x) > 0.58) grain = vec2(0.5 - 2.6 * place.z / 0.364, 1.0 - place.y / 0.091);
        else if (normal.z < -0.58) grain.y = 1.0 - (0.0885 - place.y - place.z) / 0.091;
        vec3 wood = textureGrad(woodPrint, grain, vec2(footprint / 0.364, 0.0), vec2(0.0, footprint / 0.091)).rgb * woodColor;
        vec3 bodyColor = restIsPC ? pcTint * 0.5 : wood;
        vec3 albedo = z < seam ? bodyColor : barColor + 0.012;
        vec3 world = normalize(mat3(restMatrix) * normal);
        vec3 at = (restMatrix * vec4(place, 1.0)).xyz + world * 0.0012;
        float direct = max(dot(world, keyDirection), 0.0);
        if (direct > 0.0) direct *= keyShadow(at);
        return albedo * (0.306 * direct + 0.21 + 0.10 * world.y + 0.12 * rearView);
      }

      vec3 traceScene(vec3 origin, vec3 direction, vec3 studio, float roughness) {
        float down = max(-direction.y, 0.0001);
        float reach = max(origin.y, 0.0) / down;
        vec3 hit = origin + direction * reach;
        vec2 place = hit.xz * matUv.xy + matUv.zw;
        // Rough steel blurs with distance, so widen the texture footprint.
        vec2 blur = reach * roughness * 0.35 * abs(matUv.xy);
        vec2 dx = dFdx(place) * 0.5;
        vec2 dy = dFdy(place) * 0.5;
        dx += vec2(blur.x, 0.0);
        dy += vec2(0.0, blur.y);
        vec3 print = textureGrad(matPrint, place, dx, dy).rgb;
        vec2 edge = min(hit.xz - matBounds.xy, matBounds.zw - hit.xz);
        float onMat = smoothstep(-0.0005, 0.0005, min(edge.x, edge.y));
        float shadow = keyShadow(hit);
        float light = (matSoftLight + matKeyLight * shadow) * (1.0 + 0.38 * rearView);
        vec3 floorColor = vec3(0.039) * light * floorFalloff(vec2(hit.x, matCenterZ - hit.z));
        vec3 surface = mix(floorColor, (print + 0.022 + 0.075 * rearView) * light, onMat);
        vec3 seen = mix(studio, surface, smoothstep(0.0, 0.035, -direction.y));
        vec3 normal;
        vec3 from = (restInverse * vec4(origin, 1.0)).xyz;
        vec3 along = mat3(restInverse) * direction;
        float distance = hitRest(from, along, normal);
        if (distance > 0.0 && (direction.y >= 0.0 || distance < reach + 0.001)) {
          seen = shadeRest(from + along * distance, normal, 0.0002 + distance * roughness * 0.35);
        }
        return seen;
      }

      void main() {`)
      .replace('#include <lights_fragment_maps>', `
        #include <lights_fragment_maps>
        vec3 mirrored = inverseTransformDirection(reflect(-geometryViewDir, geometryNormal), viewMatrix);
        // Four rays per pixel smooth the outlines that MSAA can't see.
        vec3 px = dFdx(steelPosition), py = dFdy(steelPosition);
        vec3 mx = dFdx(mirrored), my = dFdy(mirrored);
        vec3 traced = vec3(0.0);
        if (satinReflection > 0.5) {
          // The sandblasted substrate scatters light across a broad lobe.
          // Spread rays as well as texture footprints so silhouettes blur too.
          vec3 up = abs(mirrored.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
          vec3 tangent = normalize(cross(up, mirrored));
          vec3 bitangent = cross(mirrored, tangent);
          float spread = 1.48 * material.roughness * material.roughness;
          for (int i = 0; i < 8; i++) {
            float angle = 2.39996323 * float(i);
            float radius = sqrt((float(i) + 0.5) / 8.0) * spread;
            vec3 offset = radius * (cos(angle) * tangent + sin(angle) * bitangent);
            traced += traceScene(steelPosition, normalize(mirrored + offset), radiance, material.roughness);
          }
          radiance = mix(radiance, traced / 8.0, 0.38);
        } else {
          for (int i = 0; i < 4; i++) {
            vec2 o = vec2(i < 2 ? -0.25 : 0.25, i % 2 == 0 ? -0.25 : 0.25);
            traced += traceScene(steelPosition + px * o.x + py * o.y,
              normalize(mirrored + mx * o.x + my * o.y), radiance, material.roughness);
          }
          radiance = traced * 0.25;
        }
      `);
  };
  steel.needsUpdate = true;

  return {
    setPrint(texture) { uniforms.matPrint.value = texture; },
    setRestBase(frosted, color) {
      uniforms.restIsPC.value = frosted;
      uniforms.pcTint.value.copy(color);
    },
    update() {
      rest.updateWorldMatrix(true, false);
      uniforms.restMatrix.value.copy(rest.matrixWorld);
      uniforms.restInverse.value.copy(rest.matrixWorld).invert();
    },
  };
}
