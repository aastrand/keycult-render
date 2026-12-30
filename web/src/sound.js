// Recorded knocks for wood and metal, grainy noise for scraping, and switch
// sounds. The switches are Gateron Ink Black, which shares its bottom
// housing material with the Oil King. The Oil King's nylon top is softened in
// here with less upper clack. The depth of each hit is the same recording again,
// slower and muffled, so nothing in it is synthetic.
const PRESSES = ['space', 'enter', 'backspace', 'generic-r0', 'generic-r1', 'generic-r2', 'generic-r3', 'generic-r4'];
const RELEASES = ['space', 'enter', 'backspace', 'generic'];
const MAX_VOICES = 72;
const TAU = Math.PI * 2;

// The same key always gets the same small quirks.
function quirk(seed) {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return (x - Math.floor(x)) * 2 - 1;
}

// A muffled bump without any pitch of its own. Ringing tones sound like a drum.
function bump(context, softness, decay) {
  const rate = context.sampleRate;
  const buffer = context.createBuffer(1, Math.ceil(rate * decay * 6), rate);
  const data = buffer.getChannelData(0);
  let first = 0;
  let second = 0;
  let peak = 0;
  for (let i = 0; i < data.length; i++) {
    const t = i / rate;
    first += ((Math.random() * 2 - 1) - first) * softness;
    second += (first - second) * softness;
    data[i] = second * Math.min(1, t / .0015) * Math.exp(-t / decay);
    peak = Math.max(peak, Math.abs(data[i]));
  }
  for (let i = 0; i < data.length; i++) data[i] /= peak;
  return buffer;
}

const KNOCKS = { wood: ['wood-1', 'wood-2', 'wood-3'], metal: ['metal-1', 'metal-2', 'metal-3'] };
const FILES = [...PRESSES.map(name => `press-${name}`), ...RELEASES.map(name => `release-${name}`),
  ...Object.values(KNOCKS).flat()];

export async function fetchSamples(asset) {
  return Object.fromEntries(await Promise.all(FILES.map(async name => {
    const response = await fetch(asset(`sounds/${name}.mp3`));
    if (!response.ok) throw new Error(`Ljudet ${name} kunde inte läsas.`);
    return [name, await response.arrayBuffer()];
  })));
}

// Scraping: noise broken into irregular grains. Played faster, the grains come
// denser and higher, the way a quicker scrape does.
function grains(context, density, body) {
  const rate = context.sampleRate;
  const buffer = context.createBuffer(1, rate * 2, rate);
  const data = buffer.getChannelData(0);
  let level = 0;
  for (let i = 0; i < data.length; i++) {
    if (Math.random() < density / rate) level = .35 + Math.random() * .65;
    level *= 1 - 260 / rate;
    data[i] = (Math.random() * 2 - 1) * (body + (1 - body) * level);
  }
  return buffer;
}

const SCRAPES = {
  // Wood or aluminum across the ABS caps: raspy.
  keys: { density: 190, body: .10, low: 900, high: 4200, level: .34 },
  cloth: { density: 500, body: .55, low: 160, high: 1100, level: .30 },
  hard: { density: 320, body: .30, low: 1500, high: 6000, level: .16 },
};

export async function decodeSamples(context, files) {
  const load = async name => {
    const buffer = await context.decodeAudioData(files[name].slice(0));
    // Skip the silent lead-in, which varies from file to file, and level them.
    const data = buffer.getChannelData(0);
    let peak = 0;
    for (const value of data) peak = Math.max(peak, Math.abs(value));
    const start = data.findIndex(value => Math.abs(value) > peak * .06);
    return { buffer, start: Math.max(0, start / buffer.sampleRate - .0008), gain: 1 / peak };
  };
  const set = async (kind, names) => Object.fromEntries(await Promise.all(
    names.map(async name => [name, await load(`${kind}-${name}`)])));
  const [press, release] = await Promise.all([set('press', PRESSES), set('release', RELEASES)]);
  const knocks = Object.fromEntries(await Promise.all(Object.entries(KNOCKS).map(async ([kind, names]) =>
    [kind, await Promise.all(names.map(load))])));
  return { press, release, knocks };
}

export function makeVoices(context, samples, destination = context.destination) {
  const output = context.createGain();
  output.gain.value = .8;
  const boost = context.createGain();
  boost.gain.value = 3.2;
  const limiter = context.createDynamicsCompressor();
  Object.entries({ threshold: -16, knee: 8, ratio: 9, attack: .002, release: .09 })
    .forEach(([name, value]) => { limiter[name].value = value; });
  const nylon = context.createBiquadFilter();
  Object.assign(nylon, { type: 'peaking' });
  nylon.frequency.value = 3300;
  nylon.Q.value = .8;
  nylon.gain.value = -4;
  nylon.connect(boost).connect(limiter).connect(output).connect(destination);

  const matBump = bump(context, .05, .016);
  const scrapes = Object.fromEntries(Object.entries(SCRAPES).map(([kind, { density, body, low, high }]) => {
    const source = context.createBufferSource();
    source.buffer = grains(context, density, body);
    source.loop = true;
    const floor = context.createBiquadFilter();
    Object.assign(floor, { type: 'highpass' }).frequency.value = low;
    const ceiling = context.createBiquadFilter();
    Object.assign(ceiling, { type: 'lowpass' }).frequency.value = high;
    const gain = context.createGain();
    gain.gain.value = 0;
    source.connect(floor).connect(ceiling).connect(gain).connect(limiter);
    source.start();
    return [kind, { source, ceiling, gain, high }];
  }));
  let voices = 0;

  function play(buffer, { when, start = 0, rate, level, brightness, pan }) {
    if (voices >= MAX_VOICES || level < .002) return;
    voices++;
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.playbackRate.value = rate;
    const tone = context.createBiquadFilter();
    tone.type = 'lowpass';
    tone.Q.value = .5;
    tone.frequency.value = brightness;
    const gain = context.createGain();
    gain.gain.value = level;
    const side = context.createStereoPanner();
    side.pan.value = Math.max(-1, Math.min(1, pan));
    source.connect(tone).connect(gain).connect(side).connect(nylon);
    source.onended = () => { voices--; };
    source.start(when, start);
  }

  // Sculpted rows: the far rows are tall and thin-sounding, the near ones deep.
  const ROW_PITCH = [1.09, 1.035, 1, .975, .95, .93];
  function character({ code, row, index, width }) {
    const special = { Space: 'space', Enter: 'enter', Backspace: 'backspace' }[code];
    const seed = row * 31 + index;
    // Long keys ring lower. The recordings of the three special keys have that already.
    const size = special ? 1 : 1 - Math.min(.13, Math.max(0, width - .019) * 4.5);
    return {
      press: special ?? `generic-r${Math.max(0, row - 1)}`,
      release: special ?? 'generic',
      rate: (special ? .93 : .90 * ROW_PITCH[row]) * size * (1 + .035 * quirk(seed)),
      body: (code === 'Space' ? .74 : ROW_PITCH[row] * size) * (1 + .07 * quirk(seed + 500)),
      level: (code === 'Space' ? 1.2 : 1) * (1 + .16 * quirk(seed + 900)),
      bright: 1 + .22 * quirk(seed + 1300),
    };
  }

  return {
    output,
    // `force` runs from 0, a feather touch, to 1, a hard slam. `crowd` is how
    // many keys went at once.
    key(kind, key, force, pan = 0, crowd = 1) {
      const sound = key.sound ??= character(key);
      const wobble = 1 + (Math.random() - .5) * .03;
      // Soft presses land spread out like rain, hard ones all together.
      const when = context.currentTime + (crowd > 1 ? Math.random() * (.004 + .05 * (1 - force) ** 2) : 0);
      const share = 1 / Math.sqrt(Math.max(1, crowd / 5));
      const pressed = kind === 'press';
      const sample = samples[kind][pressed ? sound.press : sound.release];
      const level = (pressed ? .07 + .75 * force ** 1.35 : .05 + .16 * force) * sound.level * share;
      // Harder hits are brighter and a little higher. Soft ones turn creamy.
      play(sample.buffer, {
        when, start: sample.start, pan, level: level * sample.gain,
        rate: sound.rate * wobble * (pressed ? .87 + .17 * force : 1.04 + .06 * force),
        brightness: sound.bright * (900 + 7600 * force ** 1.4) * (pressed ? 1 : 1.25),
      });
      if (pressed) {
        play(sample.buffer, {
          when, start: sample.start, pan, level: (.10 + .5 * force) * sound.level * share * sample.gain,
          rate: sound.body * wobble * (.50 + .06 * force), brightness: 700 + 700 * force,
        });
      }
    },
    // What the body hit decides the sound: the mat, or the other object's wood
    // or metal.
    impact(kind, force, pan = 0, id = 'keyboard') {
      const when = context.currentTime;
      const wobble = 1 + (Math.random() - .5) * .08;
      if (kind === 'cloth') {
        const light = id === 'rest';
        play(matBump, { when, pan, level: (light ? .12 : .22) * force ** 1.2,
          rate: wobble * (light ? 1.7 : 1) + .08 * force, brightness: 350 + 3000 * force });
        return;
      }
      const strike = (name, level, rate, brightness) => {
        const choice = samples.knocks[name][Math.floor(Math.random() * samples.knocks[name].length)];
        play(choice.buffer, { when, start: choice.start, pan, level: level * choice.gain, rate: rate * wobble, brightness });
      };
      if (kind === 'wood') {
        strike('wood', .34 * force ** 1.1, 1.45, 1200 + 6500 * force);
        strike('metal', .05 * force ** 1.5, 1.5, 1500 + 6000 * force);
      } else {
        strike('metal', .26 * force ** 1.1, 1.55, 2200 + 9000 * force);
        strike('metal', .10 * force ** 1.4, 2.3, 2500 + 9000 * force);
      }
    },
    slide(kind, strength, speed) {
      const { source, ceiling, gain, high } = scrapes[kind];
      const now = context.currentTime;
      const pace = Math.min(1, speed / .6);
      gain.gain.setTargetAtTime(strength * SCRAPES[kind].level, now, strength ? .018 : .035);
      source.playbackRate.setTargetAtTime(.45 + 1.15 * pace, now, .03);
      ceiling.frequency.setTargetAtTime(high * (.45 + .75 * pace), now, .03);
    },
  };
}

// Browsers only allow sound after a tap or key press, so the audio starts then.
export function makeSound(asset) {
  let voices = null;
  let context = null;
  let enabled = true;
  // Files arrive with the page, so only decoding waits for the first tap.
  const files = fetchSamples(asset);
  files.catch(error => console.warn(error));
  let first = null;
  function wake() {
    if (!enabled) return;
    if (!context) {
      const Context = globalThis.AudioContext ?? globalThis.webkitAudioContext;
      if (!Context) return;
      context = new Context({ latencyHint: 'interactive' });
      files.then(data => decodeSamples(context, data)).then(async samples => {
        voices = makeVoices(context, samples);
        await context.resume();
        // The tap that started the audio should be heard too.
        if (first && performance.now() - first.time < 400 && ready()) voices.key(...first.args);
        first = null;
      }).catch(error => console.warn(error));
    }
    if (context.state !== 'running') context.resume();
  }
  for (const type of ['pointerdown', 'pointerup', 'keydown']) window.addEventListener(type, wake, { capture: true });
  document.addEventListener('visibilitychange', () => {
    if (!context) return;
    if (document.hidden) context.suspend();
    else if (enabled) context.resume();
  });
  const ready = () => enabled && voices && context.state === 'running';
  return {
    get enabled() { return enabled; },
    set enabled(value) {
      enabled = value;
      if (value) wake();
      else context?.suspend();
    },
    key(...args) {
      if (ready()) voices.key(...args);
      else if (enabled && context && args[0] === 'press') first ??= { time: performance.now(), args };
    },
    impact(...args) { if (ready()) voices.impact(...args); },
    slide(...args) { if (ready()) voices.slide(...args); },
  };
}
