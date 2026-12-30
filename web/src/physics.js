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

const SILENT = { key() {}, impact() {}, slide() {} };
const IMPACT_SPEED = .09; // m/s
const LOUDEST_IMPACT = 1.8;
const IMPACT_PAUSE = .05; // s
// Bodies that already lean on each other only knock when they really jolt.
const LEANING = .06; // s
const LEANING_JOLT = .4; // m/s
const SLIDE_SPEED = .012; // m/s
// Friction power, in watts, at which each kind of sliding is at its loudest.
const SLIDES = { keys: 2.5, cloth: 22, hard: 6, polycarbonate: 6, aluminium: 6, steel: 6 };
// The aluminum strip along the front of the wrist rest starts here.
const STRIP = .049;
// The baseplate covers the underside and lower rear face.
const PLATE = { rear: -.1336, seam: 0.01695 };

export async function makePhysics(records, { matCenterZ, restGap }, emit = SILENT) {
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
  const floor = world.createCollider(RAPIER.ColliderDesc.cuboid(4, .08, 4)
    .setTranslation(0, -.0841, 0).setFriction(.55).setRestitution(.50));
  const mat = world.createCollider(RAPIER.ColliderDesc.cuboid(MAT.halfWidth, .002, MAT.halfDepth)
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

  const slides = Object.fromEntries(Object.keys(SLIDES).map(kind => [kind, { power: 0, load: 0 }]));
  function slid(kind, load, speed) {
    if (speed < SLIDE_SPEED) return;
    slides[kind].power += load * speed;
    slides[kind].load += load;
  }

  const keys = makeKeys(records.find(record => record.id === 'keyboard'), records.find(record => record.id === 'rest'), {
    profile: restProfile(restGap), halfWidth: REST_HALF_WIDTH, emit, slid,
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

  // What touches what right now, how hard, and how fast it slides.
  const [keyboard, rest] = ['keyboard', 'rest'].map(id => records.find(record => record.id === id));
  const pairs = [
    ...keyboard.colliders.map(collider => [collider, rest.collider, keyboard, rest]),
    ...records.flatMap(record => [mat, floor].map(ground => [record.collider, ground, record, null])),
  ];
  const contacts = [];
  const relative = new THREE.Vector3();
  const spin = new THREE.Vector3();
  const facing = new THREE.Vector3();
  const turnBack = new THREE.Quaternion();
  function velocityAt({ body }, at, out) {
    out.copy(at).sub(body.worldCom());
    return out.copy(spin.copy(body.angvel()).cross(out)).add(body.linvel());
  }
  function touch() {
    contacts.length = 0;
    for (const pair of pairs) {
      const [a, b, record, other] = pair;
      const since = pair.since ?? 0;
      pair.since = 0;
      if (record.body.isSleeping() && (!other || other.body.isSleeping())) continue;
      world.contactPair(a, b, manifold => {
        let impulse = 0;
        for (let i = 0; i < manifold.numContacts(); i++) impulse += manifold.contactImpulse(i);
        if (!impulse || !manifold.numSolverContacts()) return;
        point.copy(manifold.solverContactPoint(0));
        velocityAt(record, point, relative);
        if (other) relative.sub(velocityAt(other, point, motion));
        facing.copy(manifold.normal());
        relative.addScaledVector(facing, -relative.dot(facing));
        let kind = 'cloth';
        let plate;
        if (other || record.id === 'keyboard') {
          turnBack.copy(record.body.rotation()).invert();
          const under = Math.abs(spin.copy(facing).applyQuaternion(turnBack).y) > .7;
          spin.copy(point).sub(record.body.translation()).applyQuaternion(turnBack);
          const onPlate = under ? spin.y < .006 : spin.z < PLATE.rear && spin.y < PLATE.seam;
          if (onPlate && a === record.collider) plate = record.plateSound ?? 'steel';
        }
        if (other) {
          turnBack.copy(other.body.rotation()).invert();
          const onStrip = point.sub(other.body.translation()).applyQuaternion(turnBack).z > STRIP;
          kind = onStrip ? 'metal' : other.bodySound ?? 'wood';
        }
        pair.since = since + STEP;
        contacts.push({ record, other, kind, plate, impulse, leaning: since > LEANING });
        let scrape = 'cloth';
        if (other) {
          if (plate === 'aluminium' || plate === 'steel') scrape = plate;
          else scrape = kind === 'polycarbonate' ? kind : 'hard';
        }
        slid(scrape, impulse / STEP, relative.length());
      });
    }
  }

  // A sudden change of speed during a step means the body hit something.
  function feel(record) {
    record.pause = Math.max(0, (record.pause ?? 0) - STEP);
    record.jolt = 0;
    if (record.body.isSleeping()) return;
    motion.copy(record.body.linvel()).sub(record.before);
    if (!grips.has(record)) motion.y += 9.81 * STEP;
    record.jolt = motion.length();
  }

  function listen(record) {
    if (record.jolt < IMPACT_SPEED || record.pause) return;
    let hit = null;
    for (const contact of contacts) {
      if ((contact.record === record || contact.other === record) && contact.impulse > (hit?.impulse ?? 0)) hit = contact;
    }
    if (!hit) return;
    // Both bodies feel the same knock, the light one most, but it is one sound.
    const jolt = Math.max(hit.record.jolt, hit.other?.jolt ?? 0);
    if (hit.leaning && jolt < LEANING_JOLT) return;
    hit.record.pause = IMPACT_PAUSE;
    if (hit.other) hit.other.pause = IMPACT_PAUSE;
    emit.impact(hit.kind, Math.min(1, jolt / LOUDEST_IMPACT), record, hit.plate);
  }

  function hearSlides(time) {
    for (const [kind, slide] of Object.entries(slides)) {
      const power = time ? slide.power * STEP / time : 0;
      emit.slide(kind, Math.min(1, Math.sqrt(power / SLIDES[kind])), slide.load ? slide.power / slide.load : 0);
      slide.power = slide.load = 0;
    }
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
    press: keys.press,
    lift: keys.lift,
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
      hearSlides(0);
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
      let stepped = 0;
      while (accumulator >= STEP) {
        driveGrips();
        keys.step(STEP);
        for (const record of records) (record.before ??= new THREE.Vector3()).copy(record.body.linvel());
        world.step();
        touch();
        records.forEach(feel);
        records.forEach(listen);
        stepped += STEP;
        accumulator -= STEP;
      }
      if (stepped) hearSlides(stepped);
      for (const { body, mesh } of records) {
        if (body.isKinematic()) continue;
        mesh.position.copy(body.translation());
        mesh.quaternion.copy(body.rotation());
      }
      return keys.show(dt);
    },
  };
}
