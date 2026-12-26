# Keycult No. 2 TKL

Blender scene for an ISO WK Keycult No. 2 TKL with Foundation CYL R2 colors and a Keycult R2 TKL walnut/black aluminum wrist rest.

```bash
blender -b -t 10 --python-exit-code 1 --python build_scene.py
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps noire
blender -b -t 10 --python-exit-code 1 --python build_scene.py -- --keycaps dualshot2
```

Run from this directory. The script writes `output/Keycult_No2_TKL_Reviderad.blend` and twelve renders to `output/`. The self-contained scene opens with the three-quarter camera active. The underside render shows the polished insert, raised edge detail, engraved key and inset feet. The desk mat view shows the complete setup on the modeled anthracite Medium Plus pad. The direct front view isolates the rounded face by hiding the wrist rest.

The optional keycap variants each write a separate Blender file, three-quarter render and overhead render. Noire uses Swedish ISO with the International kit, ivory Esc and ISO Enter accents, and the three 1.25u novelties on the left modifiers. Its saved scene uses black arrows and its extra overhead image compares the ivory arrows. It also renders a left three-quarter view, modifier close-up, front view and rear view. Dualshot 2 uses Standard and International for Swedish ISO, colored arrows from Accent, and the 1.25u Start and Select caps from Novelty. Colors and sculpted legends are visual approximations.

- Keycaps use Santiago Castelo's [Cherry-profile CAD](https://github.com/endeavoursc/cherry-mx-keycaps/tree/ac20c0fc4727bacf5cf266316c70ec2b9ac17c2e), with ISO Enter, barred home keys, and a convex 6.25u spacebar. The assigned GMK Foundation rows are R1/R1/R2/R3/R4/R4. The bundled FBX is licensed under MIT.
- The Adwaita font is used for the rendered legends. Its license is beside the bundled font.
- The [Keycult case envelope](https://resources.keycult.com/specs_no_2_tkl.html) and [NovelKeys wrist-rest envelope](https://novelkeys.com/products/keycult-wrist-rests-r2) use published measurements. The chassis has a rounded plan and an inserted lower rear baseplate with a recessed USB-C port, based on the [Keycult build log](https://keycult.com/pages/no-2-build-log) and [Rev. 2 product photos](https://keycult.com/products/no-2-rev-2-waves). The continuous underside and rear insert use mirror-polished stainless steel, as shown for the stainless bottom in the [GEON parts listing](https://geon.works/products/keycult-no-2-tkl-bottom). The lower front and side bevel and the smaller upper edge break use explicit geometry traced visually from accessible [Raw Edition gallery photographs](https://keycult.com/products/no-2-tkl-raw-edition). The rest has a sloped front wall, a narrow flat chamfer, a lower edge break and a stepped wood-to-metal joint. Exact edge details, rear port position and wool compression are approximations. The walnut appearance is tuned to the supplied product photo. The mat combines a packed procedural Merino fiber texture with a thin cork backing modeled from the supplied photo. The scene retains the published [Medium Plus footprint](https://grovemade.com/product/wool-felt-desk-pad/?initial=475) as its size assumption.
