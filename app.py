from flask import Flask, Response
import urllib.request
import xml.etree.ElementTree as ET
import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

app = Flask(__name__)

# ── Configuracion ─────────────────────────────────────────────────────────────

FEEDS = [
    ("El Observador - Cafe y Negocios", "https://www.elobservador.com.uy/rss/pages/cafe-y-negocios.xml"),
    ("El Observador - Economia",        "https://www.elobservador.com.uy/rss/pages/economia.xml"),
    ("Google News - Negocios UY",       "https://news.google.com/rss/search?q=negocios+empresas+uruguay&hl=es-419&gl=UY&ceid=UY:es-419"),
    ("Google News - Economia UY",       "https://news.google.com/rss/search?q=economia+mercado+uruguay&hl=es-419&gl=UY&ceid=UY:es-419"),
    ("Google News - Empresas UY",       "https://news.google.com/rss/search?q=empresas+inversion+uruguay&hl=es-419&gl=UY&ceid=UY:es-419"),
]

TOTAL    = 15
PER_FEED = 12

TAG_COLORS = {
    "Tecnologia": "#2563EB",
    "Economia":   "#16A34A",
    "Retail":     "#DC2626",
    "Inversion":  "#7C3AED",
    "Medios":     "#EA580C",
    "Consumo":    "#0891B2",
    "Finanzas":   "#B45309",
    "Industria":  "#4B5563",
    "General":    "#6B7280",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; UruguayNegocios/1.0)",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def fetch_feed(name, url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read()
    except Exception as e:
        print(f"  x {name}: {e}")
        return None

def parse_feed(raw, source_name):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    results = []
    for item in root.findall(".//item")[:PER_FEED]:
        def g(tag):
            el = item.find(tag)
            return (el.text or "").strip() if el is not None else ""
        title = g("title")
        link  = g("link") or g("guid")
        desc  = g("description")
        pub   = g("pubDate")
        if not title:
            continue
        dt = None
        if pub:
            try:
                dt = parsedate_to_datetime(pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except Exception:
                dt = None
        results.append({"title": title, "link": link, "desc": desc, "pub": pub, "dt": dt, "source": source_name})
    return results

def classify_tag(title, desc):
    t = (title + " " + desc).lower()
    if any(x in t for x in ["tecn","digit","softw","startup","inteligencia artificial","innovac","datos"]):
        return "Tecnologia"
    if any(x in t for x in ["pib","inflac","econom","bcu","dolar","tipo de cambio","fiscal","deuda"]):
        return "Economia"
    if any(x in t for x in ["tienda","retail","supermer","shopping","venta al"]):
        return "Retail"
    if any(x in t for x in ["invers","capital","fondo","financi","bolsa","acciones","bonos"]):
        return "Inversion"
    if any(x in t for x in ["medios","prensa","publicidad","radio","television","canal 10","canal 4","canal 12"]):
        return "Medios"
    if any(x in t for x in ["consumo","precio","tarifa","alimento","canasta"]):
        return "Consumo"
    if any(x in t for x in ["banco","credit","prestamo","tasa ","fintech","seguro","brou","itau"]):
        return "Finanzas"
    if any(x in t for x in ["industria","manufactura","produccion","exporta","importa","puerto","logistica"]):
        return "Industria"
    return "General"

def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()

def format_date(dt, pub_str):
    if dt:
        try:
            local = dt.astimezone()
            d = local.strftime("%d %b %Y").lstrip("0")
            h = local.strftime("%H:%M")
            return f"{d} · {h}"
        except Exception:
            pass
    return pub_str[:16] if pub_str else ""

def collect_news():
    pool = []
    warnings = []
    for name, url in FEEDS:
        raw = fetch_feed(name, url)
        if raw:
            items = parse_feed(raw, name)
            pool.extend(items)
        else:
            warnings.append(name)
    seen = set()
    deduped = []
    for item in pool:
        key = strip_tags(item["title"]).lower()[:60]
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    deduped.sort(
        key=lambda x: x["dt"] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True
    )
    return deduped[:TOTAL], warnings

# ── HTML ──────────────────────────────────────────────────────────────────────

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: Georgia, serif; background: #fff; color: #111; min-height: 100vh; }
header { border-bottom: 3px solid #111; padding: 20px 40px 16px; display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 8px; }
.lbl { font-family: monospace; font-size: 9px; letter-spacing: .18em; text-transform: uppercase; color: #9CA3AF; margin-bottom: 4px; }
h1 { font-size: 30px; font-weight: 900; letter-spacing: -.5px; }
.hdr-right { text-align: right; }
.hdr-date { font-family: monospace; font-size: 10px; color: #9CA3AF; text-transform: capitalize; }
.hdr-upd { font-family: monospace; font-size: 9px; color: #D1D5DB; margin-top: 3px; }
main { max-width: 860px; margin: 0 auto; padding: 36px 40px; }
.warn { background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 4px; padding: 9px 14px; margin-bottom: 24px; font-family: monospace; font-size: 10px; color: #92400E; line-height: 1.7; }
.filters { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 24px; }
.f-btn { font-family: monospace; font-size: 10px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; cursor: pointer; padding: 4px 10px; border-radius: 3px; transition: all .15s; border-width: 1.5px; border-style: solid; background: transparent; }
.divrow { display: flex; align-items: center; gap: 12px; margin-bottom: 4px; }
.divlbl { font-family: monospace; font-size: 9px; letter-spacing: .15em; text-transform: uppercase; color: #6B7280; white-space: nowrap; }
.divline { flex: 1; height: 1px; background: #E5E7EB; }
.card { border-top: 1px solid #E5E7EB; padding: 16px 0; display: flex; flex-direction: column; gap: 7px; }
.card.featured { border-top: 3px solid #111; padding-top: 22px; }
.card-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.badge { font-size: 10px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; border-radius: 3px; padding: 2px 7px; border-width: 1.5px; border-style: solid; }
.src { font-family: monospace; font-size: 11px; color: #9CA3AF; }
.dt  { font-family: monospace; font-size: 10px; color: #D1D5DB; }
.title { font-size: 16px; font-weight: 700; line-height: 1.3; color: #111; text-decoration: none; display: block; }
.card.featured .title { font-size: 22px; }
.title:hover { text-decoration: underline; }
.summary { font-family: sans-serif; font-size: 13px; color: #4B5563; line-height: 1.6; }
.footer { margin-top: 48px; border-top: 1px solid #E5E7EB; padding-top: 20px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
.fsrc { font-family: monospace; font-size: 9px; color: #D1D5DB; }
"""

JS = """
function filterBy(tag) {
  document.querySelectorAll('.f-btn').forEach(b => {
    const on = b.dataset.tag === tag;
    b.style.background = on ? b.dataset.color : 'transparent';
    b.style.color = on ? '#fff' : b.dataset.color;
  });
  const cards = Array.from(document.querySelectorAll('.card'));
  const visible = cards.filter(c => {
    const show = tag === 'Todas' || c.dataset.tag === tag;
    c.style.display = show ? '' : 'none';
    return show;
  });
  document.getElementById('count').textContent =
    visible.length + ' articulo' + (visible.length !== 1 ? 's' : '');
  visible.forEach((c, i) => {
    c.classList.toggle('featured', i === 0);
    const t = c.querySelector('.title');
    if (t) t.style.fontSize = i === 0 ? '22px' : '16px';
  });
}
"""

def build_card(item, index):
    tag    = classify_tag(item["title"], item["desc"])
    color  = TAG_COLORS.get(tag, "#6B7280")
    title  = strip_tags(item["title"])
    raw_s  = strip_tags(item["desc"])
    summ   = raw_s[:200] + ("..." if len(raw_s) > 200 else "")
    src    = item["source"].split("-")[0].strip()
    dt_str = format_date(item["dt"], item["pub"])
    link   = html.escape(item["link"] or "#")
    feat   = "featured" if index == 0 else ""
    tsize  = "22px" if index == 0 else "16px"
    return f"""
  <div class="card {feat}" data-tag="{tag}">
    <div class="card-meta">
      <span class="badge" style="color:{color};border-color:{color}">{tag}</span>
      <span class="src">{html.escape(src)}</span>
      {f'<span class="dt">· {html.escape(dt_str)}</span>' if dt_str else ""}
    </div>
    <a class="title" style="font-size:{tsize}" href="{link}" target="_blank" rel="noopener noreferrer">{html.escape(title)}</a>
    {f'<p class="summary">{html.escape(summ)}</p>' if summ else ""}
  </div>"""

def build_page(items, warnings):
    now    = datetime.now()
    d_str  = now.strftime("%d de %B de %Y").lstrip("0")
    t_str  = now.strftime("%H:%M")
    w_day  = now.strftime("%A").capitalize()
    date_label = f"{w_day}, {d_str}"
    upd_label  = f"Actualizado {d_str} · {t_str}"

    warn_html = ""
    if warnings:
        warn_html = f'<div class="warn">Sin respuesta: {html.escape(", ".join(warnings))}</div>'

    used_tags = set(classify_tag(i["title"], i["desc"]) for i in items)
    btns = []
    for tag in ["Todas"] + list(TAG_COLORS.keys()):
        if tag != "Todas" and tag not in used_tags:
            continue
        color = "#111" if tag == "Todas" else TAG_COLORS[tag]
        active = f"background:{color};color:#fff;" if tag == "Todas" else f"color:{color};"
        btns.append(
            f'<button class="f-btn" data-tag="{tag}" data-color="{color}" '
            f'style="border-color:{color};{active}" onclick="filterBy(\'{tag}\')">{tag}</button>'
        )

    cards_html = "\n".join(build_card(item, i) for i, item in enumerate(items))
    count = len(items)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Uruguay Negocios</title>
  <style>{CSS}</style>
</head>
<body>
<header>
  <div>
    <div class="lbl">Monitor de Mercado · Uruguay</div>
    <h1>Uruguay Negocios</h1>
  </div>
  <div class="hdr-right">
    <div class="hdr-date">{html.escape(date_label)}</div>
    <div class="hdr-upd">{html.escape(upd_label)}</div>
  </div>
</header>
<main>
  {warn_html}
  <div class="filters">{"".join(btns)}</div>
  <div class="divrow">
    <span class="divlbl" id="count">{count} articulo{"s" if count != 1 else ""}</span>
    <div class="divline"></div>
  </div>
  {cards_html}
  <div class="footer">
    <span class="fsrc">El Observador · Google News Uruguay</span>
    <span class="fsrc">{html.escape(upd_label)}</span>
  </div>
</main>
<script>{JS}</script>
</body>
</html>"""

# ── Ruta principal ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    items, warnings = collect_news()
    page = build_page(items, warnings)
    return Response(page, mimetype="text/html; charset=utf-8")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
