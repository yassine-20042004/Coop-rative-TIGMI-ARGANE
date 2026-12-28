"""Generate the original botanical illustrations used by the storefront."""
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "static" / "src" / "img"
OUT.mkdir(parents=True, exist_ok=True)

DEFS = """
<defs>
  <linearGradient id="glass" x1="0" x2="1" y1="0" y2=".08">
    <stop stop-color="#472613"/><stop offset=".06" stop-color="#8b4218"/>
    <stop offset=".16" stop-color="#d77d21"/><stop offset=".29" stop-color="#a64e0f"/>
    <stop offset=".52" stop-color="#e49a31"/><stop offset=".76" stop-color="#a34c0b"/>
    <stop offset=".91" stop-color="#70320c"/><stop offset="1" stop-color="#40200e"/>
  </linearGradient>
  <linearGradient id="cap"><stop stop-color="#4e321b"/><stop offset=".18" stop-color="#b88c45"/>
    <stop offset=".42" stop-color="#ead294"/><stop offset=".75" stop-color="#9a6b2c"/><stop offset="1" stop-color="#50351b"/></linearGradient>
  <linearGradient id="paper" x2=".95" y2=".05"><stop stop-color="#d2b884"/><stop offset=".14" stop-color="#f6e8c6"/>
    <stop offset=".52" stop-color="#fff3d8"/><stop offset=".88" stop-color="#e8d3a4"/><stop offset="1" stop-color="#c9ac78"/></linearGradient>
  <linearGradient id="leaf" x2=".85" y2="1"><stop stop-color="#a6a657"/><stop offset=".48" stop-color="#65713a"/>
    <stop offset="1" stop-color="#344526"/></linearGradient>
  <radialGradient id="fruit" cx=".32" cy=".25"><stop stop-color="#e6cd74"/><stop offset=".55" stop-color="#a3a04a"/>
    <stop offset="1" stop-color="#66672c"/></radialGradient>
  <linearGradient id="jar" x2="1" y2="0"><stop stop-color="#6c3015"/><stop offset=".18" stop-color="#ad632c"/>
    <stop offset=".47" stop-color="#d78b43"/><stop offset=".83" stop-color="#94501f"/><stop offset="1" stop-color="#54260f"/></linearGradient>
  <filter id="blur"><feGaussianBlur stdDeviation="13"/></filter>
  <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".65" numOctaves="3" stitchTiles="stitch"/></filter>
  <g id="leafshape">
    <path d="M0 0 C-18 -19 -18 -58 2 -83 C22 -61 24 -26 0 0Z" fill="url(#leaf)" stroke="#566031" stroke-width="1"/>
    <path d="M0 0 Q7 -41 2 -79 M4 -25 L-10 -41 M5 -38 L15 -54 M5 -49 L-8 -61 M4 -60 L12 -70"
      fill="none" stroke="#c0b76c" stroke-opacity=".66" stroke-width="1.15"/>
  </g>
  <g id="fruitshape">
    <path d="M0 -26 C17 -23 22 -5 16 14 C11 29 -8 33 -17 17 C-27 0 -18 -23 0 -26Z"
      fill="url(#fruit)" stroke="#757337" stroke-width="1.5"/>
    <path d="M-8 -16 Q-15 -5 -12 7" fill="none" stroke="#efe09c" stroke-width="2" opacity=".55"/>
  </g>
  <g id="seal" fill="none" stroke="#87652c" stroke-width="1.2">
    <circle r="22"/><circle r="17"/>
    <path d="M0 -12 Q-10 -2 0 12 Q10 -2 0 -12Z M0 -11 V11 M-9 -4 L0 3 9 -4"/>
  </g>
</defs>
"""

def leaf(x, y, angle, scale=1):
    return f'<use href="#leafshape" transform="translate({x} {y}) rotate({angle}) scale({scale})"/>'

def fruit(x, y, angle=0, scale=1):
    return f'<use href="#fruitshape" transform="translate({x} {y}) rotate({angle}) scale({scale})"/>'

def bottle(x, y, scale=1, kind="food"):
    subtitle = {"food": "ALIMENTAIRE", "cosmetic": "COSMÉTIQUE", "bulk": "EN VRAC"}[kind]
    volume = {"food": "250 ML", "cosmetic": "100 ML", "bulk": "1 L"}[kind]
    cap = "#a77834" if kind == "food" else "#4d5939"
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <ellipse cx="103" cy="458" rx="105" ry="12" fill="#57351b" opacity=".35" filter="url(#blur)"/>
      <path d="M66 42 H134 V105 Q135 120 151 133 Q175 151 177 177 L180 419
        Q180 444 161 449 Q100 460 39 449 Q20 444 20 419 L23 177 Q25 151 49 133
        Q65 120 66 105Z" fill="url(#glass)" stroke="#583011" stroke-width="2.5"/>
      <path d="M32 189 Q33 158 60 140 Q73 128 73 106 V53" fill="none" stroke="#ffd07a" stroke-width="5" opacity=".5"/>
      <path d="M165 169 L168 417 Q169 437 152 439" fill="none" stroke="#5d280b" stroke-width="5" opacity=".55"/>
      <path d="M23 418 Q100 431 177 418 L176 431 Q174 443 157 446 Q100 454 42 446 Q25 443 24 432Z"
        fill="#69300d" opacity=".75"/>
      <rect x="61" y="10" width="78" height="52" rx="7" fill="url(#cap)" stroke="#69491f" stroke-width="2"/>
      <path d="M64 18 H136 M63 53 H138" stroke="#553c20" opacity=".65" stroke-width="2"/>
      {''.join(f'<path d="M{n} 20 V48" stroke="#53391c" opacity=".25" stroke-width="1.2"/>' for n in range(67, 136, 4))}
      <path d="M23 204 Q100 211 177 204 L178 379 Q100 388 22 379Z" fill="url(#paper)" stroke="#bd9d63" stroke-width="1"/>
      <path d="M29 213 Q100 221 171 213 M28 369 Q100 378 172 369" fill="none" stroke="#8f7137" stroke-width="1.3"/>
      <use href="#seal" transform="translate(100 244) scale(.68)"/>
      <g text-anchor="middle" fill="#43391e" font-family="Georgia,serif">
        <text x="100" y="279" font-size="17" letter-spacing="1.3">TIGMI</text>
        <text x="100" y="299" font-size="18" letter-spacing="1">ARGANE</text>
      </g>
      <g text-anchor="middle" fill="#715627" font-family="Arial,sans-serif">
        <text x="100" y="321" font-size="8.5" letter-spacing="1.1">HUILE D’ARGAN</text>
        <text x="100" y="335" font-size="7.5" letter-spacing=".9">{subtitle}</text>
        <text x="100" y="357" font-size="7.5" letter-spacing="1.2">ESSAOUIRA · {volume}</text>
      </g>
      <path d="M30 180 Q36 160 47 155" fill="none" stroke="#ffe3a0" stroke-width="3" opacity=".6"/>
    </g>"""

def jar(x, y, scale=1, kind="amlou"):
    title, subtitle = ("Amlou", "TRADITIONNEL · 200 G") if kind == "amlou" else ("Miel de thym", "ATLAS · 250 G")
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <ellipse cx="105" cy="210" rx="108" ry="10" fill="#57351b" opacity=".35" filter="url(#blur)"/>
      <path d="M17 38 Q15 53 13 67 L17 181 Q19 200 38 204 Q105 213 172 204 Q191 200 193 181
        L197 67 Q195 53 193 38Z" fill="url(#jar)" stroke="#673613" stroke-width="2"/>
      <rect x="12" y="12" width="186" height="41" rx="8" fill="url(#cap)" stroke="#6c4b24" stroke-width="2"/>
      <path d="M17 21 H193 M17 45 H193" stroke="#63431f" opacity=".55" stroke-width="2"/>
      <path d="M16 80 Q105 87 194 80 L192 165 Q105 174 18 165Z" fill="url(#paper)"/>
      <g text-anchor="middle" fill="#48391e" font-family="Georgia,serif">
        <text x="105" y="112" font-size="16" letter-spacing="1.1">TIGMI ARGANE</text>
        <text x="105" y="138" font-size="22">{title}</text>
        <text x="105" y="153" font-size="8" font-family="Arial" letter-spacing="1">{subtitle}</text>
      </g>
    </g>"""

def svg(width, height, background, content):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{DEFS}<rect width="100%" height="100%" fill="{background}"/>'
            f'{content}<rect width="100%" height="100%" filter="url(#grain)" opacity=".055" '
            'style="mix-blend-mode:multiply;pointer-events:none"/></svg>')

branch = """
<g fill="none" stroke-linecap="round">
  <path d="M-35 681 Q110 550 205 389 Q282 264 414 140" stroke="#70502b" stroke-width="13"/>
  <path d="M-35 678 Q110 545 202 389 Q279 261 414 140" stroke="#a08242" stroke-width="4"/>
  <path d="M106 557 Q118 408 75 323 M178 437 Q282 405 336 312 M250 325 Q234 225 192 174
    M301 256 Q394 249 468 192" stroke="#71572e" stroke-width="7"/>
</g>"""
for x, y, angle, size in [
    (22,625,-67,1.3),(52,600,32,1.25),(77,578,-57,1.3),(105,544,55,1.15),
    (104,505,-38,1.25),(97,461,36,1.12),(83,414,-49,1.05),(75,359,8,1.15),
    (143,489,60,1.3),(170,452,-38,1.1),(196,400,63,1.15),(227,366,-47,1.2),
    (260,326,40,1.12),(260,287,-56,1.1),(238,242,23,1.15),(210,202,-43,1.0),
    (295,272,65,1.1),(326,246,-30,1.0),(365,218,62,1.0),(400,184,-19,1.0),
    (411,151,40,.9),(250,411,75,1.12),(288,376,-28,1.0),(320,341,50,.95),
    (401,240,72,.9),(444,210,40,.9)]:
    branch += leaf(x, y, angle, size)
for x, y, angle in [(115,530,20),(137,516,-10),(192,411,35),(214,394,-10),
                     (276,294,10),(298,276,-20),(355,242,30),(378,224,-20)]:
    branch += fruit(x, y, angle, .9)

hero = """
<circle cx="590" cy="265" r="215" fill="#efc77c" opacity=".7"/>
<g fill="none" stroke="#b98138" opacity=".28" stroke-width="1.4">
""" + "".join(f'<circle cx="590" cy="265" r="{r}"/>' for r in range(170, 276, 12)) + """
</g>
<path d="M0 540 Q180 440 360 526 T900 479 V740 H0Z" fill="#d4a455"/>
<path d="M0 617 Q185 518 376 591 T900 548 V740 H0Z" fill="#c18a3d"/>
<path d="M0 675 Q215 598 425 642 T900 601 V740 H0Z" fill="#b78036"/>
""" + branch + """
<ellipse cx="595" cy="663" rx="260" ry="26" fill="#62421c" opacity=".32" filter="url(#blur)"/>
""" + bottle(415, 105, 1.19) + jar(649, 455, .92)
hero += fruit(360, 652, 60, 1.1) + fruit(390, 667, 90, .92) + leaf(385, 655, -78, .8)
(OUT / "argan-hero.svg").write_text(svg(900, 740, "#e3b66b", hero), encoding="utf-8")

for kind, bg, accent in [("food", "#ead3a2", "#d6b170"), ("cosmetic", "#d6d9bf", "#aeb792"),
                         ("amlou", "#e8cbb6", "#ceaa88")]:
    scene = f"""
    <circle cx="365" cy="259" r="192" fill="{accent}" opacity=".54"/>
    <g fill="none" stroke="#fff5dc" stroke-width="1.3" opacity=".48">
    {''.join(f'<circle cx="365" cy="259" r="{r}"/>' for r in range(152, 200, 9))}</g>
    <path d="M0 456 Q190 422 360 454 T720 442 V570 H0Z" fill="{accent}"/>
    """
    scene += leaf(185, 455, -57, 1.5) + leaf(186, 454, 27, 1.18) + fruit(198, 458, 50, .85)
    if kind == "amlou":
        scene += jar(245, 205, 1.32)
    else:
        scene += bottle(273, 52, 1.02, kind)
    scene += fruit(492, 490, -56, .8) + leaf(490, 490, 66, .75)
    (OUT / f"{kind}.svg").write_text(svg(720, 570, bg, scene), encoding="utf-8")

for kind, bg, accent in [("honey", "#f0d6a0", "#d5a75b"), ("bulk", "#ded1ac", "#c0a06b"),
                         ("almonds", "#e5c8aa", "#c8a07e")]:
    scene = f'<circle cx="360" cy="255" r="194" fill="{accent}" opacity=".55"/>'
    scene += '<path d="M0 450 Q200 425 360 455 T720 440 V570 H0Z" fill="' + accent + '"/>'
    scene += leaf(175, 458, -45, 1.3) + leaf(180, 456, 30, 1.1)
    if kind == "honey":
        scene += jar(220, 177, 1.5, "honey")
    elif kind == "bulk":
        scene += bottle(265, 51, 1.03, "bulk")
    else:
        for x, y, angle in [(290, 410, -50), (365, 375, 30), (410, 438, 60),
                            (320, 465, 80), (260, 460, -20), (365, 450, -50),
                            (430, 480, 80), (340, 415, 15), (390, 500, 35)]:
            scene += f'<g transform="translate({x} {y}) rotate({angle})"><path d="M0 -43 C38 -16 35 20 0 42 C-35 20 -38 -16 0 -43Z" fill="url(#jar)" stroke="#85512b" stroke-width="2"/><path d="M0 -38 Q-14 0 0 38 M3 -32 Q17 0 3 33" fill="none" stroke="#efb87b" opacity=".6" stroke-width="2"/></g>'
    (OUT / f"{kind}.svg").write_text(svg(720, 570, bg, scene), encoding="utf-8")
