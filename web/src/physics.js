import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { makeKeys } from './keys.js';
import { REST_HALF_WIDTH, restProfile } from './rest.js';

// Short steps resolve the quick corner-to-corner rattle after an impact.
const STEP = 1 / 480;
const AIR_DRAG = .04;
const AIR_SPIN_DRAG = .12;
// The hand is a strong, slightly soft spring. Its limits give the objects heft
// and let whatever they hit push back.
const GRIP_RESPONSE = .035;
const GRIP_SPEED = 2.6;
const GRIP_ACCELERATION = 55;
const GRIP_TURN_SPEED = 11;
const GRIP_TURN_ACCELERATION = 420;

function wedge(x, zFront, zBack, bottom, frontHeight, backHeight) {
  return new Float32Array([-x, bottom, zFront, x, bottom, zFront,
    -x, bottom, zBack, x, bottom, zBack,
    -x, frontHeight, zFront, x, frontHeight, zFront,
    -x, backHeight, zBack, x, backHeight, zBack]);
}

// Rubber feet, in meters: center x and z. They press into the cloth, so they
// only collide with the wrist rest and never with the ground.
const FEET = [-.1618, .1618].flatMap(x => [-.00465, -.11915].map(z => [x, z]));
const FEET_ONLY_HIT_REST = 0x00020004;
const REST_GROUP = 0x0004ffff;
const MAT = { halfWidth: .449, halfDepth: .199, floor: -.0041 };
const geometry = {
  keyboard: wedge(.1775, 0, -.143, .0015, .027, .048),
};

export async function makePhysics(records, { matCenterZ, restGap }) {
  // The pads sink half a millimeter into the cloth.
  geometry.rest = new Float32Array(restProfile(restGap).flatMap(([z, y]) =>
    [-REST_HALF_WIDTH, REST_HALF_WIDTH].flatMap(x => [x, y || -.0005, z])));
  await RAPIER.init();
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = STEP;
  world.lengthUnit = .18;
  world.numSolverIterations = 8;
  // The default contacts are soft enough for steel to sink millimeters into wood.
  world.integrationParameters.contact_natural_frequency = 300;
  world.createCollider(RAPIER.ColliderDesc.cuboid(4, .08, 4)
    .setTranslation(0, -.0841, 0).setFriction(.55).setRestitution(.50));
  world.createCollider(RAPIER.ColliderDesc.cuboid(MAT.halfWidth, .002, MAT.halfDepth)
    .setTranslation(0, -.002, matCenterZ).setFriction(.62).setRestitution(.50));

  for (const record of records) {
    const { mesh, mass, center, inertia, id } = record;
    const c = new THREE.Vector3(...center);
    const i = new THREE.Vector3(...inertia);
    const body = world.createRigidBody(RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(...mesh.position).setRotation(mesh.quaternion)
      .setAdditionalMassProperties(mass, c, i, { x: 0, y: 0, z: 0, w: 1 })
      .setLinearDamping(AIR_DRAG).setAngularDamping(AIR_SPIN_DRAG).setCcdEnabled(true).setSleeping(true));
    record.collider = world.createCollider(RAPIER.ColliderDesc.convexHull(geometry[id])
      .setDensity(0).setFriction(.62).setRestitution(id === 'rest' ? .48 : .50), body);
    record.colliders = [record.collider];
    if (id === 'rest') record.collider.setCollisionGroups(REST_GROUP);
    else for (const [x, z] of FEET) {
      record.colliders.push(world.createCollider(RAPIER.ColliderDesc.cuboid(.0104, .0012, .002)
        .setTranslation(x, .0013, z).setCollisionGroups(FEET_ONLY_HIT_REST)
        .setDensity(0).setFriction(.8).setRestitution(.3), body));
    }
    record.body = body;
    record.home = mesh.position.clone();
    record.homeRotation = mesh.quaternion.clone();
  }

  const keys = makeKeys(records.find(record => record.id === 'keyboard'), records.find(record => record.id === 'rest'), {
    profile: restProfile(restGap), halfWidth: REST_HALF_WIDTH,
    groundAt: (x, z) => Math.abs(x) < MAT.halfWidth && Math.abs(z - matCenterZ) < MAT.halfDepth ? 0 : MAT.floor,
  });

  let accumulator = 0;
  let reset = null;
  const point = new THREE.Vector3();
  const grips = new Map();
  const motion = new THREE.Vector3();
  const turn = new THREE.Quaternion();

  function supportHeight(record, rotation) {
    const hull = geometry[record.id];
    let lowest = Infinity;
    for (let i = 0; i < hull.length; i += 3) {
      lowest = Math.min(lowest, point.fromArray(hull, i).applyQuaternion(rotation).y);
    }
    return -lowest;
  }

  function pose(record, position, rotation) {
    record.body.setTranslation(position, false);
    record.body.setRotation(rotation, false);
    record.mesh.position.copy(position);
    record.mesh.quaternion.copy(rotation);
  }

  function release(record) {
    if (!grips.delete(record)) return;
    // The body keeps the speed the hand gave it, so a flick becomes a throw.
    record.body.setGravityScale(1, true);
  }

  function pull(current, wanted, limit) {
    return wanted.sub(current).clampLength(0, limit).add(current);
  }

  function driveGrips() {
    for (const [{ body, center }, grip] of grips) {
      point.fromArray(center).applyQuaternion(grip.rotation).add(grip.position)
        .sub(body.worldCom()).divideScalar(GRIP_RESPONSE).clampLength(0, GRIP_SPEED);
      body.setLinvel(pull(motion.copy(body.linvel()), point, GRIP_ACCELERATION * STEP), true);

      turn.copy(body.rotation()).invert().premultiply(grip.rotation);
      if (turn.w < 0) turn.set(-turn.x, -turn.y, -turn.z, -turn.w);
      const sine = Math.hypot(turn.x, turn.y, turn.z);
      const angle = 2 * Math.atan2(sine, turn.w);
      point.set(turn.x, turn.y, turn.z).multiplyScalar(sine > 1e-6 ? angle / sine / GRIP_RESPONSE : 0)
        .clampLength(0, GRIP_TURN_SPEED);
      body.setAngvel(pull(motion.copy(body.angvel()), point, GRIP_TURN_ACCELERATION * STEP), true);
    }
  }

  // The cloth soaks up the last faint rocking. Real impacts stay undamped.
  function absorb(record, dt) {
    const { body } = record;
    const slow = motion.copy(body.linvel()).length() < .06 && motion.copy(body.angvel()).length() < .5;
    record.quiet = slow ? (record.quiet ?? 0) + dt : 0;
    const settling = record.quiet > .12;
    body.setLinearDamping(settling ? 9 : AIR_DRAG);
    body.setAngularDamping(settling ? 9 : AIR_SPIN_DRAG);
  }

  return {
    keys: keys.keys,
    hold(record) {
      if (reset || grips.size) return false;
      record.quiet = 0;
      record.body.setLinearDamping(0);
      record.body.setAngularDamping(0);
      record.body.setGravityScale(0, true);
      // Whatever lies on the held object must notice when it moves away.
      for (const { body } of records) body.wakeUp();
      grips.set(record, { position: record.mesh.position.clone(), rotation: record.mesh.quaternion.clone() });
      return true;
    },
    place(record, position, rotation, lift) {
      const grip = grips.get(record);
      if (!grip) return;
      grip.position.copy(position);
      grip.rotation.copy(rotation);
      grip.position.y = supportHeight(record, rotation) + lift;
    },
    release,
    beginReset(now) {
      grips.clear();
      keys.clear();
      reset = {
        started: now,
        starts: records.map(record => {
          record.body.setGravityScale(1, false);
          record.body.setBodyType(RAPIER.RigidBodyType.KinematicPositionBased, true);
          for (const collider of record.colliders) collider.setEnabled(false);
          return [record.mesh.position.clone(), record.mesh.quaternion.clone()];
        })
      };
    },
    update(dt, now) {
      if (reset) {
        const t = Math.min(1, (now - reset.started) / 740);
        const eased = t * t * (3 - 2 * t);
        records.forEach((record, index) => {
          const [position, rotation] = reset.starts[index];
          const next = position.clone().lerp(record.home, eased);
          next.y += Math.sin(Math.PI * t) * .075;
          pose(record, next, rotation.clone().slerp(record.homeRotation, eased));
          if (t === 1) {
            record.body.setBodyType(RAPIER.RigidBodyType.Dynamic, true);
            for (const collider of record.colliders) collider.setEnabled(true);
            record.body.setLinvel({ x: 0, y: 0, z: 0 }, false);
            record.body.setAngvel({ x: 0, y: 0, z: 0 }, false);
            record.body.sleep();
          }
        });
        if (t === 1) reset = null;
        return keys.show(dt);
      }
      accumulator += Math.min(dt, .05);
      for (const record of records) if (!grips.has(record)) absorb(record, dt);
      while (accumulator >= STEP) {
        driveGrips();
        keys.step(STEP);
        world.step();
        accumulator -= STEP;
      }
      for (const { body, mesh } of records) {
        if (body.isKinematic()) continue;
        mesh.position.copy(body.translation());
        mesh.quaternion.copy(body.rotation());
      }
      return keys.show(dt);
    },
  };
}
