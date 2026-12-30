import * as THREE from 'three';
import { nameKeys } from './layout.js';

// Every key rides on its own spring. Whatever presses on a key top pushes it
// down by up to 4 mm, and the spring pushes back on both bodies.
export const TRAVEL = .004;
// 55 g at the bottom. Real switches start at about 30 g, but then the light
// wrist rest would hardly press the keys at all.
const PRELOAD = .06; // N
const STIFFNESS = 120; // N/m
const DAMPING = 1.3;
const BOTTOM_STIFFNESS = 9000;
const MAX_FORCE = 14;
const GRIP = .6;
const GRIP_STIFFNESS = 400;
const GRIP_DAMPING = .8;
const RETURN_TIME = .016;
const SPACING = .006;
// Deeper overlap means something is beside the key, not on top of it.
const REACH = .0075;
const WAKE_SPEED = .02;
const FINGER_SPEED = .3; // m/s
// A cap pressed down slower than this is silent, also when something slides
// across it. Faster than SLAM is as loud as it gets.
const QUIET = .08;
const AUDIBLE_TRAVEL = .0005;
const SLAM = 1.2;

// Points across the key top. The rim is higher than the dish, so sample its
// four corners and fill in between them.
function topPoints(mesh, matrix) {
  const position = mesh.geometry.attributes.position;
  const corners = [[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, z]) => {
    let best = -Infinity;
    const corner = new THREE.Vector3();
    for (let i = 0; i < position.count; i++) {
      const score = 3 * position.getY(i) + x * position.getX(i) + z * position.getZ(i);
      if (score > best) {
        best = score;
        corner.fromBufferAttribute(position, i);
      }
    }
    return corner;
  });
  const across = Math.max(2, Math.ceil(corners[0].distanceTo(corners[1]) / SPACING));
  const along = Math.max(2, Math.ceil(corners[0].distanceTo(corners[2]) / SPACING));
  const points = [];
  for (let i = 0; i <= across; i++) {
    const back = corners[0].clone().lerp(corners[1], i / across);
    const front = corners[2].clone().lerp(corners[3], i / across);
    for (let j = 0; j <= along; j++) points.push(...back.clone().lerp(front, j / along).applyMatrix4(matrix));
  }
  return points;
}

// Outward planes [y, z, offset] of the wrist rest's convex side profile.
function profilePlanes(profile) {
  const middle = profile.reduce((sum, [z, y]) => [sum[0] + z / profile.length, sum[1] + y / profile.length], [0, 0]);
  return profile.map(([z, y], i) => {
    const [z2, y2] = profile[(i + 1) % profile.length];
    const length = Math.hypot(z2 - z, y2 - y);
    let ny = (z2 - z) / length;
    let nz = (y - y2) / length;
    if (ny * (middle[1] - y) + nz * (middle[0] - z) > 0) [ny, nz] = [-ny, -nz];
    return [0, ny, nz, ny * y + nz * z];
  });
}

export function makeKeys(keyboard, rest, { profile, halfWidth, groundAt, emit, slid }) {
  const planes = [...profilePlanes(profile), [1, 0, 0, halfWidth], [-1, 0, 0, halfWidth]];
  const keys = [];
  keyboard.mesh.updateWorldMatrix(true, true);
  const toKeyboard = keyboard.mesh.matrixWorld.clone().invert();
  keyboard.mesh.traverse(object => {
    if (!/^Key[ _]/.test(object.userData.name ?? object.name) || !object.isMesh) return;
    const matrix = toKeyboard.clone().multiply(object.matrixWorld);
    object.geometry.computeBoundingBox();
    keys.push({
      object, home: object.position.clone(),
      lift: new THREE.Vector3(0, 1, 0).applyQuaternion(object.quaternion),
      axis: new THREE.Vector3(0, 1, 0).transformDirection(matrix),
      points: new Float32Array(topPoints(object, matrix)),
      width: object.geometry.boundingBox.max.x - object.geometry.boundingBox.min.x,
      depth: 0, pressed: 0, last: 0, peak: 0, deepest: 0, finger: 0, held: false,
      closing: 0, clicked: false,
      touching: null, here: new THREE.Vector3(), there: new THREE.Vector3(),
    });
  });

  nameKeys(keys);

  const kPos = new THREE.Vector3(), kRot = new THREE.Quaternion(), kCom = new THREE.Vector3();
  const rPos = new THREE.Vector3(), rRot = new THREE.Quaternion(), rCom = new THREE.Vector3();
  const pose = new THREE.Matrix4(), toRest = new THREE.Matrix4(), one = new THREE.Vector3(1, 1, 1);
  const axis = new THREE.Vector3(), into = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Vector3();
  const normal = new THREE.Vector3(), spot = new THREE.Vector3(), slip = new THREE.Vector3();
  const speed = new THREE.Vector3(), force = new THREE.Vector3(), other = new THREE.Vector3();
  const linear = new THREE.Vector3(), angular = new THREE.Vector3(), arm = new THREE.Vector3();

  function velocityAt(body, com, at, out) {
    arm.copy(at).sub(com);
    angular.copy(body.angvel());
    return out.copy(linear.copy(body.linvel())).add(angular.cross(arm));
  }

  // How far the key must sink for its top to clear the rest or the ground.
  function measure(key, nearRest) {
    axis.copy(key.axis).applyQuaternion(kRot);
    into.copy(key.axis).negate().transformDirection(toRest);
    let depth = 0;
    let weight = 0;
    let surface = null;
    let plane = null;
    spot.set(0, 0, 0);
    for (let i = 0; i < key.points.length; i += 3) {
      p.fromArray(key.points, i).applyMatrix4(pose);
      let sink = 0;
      let hit = null;
      let face = null;
      if (axis.y < -.3) {
        const below = groundAt(p.x, p.z) - p.y;
        if (below > 0 && below / -axis.y < REACH) {
          sink = below / -axis.y;
          hit = 'ground';
        }
      }
      if (nearRest) {
        q.fromArray(key.points, i).applyMatrix4(toRest);
        let exit = Infinity;
        let through = null;
        for (const side of planes) {
          const inside = side[3] - side[0] * q.x - side[1] * q.y - side[2] * q.z;
          if (inside <= 0) { exit = 0; break; }
          const toward = side[0] * into.x + side[1] * into.y + side[2] * into.z;
          if (toward > 1e-4 && inside / toward < exit) {
            exit = inside / toward;
            through = side;
          }
        }
        if (exit > sink && exit < REACH) {
          sink = exit;
          hit = 'rest';
          face = through;
        }
      }
      if (!hit) continue;
      spot.addScaledVector(p, sink);
      weight += sink;
      if (sink > depth) {
        depth = sink;
        surface = hit;
        plane = face;
      }
    }
    if (weight) spot.divideScalar(weight);
    if (surface === 'rest') normal.fromArray(plane).applyQuaternion(rRot);
    else normal.set(0, 1, 0);
    key.depth = depth;
    return surface;
  }

  function push(key, surface, dt) {
    const against = surface === 'rest';
    velocityAt(keyboard.body, kCom, spot, speed);
    if (against) speed.sub(velocityAt(rest.body, rCom, spot, other));
    const facing = Math.max(.3, -axis.dot(normal));
    const closing = -speed.dot(normal) / facing;
    key.closing = closing;
    const travel = Math.min(key.depth, TRAVEL);
    const load = THREE.MathUtils.clamp(PRELOAD * Math.min(1, key.depth / .0002) + STIFFNESS * travel +
      BOTTOM_STIFFNESS * Math.max(0, key.depth - TRAVEL) + DAMPING * closing, 0, MAX_FORCE) / facing;

    // Static friction: a short tangential spring that lets go at the grip limit.
    if (key.touching !== surface) {
      key.touching = surface;
      key.here.copy(spot).sub(kPos).applyQuaternion(inverseK);
      key.there.copy(spot);
      if (against) key.there.sub(rPos).applyQuaternion(inverseR);
    }
    slip.copy(key.here).applyQuaternion(kRot).add(kPos);
    other.copy(key.there);
    if (against) other.applyQuaternion(rRot).add(rPos);
    slip.sub(other);
    slip.addScaledVector(normal, -slip.dot(normal));
    speed.addScaledVector(normal, -speed.dot(normal));
    slid(against ? 'keys' : 'cloth', load, speed.length());
    force.copy(slip).multiplyScalar(-GRIP_STIFFNESS).addScaledVector(speed, -GRIP_DAMPING);
    const limit = GRIP * load;
    if (force.length() > limit) {
      force.setLength(limit);
      // Drag the anchor along so the spring holds exactly the sliding force.
      other.add(slip).addScaledVector(force, 1 / GRIP_STIFFNESS);
      key.there.copy(other);
      if (against) key.there.sub(rPos).applyQuaternion(inverseR);
    }
    force.addScaledVector(normal, load).multiplyScalar(dt);
    apply(keyboard.body, rest.body);
    if (against) {
      force.negate();
      apply(rest.body, keyboard.body);
    }
  }

  // A sleeping body only wakes for something that is actually moving.
  function apply(body, source) {
    if (body.isSleeping()) {
      if (Math.hypot(...Object.values(source.linvel())) < WAKE_SPEED) return;
      body.wakeUp();
    }
    body.applyImpulseAtPoint(force, spot, false);
  }

  // A key sounds when it stops after sinking, as loud as it was fast.
  function listen(key, dt, struck) {
    // Sliding onto a cap from the side pushes it down too, but nothing hits it.
    const speed = Math.min((key.depth - key.last) / dt, key.closing);
    key.last = key.depth;
    if (speed > key.peak) key.peak = speed;
    else if (key.peak > 0 && speed < key.peak * .3) {
      if (key.peak > QUIET && key.depth > AUDIBLE_TRAVEL) struck.push(key);
      else key.peak = 0;
    }
  }
  const struck = [];
  const inverseK = new THREE.Quaternion(), inverseR = new THREE.Quaternion();
  return {
    keys,
    step(dt) {
      if (keyboard.body.isSleeping() && rest.body.isSleeping()) return;
      kPos.copy(keyboard.body.translation());
      kRot.copy(keyboard.body.rotation());
      kCom.copy(keyboard.body.worldCom());
      rPos.copy(rest.body.translation());
      rRot.copy(rest.body.rotation());
      rCom.copy(rest.body.worldCom());
      inverseK.copy(kRot).invert();
      inverseR.copy(rRot).invert();
      pose.compose(kPos, kRot, one);
      toRest.compose(rPos, rRot, one).invert().multiply(pose);
      const nearRest = kCom.distanceTo(rCom) < .42;
      for (const key of keys) {
        const surface = measure(key, nearRest);
        if (surface) push(key, surface, dt);
        else {
          key.touching = null;
          key.closing = 0;
        }
        listen(key, dt, struck);
      }
      for (const key of struck) {
        emit.key('press', key, Math.min(1, (key.peak - QUIET) / (SLAM - QUIET)) ** .6, struck.length);
        key.peak = 0;
        key.clicked = true;
      }
      struck.length = 0;
    },
    clear() {
      for (const key of keys) {
        key.depth = key.last = key.peak = 0;
        key.held = false;
        key.touching = null;
      }
    },
    // A finger on one key. It pushes the cap, but is far too light to move the board.
    press(key, force) {
      if (key.held) return;
      key.held = true;
      key.clicked = true;
      emit.key('press', key, force, 1);
    },
    lift(key) { key.held = false; },
    // Move the visible keys. Returns whether any of them moved.
    show(dt) {
      let moved = false;
      const risen = [];
      for (const key of keys) {
        key.finger = key.held ? Math.min(TRAVEL, key.finger + FINGER_SPEED * dt) : 0;
        const wanted = Math.min(Math.max(key.depth, key.finger), TRAVEL);
        let next = wanted > key.pressed ? wanted :
          wanted + (key.pressed - wanted) * Math.exp(-dt / RETURN_TIME);
        if (Math.abs(next - wanted) < 1e-6) next = wanted;
        if (next === key.pressed) continue;
        key.pressed = next;
        key.deepest = Math.max(key.deepest, next);
        // The stem clicks against the top of its housing on the way back.
        if (next < .0003) {
          if (key.clicked && key.deepest > .0008) risen.push(key);
          key.deepest = 0;
          if (!key.held) key.clicked = false;
        }
        key.object.position.copy(key.home).addScaledVector(key.lift, -next);
        moved = true;
      }
      for (const key of risen) emit.key('release', key, .5, risen.length);
      return moved;
    },
  };
}
