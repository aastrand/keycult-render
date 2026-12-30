// Side profile of the wrist rest in its local frame, in meters: z runs from
// the keyboard toward the user and y up. Matches wrist_shell in build_scene.py.
export const REST_HALF_WIDTH = .178;
const DEPTH = .0685;
const SLOPE = Math.tan(8 * Math.PI / 180);

export function restProfile(gap) {
  const topFront = .020 - (DEPTH - .00235 - .00363) * SLOPE;
  return [
    [.00078, 0], [.00013, .001], [.00254, .0192], [.00363, .020],
    [DEPTH - .00235, topFront], [DEPTH - .00135, topFront - .00108],
    [DEPTH, .001], [DEPTH - .00078, 0],
  ].map(([z, y]) => [z + gap, y]);
}
