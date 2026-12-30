"""Build the project network as a Mermaid block for the profile README.

Eight domain hubs sit on a board, placed so related domains are neighbours. Each project
sits next to its main domain, or between domains when it belongs to several, and a
curved connector runs to every domain it belongs to, in that domain's colour. Each one
takes the free spot that suits it best, so no label touches another; when the board is
full the build stops and asks for a larger HEIGHT.
The board is tilted in perspective, and the projection is computed here: the browser
draws a flat picture, so text keeps its sharp antialiasing at every zoom level.
The board is drawn 1:1 for GitHub's 846 px README column.
Every project is a Mermaid `click` link, so it opens its repo.
SVG paints nodes in file order and has no z-index, so the descriptions are nodes of their own,
written last: the one of the hovered project shows in front of everything else.

Rules learnt on github.com:
- a single quote anywhere in the init JSON makes GitHub drop the whole directive;
- every rule is scoped under #diagram, so the root <svg> itself cannot be styled;
- the CSS is re-serialized by the browser: no multi-layer `background` shorthand with var();
- clickable nodes sit in an <a> that carries Mermaid's own position: cancel it;
- the viewBox is measured after this CSS applies (first frame), so geometry must not animate;
- a CSS 3D transform makes Chrome draw the board as a texture, which blurs the text;
- GitHub sets the svg height to the viewBox height: a viewBox wider than the column leaves
  empty space under the drawing, and its zoom buttons then zoom toward that space;
- Mermaid's 50,000-character limit is applied after the init directive is removed, so the CSS is
  free: only the diagram code counts (see diagram_code), about 240 characters a project;
- WebKit (Safari, every iPhone browser) keeps an SVG transform attribute under `transform:none`, so
  Mermaid's own positions are cancelled with translate(0);
- WebKit also paints positioned HTML inside a foreignObject from the svg's top left corner and ignores
  every SVG transform above it, so each node carries its place on the board (--x, --y) and the
  @supports (hanging-punctuation:first) block, which only WebKit reads, moves, dims (--o) and zooms the HTML itself;
- labels measure 0x0, so Mermaid writes width="0" height="0" on every foreignObject, and
  Firefox draws nothing for a zero-size foreignObject: CSS gives each one 1px.
"""
import math, sys, json, random, re
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from projects import CLUSTERS, HUBS, PROJECTS, CAPTIONS

GH = "https://github.com/Marc-Dvci/"
COLUMN = 846                       # width of the README column on the profile page
HEIGHT = 820                       # height of the board; raise it when the projects run out of room
STEP = 5                           # grid the projects are placed on
NEAREST = 4000                     # spots tried for each project, cheapest first
SPREAD = (.28, 30)                 # projects with the same domains: along the way (share of it) and sideways (pixels)
RING = 72                          # how far a project sits from its only domain
MAIN = 2                           # pull of the main domain against 1 for each other one
PAD = 48                           # GitHub's flowchart diagramPadding around the measured box
EDGE = 14                          # breathing room between the outermost label and the frame
TILT = 38
SIN, COS = math.sin(math.radians(TILT)), math.cos(math.radians(TILT))
DIST = 1500                        # viewer distance, in board pixels
GAMMA = 0.5                        # labels shrink with depth by k ** GAMMA (dots and glows by k)
FONT = 13                          # project label size at mid depth, in screen pixels
HUB_FONT = 14.5
HUB_LIFT = 20                      # the domain name sits this far above its glowing core
GAP = 10                           # space between a project's dot and its label
CAPTION = 346                      # room a description needs beside its dot: 334 for the box, GAP and a margin
ZOOM = (.55, 3)                    # Shift + wheel zooms the map between these scales
CELLS = (16, 12)                   # hover grid that moves the zoom centre to the pointer
GLIDE = "1.1s cubic-bezier(.22,.61,.36,1)"   # how the view follows the pointer while zoomed
BUTTONS = (124, 120)               # GitHub's zoom and pan buttons cover this much of the bottom right
TOOLS = (92, 48)                   # and its two buttons this much of the top right
INK = "#e6edf3"
BG = "#0b0f17"
GOLD = "#fcd34d"
EASE = "cubic-bezier(.16,1,.3,1)"
FONTS = "Segoe UI Variable Text,Segoe UI,-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
DESC_FILE = Path(__file__).parent / "descriptions.json"
# clips shown under a project's description, fetched from this repo on the first hover: repo -> assets/clips/<name>.webp
CLIPS = {"Mantel": "mantel", "FieldScreen_AI": "fieldscreen", "Footlight": "footlight", "Hodgkin-s-Razor": "hodgkin",
         "On-the-Line": "ontheline", "Raccord": "raccord", "orbite-orbitsight": "orbite", "lockstep": "lockstep",
         "covered": "covered", "LUMEN": "lumen", "readback": "readback", "Mizan": "mizan", "Vitrify": "vitrify"}
CLIP_URL = "https://raw.githubusercontent.com/Marc-Dvci/Marc-Dvci/main/assets/clips/"
CLIP_H = 172                       # height a clip adds to its description


def descriptions():
    """Profile caption if set in projects.CAPTIONS, else the first sentence of the repo description."""
    raw = {r["name"]: (r["description"] or "") for r in json.loads(DESC_FILE.read_text(encoding="utf-8"))}
    out = {}
    for repo, text in raw.items():
        text = text.replace(" — ", ": ").strip()
        cut = text.find(". ")
        first = text[:cut + 1] if cut > 0 else text
        out[repo] = first
    out.update(CAPTIONS)
    return {r: t.replace('"', "").replace("#", "").replace(";", ",") for r, t in out.items()}


def label_w(name, win, f):
    return len(name) * f * (0.58 if win else 0.54) + GAP + 4


def hub_tag(label, k):
    f = HUB_FONT * k ** GAMMA
    return len(label) * f * 0.8 + 14, f * 1.5


def depth_at(y):
    """Depth scale k of the tilted board at screen height y (k > 1 in front, k < 1 at the back)."""
    b = y * DIST / (DIST * COS + y * SIN)
    return DIST / (DIST - b * SIN)


def arc_points(x, y, tx, ty, bulge, flip):
    """Points of the connector drawn by arc(): half an ellipse standing on the line to the hub."""
    u = np.linspace(.08, .92, 16)
    h = bulge * math.hypot(tx - x, ty - y) * 2 * np.sqrt(u * (1 - u)) * (-1 if flip else 1)
    a = math.atan2(ty - y, tx - x)
    return x + (tx - x) * u + h * math.sin(a), y + (ty - y) * u - h * math.cos(a)


def layout(seed=1, rounds=7):
    """Place every project on a board of COLUMN x HEIGHT pixels.

    A project that belongs to several domains is drawn between them, nearer its main one; the
    others fan out around their domain, away from the middle of the board. Each takes the
    cheapest free spot of the whole board in turn, and nothing may touch another label, a
    domain name or GitHub's buttons. Returns the layout and its total cost.
    """
    rnd = random.Random(seed)
    W = COLUMN - .75
    x0, x1, y0, y1 = frame = -W / 2, W / 2, -HEIGHT / 2, HEIGHT / 2
    hubs = {k: (x0 + u * W, y0 + v * HEIGHT, depth_at(y0 + v * HEIGHT)) for k, (u, v) in HUBS.items()}
    meta = {r: dict(name=n, k=k, others=o, win=w is not None, result=w) for r, n, k, o, w in PROJECTS}

    ax, ay = np.arange(x0 + EDGE, x1 - EDGE, STEP), np.arange(y0 + EDGE, y1 - EDGE, STEP)
    gx, gy = (g.ravel() for g in np.meshgrid(ax, ay))
    gk = depth_at(gy)
    gf = FONT * gk ** GAMMA

    taken = [(x1 - BUTTONS[0] - 4, x1, y1 - BUTTONS[1] - 4, y1), (x1 - TOOLS[0], x1, y0, y0 + TOOLS[1])]
    for k, (hx, hy, hk) in hubs.items():
        hw, hh = hub_tag(CLUSTERS[k][0], hk)
        ty = hy - HUB_LIFT * hk
        taken += [(hx - hw / 2 - 6, hx + hw / 2 + 6, ty - hh / 2 - 3, ty + hh / 2 + 3),
                  (hx - 17 * hk, hx + 17 * hk, hy - 17 * hk, hy + 17 * hk)]

    spots = {}
    for r, m in meta.items():
        hx, hy, _ = hubs[m["k"]]
        w = label_w(m["name"], m["win"], gf)
        left = gx < hx
        box = np.stack([np.where(left, gx - w, gx - 8), np.where(left, gx + 8, gx + w), gy - gf * .7, gy + gf * .7])
        ok = (box[0] > x0 + 6) & (box[1] < x1 - 6)
        for a0, a1, b0, b1 in taken:
            ok &= ~((box[0] < a1) & (box[1] > a0) & (box[2] < b1) & (box[3] > b0))
        if m["others"]:                       # between its domains
            n = len(m["others"])
            same = [q for q, v in meta.items() if v["k"] == m["k"] and v["others"] == m["others"]]
            i = same.index(r) - (len(same) - 1) / 2
            ex, ey = (sum(hubs[o][a] for o in m["others"]) / n for a in (0, 1))
            share = n / (MAIN + n) + SPREAD[0] * i / len(same)
            aside = SPREAD[1] * (-1 if same.index(r) % 2 else 1) * (len(same) > 1) / math.dist((hx, hy), (ex, ey))
            cx, cy = hx + (ex - hx) * share - (ey - hy) * aside, hy + (ey - hy) * share + (ex - hx) * aside
            cost = np.hypot(gx - cx, gy - cy)
        else:                                 # around its domain, on the outer side
            d = np.hypot(gx - hx, (gy - hy) * 1.15)
            out = math.hypot(hx, hy)
            side = ((gx - hx) * hx + (gy - hy) * hy) / (np.maximum(d, 1) * max(out, 1))
            cost = np.abs(d - RING) - 26 * side * min(1, out / 200)
        for k, (qx, qy, _) in hubs.items():   # never looks like part of a domain it isn't in
            if k != m["k"] and k not in m["others"]:
                cost = cost + 130 * np.exp(-(np.hypot(gx - qx, gy - qy) / 95) ** 2)
        near = np.where(ok, cost, np.inf).argsort()[:ok.sum()]
        spots[r] = box[:, near], ok[near], cost[near], gx[near], gy[near]

    lines = {}                                # cells each project's connectors run through
    def trace(r):
        ink = np.zeros((len(ay) + 1, len(ax) + 1))
        for k, bulge in [(meta[r]["k"], 1 / 6)] + [(o, 1 / 8) for o in meta[r]["others"]]:
            px, py = arc_points(*pos[r], *hubs[k][:2], bulge, bend.get((r, k), False))
            i = np.clip(((py - y0 - EDGE) / STEP).astype(int), 0, len(ay) - 1)
            j = np.clip(((px - x0 - EDGE) / STEP).astype(int), 0, len(ax) - 1)
            ink[i + 1, j + 1] = 1
        lines[r] = ink

    def best_bends(r):
        """Bend each connector to the side where it crosses fewer names."""
        others = np.array([b for q, b in boxes.items() if q != r] + taken[2:])
        for k, bulge in [(meta[r]["k"], 1 / 6)] + [(o, 1 / 8) for o in meta[r]["others"]]:
            hits = []
            for f in (False, True):
                px, py = (p[:, None] for p in arc_points(*pos[r], *hubs[k][:2], bulge, f))
                hit = (px > others[:, 0]) & (px < others[:, 1]) & (py > others[:, 2]) & (py < others[:, 3])
                hits.append(hit.any(axis=0).sum() + .01 * (np.hypot(px, py).mean() < math.hypot(*pos[r]) * .8))
            bend[r, k] = bool(hits[1] < hits[0])

    pos, boxes, bend, paid = {}, {}, {}, {}
    order = sorted(meta, key=lambda r: (-len(meta[r]["others"]), -len(meta[r]["name"])))
    for turn in range(rounds):
        for r in order:
            boxes.pop(r, None), lines.pop(r, None)
            ink = sum(lines.values()).cumsum(0).cumsum(1) if lines else None
            for tried in (NEAREST, None):         # the whole board only when the nearest spots are full
                box, ok, cost, atx, aty = (v[..., :tried] for v in spots[r])
                free, price = ok.copy(), cost.copy()
                for a0, a1, b0, b1 in boxes.values():
                    sx, sy = np.maximum(a0 - box[1], box[0] - a1), np.maximum(b0 - box[3], box[2] - b1)
                    free &= (sx > 3) | (sy > 1)
                    price += 16 * np.exp(-np.maximum(sx, 0) / 12 - np.maximum(sy, 0) / 8)     # some air around each label
                if free.any():
                    break
            if ink is not None:                   # keep names off the connectors
                i0, i1 = (np.clip(((v - y0 - EDGE) / STEP).astype(int), 0, len(ay)) for v in (box[2], box[3]))
                j0, j1 = (np.clip(((v - x0 - EDGE) / STEP).astype(int), 0, len(ax)) for v in (box[0] + 14, box[1] - 14))
                price += 3.5 * np.maximum(ink[i1, j1] - ink[i0, j1] - ink[i1, j0] + ink[i0, j0], 0)
            assert free.any(), f"no room left for {r}: raise HEIGHT"
            i = int(np.where(free, price, np.inf).argmin())
            pos[r], boxes[r], paid[r] = (float(atx[i]), float(aty[i])), tuple(float(v) for v in box[:, i]), float(price[i])
            best_bends(r)
            trace(r)
        rnd.shuffle(order)
    for r in meta:
        best_bends(r)
    pos = {r: pos[r] for r in meta}
    depth = {r: depth_at(p[1]) for r, p in pos.items()}
    font = {r: FONT * depth[r] ** GAMMA for r in pos}
    return (pos, meta, hubs, depth, font, frame, bend), sum(paid.values())


def best_layout(tries=3):
    return min((layout(seed) for seed in range(1, tries + 1)), key=lambda s: s[1])[0]


# GitHub's Mermaid measures a node with a label as 152 x 24 and an empty one as 32 x 24, then pads
# the union of all boxes by PAD to make the viewBox. Boxes near the edge would widen it past the
# column, so a node's box moves inside the frame and its drawing moves back by the same amount.
BOX_LABEL, BOX_EMPTY = (76, 12), (16, 12)


def inside(x, y, half, frame):
    x0, x1, y0, y1 = frame
    hw, hh = half
    dx = max(0, x0 + PAD + hw - x) - max(0, x + hw - (x1 - PAD))
    dy = max(0, y0 + PAD + hh - y) - max(0, y + hh - (y1 - PAD))
    return dx, dy


def place(x, y, half, frame):
    """CSS for a node drawn at (x, y): its box sits inside the frame, its drawing at (x, y)."""
    dx, dy = inside(x, y, half, frame)
    rule = f"transform:translate({x + dx:.0f}px,{y + dy:.0f}px);--x:{x - frame[0]:.0f}px;--y:{y - frame[2]:.0f}px"
    if dx or dy:
        rule += f";--ox:{-dx:.0f}px;--oy:{-dy:.0f}px"
    return rule


def arc(x, y, tx, ty, flip=False):
    """Connector from a project at (x, y) to a hub at (tx, ty): a tapered arc (rounded top border), rotated into place."""
    L = math.hypot(tx - x, ty - y)
    ang = math.degrees(math.atan2(ty - y, tx - x))
    return f"width:{L:.0f}px;transform:rotate({ang:.0f}deg){' scaleY(-1)' if flip else ''}"


def mermaid():
    pos, meta, hubs, depth, font, (x0, x1, y0, y1), bend = best_layout()
    desc = descriptions()
    repos = list(pos)
    keys = list(CLUSTERS)
    # hover cells, then an <hr>: the HTML parser closes the <p> before it, so it becomes the
    # scroller's own child, the element the zoom starts on (x1, halfway along the scroll range)
    cells = "<em></em>" * (CELLS[0] * CELLS[1]) + "<hr>"
    lines = ["flowchart LR", '  bg[" "]:::bg', f'  sky["{cells}"]:::sky'] + [f'  c{q}[" "]:::corner' for q in range(4)]
    css = []

    # secondary connectors: one invisible node per extra domain, painted under the projects
    extra = [(r, k2) for r in repos for k2 in meta[r]["others"]]
    for j, (r, k2) in enumerate(extra):
        lines.append(f'  s{j}[" "]:::conn')
    for n, r in enumerate(repos):
        m = meta[r]
        side = "L" if pos[r][0] < hubs[m["k"]][0] else "R"
        lines.append(f'  p{n}["{m["name"]}"]:::{"w" if m["win"] else "p"}{side.lower()}')
    for i, k in enumerate(keys):
        lines.append(f'  h{i}["{CLUSTERS[k][0]}"]:::hub')
    for n, r in enumerate(repos):                # descriptions, hung on an invisible copy of the name
        m = meta[r]
        side = "l" if pos[r][0] < hubs[m["k"]][0] else "r"
        cap = desc.get(r, "")
        if m["win"]:
            cap = f"<b>{m['result']}</b>" + cap
        if cap:
            lines.append(f'  d{n}["{m["name"]}<i>{cap}</i>"]:::{"v" if m["win"] else "d"}{side}')
            css.append(f".nodes:has([id*=t-p{n}-]:hover) [id*=t-d{n}-] i{{visibility:visible;opacity:1;transform:none}}")
    for n, r in enumerate(repos):
        if r in CLIPS:                           # the address sits in the hover rule, so nothing loads before
            css.append(f"[id*=t-d{n}-] i::after{{content:counter(x);display:block;font-size:0;width:288px;height:162px;margin:9px 0 3px;border-radius:3px;background-color:{BG};background-size:cover}}")
            css.append(f".nodes:has([id*=t-p{n}-]:hover) [id*=t-d{n}-] i::after{{background-image:url({CLIP_URL}{CLIPS[r]}.webp)}}")
    ids = ["bg", "sky"] + [f"c{q}" for q in range(4)] + [f"s{j}" for j in range(len(extra))] + \
          [f"p{n}" for n in range(len(repos))] + [f"h{i}" for i in range(len(keys))] + \
          [f"d{n}" for n, r in enumerate(repos) if desc.get(r) or meta[r]["win"]]
    for a in range(0, len(ids), 6):              # invisible chains keep Mermaid's own layout compact
        lines.append("  " + " ~~~ ".join(ids[a:a + 6]))
    for n, r in enumerate(repos):
        lines.append(f'  click p{n} "{GH}{r}"')
    # membership classes: m3 marks everything that belongs to domain 3
    for i, k in enumerate(keys):
        mem = [f"p{n}" for n, r in enumerate(repos) if meta[r]["k"] == k or k in meta[r]["others"]]
        mem += [f"s{j}" for j, (r, k2) in enumerate(extra) if k2 == k]
        lines.append(f"  class {','.join(mem)} m{i}")

    # owner classes: o12 marks the extra connectors of project 12, so its hover can light them
    owners = {}
    for j, (r, k2) in enumerate(extra):
        owners.setdefault(repos.index(r), []).append(f"s{j}")
    for n, sj in owners.items():
        lines.append(f"  class {','.join(sj)} o{n}")
        css.append(f".nodes:has([id*=t-p{n}-]:hover) .o{n}{{opacity:1!important;--o:1!important}}")

    # board extent: invisible corners, inset by GitHub's padding, so the viewBox is the board itself
    frame = (x0, x1, y0, y1)
    ix, iy = PAD + BOX_EMPTY[0], PAD + BOX_EMPTY[1]
    for q, (cx, cy) in enumerate([(x0 + ix, y0 + iy), (x1 - ix, y0 + iy), (x0 + ix, y1 - iy), (x1 - ix, y1 - iy)]):
        css.append(f"[id*=t-c{q}-]{{transform:translate({cx:.0f}px,{cy:.0f}px)}}")
    cx, cy, W, H = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    css.append(f"[id*=t-bg-],[id*=t-sky-]{{transform:translate({cx:.0f}px,{cy:.0f}px);--x:{W / 2:.0f}px;--y:{H / 2:.0f}px}}")
    # zoom centre: the hovered cell, mapped so the edge cells zoom on the edges of the board
    C, R = CELLS
    for i in range(C):
        css.append(f".nodes:has(em:nth-child({C}n+{i + 1}):hover){{--zx:{x0 + W * i / (C - 1):.0f}px}}")
    for j in range(R):
        css.append(f".nodes:has(em:nth-child(n+{j * C + 1}):nth-child(-n+{(j + 1) * C}):hover){{--zy:{y0 + H * j / (R - 1):.0f}px}}")

    for i, k in enumerate(keys):
        hx, hy, hk = hubs[k]
        css.append(f"[id*=t-h{i}-]{{{place(hx, hy, BOX_LABEL, frame)};--c:{CLUSTERS[k][1]};--k:{hk:.2f};--s:{hk ** GAMMA:.2f};--r:{(90 + 5 * sum(m['k'] == k for m in meta.values())) * hk:.0f}px}}")
        css.append(f".nodes:has(.m{i}:not(.conn):hover) [id*=t-h{i}-]{{opacity:1!important;--o:1!important}}")   # a project lights its domains
        css.append(f".nodes:has([id*=t-h{i}-]:hover) .node:not(.bg,.sky,.corner,.m{i},[id*=t-h{i}-]){{opacity:.1;--o:.1}}")
    for n, r in enumerate(repos):
        x, y = pos[r]
        k = meta[r]["k"]
        hx, hy, _ = hubs[k]
        css.append(f"[id*=t-p{n}-],[id*=t-d{n}-]{{{place(x, y, BOX_LABEL, frame)};--c:{CLUSTERS[meta[r]['k']][1]};--k:{depth[r]:.2f};--s:{depth[r] ** GAMMA:.2f}}}")
        css.append(f"[id*=t-p{n}-] div::after{{{arc(x, y, hx, hy, bend[r, k])}}}")
    for j, (r, k2) in enumerate(extra):
        x, y = pos[r]
        hx, hy, _ = hubs[k2]
        css.append(f"[id*=t-s{j}-]{{{place(x, y, BOX_EMPTY, frame)};--c:{CLUSTERS[k2][1]}}}")
        css.append(f"[id*=t-s{j}-] div::after{{{arc(x, y, hx, hy, bend[r, k2])}}}")

    # captions open toward the inside of the board near its edges
    flips = {"cr": [], "cl": [], "cu": []}
    for n, r in enumerate(repos):
        if f"d{n}" not in ids:
            continue
        x, y = pos[r]
        right = x >= hubs[meta[r]["k"]][0]
        if right and x + CAPTION > x1:
            flips["cr"].append(f"d{n}")
        if not right and x - CAPTION < x0:
            flips["cl"].append(f"d{n}")
        if y + 130 + (CLIP_H if r in CLIPS else 0) > y1:
            flips["cu"].append(f"d{n}")
    for cls, members in flips.items():
        if members:
            lines.append(f"  class {','.join(members)} {cls}")

    P = ".pl,.pr,.wl,.wr"              # projects; w = with a result
    D = ".dl,.dr,.vl,.vr"              # their descriptions; v = with a result
    base = f"""
.edgePaths,.edgeLabels{{display:none}}
.nodes a{{transform:translate(0)!important}}
.nodes{{animation:intro 1.4s {EASE} backwards}}
@keyframes intro{{from{{opacity:0;filter:blur(6px)}}to{{opacity:1;filter:blur(0)}}}}
.node foreignObject{{overflow:visible;width:1px;height:1px}}
.node foreignObject div{{position:relative;overflow:visible!important;translate:var(--ox,0px) var(--oy,0px)}}
.node rect,.node polygon,.node circle{{fill:none!important;stroke:none!important}}
.node div::before,.node div::after{{content:counter(x);color:transparent;font-size:0;position:absolute;left:50%;top:50%;pointer-events:none}}
.bg,.corner,.conn{{pointer-events:none}}
.corner div::before,.corner div::after,.bg div::after,.sky div::before,.sky div::after,.conn div::before{{display:none}}
.bg div::before{{width:3000px;height:2400px;margin:-1200px -1500px;background-color:{BG};background-image:radial-gradient(ellipse 22% 26% at 50% 50%,#151c2b,transparent)}}
.node div::after{{left:50%;top:auto;bottom:50%;height:auto;aspect-ratio:6/1;transform-origin:0 100%;border-top:1.4px solid var(--c);border-radius:50%/100% 100% 0 0;opacity:.62;z-index:-1;transition:opacity .35s {EASE}}}
.conn div::after{{aspect-ratio:8/1;border-top:1px dashed var(--c);opacity:.36}}
{P.replace(',', ' div::before,')} div::before{{width:calc(7px*var(--k));height:calc(7px*var(--k));margin:calc(-3.5px*var(--k));background-color:var(--c);border-radius:50%;box-shadow:0 0 0 2px {BG},0 0 7px var(--c)}}
.wl div::before,.wr div::before{{width:calc(8px*var(--k));height:calc(8px*var(--k));margin:calc(-4px*var(--k));background-color:{GOLD};border-radius:50%;box-shadow:0 0 0 2px {BG},0 0 0 3px {GOLD},0 0 9px {GOLD}}}
.node .nodeLabel{{position:absolute;left:50%;top:50%;display:block;font:500 calc({FONT}px*var(--s))/1.25 {FONTS};white-space:nowrap;color:{INK}!important;text-shadow:0 0 4px {BG},0 0 1px {BG};transition:color .25s}}
.node .nodeLabel p{{margin:0;color:inherit!important}}
.pr .nodeLabel,.wr .nodeLabel,.dr .nodeLabel,.vr .nodeLabel{{transform:translate({GAP}px,-50%)}}
.pl .nodeLabel,.wl .nodeLabel,.dl .nodeLabel,.vl .nodeLabel{{transform:translate(calc(-100% - {GAP}px),-50%);text-align:right}}
.wl .nodeLabel,.wr .nodeLabel{{color:#fde68a!important;font-weight:650}}
{D}{{pointer-events:none}}
{D.replace(',', ' .nodeLabel,')} .nodeLabel{{visibility:hidden}}
.vl .nodeLabel,.vr .nodeLabel{{font-weight:650}}
{D.replace(',', ' div::before,')} div::before,{D.replace(',', ' div::after,')} div::after{{display:none}}
{P.replace(',', ':hover .nodeLabel,')}:hover .nodeLabel{{color:#fff!important}}
{P}{{cursor:pointer}}
{P.replace(',', ':hover div::after,')}:hover div::after{{opacity:.95}}
.nodes:has({P.replace(',', ':hover,')}:hover) .conn div::after{{opacity:.9}}
.nodes:has({P.replace(',', ':hover,')}:hover) .node:not(:hover,.bg,.sky,.corner,.hub,{D}){{opacity:.28;--o:.28}}
.nodes:has({P.replace(',', ':hover,')}:hover) .hub{{opacity:.35;--o:.35}}
.nodeLabel i{{display:block;position:absolute;top:100%;left:0;margin-top:5px;width:max-content;max-width:310px;white-space:normal;text-align:left;font:400 13px/1.45 {FONTS};font-style:normal;color:#c9d1d9;
background-color:#0d1117;padding:7px 10px;border:1px solid #30363d;border-left:3px solid var(--c);border-radius:5px;text-shadow:none;opacity:0;transform:translateY(-3px);transition:opacity .2s,transform .2s {EASE},visibility .2s;pointer-events:none}}
.nodeLabel i b{{display:block;margin-bottom:3px;font-weight:650;color:{GOLD}}}
.dl .nodeLabel i,.vl .nodeLabel i{{left:auto;right:0}}
.cr .nodeLabel i{{left:auto!important;right:0}}
.cl .nodeLabel i{{right:auto!important;left:0}}
.cu .nodeLabel i{{top:auto;bottom:100%;margin:0 0 5px}}
.hub div::before{{display:block;width:calc(16px*var(--k));height:calc(16px*var(--k));margin:calc(-8px*var(--k));border-radius:50%;background-image:radial-gradient(circle,#fff 0,var(--c) 42%,transparent 72%);box-shadow:0 0 calc(22px*var(--k)) calc(6px*var(--k)) var(--c)}}
.hub div::after{{top:50%;bottom:auto;width:calc(var(--r)*2.3);height:calc(var(--r)*1.9);aspect-ratio:auto;margin:calc(var(--r)*-.95) calc(var(--r)*-1.15);border:0;border-radius:50%;background-image:radial-gradient(closest-side,var(--c),transparent);opacity:.11}}
.hub .nodeLabel{{transform:translate(-50%,calc(-50% - {HUB_LIFT}px*var(--k)));font:700 calc({HUB_FONT}px*var(--s))/1 {FONTS};letter-spacing:.1em;text-transform:uppercase;color:#fff!important;text-shadow:0 0 8px var(--c),0 0 2px {BG},0 0 5px {BG}}}
.hub{{transition:opacity .35s {EASE}}}
a,a:hover,a *,a:hover *{{text-decoration:none!important}}
.nodes{{timeline-scope:--z}}
.node{{transform-box:view-box;transform-origin:var(--zx,{cx:.0f}px) var(--zy,{cy:.0f}px);transition:opacity .35s {EASE},transform-origin 1ms 99999s}}
.nodes:has(em:hover) .node{{transition:opacity .35s {EASE},transform-origin {GLIDE}}}
.node:not(.bg,.sky){{animation:z 1e9s linear both;animation-timeline:--z}}
@keyframes z{{to{{scale:{ZOOM[1]}}}}}
@keyframes z2{{0%{{scale:{ZOOM[0]}}}50%{{scale:1}}to{{scale:{ZOOM[1]}}}}}
@supports (scroll-initial-target:nearest){{.node:not(.bg,.sky){{animation-name:z2}}.sky hr{{scroll-initial-target:nearest;scroll-snap-align:center}}}}
.sky foreignObject div{{position:absolute!important;left:50%;top:50%;display:block!important;width:0;height:0;max-width:none!important}}
.sky .nodeLabel{{position:absolute!important;left:0;top:0;display:flex!important;width:{W:.0f}px;height:{H:.0f}px;translate:{-W / 2:.0f}px {-H / 2:.0f}px;transform:none!important;overflow:scroll hidden;direction:rtl;scrollbar-width:none;scroll-timeline:--z x;overscroll-behavior-x:contain}}
.sky .nodeLabel p{{flex:none;position:sticky;left:0;right:0;direction:ltr;display:grid;grid-template:repeat({CELLS[1]},1fr)/repeat({CELLS[0]},1fr);width:{W:.0f}px;height:{H:.0f}px}}
.sky hr{{flex:none;width:{W:.0f}px;height:{H:.0f}px;margin:0 {W:.0f}px 0 {2 * W:.0f}px;border:0;padding:0}}
.sky .nodeLabel hr~p{{display:none}}
.sky em{{display:block}}
@supports (hanging-punctuation:first){{
.nodes{{--f:min(1,tan(atan2(100vw,{W:.0f}px)))}}
.node foreignObject div{{translate:none;transform-origin:calc(var(--zx,{cx:.0f}px) + {-x0:.0f}px) calc(var(--zy,{cy:.0f}px) + {-y0:.0f}px);transform:translate(calc((var(--x) - 50%)*var(--f)),calc(var(--y)*var(--f))) scale(var(--f));opacity:var(--o,1);transition:opacity .35s {EASE},transform-origin 1ms 99999s}}
.nodes:has(em:hover) .node foreignObject div{{transition:opacity .35s {EASE},transform-origin {GLIDE}}}
.node:not(.bg,.sky) foreignObject div{{animation:z 1e9s linear both;animation-timeline:--z}}
.sky foreignObject div{{position:relative!important;left:0;top:0}}
@media (max-width:{W - 1:.0f}px){{.node:not(.bg) foreignObject div,.bg foreignObject div{{transform-origin:0 0!important;animation:none!important}}}}
}}
"""
    theme_css = (base + "\n".join(css)).replace("\n", " ")
    assert "'" not in theme_css and '"' not in theme_css, "a quote makes GitHub drop the whole init directive"
    init = {"theme": "base", "flowchart": {"htmlLabels": True, "nodeSpacing": 14, "rankSpacing": 14, "padding": 4},
            "themeVariables": {"fontFamily": "Segoe UI"}, "themeCSS": theme_css}
    return "%%{init: " + json.dumps(init, separators=(",", ":")) + "}%%\n" + "\n".join(lines) + "\n"


def diagram_code(text):
    """The part of the block Mermaid's size limit applies to: everything but the init directive."""
    code, n = re.subn(r"^%%\{init: .*\}%%\n", "", text, count=1)
    assert n == 1, "init directive not found"
    return code


if __name__ == "__main__":
    out = mermaid()
    print(len(diagram_code(out)), "chars of diagram code", file=sys.stderr)
    print(out)
