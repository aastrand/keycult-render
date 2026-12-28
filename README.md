# Keycult No. 2 TKL

Blender scene for an ISO WK Keycult No. 2 TKL with Foundation CYL R2 colors and a Keycult R2 TKL walnut/black aluminum wrist rest.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps dualshot2
```

Run from this directory. The script writes `output/Keycult_No2_TKL_Reviderad.blend` and twelve renders to `output/`. The self-contained scene opens with the three-quarter camera active. The underside render shows the polished insert, raised edge detail, engraved key and inset feet. The desk mat view shows the complete setup on the modeled anthracite Medium Plus pad. The direct front view isolates the rounded face by hiding the wrist rest.

The optional keycap variants each write a separate Blender file. Noire uses Swedish ISO with the International kit, black caps throughout, the quarter-circle Esc novelty, and the three 1.25u novelties on the left modifiers. It renders all twelve Foundation camera views on the Disintegration deskmat by default. The print texture is packed into the Blender file. Pass `--deskmat wool` to use the wool mat and arch Esc instead. Dualshot 2 uses Standard and International for Swedish ISO, colored arrows from Accent, and the 1.25u Start and Select caps from Novelty. It renders the three-quarter and overhead views. Colors and sculpted legends are visual approximations.

For the Noire deskmat comparison, run either command below. Each writes an overhead and a three-quarter view of the full 900 × 400 × 4 mm mat, plus a closer three-quarter view of the build. The stitched corner radius is estimated from the product images.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire --deskmat diffraction
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire --deskmat disintegration
```

The Noire mat artwork is by apiarykeyboards. The print masks come from the [Oblotzky Industries product images](https://oblotzky.industries/products/gmk-cyl-noire). The material and edge reference is the [NovelKeys product photography](https://novelkeys.com/products/noire-deskpad). The Esc novelty follows the mat design, using the arch and dot for Diffraction and the quarter-circle grid for Disintegration, both based on the [Noire R2 TKL kit](https://oblotzky.industries/products/gmk-cyl-noire-r2).

Add `--noire-ivory-accents` to either command for a close-up with the matched ivory Esc novelty and four ivory arrow keys.

Both patterned mats place the front of the wrist rest 48.5 mm from the front edge, with the build centered across the mat. This aligns the wrist rest with the divider between the two bottom rows on Disintegration.

The Noire legends are traced from the [NovelKeys R2 TKL kit image](https://novelkeys.com/products/gmk-cyl-noire-keycaps) and the [GMK International kit image](https://www.gmk.net/shop/en/gmk-cyl-noire-r2-keycaps/gmk10123.4). The shapes and positions in `assets/noire-r2-legends.json` are in millimeters relative to each keycap. The trace script in `scripts/trace_noire_legends.py` reproduces them from the two native-resolution kit images with ImageMagick and Potrace.

Render the 88 isolated faces of any saved Keycult build with:

```bash
blender -b -t 10 output/Keycult_No2_TKL_GMK_Noire.blend --python-exit-code 1 \
  --python render_noire_faces.py -- /tmp/noire-faces
```

The directory contains the individual PNGs, the atlas renders, and a JSON index linking each position to its keycap profile and reference legend.

- Keycaps use Santiago Castelo's [Cherry-profile CAD](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e), with ISO Enter, barred home keys, and a convex 6.25u spacebar. The assigned GMK Foundation rows are R1/R1/R2/R3/R4/R4. The bundled FBX is licensed under MIT.
- The Adwaita font is used for the rendered legends. Its license is beside the bundled font.
- The [Keycult case envelope](https://resources.keycult.com/specs_no_2_tkl.html) and [NovelKeys wrist-rest envelope](https://novelkeys.com/products/keycult-wrist-rests-r2) use published measurements. The chassis has a rounded plan and an inserted lower rear baseplate with a recessed USB-C port, based on the [Keycult build log](https://keycult.com/pages/no-2-build-log) and [Rev. 2 product photos](https://keycult.com/products/no-2-rev-2-waves). The continuous underside and rear insert use mirror-polished stainless steel, as shown for the stainless bottom in the [GEON parts listing](https://geon.works/products/keycult-no-2-tkl-bottom). The lower front and side bevel and the smaller upper edge break use explicit geometry traced visually from accessible [Raw Edition gallery photographs](https://keycult.com/products/no-2-tkl-raw-edition). The rest has a sloped front wall, a narrow flat chamfer, a lower edge break and a stepped wood-to-metal joint. Exact edge details, rear port position and wool compression are approximations. The walnut appearance is tuned to the supplied product photo. The mat combines a packed procedural Merino fiber texture with a thin cork backing modeled from the supplied photo. The scene retains the published [Medium Plus footprint](https://grovemade.com/product/wool-felt-desk-pad/?initial=475) as its size assumption.
