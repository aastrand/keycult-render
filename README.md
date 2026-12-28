# Keycult No. 2 TKL

Blender scene for an ISO WK Keycult No. 2 TKL with Foundation CYL R2 colors and a Keycult R2 TKL walnut/black aluminum wrist rest.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps dualshot2
```

Run from this directory. The script writes `output/Keycult_No2_TKL_GMK_Foundation_R2.blend` and twelve PNGs with the same kit prefix. Pass `-- --output-dir /path/to/renders` to render in a separate directory. All builds follow `Keycult_No2_TKL_GMK_<kit>_<view>.png`, with the mat and optional accent variant before the view for Noire comparisons. The self-contained scene opens with the three-quarter camera active. The underside render shows the polished insert, rear facet, engraved key and inset feet. The desk mat view shows the complete setup on the modeled anthracite Medium Plus pad. The direct front view isolates the rounded face by hiding the wrist rest.

The optional keycap variants each write a separate Blender file. Noire uses Swedish ISO with the International kit, black caps throughout, the quarter-circle Esc novelty, and the three 1.25u novelties on the left modifiers. It renders all twelve Foundation camera views on the Disintegration deskmat by default. The print texture is packed into the Blender file. Pass `--deskmat wool` to use the wool mat and arch Esc instead. Dualshot 2 uses Standard and International for Swedish ISO, colored arrows from Accent, and the 1.25u Start and Select caps from Novelty. It renders the three-quarter and overhead views.

For the Noire deskmat comparison, run either command below. Each writes an overhead and a three-quarter view of the full 900 × 400 × 4 mm mat, plus a closer three-quarter view of the build. The stitched corner radius is estimated from the product images.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire --deskmat diffraction
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire --deskmat disintegration
```

The Noire mat artwork is by apiarykeyboards. The print masks come from the [Oblotzky Industries product images](https://oblotzky.industries/products/gmk-cyl-noire). The material and edge reference is the [NovelKeys product photography](https://novelkeys.com/products/noire-deskpad). The Esc novelty follows the mat design, using the arch and dot for Diffraction and the quarter-circle grid for Disintegration, both based on the [Noire R2 TKL kit](https://oblotzky.industries/products/gmk-cyl-noire-r2).

Add `--noire-ivory-accents` to either command for a close-up with the matched ivory Esc novelty and four ivory arrow keys.

Both patterned mats place the front of the wrist rest 48.5 mm from the front edge, with the build centered across the mat. This aligns the wrist rest with the divider between the two bottom rows on Disintegration.

The Noire outlines are traced from NovelKeys' R2 TKL card and GMK's R2 International card. Each JSON under `assets/` stores the outline and placement in millimeters relative to the keycap.

Foundation and Dualshot 2 use the same cap-local vector outlines as Noire. The outlines follow the kit artwork, including the text-and-icon modifiers, accent arrows, and secondary and tertiary Swedish marks. Foundation uses the colored modifiers and Menu from Accents, with Alt Gr from International. Dualshot 2 uses Fn at the Menu position, which is the 1.25u cap supplied by Standard. The legend renderer projects the outlines onto the Cherry-profile CAD.

The kit color assignments follow the [Foundation palette documentation](https://matrixzj.github.io/docs/gmk-keycaps/Foundation/) and [Dualshot 2 palette documentation](https://matrixzj.github.io/docs/gmk-keycaps/Dualshot-R2/). The material metadata records the [GMK standard RGB swatches](https://www.gmk.net/fileadmin/user_upload/faq/GMK_Farbcodes_Standardfarben.pdf). The shader uses the [display swatches from Matrix](https://matrixzj.github.io/docs/gmk-keycaps/ColorCodes/) to match the kit appearance under the scene lights. The published GMK RGB table omits BV, the dark Foundation Esc resin, so that shader uses the estimated RGB value 53, 51, 45. GMK lists BV as a [standard resin](https://www.gmk.net/fileadmin/user_upload/faq/Guidelines_for_Custom_GMK_Keycap_Set_14.pdf).

| Set | Alphas | Standard modifiers | Accents |
| --- | --- | --- | --- |
| Foundation R2 | CP with BJ legends | BJ with CP legends | BV Esc, 3A Shift, P3 Control, V2 Super, TU1 Alt, 3C Menu, all with CP legends |
| Dualshot 2 | 2B with N9 legends | 2B with N9, RO2, N6, TU2 or N5 legends | N6 left, RO2 up, TU2 down, N5 right, all with N9 legends |

The native kit cards are in `references/keycap-kits/`. Chassis, wrist-rest and deskmat comparison images are in their own reference directories. [Reference sources](references/sources.json) credits the original images. [Comparison camera settings](references/comparison-cameras.json) records the poses used for the before/after report. The deskmat textures and Cherry-profile FBX used by Blender are already in `assets/`.

Rebuild the keycap outlines with Python, Pillow, ImageMagick and Potrace installed:

```bash
python3 scripts/trace_legends.py --kit all
python3 scripts/trace_legends.py --kit dualshot2 --output /tmp/legend-check
```

Render individual faces from any saved build with Blender and ImageMagick:

```bash
blender -b -t 10 output/Keycult_No2_TKL_GMK_Noire.blend --python-exit-code 1 \
  --python scripts/render_keycap_faces.py -- /tmp/keycap-faces --expected-count 88
```

The directory contains the individual PNGs, the atlas renders, and a JSON index linking each position to its keycap profile and reference legend.

The black anodized finish is tuned against Lightning Keyboards' Black / Brass and Unfinished Black cases. The Classic Stainless photos show the reflection sharpness used for the polished baseplate. The seamless studio floor falls to black around the build while preserving the ambient reflection lighting.

The walnut finish uses [Poly Haven's Walnut Veneer maps](assets/materials/walnut/README.md), laid along the wrist rest and graded against the NovelKeys TKL Walnut / Ano Black reference.

- Keycaps use Santiago Castelo's [Cherry-profile CAD](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e), with ISO Enter, barred home keys, and a convex 6.25u spacebar. The assigned GMK Foundation rows are R1/R1/R2/R3/R4/R4. The bundled FBX is licensed under MIT.
- The [Keycult case envelope](https://resources.keycult.com/specs_no_2_tkl.html) and [NovelKeys wrist-rest envelope](https://novelkeys.com/products/keycult-wrist-rests-r2) use published measurements. The chassis has a rounded plan and an inserted lower rear baseplate with a recessed USB-C port, based on the [Keycult build log](https://keycult.com/pages/no-2-build-log) and [Rev. 2 product photos](https://keycult.com/products/no-2-rev-2-waves). The continuous underside and rear insert use mirror-polished stainless steel, as shown in the [NovelKeys configurator](https://novelkeys.com/products/keycult-no-2-tkl). The plate is tucked inside the aluminum sidewalls and wraps into the drafted rear wall. The underside facet and narrow perimeter match the geometry visible in the [Keycult Rev. 2 product gallery](https://keycult.com/products/no-2-rev-2-waves) and [Lightning Keyboards' Blue Hammertone build](https://www.lightningkeyboards.com/work-pt-6/keycult-no-2-rev-2-blue-hammertone-silver). The lower front and side bevel and the smaller upper edge break use explicit geometry traced visually from accessible [Raw Edition gallery photographs](https://keycult.com/products/no-2-tkl-raw-edition). The rest has a sloped front wall, a narrow flat chamfer, a lower edge break and a stepped wood-to-metal joint. Exact edge details, rear port position and wool compression are approximations. The walnut appearance is tuned to the supplied product photo. The mat combines a packed procedural Merino fiber texture with a thin cork backing modeled from the supplied photo. The scene retains the published [Medium Plus footprint](https://grovemade.com/product/wool-felt-desk-pad/?initial=475) as its size assumption.
