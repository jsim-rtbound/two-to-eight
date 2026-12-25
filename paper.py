"""Turns a page written in HTML into something that looks as if it came off an office scanner."""
import html, io, json, os, random, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1240, 1754                                        # A4 at 150 dpi
FONT = {"Kalam": ("Kalam-Regular.ttf", 27), "Patrick": ("PatrickHand-Regular.ttf", 30), "Caveat": ("Caveat.ttf", 34),
        "Indie": ("IndieFlower-Regular.ttf", 27), "Neucha": ("Neucha.ttf", 29), "Architect": ("ArchitectsDaughter-Regular.ttf", 23),
        "Handlee": ("Handlee-Regular.ttf", 27), "Gochi": ("GochiHand-Regular.ttf", 28), "Shadows": ("ShadowsIntoLight.ttf", 28)}
esc = lambda t: html.escape(str(t))


class Pen:
    """Handwriting that never sits quite straight."""
    def __init__(s, seed): s.r = random.Random(seed)
    def __call__(s, t, wrap=False):
        st = "white-space:normal;line-height:1.15" if wrap else f"transform:rotate({s.r.uniform(-2, 2):.1f}deg) translate({s.r.uniform(-3, 4):.0f}px,{s.r.uniform(-2, 3):.0f}px)"
        return f'<span class="h" style="{st}">{esc(t)}</span>'


def style(look, extra=""):
    f, z = FONT[look.get("font", "Kalam")]; fu = "file:///" + os.path.join(HERE, "fonts").replace("\\", "/")
    return f"""<meta charset="utf-8"><style>@font-face{{font-family:hand;src:url('{fu}/{f}')}}@font-face{{font-family:sig;src:url('{fu}/Caveat.ttf')}}
*{{box-sizing:border-box}}body{{margin:0;width:{W}px;height:{H}px;position:relative;overflow:hidden;color:#1a1a1a}}
.h{{font-family:hand;font-size:{z}px;color:#1d2f7a;display:inline-block;line-height:1;white-space:nowrap}}
.sig{{font-family:sig;font-size:46px;color:#16255f;display:inline-block;transform:rotate(-5deg);line-height:1}}
table{{border-collapse:collapse;width:100%}}s{{text-decoration:none;position:relative;display:inline-block;margin-right:11px}}s:after{{content:'';position:absolute;left:-4px;right:-5px;top:52%;height:3px;background:#16255f;transform:rotate(-6deg)}}.ini{{font-family:sig;font-size:25px;color:#16255f}}
.ft{{position:absolute;left:70px;right:70px;bottom:24px;font:13px Arial;color:#777;text-align:center}}{extra}</style>"""


def scan(im, look, blur_from, rng):
    a = np.asarray(im.convert("RGB")).astype(np.float32); h, w, _ = a.shape
    if blur_from:
        soft = np.asarray(im.filter(ImageFilter.GaussianBlur(9)).resize((w // 6, h // 6)).resize((w, h))).astype(np.float32)
        m = np.clip((np.arange(h) - h * blur_from) / (h * .06), 0, 1)[:, None, None]; a = a * (1 - m) + (soft * .82 + 38) * m
    n = np.random.default_rng(rng.randrange(1 << 30))
    a = a + np.linspace(-1, 1, w)[None, :, None] * rng.uniform(-7, 7) + np.linspace(-1, 1, h)[:, None, None] * rng.uniform(-7, 7) + n.normal(0, 4.5, (h, w, 1))
    if look.get("photocopy"):
        a = np.repeat(np.clip((a.mean(2, keepdims=True) - 118) * 1.75 + 96, 0, 250), 3, 2)
        a[n.random((h, w)) < .0011] = 25; a[:, :int(w * .012)] = 40
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.55))
    return im.rotate(look.get("skew", 0) + rng.uniform(-.7, .7), Image.BICUBIC, fillcolor=(226, 224, 216))


def build(packets, css, folder="cases", only=None):
    """packets: [{id, look, expected, pages:[{type, html, read, blur}]}]. Writes <folder>/<id>.pdf, <folder>/truth/<id>.json, page pictures and two-up sheets."""
    from playwright.sync_api import sync_playwright
    out = os.path.join(HERE, folder); two = os.path.join(HERE, folder + "_2up")
    for d in (out, two, out + "/truth", out + "/pages", out + "/html"): os.makedirs(d, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True); pg = b.new_page(viewport=dict(width=W, height=H))
        for c in packets:
            if only and c["id"] not in only: continue
            ims = []
            for i, p in enumerate(c["pages"]):
                f = os.path.join(out, "html", f'{c["id"]}_{i + 1}.html'); open(f, "w", encoding="utf-8").write(style(c["look"], css) + p["html"])
                pg.goto("file:///" + f.replace("\\", "/")); pg.evaluate("document.fonts.ready")
                bottom, right = pg.evaluate("(()=>{const r=[...document.querySelectorAll('body *:not(.ft):not(style):not(meta)')].map(x=>x.getBoundingClientRect());return [Math.max(...r.map(q=>q.bottom)),Math.max(...r.map(q=>q.right))]})()")
                if bottom > H - 44 or right > W - 20: print("  does not fit:", c["id"], p["type"], round(bottom), round(right))
                im = scan(Image.open(io.BytesIO(pg.screenshot())), c["look"], p.get("blur"), random.Random(f'{c["id"]}{i}')); ims.append(im)
                im.save(os.path.join(out, "pages", f'{c["id"]}_{i + 1}.jpg'), quality=80)
            ims[0].save(os.path.join(out, c["id"] + ".pdf"), save_all=True, append_images=ims[1:], resolution=150, quality=82)
            sheets = []
            for j in range(0, len(ims), 2):
                s = Image.new("RGB", (W * 2, H), (255, 255, 255)); [s.paste(q, (W * k, 0)) for k, q in enumerate(ims[j:j + 2])]; sheets.append(s)
            sheets[0].save(os.path.join(two, c["id"] + ".pdf"), save_all=True, append_images=sheets[1:], resolution=150, quality=82)
            json.dump(dict(id=c["id"], expected=c["expected"], papers=[dict(type=p["type"], page=i + 1, read=p["read"]) for i, p in enumerate(c["pages"])]),
                      open(os.path.join(out, "truth", c["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        b.close()
    print(len(packets), "packets in", folder)
