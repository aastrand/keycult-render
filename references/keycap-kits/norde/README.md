# NorDe kit cards

| Studio preset | Reference kit | Designer | Publisher |
| --- | --- | --- | --- |
| Botanical 2 | Standard and International | Hazzy | [Omnitype](https://omnitype.com/products/gmk-botanical-2-keycap-set) |
| Striker 2 | Core and International | Zambumon | [Oblotzky Industries](https://oblotzky.industries/products/gmk-cyl-striker-2) |
| Oblivion v3.1 | Git Base and International | Oblotzky | [Oblotzky Industries](https://oblotzky.industries/products/gmk-cyl-oblivion-v3-1) |
| 8008 2 | Pink Standard and International | Omnitype | [Oblotzky Industries](https://oblotzky.industries/products/gmk-cyl-80082) |
| Metropolis R2 | Base and NorDeUK | Nephlock | [Oblotzky Industries](https://oblotzky.industries/products/gmk-cyl-metropolis-r2) |
| WoB | GMK CYL NorDe WoB | Oblotzky | [Oblotzky Industries](https://oblotzky.industries/products/gmk-cyl-norde) |
| BoW | GMK Minimal 2 Standard and Norde | Janglad and Quaddepo | [Omnitype](https://omnitype.com/products/gmk-minimal-2-keycap-set) |

GMK electronic design GmbH manufactures all seven sets. The Oblivion Git Base
card credits the Git logo to Jason Long under CC BY 3.0. [Original image URLs](sources.tsv)

The studio uses Swedish ISO WK and picks the matching Nordic molds, including
third-level marks shown on the kit cards. Base-kit modifier legends are kept
as drawn, including Git commands, Striker kana and the kit's Fn or Code labels.
Each trace records the native card crop, key center and calibrated scale.

[Open the per-key comparisons](../../../output/legend-review/index.html)
Every comparison uses the web model's exported mesh in a perpendicular view
with the vendor card crop shown at the same scale.

Regenerate the legend traces with `python scripts/tracing/norde_cards.py`.
Export each updated kit one at a time with
`blender -b -t 2 --python scripts/export_web_keycaps.py -- <kit>`.
Regenerate the comparisons with `python scripts/review_web_keycaps.py output/legend-review`.
