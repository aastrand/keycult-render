# Keycult No. 2 TKL

A Blender study of the black anodized Keycult No. 2 TKL with a mirror-polished stainless steel baseplate, Swedish ISO keycaps, and the R2 walnut and black aluminum wrist rest.

**[Open the interactive web studio](https://aastrand.github.io/keycult-render/)** · [Render gallery](GALLERY.md)

## GMK Noire on Disintegration

![Three-quarter view of the Keycult No. 2 TKL with GMK Noire, the walnut wrist rest, and the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Snedvy.png)

![Overhead view of the Keycult No. 2 TKL and walnut wrist rest on the Disintegration deskmat](output/Keycult_No2_TKL_GMK_Noire_Ovanifran.png)

![Rear view of the Keycult No. 2 TKL with GMK Noire, showing the polished stainless steel and USB-C port](output/Keycult_No2_TKL_GMK_Noire_Baksida.png)

[Open the Noire Blender scene](output/Keycult_No2_TKL_GMK_Noire.blend)

## Interactive web studio

[The web studio](https://aastrand.github.io/keycult-render/) starts with Noire on Disintegration. In **Configuration**, you can swap between ten Swedish ISO keycap presets, change finishes and wrist rest materials, and choose a patterned or solid desk mat. The keyboard and wrist rest are rigid bodies with estimated masses, so you can lift, stack and throw them. The keys have 4 mm of travel, and the polished steel baseplate reflects the mat and wrist rest as they move.

Drag an object or the background to control it.

| | On an object | On the background |
| --- | --- | --- |
| One finger / left drag | Turn it | Rotate the view |
| Two fingers / right drag | Move it, or let go mid-motion to throw it | Pan |
| Pinch / scroll | Raise or lower it while holding it | Zoom |

Type or tap a key to press it. Double-tap or double-click an object to move closer. Shift plus the arrow keys rotates the view. **Reset** returns the objects and camera to their starting positions.

The speaker button controls sound. Phones and tablets start muted. Contact sounds follow the selected wrist rest and backplate materials. [Studio audio and sample credits](web/README.md#sound)

Run the development server from the repository root.

```bash
npm --prefix web ci
npm --prefix web run dev
```

For a single offline file, run `npm --prefix web run build` and open `web/dist/keycult-studio.html` in a WebGL 2 browser. [Studio configuration, export and physics details](web/README.md)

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
| Botanical 2, Striker 2, Oblivion Git, 8008 2, Metropolis R2, WoB and BoW | `botanical`, `striker`, `oblivion`, `80082`, `metropolis`, `wob`, `bow` | Anthracite wool | Three-quarter and overhead |

Each build saves a self-contained `.blend` and PNGs in `output/`. Add `--output-dir /path/to/renders` after the Blender `--` separator to write elsewhere.

### Noire deskmat variants

Append `--deskmat diffraction` or `--deskmat disintegration` to render three comparison views of the selected mat. Both patterned mats are 900 × 400 × 4 mm, with stitched edges and rounded corners. The wrist rest is centered across the mat, 48.5 mm from its front edge.

The black Esc novelty matches the mat artwork. Add `--noire-ivory-accents` to a comparison for a close-up with ivory Esc and arrow keys. Use `--deskmat wool` for the full Noire build on anthracite wool.

## Keycap tools

The Swedish ISO legends are traced from vendor kit cards and projected onto the Cherry-profile keycap geometry. The outline JSON files in `assets/` store cap-local coordinates in millimeters.

```bash
# Rebuild Noire, Foundation and Dualshot outlines.
python3 scripts/trace_legends.py --kit all

# Rebuild the seven additional NorDe outline sets.
python3 scripts/tracing/norde_cards.py

# Render the 88 keycap faces from a saved scene. Requires Blender and ImageMagick.
blender -b -t 10 output/Keycult_No2_TKL_GMK_Noire.blend --python-exit-code 1 \
  --python scripts/render_keycap_faces.py -- /tmp/keycap-faces --expected-count 88
```

The original tracing tools use Pillow, ImageMagick and Potrace. The NorDe tracer uses Pillow, NumPy and Potrace. The face renderer writes individual PNGs, atlas sheets, and a JSON index. The [bundled GMK swatch chart](references/keycap-kits/gmk-standard-colors.pdf) records the published resin colors. Foundation's BV Esc uses an estimated display RGB of `53, 51, 45`.

## References and credits

This is an unofficial fan-made study of Keycult's No. 2/TKL and Wrist Rest R2. The live model is exported from the Blender scene in this repository. The web viewer, lighting and physics are implemented here using three.js and Rapier. [Blender scene source](build_scene.py) · [Web export](scripts/export_web_scene.py) · [Bundled notices](web/public/THIRD_PARTY_NOTICES.txt)

- **Keycult and NovelKeys** published the dimensions, product imagery and finish references used here. The black WK top and underside comparison images combine official NovelKeys configurator layers. Those composites live in the reference folder and the live viewer uses the Blender export. The online catalogue informed the available finish combinations. The wrist rest follows NovelKeys’ R2 drawing and sample photos. [Official No. 2/TKL configurator](https://novelkeys.com/products/keycult-no-2-tkl) · [Wrist Rest R2](https://novelkeys.com/products/keycult-wrist-rests-r2) · [Keycult specifications](https://resources.keycult.com/specs_no_2_tkl.html) · [Image-by-image sources](references/sources.json) · [Comparison cameras](references/comparison-cameras.json)
- **Lightning Keyboards** photographed the finish references used to compare satin anodization and polished steel. The walnut maps are generated here and the color follows the NovelKeys TKL Walnut / Ano Black sample photo. [Classic Stainless photography](https://www.lightningkeyboards.com/work-pt-5/keycult-no-2-classic-stainless) · [Black / Brass photography](https://www.lightningkeyboards.com/work-pt-6/keycult-no-2-black-brass)
- Noire deskmat artwork is by apiarykeyboards. The Blender mats use Oblotzky Industries artwork and NovelKeys material and edge references. The web studio also uses vendor images for its patterned presets, including Zambumon's Hexagon Light. [Blender deskmat references](references/deskmats/) · [Web deskmat sources](web/public/mats/SOURCES.md)
- The keycap legends are traced from kit renders. Noire uses NovelKeys and GMK images, Foundation R2 uses NovelKeys and GMK images, and Dualshot 2 uses Omnitype images. The additional NorDe presets use renders published by Omnitype and Oblotzky Industries. [Original kit images and swatches](references/sources.json) · [NorDe kit designers and publishers](references/keycap-kits/norde/README.md)
- The Cherry-profile CAD is by Santiago Castelo and is distributed under the MIT license. [CAD source](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e) · [License](assets/Cherry-MIT.txt)
- Adwaita Sans is distributed under the SIL Open Font License. [Font credits and license](assets/Adwaita-LICENSE.txt)
- Switch recordings are from Thomas Lai's kbsim. The recorded wood and metal knocks are from Kenney's Impact Sounds. [Sound sources and licenses](web/public/sounds/LICENSE.txt)

## License

The original project code and project-owned assets are available under the [BSD Zero Clause License (0BSD)](LICENSE). Third-party materials, including reference imagery, printed artwork, CAD, fonts, sound recordings and dependencies, retain their respective rights and license terms.
