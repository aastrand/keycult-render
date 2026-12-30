// Which physical key each cap answers to, row by row from the back, left to right.
const letters = text => [...text].map(letter => `Key${letter}`);
const digits = [...'1234567890'].map(digit => `Digit${digit}`);
const ROWS = [
  ['Escape', ...Array.from({ length: 12 }, (_, i) => `F${i + 1}`), 'PrintScreen', 'ScrollLock', 'Pause'],
  ['Backquote', ...digits, 'Minus', 'Equal', 'Backspace', 'Insert', 'Home', 'PageUp'],
  ['Tab', ...letters('QWERTYUIOP'), 'BracketLeft', 'BracketRight', 'Delete', 'End', 'PageDown'],
  ['CapsLock', ...letters('ASDFGHJKL'), 'Semicolon', 'Quote', 'Backslash'],
  ['ShiftLeft', 'IntlBackslash', ...letters('ZXCVBNM'), 'Comma', 'Period', 'Slash', 'ShiftRight', 'ArrowUp'],
  ['ControlLeft', 'MetaLeft', 'AltLeft', 'Space', 'AltRight', 'MetaRight', 'ContextMenu', 'ControlRight',
    'ArrowLeft', 'ArrowDown', 'ArrowRight'],
];

export function nameKeys(keys) {
  const rows = new Map();
  for (const key of keys) {
    const depth = Math.round(key.home.z * 1000);
    if (!rows.has(depth)) rows.set(depth, []);
    rows.get(depth).push(key);
  }
  const sorted = [...rows].sort(([a], [b]) => a - b).map(([, row]) => row.sort((a, b) => a.home.x - b.home.x));
  // ISO Enter spans two rows, so it stands alone between them.
  const enter = sorted.findIndex(row => row.length === 1);
  const [[tall]] = sorted.splice(enter, 1);
  Object.assign(tall, { code: 'Enter', row: 3, index: 13 });
  sorted.forEach((row, i) => {
    if (row.length !== ROWS[i]?.length) throw new Error(`Rad ${i + 1} har ${row.length} tangenter.`);
    row.forEach((key, index) => Object.assign(key, { code: ROWS[i][index], row: i, index }));
  });
}
