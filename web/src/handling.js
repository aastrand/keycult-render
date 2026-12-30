import * as THREE from 'three';

const TAP_MS = 300;
const TAP_SLOP = 8;
const DOUBLE_TAP_SLOP = 28;
const MAX_RAISE = .35;
const DRAG_SLOP = 6;
const TAP_FORCE = .55;

// A gesture acts on whatever it starts on. On an object, one finger or the
// left button rotates it and two fingers or the right button moves it. On the
// background, OrbitControls moves the camera. Until it moves, a finger on a key
// just presses that key. Pinching or scrolling raises and
// lowers a held object, and otherwise zooms.
export function bindHandling(canvas, orbit, camera, records, physics, { begin, focus }) {
  const ray = new THREE.Raycaster();
  const cursor = new THREE.Vector2();
  const sphere = new THREE.Vector3();
  const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0));
  const up = new THREE.Vector3(0, 1, 0);
  const point = new THREE.Vector3();
  const spin = new THREE.Quaternion();
  const objects = records.map(record => record.mesh);
  const owners = new WeakMap();
  for (const record of records) record.mesh.traverse(object => owners.set(object, record));
  let drag = null;
  // An object that is touched but not yet dragged.
  let touched = null;
  const caps = new WeakMap();
  const keyOf = new Map(physics.keys.map(key => [key.object, key]));
  function registerKeyChildren(mesh) {
    const key = keyOf.get(mesh);
    const record = owners.get(mesh);
    mesh.traverse(object => {
      caps.set(object, key);
      owners.set(object, record);
    });
  }
  for (const key of physics.keys) registerKeyChildren(key.object);

  function updateRay(x, y) {
    const bounds = canvas.getBoundingClientRect();
    cursor.set(2 * (x - bounds.left) / bounds.width - 1, 1 - 2 * (y - bounds.top) / bounds.height);
    ray.setFromCamera(cursor, camera);
  }

  function pick(x, y) {
    updateRay(x, y);
    return ray.intersectObjects(objects, true)[0];
  }

  function trackball(x, y, out) {
    const dx = (x - drag.screenCenter.x) / drag.radius;
    const dy = (drag.screenCenter.y - y) / drag.radius;
    const distance = dx * dx + dy * dy;
    // The hyperbolic continuation keeps rotation responsive outside the object.
    return out.set(dx, dy, distance < .5 ? Math.sqrt(1 - distance) : .5 / Math.sqrt(distance))
      .normalize().applyQuaternion(camera.quaternion);
  }

  function place() {
    physics.place(drag.record, drag.position, drag.rotation, (drag.moving ? .022 : .026) + drag.raise);
  }

  function raise(amount) {
    drag.raise = THREE.MathUtils.clamp(drag.raise + amount, 0, MAX_RAISE);
    place();
  }

  function gesture() {
    const [a, b] = [...drag.pointers.values()];
    if (!b) return { x: a.x, y: a.y, angle: 0, spread: 0 };
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, angle: Math.atan2(b.y - a.y, b.x - a.x),
      spread: Math.hypot(b.x - a.x, b.y - a.y) };
  }

  // Restart from the current pose when a second finger lands, so the
  // object never jumps between rotating and moving.
  function rebase() {
    const { x, y, angle, spread } = gesture();
    const bounds = canvas.getBoundingClientRect();
    const projected = point.copy(drag.worldCenter).project(camera);
    drag.screenCenter.set(bounds.left + (projected.x + 1) * bounds.width / 2,
      bounds.top + (1 - projected.y) * bounds.height / 2);
    drag.radius = Math.max(50, Math.min(bounds.width, bounds.height) * .19);
    drag.moving = drag.moveButton || drag.pointers.size > 1;
    drag.angle = angle;
    drag.spread = spread;
    trackball(x, y, drag.previousOnSphere);
    plane.constant = -drag.worldCenter.y;
    updateRay(x, y);
    drag.anchored = Boolean(ray.ray.intersectPlane(plane, drag.anchor));
  }

  canvas.addEventListener('pointerdown', event => {
    if (touched && event.pointerId !== touched.id) grab();
    if (touched) {
      event.stopImmediatePropagation();
      return;
    }
    if (drag) {
      // A second finger joins the object gesture. Ignore any further ones.
      event.stopImmediatePropagation();
      if (event.pointerType === 'touch' && drag.touch && drag.pointers.size < 2) {
        drag.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
        canvas.setPointerCapture(event.pointerId);
        rebase();
      }
      return;
    }
    if (!event.isPrimary || (event.button !== 0 && event.button !== 2)) return;
    const hit = pick(event.clientX, event.clientY);
    if (!hit) return;
    const record = owners.get(hit.object);
    event.preventDefault();
    event.stopImmediatePropagation();
    orbit.enabled = false;
    begin();
    const key = caps.get(hit.object);
    const moveButton = event.shiftKey || event.button === 2;
    touched = { record, moveButton, id: event.pointerId, touch: event.pointerType === 'touch',
      x: event.clientX, y: event.clientY, key: moveButton ? null : key };
    if (touched.key) physics.press(key, TAP_FORCE);
    canvas.setPointerCapture(event.pointerId);
  }, { capture: true });

  function grab() {
    const { record, moveButton, touch, id, x, y } = touched;
    if (!physics.hold(record)) return;
    if (touched.key) physics.lift(touched.key);
    touched = null;
    const center = new THREE.Vector3(...record.center);
    const rotation = record.mesh.quaternion.clone();
    drag = {
      record, center, rotation, raise: 0,
      touch, pointers: new Map([[id, { x, y }]]),
      worldCenter: center.clone().applyQuaternion(rotation).add(record.mesh.position),
      moveButton,
      screenCenter: new THREE.Vector2(), previousOnSphere: new THREE.Vector3(), anchor: new THREE.Vector3(),
    };
    rebase();
    canvas.classList.add('dragging');
    drag.position = record.mesh.position.clone();
    place();
  }

  canvas.addEventListener('pointermove', event => {
    if (touched?.id === event.pointerId &&
      Math.hypot(event.clientX - touched.x, event.clientY - touched.y) > DRAG_SLOP) grab();
    if (touched) return;
    if (!drag) {
      if (event.pointerType === 'mouse' && event.buttons === 0) {
        canvas.classList.toggle('movable', Boolean(pick(event.clientX, event.clientY)));
      }
      return;
    }
    const pointer = drag.pointers.get(event.pointerId);
    if (!pointer) return;
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    const { x, y, angle, spread } = gesture();
    if (drag.moving) {
      updateRay(x, y);
      if (ray.ray.intersectPlane(plane, point)) {
        if (drag.anchored) drag.worldCenter.add(sphere.copy(point).sub(drag.anchor));
        drag.anchor.copy(point);
        drag.anchored = true;
      }
      // Take the short way around when the finger angle wraps.
      const twist = Math.atan2(Math.sin(angle - drag.angle), Math.cos(angle - drag.angle));
      drag.angle = angle;
      drag.rotation.premultiply(spin.setFromAxisAngle(up, -twist)).normalize();
    } else {
      trackball(x, y, sphere);
      drag.rotation.premultiply(spin.setFromUnitVectors(drag.previousOnSphere, sphere)).normalize();
      drag.previousOnSphere.copy(sphere);
    }
    const offset = drag.center.clone().applyQuaternion(drag.rotation);
    const position = drag.worldCenter.clone().sub(offset);
    position.x = THREE.MathUtils.clamp(position.x, -.65, .65);
    position.z = THREE.MathUtils.clamp(position.z, -.58, .48);
    drag.worldCenter.copy(position).add(offset);
    drag.position = position;
    raise((spread - drag.spread) * .001);
    drag.spread = spread;
  });

  function letGo() {
    if (!touched) return;
    if (touched.key) physics.lift(touched.key);
    const { id } = touched;
    touched = null;
    orbit.enabled = true;
    if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
  }

  function clear() {
    letGo();
    if (!drag) return;
    const pointers = [...drag.pointers.keys()];
    drag = null;
    orbit.enabled = true;
    canvas.classList.remove('dragging');
    for (const id of pointers) if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
  }

  function lift(event) {
    if (touched?.id === event.pointerId) letGo();
    if (!drag?.pointers.delete(event.pointerId)) return;
    // Fingers never lift at quite the same time. Let go with the first one, so
    // a two-finger flick keeps its speed.
    physics.release(drag.record);
    clear();
  }

  canvas.addEventListener('pointerup', lift);
  canvas.addEventListener('pointercancel', lift);
  canvas.addEventListener('lostpointercapture', lift);
  canvas.addEventListener('contextmenu', event => event.preventDefault());
  canvas.addEventListener('wheel', event => {
    if (touched) grab();
    if (!drag) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    const pixels = event.deltaY * (event.deltaMode === 1 ? 33 : event.deltaMode === 2 ? 400 : 1);
    raise(-pixels * .0002);
  }, { passive: false, capture: true });

  // Mobile browsers disagree about dblclick, so detect double taps here.
  let down = null;
  let tap = null;
  const near = (a, b, slop) => Math.hypot(a.x - b.x, a.y - b.y) < slop;
  canvas.addEventListener('pointerdown', event => {
    down = event.isPrimary && event.button === 0 ?
      { x: event.clientX, y: event.clientY, time: event.timeStamp } : null;
    if (!down) tap = null;
  }, { capture: true });
  canvas.addEventListener('pointerup', event => {
    const end = { x: event.clientX, y: event.clientY, time: event.timeStamp };
    const tapped = down && event.isPrimary && end.time - down.time < TAP_MS && near(down, end, TAP_SLOP);
    down = null;
    if (!tapped) {
      tap = null;
    } else if (tap && end.time - tap.time < TAP_MS + 50 && near(tap, end, DOUBLE_TAP_SLOP)) {
      tap = null;
      const hit = pick(end.x, end.y);
      // Tapping the same key twice is typing, not zooming.
      if (!hit || !caps.has(hit.object)) focus(hit?.point ?? null);
    } else {
      tap = end;
    }
  });

  return {
    clear,
    registerKeyChildren,
    get held() { return Boolean(drag || touched); },
  };
}
