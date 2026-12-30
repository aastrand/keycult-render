# Keycult No. 2 TKL

A Blender study of the black anodized Keycult No. 2 TKL with a mirror-polished stainless steel baseplate, Swedish ISO keycaps, and the R2 walnut and black aluminum wrist rest.

[View the render gallery](GALLERY.md)

[Interactive web studio](https://aastrand.github.io/keycult-render/) · [About the studio](web/README.md)

## GMK Noire on Disintegration

![Three-quarter view of the Keycult No. 2 TKL with GMK Noire, the walnut wrist rest, and the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Snedvy.png)

![Overhead view of the Keycult No. 2 TKL and walnut wrist rest on the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Ovanifran.png)

![Rear view of the Keycult No. 2 TKL with GMK Noire, showing the polished stainless steel and USB-C port](output/Keycult_No2_TKL_GMK_Noire_Baksida.png)

[Open the Noire Blender scene](output/Keycult_No2_TKL_GMK_Noire.blend)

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

- Chassis dimensions and details come from Keycult specifications and product photography. Edge radii and mat compression are modeled estimates. [Source images](references/sources.json) · [Comparison cameras](references/comparison-cameras.json)
- The satin anodization and polished steel are matched visually to Lightning Keyboards' finish references. The walnut maps are generated at real scale, with open pores that drive color, roughness and relief. The color follows the TKL Walnut / Ano Black product image.
- Deskmat artwork is by apiarykeyboards. The patterned mats use Oblotzky Industries artwork and NovelKeys material and edge references. [Deskmat references](references/deskmats/)
- The Cherry-profile CAD is by Santiago Castelo and is distributed under the MIT license. [CAD source](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e) · [License](assets/Cherry-MIT.txt)
