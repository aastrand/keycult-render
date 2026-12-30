# Keycult No. 2 TKL

A Blender study of the black anodized Keycult No. 2 TKL with a mirror-polished stainless steel baseplate, Swedish ISO keycaps, and the R2 walnut and black aluminum wrist rest.

**[Open the interactive web studio](https://aastrand.github.io/keycult-render/)** · [View the render gallery](GALLERY.md)

## GMK Noire on Disintegration

![Three-quarter view of the Keycult No. 2 TKL with GMK Noire, the walnut wrist rest, and the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Snedvy.png)

![Overhead view of the Keycult No. 2 TKL and walnut wrist rest on the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Ovanifran.png)

![Rear view of the Keycult No. 2 TKL with GMK Noire, showing the polished stainless steel and USB-C port](output/Keycult_No2_TKL_GMK_Noire_Baksida.png)

[Open the Noire Blender scene](output/Keycult_No2_TKL_GMK_Noire.blend)

## Interactive web studio

[The web studio](https://aastrand.github.io/keycult-render/) shows the Noire build in the browser, on desktop and mobile. The keyboard and wrist rest are rigid bodies with their estimated masses, so you can lift, stack and throw them. Each key has its own spring with 4 mm of travel and sinks under whatever presses on it. The polished baseplate reflects the mat and the wrist rest as they move.

Whatever you start dragging is what you control:

| | On an object | On the background |
| --- | --- | --- |
| One finger / left drag | Turn it | Rotate the view |
| Two fingers / right drag | Move it, or let go mid-motion to throw it | Pan |
| Pinch / scroll | Raise or lower it while holding it | Zoom |

Type on your keyboard, or tap a key, to press it. Double-tap or double-click an object, other than a key, to move closer. Shift with the arrow keys rotates the view. **Återställ** (Reset) puts everything back.

Keys, impacts and sliding have sound, driven by the physics. It starts with your first tap or key press, and **Ljud på** (Sound on) turns it off. The switch recordings are Gateron Ink Black from [kbsim](https://github.com/tplai/kbsim), the closest free match to the Oil King. The wood and metal knocks are from Kenney's Impact Sounds. [Sound licenses](web/public/sounds/LICENSE.txt)

To run it locally:

```bash
npm --prefix web ci
npm --prefix web run dev
```

After changing `build_scene.py`, export the model again:

```bash
blender -b --python-exit-code 1 --python scripts/export_web_scene.py --
```

GitHub Actions publishes the studio when files in `web/` change on `main`. [Physics, reflections and calibration (Swedish)](web/README.md)

## Render a build

Run from the repository root with Blender installed.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire
```

| Keycap set | `--keycaps` | Default mat | Views |
| --- | --- | --- | --- |
| GMK Noire | `noire` | Disintegration | 12 |
| GMK Foundation R2 | `foundation` (default) | Anthracite wool | 12 |
| GMK Dualshot 2 | `dualshot2` | Anthracite wool | Three-quarter and overhead |

Each build saves a self-contained `.blend` and PNGs in `output/`. Add `--output-dir /path/to/renders` after the Blender `--` separator to write elsewhere.

### Noire deskmat variants

Append `--deskmat diffraction` or `--deskmat disintegration` to render three comparison views of the selected mat. Both patterned mats are 900 × 400 × 4 mm, with stitched edges and rounded corners. The wrist rest is centered across the mat, 48.5 mm from its front edge.

The black Esc novelty matches the mat artwork. Add `--noire-ivory-accents` to a comparison for a close-up with ivory Esc and arrow keys. Use `--deskmat wool` for the full Noire build on anthracite wool.

## Keycap tools

The Swedish ISO legends are traced from vendor kit cards and projected onto the Cherry-profile keycap geometry. The outline JSON files in `assets/` store cap-local coordinates in millimeters.

```bash
# Rebuild the outlines from the bundled cards. Requires Pillow, ImageMagick, and Potrace.
python3 scripts/trace_legends.py --kit all

# Render the 88 keycap faces from a saved scene. Requires Blender and ImageMagick.
blender -b -t 10 output/Keycult_No2_TKL_GMK_Noire.blend --python-exit-code 1 \
  --python scripts/render_keycap_faces.py -- /tmp/keycap-faces --expected-count 88
```

The face renderer writes individual PNGs, atlas sheets, and a JSON index. The [bundled GMK swatch chart](references/keycap-kits/gmk-standard-colors.pdf) records the published resin colors. Foundation's BV Esc uses an estimated display RGB of `53, 51, 45`.

## References and credits

- Chassis dimensions and details come from Keycult specifications and product photography. Edge radii and mat compression are modeled estimates. The wrist rest follows the published NovelKeys drawing, including the chamfer around its top edge, and sits against the keyboard. [Source images](references/sources.json) · [Comparison cameras](references/comparison-cameras.json)
- The satin anodization and polished steel are matched visually to Lightning Keyboards' finish references. The walnut maps are generated at real scale, with open pores that drive color, roughness and relief. The color follows the TKL Walnut / Ano Black product image.
- Deskmat artwork is by apiarykeyboards. The patterned mats use Oblotzky Industries artwork and NovelKeys material and edge references. [Deskmat references](references/deskmats/)
- The Cherry-profile CAD is by Santiago Castelo and is distributed under the MIT license. [CAD source](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e) · [License](assets/Cherry-MIT.txt)
