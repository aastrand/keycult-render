// Recorded switches and knocks, with synthesized noise for sliding. The
// default Black Inks get a low-end lift to approximate Oil Kings.
const PRESSES = ['space', 'enter', 'backspace', 'generic-r0', 'generic-r1', 'generic-r2', 'generic-r3', 'generic-r4'];
const RELEASES = ['space', 'enter', 'backspace', 'generic'];
const DEFAULT_SWITCH = 'blackink';
export const SWITCH_PRESETS = {
  blackink: 'Gateron Black Inks', redink: 'Gateron Red Inks', cream: 'NovelKeys Creams',
  holypanda: 'Holy Pandas', alpaca: 'Alpacas', turquoise: 'Turquoise Tealios',
  mxblack: 'Cherry MX Blacks', mxbrown: 'Cherry MX Browns', mxblue: 'Cherry MX Blues',
  boxnavy: 'Kailh Box Navies',
};
const MAX_VOICES = 72;
const SWITCH_LEVEL = .85;
const HEADROOM = 6;
const THOCK = { pitch: 420, lift: 5, top: -10 };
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

function polycarbonateTap(context) {
  const rate = context.sampleRate;
  const buffer = context.createBuffer(1, Math.ceil(rate * .10), rate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i++) {
    const t = i / rate;
    const body = .54 * Math.sin(TAU * 630 * t) + .21 * Math.sin(TAU * 1190 * t);
    const attack = .40 * (Math.random() * 2 - 1) * Math.exp(-t / .003);
    samples[i] = Math.min(1, t / .0008) * (body * Math.exp(-t / .010) + attack);
  }
  return buffer;
}

const KNOCKS = { wood: ['wood-1', 'wood-2', 'wood-3'], metal: ['metal-1', 'metal-2', 'metal-3'],
  steel: ['steel-1', 'steel-2'], ring: ['ring-1', 'ring-2'] };
const KEY_FILES = [...PRESSES.map(name => `press-${name}`), ...RELEASES.map(name => `release-${name}`)];
const FILES = [...KEY_FILES, ...Object.values(KNOCKS).flat()];

// One file that fails to load or decode only silences that one sound.
const failures = [];
let played = 0;
async function gather(names, read) {
  const entries = await Promise.all(names.map(async name => {
    try {
      return [name, await read(name)];
    } catch (error) {
      failures.push(`${name}: ${error.message ?? error}`);
      return null;
    }
  }));
  return Object.fromEntries(entries.filter(Boolean));
}

async function fetchClip(asset, path) {
  const response = await fetch(asset(path));
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.arrayBuffer();
}

export function fetchSamples(asset) {
  return gather(FILES, name => fetchClip(asset, `sounds/${name}.wav`));
}

async function fetchSwitch(asset, preset) {
  // The MX Blue bank uses generic recordings for the stabilised keys too.
  const names = preset === 'mxblue' ? KEY_FILES.filter(name => name.includes('generic')) : KEY_FILES;
  const entries = await Promise.all(names.map(async name =>
    [name, await fetchClip(asset, `sounds/switches/${preset}/${name}.mp3`)]));
  return Object.fromEntries(entries);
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
  // Wood or aluminum across the ABS caps: a whisper, more air than grit.
  keys: { density: 700, body: .8, low: 750, high: 3000, level: .15 },
  // Cloth over rubber: a dull brush without any hiss.
  cloth: { density: 420, body: .7, low: 70, high: 380, level: 1.5 },
  hard: { density: 320, body: .30, low: 1500, high: 6000, level: .40 },
  polycarbonate: { density: 520, body: .44, low: 550, high: 2450, level: .36 },
  // Anodizing has a soft, fine rasp. Polished steel slides more quietly with
  // a slightly brighter overtone from the backplate.
  aluminium: { density: 760, body: .68, low: 220, high: 2050, level: .19, resonance: 690 },
  steel: { density: 920, body: .88, low: 470, high: 3800, level: .13, resonance: 1750 },
};

export async function decodeSamples(context, files) {
  const samples = await gather(Object.keys(files), async name => {
    const buffer = await context.decodeAudioData(files[name].slice(0));
    // Skip the silent lead-in, which varies from file to file, and level them.
    const data = buffer.getChannelData(0);
    let peak = 0;
    for (const value of data) peak = Math.max(peak, Math.abs(value));
    const start = data.findIndex(value => Math.abs(value) > peak * .015);
    return { buffer, start: Math.max(0, start / buffer.sampleRate - .0008), peak };
  });
  const switches = (kind, names) => Object.fromEntries(names.map(name =>
    [name, samples[`${kind}-${name}`] ?? samples[`${kind}-generic-r2`] ?? samples[`${kind}-generic`]]));
  return {
    count: Object.keys(samples).length,
    press: switches('press', PRESSES), release: switches('release', RELEASES),
    knocks: Object.fromEntries(Object.entries(KNOCKS).map(([kind, names]) =>
      [kind, names.map(name => samples[name]).filter(Boolean)])),
  };
}

export function makeVoices(context, samples, destination = context.destination) {
  const output = context.createGain();
  output.gain.value = .8;
  const boost = context.createGain();
  boost.gain.value = 3.2;
  // Straight through up to .7, then rounded off, so pile-ups don't crackle. A
  // compressor would blunt the attack that makes a switch sound like one.
  const shield = context.createWaveShaper();
  shield.curve = Float32Array.from({ length: 4097 }, (_, i) => {
    const x = (i / 2048 - 1) * HEADROOM;
    const size = Math.abs(x);
    return size < .7 ? x : Math.sign(x) * (.7 + .28 * Math.tanh((size - .7) / .28));
  });
  const fit = context.createGain();
  fit.gain.value = 1 / HEADROOM;
  boost.connect(fit).connect(shield).connect(output).connect(destination);

  // More thock: lift the low end the recordings already have, and ease the top.
  const switches = context.createBiquadFilter();
  Object.assign(switches, { type: 'peaking' });
  switches.frequency.value = THOCK.pitch;
  switches.Q.value = .55;
  switches.gain.value = THOCK.lift;
  const top = context.createBiquadFilter();
  Object.assign(top, { type: 'highshelf' });
  top.frequency.value = 3800;
  top.gain.value = THOCK.top;
  switches.connect(top).connect(boost);

  const matBump = bump(context, .032, .022);
  const plasticTap = polycarbonateTap(context);
  const scrapes = Object.fromEntries(Object.entries(SCRAPES).map(([kind, { density, body, low, high, resonance }]) => {
    const source = context.createBufferSource();
    source.buffer = grains(context, density, body);
    source.loop = true;
    const floor = context.createBiquadFilter();
    Object.assign(floor, { type: 'highpass' }).frequency.value = low;
    const ceiling = context.createBiquadFilter();
    Object.assign(ceiling, { type: 'lowpass' }).frequency.value = high;
    const gain = context.createGain();
    gain.gain.value = 0;
    source.connect(floor).connect(ceiling);
    if (resonance) {
      const tone = context.createBiquadFilter();
      tone.type = 'peaking';
      tone.frequency.value = resonance;
      tone.Q.value = 1.8;
      tone.gain.value = 4;
      ceiling.connect(tone).connect(gain);
    } else ceiling.connect(gain);
    gain.connect(fit);
    source.start();
    return [kind, { source, ceiling, gain, high }];
  }));
  let voices = 0;

  function play(buffer, { when, start = 0, rate, level, brightness, pan, into = boost }) {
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
    source.connect(tone).connect(gain).connect(side).connect(into);
    source.onended = () => { voices--; };
    source.start(when, start);
    played++;
  }

  function character({ code, row, index }) {
    const special = { Space: 'space', Enter: 'enter', Backspace: 'backspace' }[code];
    const seed = row * 31 + index;
    return {
      // The recordings already run from the tall back row to the low front row.
      press: special ?? `generic-r${Math.max(0, row - 1)}`,
      release: special ?? 'generic',
      rate: (row === 0 ? 1.035 : 1) * (1 + .022 * quirk(seed)),
      level: 1 + .12 * quirk(seed + 900),
    };
  }

  return {
    output,
    // `force` runs from 0, a feather touch, to 1, a hard slam. `crowd` is how
    // many keys went at once.
    key(kind, key, force, pan = 0, crowd = 1, recordings = samples) {
      const sound = key.sound ??= character(key);
      const wobble = 1 + (Math.random() - .5) * .016;
      // Soft presses land spread out like rain, hard ones all together.
      const when = context.currentTime + (crowd > 1 ? Math.random() * (.004 + .05 * (1 - force) ** 2) : 0);
      const share = 1 / Math.sqrt(Math.max(1, crowd / 5));
      const pressed = kind === 'press';
      const sample = recordings[kind][pressed ? sound.press : sound.release];
      if (!sample) return;
      // Around .5 is normal typing and leaves the recording alone. Softer gets
      // darker and lower, harder a little higher.
      play(sample.buffer, {
        when, start: sample.start, pan, into: recordings === samples ? switches : boost,
        level: SWITCH_LEVEL * sound.level * share * (pressed ? .12 + 1.76 * force ** 1.2 : .5 + force),
        rate: sound.rate * wobble * (pressed ? .95 + .10 * force : 1),
        brightness: pressed && force < .4 ? 2600 + 34000 * force : 20000,
      });
    },
    impact(kind, force, pan = 0, id = 'keyboard', plate, bodyMaterial) {
      const when = context.currentTime;
      const wobble = 1 + (Math.random() - .5) * .08;
      const strike = (name, level, rate, brightness) => {
        const choices = samples.knocks[name];
        const choice = choices[Math.floor(Math.random() * choices.length)];
        if (!choice) return;
        play(choice.buffer, { when, start: choice.start, pan, level: level / choice.peak, rate: rate * wobble, brightness });
      };
      if (kind === 'cloth') {
        const light = id === 'rest';
        play(matBump, { when, pan, level: (light ? .15 : .26) * force ** 1.2,
          rate: wobble * (light ? 1.2 : .9), brightness: 220 + 480 * force });
        if (plate === 'aluminium') strike('metal', .042 * force ** 1.5, 1.18, 660);
        if (bodyMaterial === 'polycarbonate') play(plasticTap, { when, pan,
          level: .075 * force ** 1.35, rate: wobble, brightness: 380 + 480 * force });
        return;
      }
      if (kind === 'polycarbonate') {
        play(plasticTap, { when, pan, level: .32 * force ** 1.1,
          rate: wobble, brightness: 1700 + 3300 * force });
      }
      if (plate === 'steel') {
        // The polished baseplate is a big, bare slab: a hard clonk that rings on.
        if (kind !== 'polycarbonate') strike(kind, .20 * force, kind === 'wood' ? 1.45 : 1.55, 1500 + 7000 * force);
        strike('steel', .24 * force ** 1.1, .78, 3000 + 12000 * force);
        strike('ring', .24 * force ** 1.2, 2.3, 2500 + 8000 * force);
        return;
      }
      if (plate === 'aluminium') {
        if (kind === 'wood') strike('wood', .15 * force, 1.38, 1800 + 3600 * force);
        strike('metal', .23 * force ** 1.1, 1.18, 1400 + 4500 * force);
        return;
      }
      if (kind === 'polycarbonate') return;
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
export function makeSound(asset, enabled = true) {
  let voices = null;
  let context = null;
  let samples = null;
  let selected = DEFAULT_SWITCH;
  const downloads = new Map();
  const banks = new Map();
  let first = null;
  let attempts = 0;
  let asked = 0;
  // Files arrive with the page, so only decoding waits for the first tap.
  const files = fetchSamples(asset);
  const ready = () => enabled && voices && context.state === 'running';
  const keysReady = () => ready() && (selected === DEFAULT_SWITCH || banks.has(selected));

  function download(preset) {
    if (!downloads.has(preset)) downloads.set(preset, fetchSwitch(asset, preset).catch(error => {
      downloads.delete(preset);
      throw error;
    }));
    return downloads.get(preset);
  }

  async function decodeBank(opened, preset) {
    if (banks.has(preset)) return;
    const data = await download(preset);
    const bank = await decodeSamples(opened, data);
    if (bank.count !== Object.keys(data).length) throw new Error(`Could not decode ${SWITCH_PRESETS[preset]}.`);
    banks.set(preset, bank);
  }

  function playKey(args) {
    const bank = selected === DEFAULT_SWITCH ? samples : banks.get(selected);
    if (bank) voices.key(args[0], args[1], args[2], args[3], args[4], bank);
  }

  function open() {
    const Context = globalThis.AudioContext ?? globalThis.webkitAudioContext;
    if (!Context) return;
    context?.close().catch(() => {});
    voices = null;
    attempts++;
    asked = performance.now();
    const opened = new Context();
    context = opened;
    const replay = () => {
      // The tap that started the audio should be heard too.
      if (!first || !keysReady()) return;
      if (performance.now() - first.time < 600) playKey(first.args);
      first = null;
    };
    opened.onstatechange = replay;
    (async () => {
      samples ??= await decodeSamples(opened, await files);
      if (context !== opened) return;
      voices = makeVoices(opened, samples);
      if (selected !== DEFAULT_SWITCH) await decodeBank(opened, selected);
      if (context !== opened) return;
      replay();
    })().catch(error => failures.push(String(error)));
  }

  function wake(event) {
    if (!enabled) return;
    // A finger going down doesn't count as permission yet, only lifting it does.
    if (event?.type === 'pointerdown' && event.pointerType !== 'mouse') return;
    // Some phones leave the first attempt stuck. Start over on a later tap.
    if (!context || (context.state !== 'running' && performance.now() - asked > 700)) open();
    if (context && context.state !== 'running') context.resume().catch(() => {});
  }
  for (const type of ['pointerdown', 'pointerup', 'touchend', 'click', 'keydown']) {
    window.addEventListener(type, wake, { capture: true });
  }
  document.addEventListener('visibilitychange', () => {
    if (!context) return;
    if (document.hidden) context.suspend();
    else if (enabled) context.resume().catch(() => {});
  });
  return {
    async selectSwitch(preset) {
      if (preset !== DEFAULT_SWITCH) {
        await download(preset);
        if (context) await decodeBank(context, preset);
      }
      selected = preset;
    },
    get enabled() { return enabled; },
    set enabled(value) {
      enabled = value;
      asked = performance.now();
      // Tapping the speaker asks for sound, so play even if an iPhone is on silent.
      if (navigator.audioSession) navigator.audioSession.type = value ? 'playback' : 'auto';
      if (value) wake();
      else context?.suspend();
    },
    // For `?soundinfo`, which shows on a phone why it is silent.
    describe() {
      if (!enabled) return 'Sound is off. Tap the speaker to enable it.';
      return ['Sound is on', `engine: ${context?.state ?? 'not started'}`,
        `clock ${context?.currentTime.toFixed(1) ?? '–'} s`, `${context?.sampleRate ?? '–'} Hz`,
        `files ${samples?.count ?? 0}/${FILES.length}`, `attempts ${attempts}`, `played ${played}`,
        SWITCH_PRESETS[selected],
        `audio mode ${navigator.audioSession?.type ?? 'unavailable'}`,
        ...failures.slice(0, 3)].join(' · ');
    },
    key(...args) {
      if (keysReady()) playKey(args);
      else if (enabled && args[0] === 'press') first = { time: performance.now(), args };
    },
    impact(...args) { if (ready()) voices.impact(...args); },
    slide(...args) { if (ready()) voices.slide(...args); },
  };
}
