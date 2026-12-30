# Keycult-studion

En lokal, interaktiv WebGL-vy av No. 2 TKL med GMK Noire, Disintegration och
handledsstödet i valnöt och svart aluminium. Geometrin, legends och positionerna
kommer från samma Blender-skript som galleriets PNG-bilder.

[Öppna studion](https://aastrand.github.io/keycult-render/)

```sh
npm --prefix web ci
npm --prefix web run dev
```

Bygg med `npm --prefix web run build`. Öppna sedan `web/dist/keycult-studio.html`
i en WebGL 2-webbläsare. Filen innehåller modell, texturer och fysikmotor.
Om du öppnar `web/dist/index.html` direkt från disken skickar den dig vidare till
den fristående filen.

GitHub Actions bygger och publicerar sidan när `web/` ändras på `main`.

## Styrning

Det du börjar dra i är det du styr.

| | På en pryl | I bakgrunden |
| --- | --- | --- |
| Ett finger / vänsterdrag | vrid | rotera vyn |
| Två fingrar / högerdrag | flytta, eller kasta genom att släppa i farten | panorera |
| Nyp / scroll | höj och sänk medan du håller i prylen | zooma |

Skift-drag fungerar som högerdrag. Skriv på tangentbordet eller klicka på en
tangent för att trycka ner den. Dubbeltryck på en pryl, utom på tangenterna, för
att gå närmare, eller i bakgrunden för att återställa kameran. Skift och pilarna
roterar vyn. **Återställ** ställer tillbaka allt.

## Ljud

Ljudet startar vid första trycket och går att stänga av (`src/sound.js`).
På mobil och surfplatta är det avstängt tills man trycker på högtalaren.
Då hörs det även när en iPhone står på ljudlöst (iOS 16.4 och senare). Är det tyst
på en enhet visar `?ljudinfo` i adressen vad ljudmotorn gör.

- Tangenterna använder inspelningar av Gateron Ink Black från kbsim, de
  närmaste fria till Oil King. De spelas med lite mer bas och små skillnader per
  tangent. Mjuka slag låter mörkare och hårda lite ljusare.
  En tangent klickar bara om den trycks ner med fart.
- Stötar låter som tyg, trä eller aluminium, beroende på var kropparna möts.
  Träffar stödet den rostfria undersidan eller baksidan klingar stålet.
- Raspet när något glider följer friktionskraften och farten.

Källor och licenser finns i [`public/sounds/LICENSE.txt`](public/sounds/LICENSE.txt).

## Reflektioner

Stålet spårar fyra strålar per pixel mot mattan, golvet och handledsstödets profil.
Softboxarna kommer från en förberäknad studiomiljö. Tangentbordet speglar inte sig
självt.

## Massor och tyngdpunkter

Värdena i `public/scene.json` använder meter och kilogram. Tyngdpunkterna är
uttryckta i varje glTF-grupps lokala koordinater.

| Objekt | Massa | Beräknad tyngdpunkt |
| --- | ---: | --- |
| Keycult No. 2 TKL, alu/rostfritt, monterad | 3,84 kg | cirka 5 mm höger om mitten, 83 mm bakom framkanten och 14 mm över underlaget |
| Handledsstöd, valnöt och anodiserat aluminium | cirka 0,38 kg | i sidled centrerad, cirka 26 mm bakom framkanten och 7 mm över undersidan |

Keycults metriska tabell anger 3,84 kg för monterad alu/rostfritt och 2,64 kg för
alu/alu, båda med keycaps. För alu/rostfritt anges också 7 lb 7 oz, motsvarande
3,37 kg. Simuleringen använder det metriska värdet. Skillnaden mellan de
metriska värdena och densiteterna ger en uppskattad massa för den utbytbara
stålkomponenten. Den sammanvägda tyngdpunkten utgår från volymcentra i den
modellerade geometrin plus en uppskattning av elektroniken, switcharna och keycapsen.
[Keycults tekniska specifikationer](https://resources.keycult.com/specs_no_2_tkl.html)

NovelKeys anger valnöt och anodiserat aluminium. Stödets massa beräknas genom
att integrera den modellerade profilen med 610 kg/m³ för valnöt och 2 700 kg/m³
för aluminium. Stödets verkliga vikt och de båda objektens verkliga
tyngdpunkter har inte uppmätts. Tangentbordets kollisionskropp är en förenklad kil
med fyra gummifötter, medan stödet använder sin modellerade profil.

Varje tangent har en egen fjäder med 4 mm slag (`src/keys.js`). Den trycks ner av
mattan, golvet eller handledsstödet och trycker tillbaka lika mycket. Upp och ner
vilar tangentbordet därför på sina tangenter tills chassikanten tar i.
Fjädrarna ger 55 g i botten. Startkraften är satt till 6 g, mot ungefär 30 g i
verkliga brytare, för att det lätta handledsstödet ska synas trycka ner dem. Friktion och studs är inställda på känsla.
[NovelKeys](https://novelkeys.com/collections/keycult/products/keycult-wrist-rests-r2) ·
[COFORD, Guide to Hardwoods](https://www.coford.ie/media/coford/content/publications/projectreports/GuideHardwoods.pdf#page=52) ·
[INL, materialdensiteter](https://inldigitallibrary.inl.gov/sites/sti/sti/Sort_12385.pdf#page=7)

## Uppdatera modellen

Kör från projektroten:

```sh
blender -b --python-exit-code 1 --python scripts/export_web_scene.py --
```

Exporten bygger den aktuella Blender-scenen och tar fram glTF-kompatibla
texturer för trycket, väven och valnöten. Webbvyn använder ett kalibrerat
studioljus med dynamiska skuggor och metallreflektioner från omgivningen.

Jämför med galleriets PNG-bilder genom att öppna `?compare=close` eller
`?compare=rear` vid 1400 × 900, eller `?compare=top` vid 1400 × 915. De lägena använder exakt
kamerautsnitt från Blender och döljer kontrollerna.

Mjukljusen och miljöljuset kastar inga skuggor i WebGL. Därför räknas det ut en
gång vid laddning hur öppet varje ställe på tangentbordet är uppåt. Det ger
svärtan mellan tangenterna och följer med när tangentbordet flyttas
(`src/occlusion.js`).

[Se Blender och webbvyn sida vid sida](previews/blender-vs-web.jpg).
