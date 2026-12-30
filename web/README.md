# Keycult Studio

An interactive WebGL view of the No. 2 TKL. The default build pairs GMK Noire
and a Disintegration desk mat with a walnut wrist rest and black aluminium bar.
The geometry, legends and layout come from the same Blender script as the
gallery renders.

[Open the studio](https://aastrand.github.io/keycult-render/)

```sh
npm --prefix web ci
npm --prefix web run dev
```

Run `npm --prefix web run build` and open `web/dist/keycult-studio.html` in a
WebGL 2 browser for an offline preview. It includes the models, textures and
physics engine. Alternate models and textures are decoded when selected.
Opening `web/dist/index.html` from disk redirects to the
standalone file. GitHub Actions publishes the viewer when `web/` changes on
`main`.

## Controls

| Gesture | On an object | On the background |
| --- | --- | --- |
| One finger / left drag | Turn the object | Orbit the camera |
| Two fingers / right drag | Move the object or release it in motion to throw it | Pan the camera |
| Pinch / scroll | Raise or lower the held object | Zoom the camera |

Shift-drag also moves the object. Type or click a key to press it. Double-tap
an object outside its keys to move closer, or double-tap the background to reset
the camera. Shift plus the arrow keys orbits the view. **Reset** returns the
objects and camera to their starting positions.

## Configuration

Open **Configuration** to mix finishes and materials based on the NovelKeys No. 2/TKL WK
and Wrist Rest R2 TKL catalogues. NovelKeys’ configurator imagery was used for visual
comparison. The live scene uses the Blender meshes exported from this repository.

- Choose an exterior case finish independently of the bottom plate.
- Choose mirror-polished stainless steel, satin clear-coated brass or copper,
  or anodised aluminium for the bottom. Aluminium also has Horizontal, Vertical and Envelope milling patterns.
- Choose walnut or frosted polycarbonate for the wrist rest and a separate finish
  for the front bar.
- Choose black, grey or white rubber feet independently for the keyboard and wrist rest.
- Choose GMK Noire, Foundation R2, Dualshot 2, Botanical 2, Striker 2, Oblivion
  v3.1 Git Base, 8008 2 Standard (pink), Metropolis R2, NorDe WoB or Minimal 2
  (BoW). All ten use the 88-key Swedish ISO layout.
- Choose Hexagon Light, a solid in black, white, beige or grey, or a patterned
  mat from Noire, Oblivion, Botanical, Dualshot, 80082, Metropolis, Godspeed,
  NASA or Mizu. The solids keep the 900 × 400 mm woven surface and use
  colour-matched stitching.

The viewer uses the ISO WK geometry throughout. Finishes and milling patterns
are visual approximations. The simulation uses the mass and contact properties
of the reference steel-bottom keyboard and walnut rest with an aluminium bar.

[NovelKeys No. 2/TKL](https://novelkeys.com/products/keycult-no-2-tkl) ·
[Bottom plates](https://novelkeys.com/products/keycult-no-2-tkl-bottom) ·
[Wrist Rest R2](https://novelkeys.com/products/keycult-wrist-rests-r2)

[Desk mat artwork credits](public/mats/SOURCES.md) ·
[NorDe kit card credits](../references/keycap-kits/norde/README.md) ·
[Full reference credits](../README.md#references-and-credits) ·
[Bundled software and CAD notices](public/THIRD_PARTY_NOTICES.txt)

## Sound

Sound starts on the first interaction and can be muted. Phones and tablets start
muted. Tapping the speaker enables audio, including on an iPhone in silent mode
with iOS 16.4 or newer. Add `?soundinfo` to see audio diagnostics.

- The **Switch** selector offers ten MX-style switch sound packs from kbsim.
  Gateron Black Inks are the default, with a bass boost as an approximation of
  Oil Kings. Other packs use their recorded tone. A soft press sounds darker,
  a hard press brighter. Slow presses remain silent.
- Impacts follow the point of contact and selected finish. The polycarbonate
  rest has a short plastic tap and softer scrape. The anodized aluminium
  baseplate has a short clack, while stainless steel can ring.
- Sliding sound follows friction and speed. The synthesized scrape is a soft
  rasp on anodised aluminium and quieter on polished stainless steel.

[Sound sources and licences](public/sounds/LICENSE.txt)

## Reflections and comparison

The polished base uses four rays per pixel to reflect the mat, floor and wrist
rest. Sandblasted brass and copper spread those rays over a wider angle for
softer reflections. Softbox reflections come from a prepared studio environment.
Self-reflections within the keyboard are outside this approximation.

Use `?compare=close` or `?compare=rear` at 1400 × 900, or `?compare=top` at
1400 × 915, to use the matched Blender camera with the controls hidden.
At startup the viewer computes how much of the sky the areas between the keys
can see. This shading moves with the keyboard. The cap shader also approximates
light bounced from the selected case finish into the keywell.

[Blender and WebGL side by side](previews/blender-vs-web.jpg)

## Mass and centre of gravity

Values in `public/scene.json` use metres and kilograms. Centres are relative to
the corresponding glTF group.

| Object | Mass | Modelled centre of gravity |
| --- | ---: | --- |
| Assembled Keycult No. 2 TKL, aluminium/stainless steel | 3.84 kg | About 5 mm right of centre, 83 mm behind the front edge and 14 mm above the surface |
| Wrist rest, walnut and anodised aluminium | About 0.38 kg | Centred left to right, about 26 mm behind the front edge and 7 mm above the bottom |

Keycult's metric table gives 3.84 kg for the assembled aluminium/stainless model
and 2.64 kg for aluminium/aluminium, both with keycaps. The same row gives 7 lb 7
oz for aluminium/stainless, equivalent to 3.37 kg. The simulation uses the
published metric value and estimates the weight of the replaceable lower piece
from the difference between the two builds and the material densities. The
centre of gravity uses modelled volume centroids and an estimate for the
electronics, switches and keycaps.

[Keycult specifications](https://resources.keycult.com/specs_no_2_tkl.html)

The wrist rest mass integrates the modelled profile with densities of
610 kg/m³ for walnut and 2,700 kg/m³ for aluminium. Both centres of gravity and
the wrist rest weight are estimates. The keyboard collider uses a simplified
wedge and four feet. The wrist rest collider uses its modelled profile.

Each key has an individual spring with 4 mm of travel. Contact with the mat,
floor or wrist rest can depress a key and apply an equal reaction force. When
upside down, the keyboard rests on its keys until the case makes contact.
Spring force reaches 55 g at the bottom. The simulation uses a 6 g starting
force so the wrist rest can visibly depress the keys. Friction and bounce are
tuned for the viewer.

[NovelKeys](https://novelkeys.com/collections/keycult/products/keycult-wrist-rests-r2) ·
[COFORD, Guide to Hardwoods](https://www.coford.ie/media/coford/content/publications/projectreports/GuideHardwoods.pdf#page=52) ·
[INL material densities](https://inldigitallibrary.inl.gov/sites/sti/sti/Sort_12385.pdf#page=7)

## Export the models

Run from the project root. Export alternate kits one at a time.

```sh
blender -b --python-exit-code 1 --python scripts/export_web_scene.py --
blender -b -t 2 --python-exit-code 1 --python scripts/export_web_keycaps.py -- botanical
```

The main export builds the current Blender scene and prepares glTF-compatible
maps for the print, weave and walnut. Use `foundation`, `dualshot2`,
`botanical`, `striker`, `oblivion`, `80082`, `metropolis`, `wob` or `bow`
for a cap-only export. The standalone build picks up each exported kit.
