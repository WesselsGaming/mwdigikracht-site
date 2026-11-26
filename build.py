#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MW DigiKracht - statische sitegenerator (alleen standaardbibliotheek, Python 3.9+).

  python build.py             bouwt de site in ./public en draait de SEO-controle
  python build.py --strict    faalt als er open punten ([[...]]) of SEO-fouten zijn
  python build.py --preview   bouwt ook ./preview/index.html (alles-in-een voorbeeld)

Inhoud staat in ./content (markdown met front matter), stijl in ./static/style.css.
"""
import argparse, base64, datetime, html, json, math, re, shutil, struct, sys, unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CONTENT, STATIC, OUT, PREVIEW = ROOT / 'content', ROOT / 'static', ROOT / 'public', ROOT / 'preview'

SITE = dict(
    name='MW DigiKracht',
    domain='mwdigikracht.nl',
    base_url='https://mwdigikracht.nl',
    email='info@mwdigikracht.nl',
    tagline='Digitale ondersteuning op maat in de zorg',
    description='Digitale ondersteuning op maat voor mensen met autisme of een verstandelijke beperking, hun naasten en zorgorganisaties.',
    author='Melvin Wessels',
    locality='Horn', region='Limburg',
    kvk='[[KvK-nummer]]',
    kvk_voorlopig='inschrijving volgt (verwacht januari 2027)',
    phase='voorlopig',  # 'voorlopig': artikelen live, aanbod 'binnenkort'. Zet op 'live' zodra de KvK-inschrijving rond is.
    social={},          # kanalen, bijvoorbeeld {'LinkedIn': 'https://www.linkedin.com/company/...', 'Facebook': 'https://www.facebook.com/...'}
    theme='#0B2A2F',
    lastmod='2026-11-17',
)
B = SITE['base_url']
PRE = SITE['phase'] == 'voorlopig'
KNOWS = ['Autisme', 'Verstandelijke beperking', 'Digitale ondersteuning', 'Visuele ondersteuning', 'Dagplanning']
AUD_LABEL = {'begeleiders': 'Voor begeleiders', 'naasten': 'Voor naasten', 'jezelf': 'Voor jezelf', 'organisaties': 'Voor zorgorganisaties'}
GROUP_LABEL = {'autisme': 'Autisme', 'vb': 'Verstandelijke beperking', 'lvb': 'Licht verstandelijke beperking (LVB)', 'mvb': 'Matig verstandelijke beperking (MVB)',
               'evb': 'Ernstig verstandelijke beperking (EVB)', 'emb': 'Ernstig meervoudige beperking (EMB)'}
AUD_TITLE = {'/voor-begeleiders/': 'Voor begeleiders en zorgorganisaties', '/voor-naasten/': 'Voor familie en naasten', '/voor-jezelf/': 'Voor jezelf'}
MONTHS = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december']
TODOS = []

# --------------------------------------------------------------------------- helpers
esc = lambda s: html.escape(str(s), quote=True)


def nl_date(iso):
    y, m, d = map(int, iso.split('-'))
    return f'{d} {MONTHS[m - 1]} {y}'


def slugify(s):
    s = unicodedata.normalize('NFKD', re.sub(r'<[^>]+>', '', s).lower()).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'sectie'


def strip_tags(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def png_size(p):
    with open(p, 'rb') as f:
        return struct.unpack('>II', f.read(24)[16:24])


def img_size(p):
    """Breedte en hoogte van een png, jpg of webp (alleen standaardbibliotheek)."""
    b = Path(p).read_bytes()
    if str(p).endswith('.svg'):
        m = re.search(r'<svg[^>]*?\swidth="(\d+)"[^>]*?\sheight="(\d+)"', b[:600].decode('utf-8', 'ignore'), re.S)
        if not m:
            sys.exit(f'SVG zonder width en height op het <svg>-element: {p}')
        return int(m.group(1)), int(m.group(2))
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', b[16:24])
    if b[:2] == b'\xff\xd8':
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            mk = b[i + 1]
            if mk in (0xD8, 0x01) or 0xD0 <= mk <= 0xD7:
                i += 2
                continue
            if mk in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack('>HH', b[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        kind = b[12:16]
        if kind == b'VP8 ':
            w, h = struct.unpack('<HH', b[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if kind == b'VP8L':
            v = struct.unpack('<I', b[21:25])[0]
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        if kind == b'VP8X':
            return int.from_bytes(b[24:27], 'little') + 1, int.from_bytes(b[27:30], 'little') + 1
    raise ValueError(f'Onbekend afbeeldingsformaat: {p}')


LOGO_W, LOGO_H = png_size(STATIC / 'img' / 'logo.png')


def img_tag(src, alt, sizes, eager=False):
    """<img> met width/height en, als er een -640-versie naast staat, een srcset."""
    f = STATIC / src.lstrip('/')
    if not f.exists():
        sys.exit(f'Afbeelding niet gevonden: {src} (zet het bestand in static/img/)')
    w, h = img_size(f)
    small = f.with_name(f'{f.stem}-640{f.suffix}')
    srcset = ''
    if small.exists():
        sw, _ = img_size(small)
        srcset = f' srcset="{esc(src[:-len(f.suffix)])}-640{f.suffix} {sw}w, {esc(src)} {w}w" sizes="{sizes}"'
    load = ' fetchpriority="high"' if eager else ' loading="lazy"'
    return f'<img src="{esc(src)}"{srcset} alt="{esc(alt)}" width="{w}" height="{h}"{load} decoding="async">'

MAILTO = 'mailto:%s?subject=%s&body=%s' % (
    SITE['email'], quote('Kennismaking MW DigiKracht'),
    quote('Hallo,\n\nIk ben op zoek naar digitale ondersteuning.\n\nVoor wie is het: \nWat speelt er: \nHoe wil ik het gebruiken (tv, knoppen, video): \nWanneer wil ik starten: \n\nGroet,\n'))

ICONS = {
    'calendar': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    'tv': '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    'gamepad': '<rect x="2" y="7" width="20" height="11" rx="5.5"/><path d="M7 10.5v4M5 12.5h4"/><circle cx="16" cy="11.5" r=".6"/><circle cx="18.5" cy="14" r=".6"/>',
    'video': '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M10 9.5v5l4.5-2.5z"/>',
    'sliders': '<path d="M4 6h8M16 6h4M4 12h2M10 12h10M4 18h10M18 18h2"/><circle cx="14" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
    'users': '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14c2.5 0 4 2 4 5"/>',
    'heart': '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/>',
    'check': '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    'arrow': '<path d="M5 12h14M13 6l6 6-6 6"/>',
    'chevron': '<path d="M9 6l6 6-6 6"/>',
    'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    'book': '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M4 19a2 2 0 0 1 2-2h13"/>',
    'leaf': '<path d="M12 21V11M12 11c0-4 3-6 7-6 0 4-3 6-7 6zM12 15c0-3-2-5-6-5 0 3 2 5 6 5z"/>',
    'shield': '<path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6l8-3z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    'target': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    'home': '<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',
    'play': '<path d="M8 5v14l11-7z"/>',
}
SPRITE = ('<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
          + ''.join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items()) + '</defs></svg>')


def icon(name, size=24, cls=''):
    c = f' {cls}' if cls else ''
    return f'<svg class="icon{c}" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><use href="#i-{name}"></use></svg>'


# --------------------------------------------------------------------------- markdown (kleine subset)
def inline(s, path=None):
    s = html.escape(s, quote=False)

    def todo(m):
        TODOS.append((path, m.group(1)))
        return f'<mark class="todo">[{m.group(1)}]</mark>'
    s = re.sub(r'\[\[(.+?)\]\]', todo, s)

    def link(m):
        url = m.group(2)
        rel = ' rel="noopener"' if url.startswith('http') else ''
        return f'<a href="{url}"{rel}>{m.group(1)}</a>'
    s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, s)
    # losse webadressen (bijv. in een bronnenlijst) worden een link
    s = re.sub(r'(?<![">=/\w])(https?://[^\s<>"]+?)(?=[.,;:)]*(?:\s|<|$))', r'<a href="\1" rel="noopener">\1</a>', s)
    # bronverwijzing [1] wordt een klein verwijsnummer naar de bronnenlijst onderaan
    s = re.sub(r'(?<![>\[\w])\[(\d{1,2})\](?![(\]])',
               lambda m: f'<sup class="cite"><a href="#bron-{m.group(1)}" aria-label="Bron {m.group(1)}">[{m.group(1)}]</a></sup>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![*\w])\*(?!\s)([^*]+?)(?<!\s)\*(?![*\w])', r'<em>\1</em>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    return s


def figure_html(alt, src, caption, path):
    cap = f'<figcaption>{inline(caption, path)}</figcaption>' if caption else ''
    return f'<figure class="figure">{img_tag(src, alt, "(min-width:961px) 700px, calc(100vw - 40px)")}{cap}</figure>'


def source_items(md):
    """Platte tekst van de genummerde bronnen (voor de structured data)."""
    return [strip_tags(inline(m.group(1), None)) for m in re.finditer(r'^\d+\. (.+)$', md, re.M)]


def render_md(md, path):
    lines = md.replace('\r\n', '\n').strip('\n').split('\n')
    out, heads, used, i, h2t = [], [], set(), 0, ''
    block_start = re.compile(r'^(#{2,3} |[-*] |\d+\. |\||> |!\[)')

    def hid(t):
        base = slugify(t); n, k = base, 2
        while n in used:
            n = f'{base}-{k}'; k += 1
        used.add(n)
        return n
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        m = re.match(r'^(#{2,3}) (.+)$', ln)
        if m:
            lvl, t = len(m.group(1)), m.group(2).strip()
            if lvl == 2:
                h2t = t
            idv = hid(t)
            heads.append((lvl, strip_tags(inline(t, path)), idv))
            out.append(f'<h{lvl} id="{idv}">{inline(t, path)}</h{lvl}>'); i += 1; continue
        if ln.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            labels = [esc(strip_tags(inline(c, path))) for c in rows[0]]
            th = ''.join(f'<th scope="col" role="columnheader">{inline(c, path)}</th>' for c in rows[0])
            tb = ''.join('<tr role="row"><th scope="row" role="rowheader">%s</th>%s</tr>' % (
                inline(r[0], path),
                ''.join(f'<td role="cell" data-label="{labels[j + 1] if j + 1 < len(labels) else ""}">{inline(c, path)}</td>' for j, c in enumerate(r[1:])))
                for r in rows[2:])
            out.append(f'<div class="table-wrap"><table role="table"><thead role="rowgroup"><tr role="row">{th}</tr></thead><tbody role="rowgroup">{tb}</tbody></table></div>'); continue
        if re.match(r'^[-*] ', ln):
            items = []
            while i < len(lines) and re.match(r'^[-*] ', lines[i]):
                items.append(inline(lines[i][2:].strip(), path)); i += 1
            out.append('<ul>' + ''.join(f'<li>{x}</li>' for x in items) + '</ul>'); continue
        if re.match(r'^\d+\. ', ln):
            items, nums = [], []
            while i < len(lines) and re.match(r'^\d+\. ', lines[i]):
                nums.append(re.match(r'^(\d+)\. ', lines[i]).group(1))
                items.append(inline(re.sub(r'^\d+\. ', '', lines[i]).strip(), path)); i += 1
            if h2t.lower().startswith('bronnen'):
                # bronnenlijst: elk nummer krijgt een anker waar [1], [2], ... naartoe verwijzen
                out.append('<ol class="sources">' + ''.join(f'<li id="bron-{n}">{x}</li>' for n, x in zip(nums, items)) + '</ol>'); continue
            out.append('<ol>' + ''.join(f'<li>{x}</li>' for x in items) + '</ol>'); continue
        if ln.startswith('> '):
            buf = []
            while i < len(lines) and lines[i].startswith('> '):
                buf.append(lines[i][2:].strip()); i += 1
            out.append(f'<aside class="callout"><p>{inline(" ".join(buf), path)}</p></aside>'); continue
        fig = re.match(r'^!\[([^\]]*)\]\((\S+?)(?:\s+"([^"]*)")?\)\s*$', ln)
        if fig:
            out.append(figure_html(fig.group(1), fig.group(2), fig.group(3), path)); i += 1; continue
        buf = []
        while i < len(lines) and lines[i].strip() and not block_start.match(lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append(f'<p>{inline(" ".join(buf), path)}</p>')
    return '\n'.join(out), heads


def parse_front(text):
    m = re.match(r'^---\n(.*?)\n---\n?(.*)$', text, re.S)
    meta, body = {}, text
    if m:
        for line in m.group(1).split('\n'):
            if not line.strip() or line.startswith('#'):
                continue
            k, _, v = line.partition(':')
            v = v.strip()
            if v.startswith('[') and v.endswith(']'):
                v = [x.strip() for x in v[1:-1].split(',') if x.strip()]
            meta[k.strip()] = v
        body = m.group(2)
    return meta, body


def subst(text):
    return text.replace('{{MAILTO_PLAIN}}', 'mailto:' + SITE['email']).replace('{{EMAIL}}', SITE['email'])


def split_faq(md):
    """Splitst in (tekst voor de FAQ, FAQ-vragen, tekst na de FAQ, bijv. de bronnenlijst)."""
    m = re.search(r'^## Veelgestelde vragen\s*$', md, re.M)
    if not m:
        return md, [], ''
    main, rest = md[:m.start()], md[m.end():]
    nxt = re.search(r'^## ', rest, re.M)
    faq_md, tail = (rest[:nxt.start()], rest[nxt.start():]) if nxt else (rest, '')
    items = []
    for blk in re.split(r'^### ', faq_md, flags=re.M)[1:]:
        q, _, a = blk.partition('\n')
        items.append((q.strip(), a.strip()))
    return main, items, tail


# --------------------------------------------------------------------------- content laden
def apply_phase(text):
    """{{#voorlopig}}...{{/voorlopig}} en {{#live}}...{{/live}}: laat alleen het blok van de huidige fase staan."""
    for tag, active in (('voorlopig', PRE), ('live', not PRE)):
        if active:
            text = re.sub(r'\{\{[#/]%s\}\}[ \t]*\n?' % tag, '', text)
        else:
            text = re.sub(r'\{\{#%s\}\}.*?\{\{/%s\}\}[ \t]*\n?' % (tag, tag), '', text, flags=re.S)
    return text


def cta():
    """Label, korte label en adres van de hoofdknop, per fase."""
    return ('Wat komt eraan', 'Binnenkort', '/binnenkort/') if PRE else ('Plan een gesprek', 'Contact', '/contact/')


def status_of(p):
    return p.get('status') or ('binnenkort' if PRE and p['kind'] == 'solution' else '')


def social_html():
    if not SITE['social']:
        return '<p>Mijn kanalen volgen binnenkort. Wil je op de hoogte blijven? Stuur me dan een e-mail.</p>'
    return '<ul class="social-list">' + ''.join(f'<li><a class="btn btn--ghost" href="{esc(u)}" rel="me noopener">{esc(n)}</a></li>' for n, u in SITE['social'].items()) + '</ul>'


def load_pages():
    pages = {}
    for f in sorted(CONTENT.rglob('*.md')):
        meta, body = parse_front(apply_phase(f.read_text(encoding='utf-8')))
        if meta.get('only') == 'voorlopig' and not PRE:
            continue
        meta['body'] = body
        meta['file'] = str(f.relative_to(ROOT))
        for k in ('related', 'audience', 'solutions', 'articles', 'themes', 'groups'):
            meta.setdefault(k, [])
        meta['words'] = len(re.findall(r'\w+', re.sub(r'[#*\[\]()|`]|\(/[^)]*\)', ' ', re.split(r'^## Bronnen', body, flags=re.M)[0])))  # zonder bronnenlijst
        meta['minutes'] = max(1, math.ceil(meta['words'] / 200))
        meta.setdefault('updated', meta.get('date', SITE['lastmod']))
        pages[meta['path']] = meta
    return pages


def check_pages(pages):
    """Controles op de gegevens bovenin de pagina's: datums, controledatum, afbeeldingen en interne links."""
    err, warn = [], []
    today = datetime.date.today()
    theme_slugs = {t['path'].rstrip('/').rsplit('/', 1)[-1]: t['path'] for t in pages.values() if t['kind'] == 'theme'}
    used = set()

    def day(v):
        try:
            return datetime.date.fromisoformat(v)
        except (TypeError, ValueError):
            return None
    for path, p in pages.items():
        e = lambda m: err.append(f'{path}: {m}')
        w = lambda m: warn.append(f'{path}: {m}')
        dt, up, rv = day(p.get('date')), day(p.get('updated')), day(p.get('reviewed'))
        if p.get('date') and not dt: e(f'date "{p["date"]}" is geen geldige datum (JJJJ-MM-DD)')
        if p.get('updated') and not up: e(f'updated "{p["updated"]}" is geen geldige datum (JJJJ-MM-DD)')
        if dt and up and up < dt: e('updated ligt voor date')
        if p.get('reviewed'):
            if not rv: e(f'reviewed "{p["reviewed"]}" is geen geldige datum (JJJJ-MM-DD)')
            else:
                if dt and rv < dt: e('reviewed ligt voor date: een artikel kan niet voor publicatie gecontroleerd zijn')
                if rv > today: e('reviewed ligt in de toekomst: vul alleen een datum in als de controle al is gedaan')
                if up and up > rv: w('het artikel is bijgewerkt na de laatste controle: controleer opnieuw en zet reviewed op de nieuwe datum, of haal reviewed weg')
        if p['kind'] == 'theme' and not path.startswith('/kennisbank/thema/'): e("themapagina's horen onder /kennisbank/thema/")
        if p['kind'] == 'article':
            ths = p.get('themes', [])
            if not ths: w('geen thema bij themes (kies er een of meer)')
            for sl in ths:
                if sl not in theme_slugs: e(f'onbekend thema "{sl}" bij themes')
                used.add(sl)
            for g_ in p.get('groups', []):
                if g_ not in GROUP_LABEL: e(f'onbekende waarde "{g_}" bij groups (kies uit: {", ".join(GROUP_LABEL)})')
            for a_ in p.get('audience', []):
                if a_ not in AUD_LABEL: e(f'onbekende waarde "{a_}" bij audience (kies uit: {", ".join(AUD_LABEL)})')
            if 'wetenschap-praktijk' in ths and not re.search(r'^## Bronnen', p['body'], re.M): e('thema wetenschap-praktijk vraagt een bronnenlijst (## Bronnen en wetenschappelijke literatuur)')
            if len(p.get('related', [])) < 2: w('minder dan twee gerelateerde pagina\'s bij related')
            if not re.search(r'\]\(/', p['body']): w('geen interne link in de tekst')
            if p.get('image') and not p.get('image_alt'): e('image zonder image_alt (alt-tekst is verplicht)')
            if p.get('image') and not p.get('og_image'): w('image zonder og_image (afbeelding voor delen op social media)')
    for sl, tp in sorted(theme_slugs.items()):
        if sl not in used: err.append(f'{tp}: thema zonder artikelen (zet "{sl}" bij themes van een artikel)')
    return err, warn


def make_ctx(pages):
    by = lambda kind: [p for p in pages.values() if p['kind'] == kind]
    return dict(
        pages=pages,
        solutions=sorted(by('solution'), key=lambda p: int(p.get('order', 99))),
        audiences=sorted(by('audience'), key=lambda p: int(p.get('order', 99))),
        articles=sorted(by('article'), key=lambda p: (p['date'], p['path']), reverse=True),
        themes=sorted(by('theme'), key=lambda p: int(p.get('order', 99))),
    )


# --------------------------------------------------------------------------- visuals
def logo_img(cls='', h=40):
    w = round(LOGO_W * h / LOGO_H)
    cls_attr = f' class="{cls}"' if cls else ''
    return f'<img src="/img/logo.png" alt="" width="{w}" height="{h}"{cls_attr}>'


def v_tv():
    def card(sel, photo, ic, title, sub):
        return (f'<div class="tv__card{" tv__card--sel" if sel else ""}"><div class="tv__photo tv__photo--{photo}"></div>'
                f'<div class="tv__body"><div class="tv__title">{icon(ic)}<span>{title}</span></div><div class="tv__sub">{sub}</div>'
                f'<span class="tv__go">{icon("chevron")}</span></div></div>')
    return f'''<div class="tv"><div class="tv__screen" role="img" aria-label="Voorbeeld van een persoonlijk startscherm op de tv met drie keuzes: Mijn overzicht, Vrije tijd en Dit helpt mij"><div class="tv__ui">
<div><div class="tv__brand"><img src="/img/logo.png" alt="" width="{LOGO_W}" height="{LOGO_H}"><i></i><span>MW DigiKracht</span></div>
<div class="tv__greet"><div class="tv__who"><div class="tv__avatar">S</div><div><div class="tv__hello">Goedenavond, Sam</div><div class="tv__date">Dinsdag 17 november · 22:42</div></div></div>
<div class="tv__now"><div><b>Nu</b>Avondrust</div><div><b>Straks</b>Tanden poetsen</div></div></div></div>
<div class="tv__cards">{card(True, 'a', 'calendar', 'Mijn overzicht', 'Mijn dag, mijn week en mijn afspraken')}{card(False, 'b', 'leaf', 'Vrije tijd', 'Muziek, spelletjes en fijne activiteiten')}{card(False, 'c', 'users', 'Dit helpt mij', 'Dit helpt mij, ook bij gewone taken')}</div>
<div class="tv__bar"><div class="tv__pills"><span class="tv__pill">← Terug</span></div><span>Kies met ← → en bevestig met OK</span></div>
</div></div></div>'''


def v_planning():
    return '''<div class="mock" role="img" aria-label="Voorbeeld van een digitale dagplanning met de stappen opstaan, aankleden, ontbijten en tanden poetsen">
<div class="mock__head"><span>Mijn ochtend</span><small>Voorbeeld</small></div>
<ol class="mock-steps"><li class="done"><span>Opstaan</span><em>07:30</em></li><li class="now"><span>Aankleden</span><em>Nu</em></li><li><span>Ontbijten</span><em>Straks</em></li><li><span>Tanden poetsen</span><em>08:15</em></li></ol></div>'''


def v_knoppen():
    def btn(cx, face, dark, sym):
        return (f'<ellipse cx="{cx}" cy="236" rx="70" ry="14" fill="#071E22"/><circle cx="{cx}" cy="196" r="62" fill="{dark}"/>'
                f'<circle cx="{cx}" cy="186" r="62" fill="{face}"/>{sym.replace("CX", str(cx))}')
    circ = '<circle cx="CX" cy="186" r="22" fill="none" stroke="#0B2A2F" stroke-width="7"/>'
    tri = '<path d="M CX 160 L CX+25 204 L CX-25 204 Z" fill="#0B2A2F"/>'.replace('CX+25', 'X1').replace('CX-25', 'X2')
    return f'''<div class="mock" role="img" aria-label="Voorbeeld met drie grote knoppen met een vorm erop: cirkel, driehoek en vierkant. Het aantal knoppen verschilt per persoon."><div class="mock__head"><span>Drie knoppen</span><small>Voorbeeld</small></div><svg class="buttons" viewBox="0 0 480 270" aria-hidden="true">
<rect x="70" y="14" width="340" height="62" rx="18" fill="rgba(255,255,255,.08)"/>
<text x="240" y="55" text-anchor="middle" font-size="24" font-weight="700" fill="#F4EFE3" font-family="inherit">Druk op de gouden knop</text>
{btn(110, '#5BA8F5', '#2F6FB3', circ)}
{btn(240, '#E3AE3C', '#A87A1E', '<path d="M240 160 L265 204 L215 204 Z" fill="#0B2A2F"/>')}
{btn(370, '#F4EFE3', '#BDB5A2', '<rect x="348" y="164" width="44" height="44" rx="4" fill="#0B2A2F"/>')}
</svg></div>'''


def v_video():
    return f'''<div class="mock" role="img" aria-label="Voorbeeld van een korte instructievideo met een afspeelknop en het bijschrift: stap 2 van 4">
<div class="mock-video"><span class="mock-video__play">{icon('play', 34)}</span>
<div class="mock-video__cap"><span>Stap 2 van 4: tandpasta op de borstel</span><span class="dots"><i class="on"></i><i class="on"></i><i></i><i></i></span></div></div></div>'''


def v_maatwerk():
    def row(label, chips):
        return f'<div class="mock-row"><small>{label}</small><div class="chips">' + ''.join(f'<span class="chip{" chip--on" if on else ""}">{t}</span>' for t, on in chips) + '</div></div>'
    return ('<div class="mock" role="img" aria-label="Voorbeeld van keuzes bij een oplossing op maat: wat is nodig, in welke vorm en in welke stijl">'
            '<div class="mock__head"><span>Jouw keuzes</span><small>Voorbeeld</small></div>'
            + row('Wat is nodig', [('Overzicht in de ochtend', True), ('Rust na het eten', False), ('Zelf thee zetten', False)])
            + row('In welke vorm', [('Tv', True), ('Knoppen', False), ('Video', False)])
            + row('Welke stijl', [('Rustige kleuren', True), ('Grote letters', True), ('Met geluid', False)]) + '</div>')


VISUALS = {'planning': v_planning, 'tv': v_tv, 'knoppen': v_knoppen, 'video': v_video, 'maatwerk': v_maatwerk}


# --------------------------------------------------------------------------- bouwstenen
def solution_card(p):
    return (f'<article class="card"><span class="card__icon">{icon(p.get("icon", "sliders"), 26)}</span>'
            f'<h3><a href="{p["path"]}">{esc(p.get("nav_title", p["h1"]))}</a></h3><p>{esc(p.get("card", p["description"]))}</p>'
            + (f'<p class="card__meta"><span class="tag tag--status">{esc(status_of(p).capitalize())}</span></p>' if status_of(p) else '')
            + f'<span class="card__more" aria-hidden="true">Lees meer {icon("arrow", 18)}</span></article>')


def cta_card():
    if PRE:
        return ('<div class="card card--cta"><h3>Wat komt eraan?</h3><p>Maatwerk volgt zodra mijn onderneming is ingeschreven. Lees wat er binnenkort bij komt.</p>'
                '<a class="btn btn--gold btn--sm" href="/binnenkort/">Wat komt eraan</a></div>')
    return ('<div class="card card--cta"><h3>Staat jouw vraag er niet tussen?</h3>'
            '<p>Elke oplossing is op maat. Vertel me kort wat er speelt, dan denk ik met je mee.</p>'
            '<a class="btn btn--gold btn--sm" href="/contact/">Plan een gesprek</a></div>')


def audience_card(p):
    return (f'<article class="card"><span class="card__icon">{icon(p.get("icon", "users"), 26)}</span>'
            f'<h3><a href="{p["path"]}">{esc(AUD_TITLE.get(p["path"], p["nav_title"]))}</a></h3><p>{esc(p.get("card", p["description"]))}</p>'
            f'<span class="card__more" aria-hidden="true">Lees meer {icon("arrow", 18)}</span></article>')


def article_card(p):
    tags = ''.join(f'<span class="tag">{esc(AUD_LABEL[a])}</span>' for a in p.get('audience', []) if a in AUD_LABEL)
    return (f'<article class="card"><div class="tags">{tags}</div><h3><a href="{p["path"]}">{esc(p["title"])}</a></h3>'
            f'<p>{esc(p["description"])}</p><p class="card__meta">{nl_date(p["date"])} · {p["minutes"]} min lezen</p></article>')


def theme_slug(t):
    return t['path'].rstrip('/').rsplit('/', 1)[-1]


def articles_in(theme, ctx):
    s = theme_slug(theme)
    return [a for a in ctx['articles'] if s in a.get('themes', [])]


def themes_of(p, ctx):
    by_slug = {theme_slug(t): t for t in ctx['themes']}
    return [by_slug[s] for s in p.get('themes', []) if s in by_slug]


def theme_card(t, n):
    word = 'artikel' if n == 1 else 'artikelen'
    return (f'<article class="card"><span class="card__icon">{icon(t.get("icon", "book"), 26)}</span>'
            f'<h3><a href="{t["path"]}">{esc(t["nav_title"])}</a></h3><p>{esc(t["card"])}</p>'
            f'<span class="card__more" aria-hidden="true">{n} {word} {icon("arrow", 18)}</span></article>')


def chip_links(items):
    return ''.join(f'<li><a class="tag" href="{t["path"]}">{esc(t["nav_title"])}</a></li>' for t in items)


def cards_for(paths, ctx):
    out = []
    for path in paths:
        q = ctx['pages'].get(path)
        if not q:
            continue
        out.append({'solution': solution_card, 'audience': audience_card, 'article': article_card}.get(q['kind'], solution_card)(q))
    return '<div class="grid">' + ''.join(out) + '</div>'


def faq_block(items, path, split_intro=None):
    if not items:
        return '', []
    parts, plain = [], []
    for q, a in items:
        ah, _ = render_md(subst(a), path)
        parts.append(f'<details><summary>{inline(q, path)}</summary><div class="faq__a">{ah}</div></details>')
        plain.append((strip_tags(inline(q, path)), re.sub(r'\s+', ' ', strip_tags(ah))))
    if split_intro is not None:
        return (f'<div class="faq-split"><div class="faq-split__head"><h2 id="faq">Veelgestelde vragen</h2><p>{esc(split_intro)}</p></div>'
                f'<div class="faq">{"".join(parts)}</div></div>'), plain
    return f'<div class="faq"><h2 id="faq">Veelgestelde vragen</h2>{"".join(parts)}</div>', plain


def crumbs_for(p):
    c = [('Home', '/')]
    if p['kind'] == 'home':
        return c
    if p['kind'] == 'solution':
        c.append(('Oplossingen', '/oplossingen/'))
    if p['kind'] in ('article', 'theme'):
        c.append(('Kennisbank', '/kennisbank/'))
    c.append((p.get('nav_title') or p['title'], p['path']))
    return c


def crumbs_html(crumbs):
    lis = ''.join(f'<li aria-current="page">{esc(n)}</li>' if i == len(crumbs) - 1 else f'<li><a href="{u}">{esc(n)}</a></li>' for i, (n, u) in enumerate(crumbs))
    return f'<nav class="crumbs" aria-label="Kruimelpad"><ol>{lis}</ol></nav>'


def section_of(p):
    k, path = p['kind'], p['path']
    if k == 'solution' or path == '/oplossingen/':
        return '/oplossingen/'
    if k in ('article', 'theme') or path == '/kennisbank/':
        return '/kennisbank/'
    return path if path in ('/over-mij/', '/contact/', '/binnenkort/') else ''


def header_html(p):
    cur = section_of(p)
    def a(href, label):
        attr = ' aria-current="page"' if cur == href else ''
        return f'<a href="{href}"{attr}>{label}</a>'
    cl, cs, ch = cta()
    cta_cur = ' aria-current="page"' if cur == ch else ''
    bar = ('<div class="phase-bar"><div class="container"><p><strong>In opbouw:</strong> de kennisbank is al te lezen, maatwerk volgt. <a href="/binnenkort/">Wat komt eraan?</a></p></div></div>\n' if PRE else '')
    return f'''<a class="skip" href="#inhoud">Ga naar de inhoud</a>
{bar}<header class="site-header"><div class="container header-row">
<a class="brand" href="/" aria-label="MW DigiKracht, naar de homepage">{logo_img()}<span class="brand__sep" aria-hidden="true"></span><span class="brand__name">MW DigiKracht</span></a>
<nav class="nav" aria-label="Hoofdmenu">{a("/oplossingen/", "Oplossingen")}{a("/kennisbank/", "Kennisbank")}{a("/over-mij/", "Over mij")}</nav>
<a class="btn btn--gold btn--sm header-cta" href="{ch}"{cta_cur}><span class="cta-long">{cl}</span><span class="cta-short">{cs}</span></a>
</div></header>'''


def footer_html(ctx):
    kvk_txt = ('KvK-' + SITE['kvk_voorlopig']) if PRE else 'KvK ' + inline(SITE['kvk'], 'footer')
    soc = ('<p class="footer-social">Volg: ' + ' · '.join(f'<a href="{esc(u)}" rel="me noopener">{esc(n)}</a>' for n, u in SITE['social'].items()) + '</p>') if SITE['social'] else ''
    sol = ''.join(f'<li><a href="{s["path"]}">{esc(s["nav_title"])}</a></li>' for s in ctx['solutions'])
    aud = ''.join(f'<li><a href="{s["path"]}">{esc(s["nav_title"])}</a></li>' for s in ctx['audiences'])
    return f'''<footer class="site-footer"><div class="container footer-grid">
<div><div class="footer-brand">{logo_img(h=32)}<span>MW DigiKracht</span></div><p>{esc(SITE["tagline"])}.</p><p><a href="mailto:{SITE["email"]}">{SITE["email"]}</a><br>{SITE["locality"]} ({SITE["region"]})</p>{soc}</div>
<nav aria-label="Oplossingen"><p class="footer-h">Oplossingen</p><ul>{sol}</ul></nav>
<nav aria-label="Voor wie"><p class="footer-h">Voor wie</p><ul>{aud}</ul></nav>
<nav aria-label="Meer"><p class="footer-h">Meer</p><ul><li><a href="/kennisbank/">Kennisbank</a></li><li><a href="/over-mij/">Over mij</a></li><li><a href="/contact/">Contact</a></li><li><a href="/privacyverklaring/">Privacyverklaring</a></li><li><a href="/feed.xml">RSS-feed</a></li></ul></nav>
</div><div class="container"><div class="footer-bottom"><span>© 2026 MW DigiKracht · {kvk_txt}</span><span>Digitale ondersteuning op maat in de zorg</span></div></div></footer>'''


def cta_band(title='Loop je ergens tegenaan?', text='Vertel me kort wat er speelt. Ik denk graag mee over een digitale oplossing die past.', ghost=True):
    g = '<a class="btn btn--ondark" href="/oplossingen/">Bekijk de oplossingen</a>' if ghost else ''
    if PRE:
        title, text = 'Wil je weten wat eraan komt?', 'Er komen steeds meer artikelen en later ook digitale ondersteuning op maat. Lees wat er binnenkort bij komt.'
    return f'<section class="section cta-band" aria-labelledby="cta-titel"><div class="container"><h2 id="cta-titel">{esc(title)}</h2><p>{esc(text)}</p><div class="btn-row"><a class="btn btn--gold" href="{cta()[2]}">{cta()[0]}</a>{g}</div></div></section>'


# --------------------------------------------------------------------------- pagina's
def home_main(p, ctx):
    path = p['path']
    _, faq, _ = split_faq(subst(p['body']))
    faq_html, faq_plain = faq_block(faq, path, split_intro='Korte antwoorden over wat MW DigiKracht doet, voor wie het is en hoe het werkt.')
    auds = ''.join(audience_card(a) for a in ctx['audiences'])
    sols = ''.join(solution_card(s) for s in ctx['solutions']) + cta_card()
    soon = ('<section class="section section--tight" aria-labelledby="h-binnenkort"><div class="container"><div class="soon"><div><p class="eyebrow">Binnenkort</p><h2 id="h-binnenkort">Wat komt eraan?</h2>'
            '<p>MW DigiKracht is in opbouw. Er komen steeds meer artikelen in de kennisbank. Zodra mijn onderneming is ingeschreven, volgt ook digitale ondersteuning op maat.</p></div>'
            '<p><a class="btn btn--gold" href="/binnenkort/">Bekijk wat eraan komt</a></p></div></div></section>') if PRE else ''
    arts = ''.join(article_card(a) for a in ctx['articles'][:3])
    ck = lambda t: f'<li>{icon("check", 22)}<span>{t}</span></li>'
    html_ = f'''
<section class="hero" aria-labelledby="h1"><div class="container hero__grid"><div>
<p class="eyebrow">Voor mensen met autisme of een verstandelijke beperking</p>
<h1 id="h1">{esc(p["h1"])}</h1>
<p class="lead">{inline(p["summary"], path)}</p>
<div class="btn-row"><a class="btn btn--gold" href="/oplossingen/">Bekijk de oplossingen</a><a class="btn btn--ghost" href="/contact/">Neem contact op</a></div>
<ul class="ticks"><li>{icon("check", 20)}Persoonlijk en op maat</li><li>{icon("check", 20)}Rustig en duidelijk</li><li>{icon("check", 20)}Een mens houdt de controle</li></ul>
</div><div>{v_tv()}<p class="caption">Voorbeeldscherm met een fictieve gebruiker.</p></div></div></section>

<section class="section section--tight section--features" aria-labelledby="h-kenmerken"><div class="container">
<h2 id="h-kenmerken" class="features__title">Wat MW DigiKracht anders maakt</h2>
<ul class="features">
<li><span class="card__icon">{icon("heart", 22)}</span><h3>Vanuit de zorgpraktijk</h3><p>Ontwikkeld met kennis van autisme en ervaring in de zorg.</p></li>
<li><span class="card__icon">{icon("gamepad", 22)}</span><h3>Toegankelijke bediening</h3><p>Eenvoudige bediening staat voorop. Grote, fysieke knoppen worden onderzocht en in de praktijk getest, van één knop tot twee, vier of meer.</p></li>
<li><span class="card__icon">{icon("shield", 22)}</span><h3>Lokaal en privacybewust</h3><p>Waar mogelijk lokaal. Functies die internet nodig hebben, zoals het actuele weer of YouTube-video's, werken alleen online.</p></li>
<li><span class="card__icon">{icon("sliders", 22)}</span><h3>Persoonlijke afstemming</h3><p>Vorm, bediening, tempo, taal, beelden en prikkels passen bij de persoon.</p></li></ul>
</div></section>

<section class="section section--tight" aria-labelledby="h-wie"><div class="container">
<div class="section__head"><p class="eyebrow">Voor wie</p><h2 id="h-wie">Voor iedereen die betrokken is bij zorg en ondersteuning</h2><p>Kies waar je je het meest in herkent. Overal vind je uitleg in gewone taal.</p></div>
<div class="grid">{auds}</div></div></section>

<section class="section" aria-labelledby="h-oplossingen"><div class="container">
<div class="section__head"><p class="eyebrow">Oplossingen</p><h2 id="h-oplossingen">Digitale ondersteuning voor het dagelijks leven</h2><p>Vijf vormen van ondersteuning. Alles wordt op maat gemaakt, ook als er iets tussen zit of iets ontbreekt.</p></div>
<div class="grid">{sols}</div>
<p style="margin-top:28px"><a class="btn btn--ghost" href="/oplossingen/">Alle oplossingen</a></p></div></section>

<section class="section section--sand" aria-labelledby="h-maat"><div class="container">
<div class="section__head"><p class="eyebrow">Op maat</p><h2 id="h-maat">Alles op maat: in wat je nodig hebt én in hoe je het gebruikt</h2></div>
<div class="duo">
<div class="duo__item"><h3>{icon("target", 28)}Op maat in wat je nodig hebt</h3><ul class="checks">{ck("Welke momenten of taken lastig zijn")}{ck("Welke stappen erbij horen")}{ck("Welke taal, beelden en geluiden passen")}{ck("Welk tempo en hoeveel informatie prettig is")}</ul></div>
<div class="duo__item"><h3>{icon("sliders", 28)}Op maat in hoe je het gebruikt</h3><ul class="checks">{ck("Op de tv in de woonkamer of op de groep")}{ck("Met één of meer grote, fysieke knoppen (nog in ontwikkeling)")}{ck("Als korte video in de eigen omgeving")}{ck("Op vaste tijden of op eigen verzoek")}</ul></div></div>
<p class="statement">Dezelfde vraag kan om een andere oplossing vragen. Daarom begin ik altijd met luisteren.</p></div></section>

<section class="section section--dark" aria-labelledby="h-werkwijze"><div class="container">
<div class="section__head"><p class="eyebrow">Werkwijze</p><h2 id="h-werkwijze">Van zorgvraag naar digitale oplossing</h2><p>Ik begin bij de vraag en de persoon, niet bij de techniek.</p></div>
<ol class="steps">
<li><h3>Eerst luisteren</h3><p>Wat lukt al en wat kost moeite? Samen maken we de vraag helder.</p></li>
<li><h3>Vertalen naar een ontwerp</h3><p>De vraag wordt een visueel stappenplan, een scherm of een melding op het juiste moment.</p></li>
<li><h3>Maken en uitproberen</h3><p>Een eerste versie is snel te proberen. Wat werkt blijft, de rest passen we aan.</p></li>
<li><h3>Meegroeien</h3><p>De oplossing past zich aan de persoon en de situatie aan, met een mens aan het stuur.</p></li></ol></div></section>

<section class="section" aria-labelledby="h-kennis"><div class="container">
<div class="section__head"><p class="eyebrow">Kennisbank</p><h2 id="h-kennis">Antwoorden op vragen die je echt stelt</h2><p>Praktische artikelen uit de zorgpraktijk, in gewone taal.</p></div>
<div class="grid">{arts}</div>
<p class="chips-label">Of bekijk de kennisbank per thema:</p><ul class="chips">{chip_links(ctx['themes'])}</ul>
<p style="margin-top:28px"><a class="btn btn--ghost" href="/kennisbank/">Alle artikelen</a></p></div></section>

{soon}<section class="section section--sand" aria-labelledby="h-uitgangspunten"><div class="container">
<div class="section__head"><p class="eyebrow">Uitgangspunten</p><h2 id="h-uitgangspunten">Zo werk ik</h2></div>
<div class="grid grid--4">
<div class="card card--static"><span class="card__icon">{icon("users", 26)}</span><h3>De mens staat centraal</h3><p>De techniek past zich aan de persoon aan en niet andersom.</p></div>
<div class="card card--static"><span class="card__icon">{icon("leaf", 26)}</span><h3>Rustig en duidelijk</h3><p>Weinig tegelijk, begrijpelijke taal en beelden.</p></div>
<div class="card card--static"><span class="card__icon">{icon("check", 26)}</span><h3>Een mens houdt de controle</h3><p>Ook als AI meehelpt, kijkt een mens mee en beslist een mens.</p></div>
<div class="card card--static"><span class="card__icon">{icon("shield", 26)}</span><h3>Zorgvuldig met privacy</h3><p>Herleidbare cliëntinformatie gebruik ik niet in externe AI-tools zonder toestemming.</p></div></div></div></section>

<section class="section section--faq" aria-labelledby="faq"><div class="container">{faq_html}</div></section>
{cta_band()}'''
    return html_, faq_plain


def generic_main(p, ctx):
    k, path = p['kind'], p['path']
    main_md, faq, tail_md = split_faq(subst(p['body']))
    body_html, heads = render_md(main_md, path) if main_md.strip() else ('', [])
    tail_html, tail_heads = render_md(tail_md, path) if tail_md.strip() else ('', [])
    p['_sources'] = source_items(tail_md)
    body_html = body_html.replace('<p>{{SOCIAL}}</p>', social_html())
    body_html = body_html.replace('<p>{{MAILBUTTON}}</p>', f'<p><a class="btn btn--gold" href="{esc(MAILTO)}">{icon("mail", 22)} Stuur een e-mail</a></p>')
    faq_html, faq_plain = faq_block(faq, path)
    crumbs = crumbs_for(p)
    visual = VISUALS.get(p.get('visual', ''))
    label = {'article': 'Kort antwoord', 'solution': 'In het kort', 'audience': 'In het kort', 'theme': 'In het kort'}.get(k)
    meta = ''
    if k == 'article':
        upd = f'<span>Bijgewerkt op {nl_date(p["updated"])}</span>' if p['updated'] != p['date'] else ''
        by = f' door {esc(p["reviewed_by"])}' if p.get('reviewed_by') else ''
        rev = f'<span>Inhoudelijk gecontroleerd op {nl_date(p["reviewed"])}{by}</span>' if p.get('reviewed') else ''
        meta = f'<p class="meta"><span>Door {esc(SITE["name"])}</span><span>{nl_date(p["date"])}</span>{upd}{rev}<span>{p["minutes"]} min lezen</span></p>'
    intro = (f'<div class="answer"><span class="answer__label">{label}</span>{inline(p["summary"], path)}</div>' if label
             else f'<p class="lead">{inline(p["summary"], path)}</p>')
    ctas = ''
    st, st_note = p.get('status'), p.get('status_note', '')
    if k == 'solution' and not st and PRE:
        st, st_note = 'binnenkort', 'Maatwerk is beschikbaar zodra mijn onderneming is ingeschreven (verwacht januari 2027). [Wat komt eraan?](/binnenkort/)'
    if k == 'solution' and st:
        ctas = f'<p class="status-note"><span class="tag tag--status">{esc(st.capitalize())}</span> {inline(st_note, path)}</p>'
    if k in ('solution', 'audience'):
        ctas += f'<div class="btn-row"><a class="btn btn--gold" href="{cta()[2]}">{cta()[0]}</a><a class="btn btn--ghost" href="/oplossingen/">Alle oplossingen</a></div>'
    chips = ''
    if k == 'article':
        tl = themes_of(p, ctx)
        gl = [GROUP_LABEL[g] for g in p.get('groups', []) if g in GROUP_LABEL]
        if tl or gl:
            chips = (('<ul class="chips" aria-label="Thema\'s van dit artikel">' + chip_links(tl) + '</ul>') if tl else '')
            chips += (('<ul class="chips" aria-label="Doelgroep van dit artikel"><li class="chips__label">Doelgroep:</li>'
                       + ''.join(f'<li><span class="tag tag--plain">{esc(g)}</span></li>' for g in gl) + '</ul>') if gl else '')
    vis_html = visual() if visual else ''
    if k == 'article' and p.get('image'):
        vis_html = f'<figure class="hero-figure">{img_tag(p["image"], p.get("image_alt", ""), "(min-width:901px) 540px, calc(100vw - 32px)", eager=True)}</figure>'
    hero = (f'<section class="page-hero{"" if vis_html else " page-hero--single"}" aria-labelledby="h1"><div class="container">{crumbs_html(crumbs)}'
            f'<div class="page-hero__grid"><div><h1 id="h1">{inline(p["h1"], path)}</h1>{meta}{chips}{intro}{ctas}</div>'
            f'{"<div>" + vis_html + "</div>" if vis_html else ""}</div></div></section>')
    out = hero
    if k == 'list':
        src = ctx['articles'] if p['list'] == 'articles' else ctx['solutions']
        grid = '<div class="grid">' + ''.join((article_card if p['list'] == 'articles' else solution_card)(x) for x in src) + ('' if p['list'] == 'articles' else cta_card()) + '</div>'
        list_h = 'Alle artikelen' if p['list'] == 'articles' else 'Alle oplossingen'
        if p['list'] == 'articles':
            tiles = ''.join(theme_card(t, len(articles_in(t, ctx))) for t in ctx['themes'])
            out += ('<section class="section section--tight" aria-labelledby="h-thema"><div class="container"><div class="section__head"><h2 id="h-thema">Kies een thema</h2>'
                    '<p>Een artikel kan bij meer dan één thema horen. Het blijft altijd op één vast adres staan.</p></div>'
                    f'<div class="grid">{tiles}</div></div></section>')
        out += f'<section class="section section--tight" aria-labelledby="h-alle"><div class="container"><div class="section__head"><h2 id="h-alle">{list_h}</h2></div>{grid}</div></section>'
        if p['list'] == 'articles':
            out += ('<section class="section section--tight section--sand" aria-labelledby="h-wie"><div class="container"><div class="section__head"><h2 id="h-wie">Kies je ingang</h2><p>Waar herken je je het meest in?</p></div>'
                    + cards_for([a['path'] for a in ctx['audiences']], ctx) + '</div></section>')
        out += cta_band(ghost=(p['list'] == 'articles'))
        return out, [], []
    # inhoud + zijbalk
    toc = ''
    if k == 'article':
        h2 = [h for h in heads if h[0] == 2]
        if faq:
            h2.append((2, 'Veelgestelde vragen', 'faq'))
        h2 += [h for h in tail_heads if h[0] == 2]
        if len(h2) >= 3:
            toc = '<nav class="toc" aria-label="In dit artikel"><p class="toc__title">In dit artikel</p><ol>' + ''.join(f'<li><a href="#{i}">{esc(t)}</a></li>' for _, t, i in h2) + '</ol></nav>'
    after = ''
    if k == 'article':
        after = (f'<aside class="author-box" aria-labelledby="auteur"><h2 id="auteur">Over MW DigiKracht</h2><p>MW DigiKracht ontwikkelt digitale ondersteuning op maat voor mensen met autisme of een verstandelijke beperking, vanuit ervaring in de zorg.</p>'
                 f'<p><a href="/over-mij/">Lees meer over MW DigiKracht</a></p></aside>'
                 '<p class="note">' + esc(p.get('disclaimer') or 'Dit artikel geeft algemene informatie en is geen medisch of therapeutisch advies. Heb je vragen over een persoon? Overleg dan met een zorgprofessional.') + '</p>')
    cta_side = ('<div class="side-card side-card--dark"><h2>Wat komt eraan?</h2><p>Naast artikelen werk ik aan digitale ondersteuning op maat. Lees wat er binnenkort bij komt.</p><a class="btn btn--gold btn--sm" href="/binnenkort/">Wat komt eraan</a></div>' if PRE else '<div class="side-card side-card--dark"><h2>Op maat laten maken?</h2><p>Vertel me kort wat je zoekt. Je krijgt een vrijblijvend gesprek en een offerte op maat.</p>'
                '<a class="btn btn--gold btn--sm" href="/contact/">Plan een gesprek</a></div>')
    side = ''
    if k == 'solution':
        others = ''.join(f'<li><a href="{s["path"]}">{icon(s.get("icon", "sliders"), 22)}{esc(s["nav_title"])}</a></li>' for s in ctx['solutions'] if s['path'] != path)
        side = f'<div class="side-card"><h2>Andere oplossingen</h2><ul class="side-list">{others}</ul></div>{cta_side}'
    elif k == 'audience':
        others = ''.join(f'<li><a href="{s["path"]}">{icon(s.get("icon", "users"), 22)}{esc(AUD_TITLE.get(s["path"], s["nav_title"]))}</a></li>' for s in ctx['audiences'] if s['path'] != path)
        side = f'<div class="side-card"><h2>Voor wie nog meer?</h2><ul class="side-list">{others}</ul></div>{cta_side}'
    elif k == 'article':
        rel = [ctx['pages'][r] for r in p['related'] if r in ctx['pages'] and ctx['pages'][r]['kind'] == 'solution']
        lst = ''.join(f'<li><a href="{s["path"]}">{icon(s.get("icon", "sliders"), 22)}{esc(s["nav_title"])}</a></li>' for s in rel)
        side = (f'<div class="side-card"><h2>Bijbehorende oplossing</h2><ul class="side-list">{lst}</ul></div>' if lst else '') + cta_side
    elif path in ('/over-mij/', '/contact/'):
        items = [('/oplossingen/', 'sliders', 'Oplossingen'), ('/kennisbank/', 'book', 'Kennisbank')]
        items.append(('/over-mij/', 'user', 'Over mij') if path == '/contact/' else ('/contact/', 'mail', 'Contact'))
        lst = ''.join(f'<li><a href="{u}">{icon(ic, 22)}{t}</a></li>' for u, ic, t in items)
        title = 'Eerst rondkijken?' if path == '/contact/' else 'Ontdek meer'
        side = f'<div class="side-card"><h2>{title}</h2><ul class="side-list">{lst}</ul></div>' + (cta_side if path == '/over-mij/' else '')
    body_wrap = f'<div class="prose">{body_html}</div>' if body_html else ''
    tail_wrap = f'<div class="prose prose--tail">{tail_html}</div>' if tail_html else ''
    if side:
        out += f'<section class="section--tight section" aria-label="Inhoud"><div class="container layout"><div>{toc}{body_wrap}{faq_html}{tail_wrap}{after}</div><aside class="sidebar" aria-label="Aanvullende informatie">{side}</aside></div></section>'
    else:
        out += f'<section class="section--tight section" aria-label="Inhoud"><div class="container">{body_wrap}{faq_html}{tail_wrap}{after}</div></section>'
    if k == 'audience':
        if p['solutions']:
            out += f'<section class="section section--sand" aria-labelledby="h-sol"><div class="container"><div class="section__head"><h2 id="h-sol">Oplossingen die vaak passen</h2></div>{cards_for(p["solutions"], ctx)}</div></section>'
        if p['articles']:
            out += f'<section class="section" aria-labelledby="h-art"><div class="container"><div class="section__head"><h2 id="h-art">Kennis uit de praktijk</h2></div>{cards_for(p["articles"], ctx)}</div></section>'
    if k in ('solution', 'article') and p['related']:
        out += f'<section class="section section--sand" aria-labelledby="h-lees"><div class="container"><div class="section__head"><h2 id="h-lees">Lees ook</h2></div>{cards_for(p["related"], ctx)}</div></section>'
    if k == 'theme':
        arts = articles_in(p, ctx)
        others = ''.join(theme_card(t, len(articles_in(t, ctx))) for t in ctx['themes'] if t['path'] != path)
        out += (f'<section class="section section--tight" aria-labelledby="h-art"><div class="container"><div class="section__head"><h2 id="h-art">Artikelen in dit thema</h2></div>'
                f'<div class="grid">{"".join(article_card(a) for a in arts)}</div></div></section>')
        out += (f'<section class="section section--sand section--tight" aria-labelledby="h-th"><div class="container"><div class="section__head"><h2 id="h-th">Andere thema\'s</h2></div>'
                f'<div class="grid">{others}</div></div></section>')
    if k in ('solution', 'article', 'audience', 'theme') or path == '/over-mij/':
        out += cta_band()
    return out, heads, faq_plain


# --------------------------------------------------------------------------- structured data
def ld_graph(p, url, title, desc, crumbs, faq_plain, ctx):
    org, web, per = B + '/#organization', B + '/#website', B + '/#melvin'
    k = p['kind']
    g = [
        {'@type': 'Organization', '@id': org, 'name': SITE['name'], 'url': B + '/', 'description': SITE['description'], 'email': SITE['email'],
         'logo': {'@type': 'ImageObject', '@id': B + '/#logo', 'url': B + '/img/icon-512.png', 'width': 512, 'height': 512},
         'image': B + '/img/og-default.png',
         'address': {'@type': 'PostalAddress', 'addressLocality': SITE['locality'], 'addressRegion': SITE['region'], 'addressCountry': 'NL'},
         'knowsAbout': KNOWS, **({'founder': {'@id': per}} if p['path'] == '/over-mij/' else {}),
         **({'sameAs': list(SITE['social'].values())} if SITE['social'] else {})},
        {'@type': 'WebSite', '@id': web, 'url': B + '/', 'name': SITE['name'], 'description': SITE['tagline'], 'inLanguage': 'nl-NL', 'publisher': {'@id': org}},
    ]
    if p['path'] == '/over-mij/':
        g.append({'@type': 'Person', '@id': per, 'name': SITE['author'], 'url': B + '/over-mij/', 'jobTitle': 'Oprichter van MW DigiKracht',
                  'worksFor': {'@id': org}, 'knowsAbout': KNOWS})
    og = p.get('og_image') or '/img/og-default.png'
    ow, oh = img_size(STATIC / og.lstrip('/'))
    wp = {'home': 'WebPage', 'list': 'CollectionPage'}.get(k, p.get('schema', 'WebPage'))
    page = {'@type': wp, '@id': url + '#webpage', 'url': url, 'name': title, 'description': desc, 'inLanguage': 'nl-NL', 'isPartOf': {'@id': web},
            'about': {'@id': org}, 'primaryImageOfPage': {'@type': 'ImageObject', 'url': B + og, 'width': ow, 'height': oh},
            'datePublished': p.get('date', SITE['lastmod']), 'dateModified': p.get('updated', SITE['lastmod'])}
    if len(crumbs) > 1:
        page['breadcrumb'] = {'@id': url + '#breadcrumb'}
        g.append({'@type': 'BreadcrumbList', '@id': url + '#breadcrumb',
                  'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': B + u} for i, (n, u) in enumerate(crumbs)]})
    if k == 'article' and p.get('reviewed'):
        page['lastReviewed'] = p['reviewed']
        page['reviewedBy'] = {'@type': 'Person', 'name': p['reviewed_by']} if p.get('reviewed_by') else {'@id': org}
    g.append(page)
    if k == 'solution':
        g.append({'@type': 'Service', '@id': url + '#service', 'name': p['h1'], 'serviceType': p['nav_title'], 'description': p['summary'], 'url': url,
                  'provider': {'@id': org},
                  'audience': {'@type': 'Audience', 'audienceType': 'Mensen met autisme of een verstandelijke beperking, hun naasten, begeleiders en zorgorganisaties'}})
        page['mainEntity'] = {'@id': url + '#service'}
    if k == 'article':
        art = {'@type': 'Article', '@id': url + '#article', 'headline': p['h1'][:110], 'description': desc, 'url': url,
               'datePublished': p['date'], 'dateModified': p['updated'], 'author': {'@id': org}, 'publisher': {'@id': org},
               'mainEntityOfPage': {'@id': url + '#webpage'}, 'image': [B + og] + ([B + p['image']] if p.get('image') else []), 'inLanguage': 'nl-NL',
               'wordCount': p['words'], 'timeRequired': f'PT{p["minutes"]}M', 'isAccessibleForFree': True}
        kw = p.get('keywords')
        if kw:
            art['keywords'] = ', '.join(kw) if isinstance(kw, list) else kw
        if p.get('_sources'):
            art['citation'] = p['_sources']
        abt = [t['nav_title'] for t in themes_of(p, ctx)] + [GROUP_LABEL[x] for x in p.get('groups', []) if x in GROUP_LABEL]
        if abt:
            art['about'] = [{'@type': 'Thing', 'name': n} for n in dict.fromkeys(abt)]
        g.append(art)
        page['mainEntity'] = {'@id': url + '#article'}
    if k == 'theme':
        page['mainEntity'] = {'@type': 'ItemList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': B + x['path'], 'name': x['title']} for i, x in enumerate(articles_in(p, ctx))]}
    if k == 'list':
        src = ctx['articles'] if p['list'] == 'articles' else ctx['solutions']
        page['mainEntity'] = {'@type': 'ItemList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': B + x['path'], 'name': x.get('nav_title', x['title'])} for i, x in enumerate(src)]}
    if faq_plain:
        g.append({'@type': 'FAQPage', '@id': url + '#faq', 'url': url, 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq_plain]})
    return {'@context': 'https://schema.org', '@graph': g}


# --------------------------------------------------------------------------- document
def min_css(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    css = re.sub(r'\s+', ' ', css)
    css = re.sub(r'\s*([{};,>])\s*', r'\1', css)
    return css.replace(';}', '}').strip()


def full_title(p):
    if p.get('seo_title'):
        return p['seo_title']
    t = p['title']
    if p['kind'] == 'home' or SITE['name'].lower() in t.lower():
        return t
    s = f'{t} | {SITE["name"]}'
    return s if len(s) <= 60 else t


def render_page(p, ctx, css):
    url = B + p['path']
    k = p['kind']
    if k == 'home':
        main_, faq_plain = home_main(p, ctx); heads = []
    else:
        main_, heads, faq_plain = generic_main(p, ctx)
    title, desc = full_title(p), p['description']
    og = p.get('og_image') or '/img/og-default.png'
    ow, oh = img_size(STATIC / og.lstrip('/'))
    og_alt = p.get('image_alt') or 'MW DigiKracht: digitale ondersteuning op maat in de zorg'
    crumbs = crumbs_for(p)
    graph = ld_graph(p, url, title, desc, crumbs, faq_plain, ctx)
    ld = json.dumps(graph, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    og_type = 'article' if k == 'article' else 'website'
    art = ''
    if k == 'article':
        art = (f'<meta property="article:published_time" content="{p["date"]}"><meta property="article:modified_time" content="{p["updated"]}">'
               f'<meta property="article:author" content="{esc(SITE["name"])}"><meta name="author" content="{esc(SITE["name"])}">')
    head = f'''<meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="{SITE["theme"]}">
<meta property="og:site_name" content="{SITE["name"]}"><meta property="og:locale" content="nl_NL"><meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{B}{og}"><meta property="og:image:width" content="{ow}"><meta property="og:image:height" content="{oh}">
<meta property="og:image:alt" content="{esc(og_alt)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="twitter:image" content="{B}{og}"><meta name="twitter:image:alt" content="{esc(og_alt)}">
{art}
<link rel="icon" href="/img/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="apple-touch-icon" href="/img/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="application/atom+xml" title="MW DigiKracht kennisbank" href="/feed.xml">
<link rel="preload" href="/fonts/inter-400.woff" as="font" type="font/woff" crossorigin><link rel="preload" href="/fonts/inter-700.woff" as="font" type="font/woff" crossorigin>
<style>{css}</style>
<script type="application/ld+json">{ld}</script>'''
    inner = f'{header_html(p)}\n<main id="inhoud" tabindex="-1">\n{main_}\n</main>\n{footer_html(ctx)}'
    doc = f'<!doctype html>\n<html lang="nl">\n<head>\n{head}\n</head>\n<body>\n{SPRITE}\n{inner}\n</body>\n</html>\n'
    schema_types = [n['@type'] if isinstance(n['@type'], str) else '/'.join(n['@type']) for n in graph['@graph']]
    return dict(html=doc, inner=inner, title=title, desc=desc, url=url, h1=p['h1'], words=p['words'], schema=schema_types, path=p['path'])


def render_404(ctx, css):
    p = dict(kind='page', path='/404.html', title='Pagina niet gevonden', h1='Deze pagina bestaat niet',
             description='De pagina die je zocht bestaat niet (meer). Ga terug naar de homepage of bekijk de oplossingen van MW DigiKracht.', summary='', words=0, nav_title='404')
    inner = (f'{header_html(p)}\n<main id="inhoud" tabindex="-1"><section class="section"><div class="container"><div class="prose"><h1 id="h1">Deze pagina bestaat niet</h1>'
             '<p>Misschien is het adres veranderd of is er een typefout gemaakt. Je kunt verder via een van deze pagina\'s:</p>'
             '<ul><li><a href="/">Naar de homepage</a></li><li><a href="/oplossingen/">Bekijk de oplossingen</a></li><li><a href="/kennisbank/">Lees de kennisbank</a></li><li><a href="/contact/">Neem contact op</a></li></ul></div></div></section></main>\n'
             + footer_html(ctx))
    head = f'''<meta charset="utf-8"><title>Pagina niet gevonden | {SITE["name"]}</title><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,follow"><meta name="theme-color" content="{SITE["theme"]}"><link rel="icon" href="/img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/inter-400.woff" as="font" type="font/woff" crossorigin><style>{css}</style>'''
    doc = f'<!doctype html>\n<html lang="nl">\n<head>\n{head}\n</head>\n<body>\n{SPRITE}\n{inner}\n</body>\n</html>\n'
    return dict(html=doc, inner=inner, title=f'Pagina niet gevonden | {SITE["name"]}', desc=p['description'], url=B + '/404.html', h1=p['h1'], words=0, schema=[], path='/404.html')


# --------------------------------------------------------------------------- extra bestanden
def write_site_files(pages, ctx):
    urls = sorted(pages.values(), key=lambda p: (p['path'] != '/', p['path']))
    sm = ''.join(f'<url><loc>{B}{p["path"]}</loc><lastmod>{p["updated"]}</lastmod></url>' for p in urls)
    (OUT / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n', encoding='utf-8')
    bots = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Google-Extended', 'Applebot-Extended', 'CCBot']
    robots = ('# MW DigiKracht: alle zoekmachines en AI-systemen mogen de site lezen.\n# Wil je een bot weren? Verander "Allow: /" bij die bot in "Disallow: /".\n\n'
              'User-agent: *\nAllow: /\n\n' + ''.join(f'User-agent: {b}\nAllow: /\n\n' for b in bots) + f'Sitemap: {B}/sitemap.xml\n')
    (OUT / 'robots.txt').write_text(robots, encoding='utf-8')
    sol = '\n'.join(f'- [{s["nav_title"]}]({B}{s["path"]}): {s["card"]}' for s in ctx['solutions'])
    art = '\n'.join(f'- [{a["title"]}]({B}{a["path"]}): {a["description"]}' for a in ctx['articles'])
    thm = '\n'.join(f'- [{t["nav_title"]}]({B}{t["path"]}): {t["card"]}' for t in ctx['themes'])
    aud = '\n'.join(f'- [{AUD_TITLE.get(a["path"], a["nav_title"])}]({B}{a["path"]}): {a["card"]}' for a in ctx['audiences'])
    contact_lines = ((f'- [Wat komt eraan]({B}/binnenkort/): artikelen en maatwerk die binnenkort volgen. Status: de kennisbank is live, maatwerk volgt zodra de onderneming is ingeschreven.\n'
                     f'- [Contact]({B}/contact/): vragen en reacties\n') if PRE else f'- [Contact en offerte aanvragen]({B}/contact/): kennismakingsgesprek en offerte op maat\n')
    llms = (f'# {SITE["name"]}\n\n> {SITE["description"]} Alles is op maat, in wat iemand nodig heeft en in de vorm waarin het wordt aangeboden (tv, video, en in ontwikkeling: bediening met één of meer fysieke knoppen). '
            f'Een mens houdt altijd de controle en herleidbare cliëntinformatie wordt niet zonder toestemming in externe AI-tools gebruikt.\n\n'
            f'## Oplossingen\n{sol}\n\n## Voor wie\n{aud}\n\n## Kennisbank\n{art}\n\n## Kennisbank per thema\n{thm}\n\n## Over en contact\n'
            f'- [Over MW DigiKracht]({B}/over-mij/): wie er achter MW DigiKracht zit en hoe ik werk\n{contact_lines}')
    (OUT / 'llms.txt').write_text(llms, encoding='utf-8')
    ent = ''.join(f'<entry><title>{esc(a["title"])}</title><link href="{B}{a["path"]}"/><id>{B}{a["path"]}</id><updated>{a["updated"]}T00:00:00Z</updated><published>{a["date"]}T00:00:00Z</published><summary>{esc(a["description"])}</summary><author><name>{esc(SITE["name"])}</name></author></entry>' for a in ctx['articles'])
    upd = max([a['updated'] for a in ctx['articles']] or [SITE['lastmod']])
    (OUT / 'feed.xml').write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="nl"><title>{SITE["name"]} kennisbank</title><link href="{B}/kennisbank/"/><link rel="self" href="{B}/feed.xml"/><id>{B}/</id><updated>{upd}T00:00:00Z</updated>{ent}</feed>\n', encoding='utf-8')
    manifest = dict(name=SITE['name'], short_name=SITE['name'], description=SITE['tagline'], lang='nl', start_url='/', display='browser', theme_color=SITE['theme'], background_color='#F7F3EA',
                    icons=[dict(src='/img/icon-192.png', sizes='192x192', type='image/png'), dict(src='/img/icon-512.png', sizes='512x512', type='image/png')])
    (OUT / 'site.webmanifest').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'CNAME').write_text(SITE['domain'] + '\n')
    (OUT / '.nojekyll').write_text('')


# --------------------------------------------------------------------------- SEO-controle
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
BLOCK = {'div', 'ul', 'ol', 'table', 'section', 'aside', 'nav', 'article', 'details', 'p', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'footer', 'main'}


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = self.canonical = None; self.title = ''; self.meta = {}; self.links = []; self.ids = set(); self.heads = []
        self.imgs = []; self.ld = []; self.mains = 0; self._t = False; self._h = None; self._l = None; self.text = []; self._skip = 0
        self.id_list = []; self.refs = []; self.stack = []; self.problems = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            if tag in BLOCK and 'p' in self.stack: self.problems.append(f'<{tag}> binnen <p>')
            if tag == 'a' and 'a' in self.stack: self.problems.append('<a> binnen <a>')
            self.stack.append(tag)
        if 'id' in a: self.id_list.append(a['id'])
        for k in ('aria-labelledby', 'aria-describedby'):
            if k in a: self.refs.extend(a[k].split())
        if tag == 'html': self.lang = a.get('lang')
        elif tag == 'title': self._t = True
        elif tag == 'meta':
            key = a.get('name') or a.get('property')
            if key: self.meta[key] = a.get('content', '')
        elif tag == 'link' and a.get('rel') == 'canonical': self.canonical = a.get('href')
        elif tag == 'a' and a.get('href') is not None: self.links.append(a['href'])
        elif tag == 'img': self.imgs.append(a)
        elif tag == 'main': self.mains += 1
        elif tag in ('script', 'style'):
            self._skip += 1
            if tag == 'script' and a.get('type') == 'application/ld+json': self._l = ''
        if 'id' in a: self.ids.add(a['id'])
        if re.fullmatch(r'h[1-6]', tag): self.heads.append([int(tag[1]), '']); self._h = len(self.heads) - 1

    def handle_endtag(self, tag):
        if tag not in VOID:
            if self.stack and self.stack[-1] == tag: self.stack.pop()
            else: self.problems.append(f'</{tag}> sluit niet aan op een open <{self.stack[-1] if self.stack else "-"}>')
        if tag == 'title': self._t = False
        elif tag in ('script', 'style'):
            self._skip -= 1
            if tag == 'script' and self._l is not None: self.ld.append(self._l); self._l = None
        if re.fullmatch(r'h[1-6]', tag): self._h = None

    def handle_data(self, d):
        if self._t: self.title += d
        if self._l is not None: self._l += d
        if self._h is not None: self.heads[self._h][1] += d
        if not self._skip: self.text.append(d)


def audit(rendered):
    err, warn = [], []
    for n_, u_ in SITE['social'].items():
        if not u_.startswith('https://'):
            err.append(f'social: {n_} moet een volledige https-link zijn')
    valid = set(rendered)
    exists = lambda u: (OUT / u.lstrip('/') / 'index.html').exists() if u.endswith('/') else (OUT / u.lstrip('/')).exists()
    titles, descs, inbound, ids = {}, {}, {p: 0 for p in rendered}, {}
    info = {}
    for path, r in rendered.items():
        a = Audit(); a.feed(r['html']); a.close(); info[path] = a; ids[path] = a.ids
    for path, r in rendered.items():
        a, idx = info[path], path != '/404.html'
        e = lambda m: err.append(f'{path}: {m}'); w = lambda m: warn.append(f'{path}: {m}')
        if a.lang != 'nl': e('html lang is niet "nl"')
        if a.mains != 1: e(f'{a.mains}x <main>')
        for pr in sorted(set(a.problems)): e(f'HTML-structuur: {pr}')
        if a.stack: e(f'HTML-structuur: niet gesloten: {a.stack}')
        for dup in sorted({i for i in a.id_list if a.id_list.count(i) > 1}): e(f'id "{dup}" komt meer dan een keer voor')
        for ref in sorted(set(a.refs)):
            if ref not in a.ids: e(f'aria-verwijzing naar onbekend id "{ref}"')
        if re.search(r'\{\{[A-Z_]+\}\}', r['html']): e('niet-ingevulde {{TOKEN}} in de pagina')
        h1 = [h for h in a.heads if h[0] == 1]
        if len(h1) != 1: e(f'{len(h1)}x <h1>')
        prev = 0
        for lvl, t in a.heads:
            if prev and lvl > prev + 1: w(f'kopniveau springt van h{prev} naar h{lvl} ("{t.strip()[:40]}")')
            prev = lvl
        t = a.title.strip()
        if idx:
            if not t: e('geen <title>')
            if len(t) > 62: w(f'title is {len(t)} tekens (max ~62; Google knipt af rond 600 px)')
            if t in titles: e(f'title dubbel met {titles[t]}')
            titles[t] = path
            d = a.meta.get('description', '')
            if not d: e('geen meta description')
            elif not 70 <= len(d) <= 160: w(f'meta description is {len(d)} tekens (70-160)')
            if d in descs: e(f'meta description dubbel met {descs[d]}')
            descs[d] = path
            if a.canonical != B + path: e(f'canonical klopt niet: {a.canonical}')
            for k in ('og:title', 'og:description', 'og:image', 'og:url'):
                if not a.meta.get(k): e(f'{k} ontbreekt')
            if 'noindex' in a.meta.get('robots', ''): e('noindex op indexeerbare pagina')
            if not a.ld: e('geen JSON-LD')
            lim = 60 if path.startswith('/kennisbank/thema/') else 120  # themapagina's zijn overzichtspagina's: korte inleiding + artikelen
            if r['words'] < lim and path not in ('/oplossingen/', '/kennisbank/'): w(f'weinig tekst ({r["words"]} woorden)')
        else:
            if 'noindex' not in a.meta.get('robots', ''): e('404 mist noindex')
        for raw in a.ld:
            try:
                j = json.loads(raw)
                if '@graph' not in j: e('JSON-LD mist @graph')
            except Exception as ex: e(f'JSON-LD ongeldig: {ex}')
        for im in a.imgs:
            if 'alt' not in im: e(f'<img> zonder alt: {im.get("src")}')
            elif not im['alt'].strip() and 'logo' not in im.get('src', ''): e(f'<img> met lege alt-tekst: {im.get("src")}')
            if not (im.get('width') and im.get('height')): w(f'<img> zonder width/height: {im.get("src")}')
            files = [im.get('src', '')] + re.findall(r'(\S+)\s+\d+w', im.get('srcset', ''))
            for f_ in files:
                if f_.startswith('/') and not (OUT / f_.lstrip('/')).exists(): e(f'afbeelding bestaat niet: {f_}')
        ogp = a.meta.get('og:image', '')
        if idx and ogp.startswith(B) and not (OUT / ogp[len(B):].lstrip('/')).exists(): e(f'og:image bestaat niet: {ogp}')
        for href in a.links:
            if re.match(r'^(https?:|mailto:|tel:)', href): continue
            tgt, _, frag = href.partition('#'); tgt = tgt.split('?')[0]
            if tgt == '':
                if frag and frag not in a.ids: e(f'anker #{frag} bestaat niet op de pagina')
                continue
            if not tgt.startswith('/'): e(f'relatieve link: {href}'); continue
            if not exists(tgt): e(f'kapotte link: {href}'); continue
            if tgt in inbound and tgt != path: inbound[tgt] += 1
            if frag and tgt in ids and frag not in ids[tgt]: e(f'anker #{frag} bestaat niet op {tgt}')
    for p, n in inbound.items():
        if n == 0 and p not in ('/', '/404.html'): warn.append(f'{p}: geen interne links naar deze pagina (weesblad)')
    sm = (OUT / 'sitemap.xml').read_text(encoding='utf-8')
    for p in rendered:
        if p != '/404.html' and f'<loc>{B}{p}</loc>' not in sm: err.append(f'{p}: niet in sitemap.xml')
    return err, warn


# --------------------------------------------------------------------------- voorbeeld (alles-in-een)
PREVIEW_SHELL = '''<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MW DigiKracht - voorbeeld van de website</title>
<style>__CSS__
.pv-btn{position:fixed;right:16px;bottom:16px;z-index:50;min-height:44px;padding:0 18px;border:0;border-radius:999px;background:#0B2A2F;color:#F4EFE3;font:700 15px/1 var(--font);cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,.3)}
.pv-btn:hover{background:#12383E}
.pv-panel{position:fixed;right:16px;bottom:70px;z-index:50;width:min(420px,calc(100vw - 32px));max-height:70vh;overflow:auto;padding:20px;border-radius:16px;background:#fff;color:#0E2D32;box-shadow:0 20px 60px rgba(0,0,0,.35);font:400 15px/1.45 var(--font)}
.pv-panel[hidden]{display:none}
.pv-panel h2{margin:0 0 10px;font-size:16px}
.pv-snip{padding:14px;border:1px solid #E3DAC6;border-radius:12px;margin-bottom:14px}
.pv-url{font-size:13px;color:#3F5A5E}.pv-title{font-size:19px;color:#1a0dab;margin:2px 0 4px;line-height:1.25}.pv-desc{font-size:14px;color:#4d5156}
.pv-facts{list-style:none;margin:0;padding:0}.pv-facts li{display:flex;gap:8px;padding:5px 0;border-top:1px solid #EFE8D8}
.pv-ok{color:#1D6B3A;font-weight:700}.pv-warn{color:#9A5B00;font-weight:700}
.pv-note{margin:12px 0 0;font-size:13px;color:#3F5A5E}
</style></head><body>__SPRITE__<div id="app"></div>
<button class="pv-btn" id="pvbtn" type="button" aria-expanded="false" aria-controls="pvpanel">SEO-controle</button>
<div class="pv-panel" id="pvpanel" hidden><h2>Zo ziet Google deze pagina</h2><div id="pvbody"></div><p class="pv-note">Alleen in dit voorbeeld zichtbaar. Google bepaalt zelf welke titel en omschrijving worden getoond.</p></div>
__TEMPLATES__
<script>
(function(){
var app=document.getElementById('app'),T={},btn=document.getElementById('pvbtn'),panel=document.getElementById('pvpanel'),box=document.getElementById('pvbody');
document.querySelectorAll('template[data-route]').forEach(function(t){T[t.getAttribute('data-route')]=t;});
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function fact(l,v,ok){return '<li><span class="'+(ok?'pv-ok':'pv-warn')+'">'+(ok?'✓':'!')+'</span><span><b>'+l+':</b> '+esc(v)+'</span></li>';}
function seo(t){
  var ti=t.getAttribute('data-title'),de=t.getAttribute('data-desc'),u=t.getAttribute('data-url'),w=+t.getAttribute('data-words');
  box.innerHTML='<div class="pv-snip"><div class="pv-url">'+esc(u.replace('https://','').replace(/\\/$/,'').replace(/\\//g,' › '))+'</div><div class="pv-title">'+esc(ti)+'</div><div class="pv-desc">'+esc(de)+'</div></div><ul class="pv-facts">'
   +fact('Titel',ti.length+' tekens',ti.length<=62)+fact('Omschrijving',de.length+' tekens',de.length>=70&&de.length<=160)+fact('H1',t.getAttribute('data-h1'),true)
   +fact('Structured data',t.getAttribute('data-schema')||'noindex-pagina',true)+fact('Tekst',w+' woorden',w>=120||w===0)+fact('Canonical',u,true)+'</ul>';
}
var MAP=__MAP__;
function go(){
  var h=(location.hash||'').replace(/^#/,'');
  var t=T[h]||T['home'];
  app.replaceChildren(t.content.cloneNode(true));
  app.querySelectorAll('a[href^="/"]').forEach(function(a){
    var k=MAP[a.getAttribute('href')];
    if(k){a.setAttribute('href','#'+k);}else{a.removeAttribute('href');a.setAttribute('aria-disabled','true');}
  });
  document.title=t.getAttribute('data-title'); window.scrollTo(0,0); seo(t);
}
document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest('a[href^="#"]'); if(!a) return;
  var id=a.getAttribute('href').slice(1);
  if(T[id]) return;
  e.preventDefault();
  var el=id?app.querySelector('[id="'+id+'"]'):null;
  if(el){el.scrollIntoView({behavior:'smooth',block:'start'});el.setAttribute('tabindex','-1');el.focus({preventScroll:true});} else {window.scrollTo(0,0);}
});
btn.addEventListener('click',function(){var o=panel.hasAttribute('hidden');if(o)panel.removeAttribute('hidden');else panel.setAttribute('hidden','');btn.setAttribute('aria-expanded',o?'true':'false');});
window.addEventListener('hashchange',go);go();
})();
</script></body></html>'''


def route_key(path):
    if path == '/':
        return 'home'
    if path == '/404.html':
        return '404'
    return path.strip('/').replace('/', '-')


def build_preview(rendered, css):
    def b64(p, mime):
        return f'data:{mime};base64,' + base64.b64encode((STATIC / p).read_bytes()).decode()
    css = css.replace('url(/fonts/inter-400.woff)', f'url({b64("fonts/inter-400.woff", "font/woff")})').replace('url(/fonts/inter-700.woff)', f'url({b64("fonts/inter-700.woff", "font/woff")})')
    mimes = {'.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml'}
    cache = {}

    def data_uri(m):
        src = m.group(1)
        if src not in cache:
            cache[src] = b64(src.lstrip('/'), mimes[Path(src).suffix])
        return f'src="{cache[src]}"'
    tpls = []
    for path, r in rendered.items():
        # in het alles-in-een voorbeeld staan de afbeeldingen als data-adres in de pagina (zonder srcset)
        inner = re.sub(r'\s(?:srcset|sizes)="[^"]*"', '', r['inner'])
        inner = re.sub(r'src="(/img/[^"]+)"', data_uri, inner)
        tpls.append(f'<template data-route="{route_key(path)}" data-title="{esc(r["title"])}" data-desc="{esc(r["desc"])}" data-url="{esc(r["url"])}" data-h1="{esc(r["h1"])}" '
                    f'data-schema="{esc(", ".join(r["schema"]))}" data-words="{r["words"]}">{inner}</template>')
    route_map = json.dumps({p: route_key(p) for p in rendered if p != '/404.html'})
    PREVIEW.mkdir(exist_ok=True)
    shell = PREVIEW_SHELL.replace('__MAP__', route_map).replace('__CSS__', css).replace('__SPRITE__', SPRITE).replace('__TEMPLATES__', '\n'.join(tpls))
    (PREVIEW / 'index.html').write_text(shell, encoding='utf-8')


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--strict', action='store_true'); ap.add_argument('--preview', action='store_true')
    args = ap.parse_args()
    TODOS.clear()
    pages = load_pages(); ctx = make_ctx(pages)
    css = min_css((STATIC / 'style.css').read_text(encoding='utf-8'))
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for d in ('img', 'fonts'):
        shutil.copytree(STATIC / d, OUT / d)
    shutil.copy(STATIC / 'img' / 'favicon.ico', OUT / 'favicon.ico')
    rendered = {path: render_page(p, ctx, css) for path, p in pages.items()}
    rendered['/404.html'] = render_404(ctx, css)
    for path, r in rendered.items():
        f = OUT / path.lstrip('/') if path.endswith('.html') else OUT / path.lstrip('/') / 'index.html'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(r['html'], encoding='utf-8')
    write_site_files(pages, ctx)
    err, warn = audit(rendered)
    e2, w2 = check_pages(pages)
    err += e2; warn += w2
    todos = sorted(set(TODOS), key=lambda x: (str(x[0]), x[1]))
    print(f'\nGebouwd: {len(rendered)} pagina\'s in {OUT.relative_to(ROOT)}/')
    print(f'SEO-controle: {len(err)} fout(en), {len(warn)} waarschuwing(en), {len(todos)} open punt(en)')
    for m in err: print('  FOUT      ', m)
    for m in warn: print('  waarschuwing', m)
    for pth, t in todos: print('  OPEN PUNT ', f'{pth}: {t}')
    if args.preview:
        build_preview(rendered, css); print('Voorbeeld:', (PREVIEW / 'index.html').relative_to(ROOT))
    if args.strict and (err or todos):
        print('\n--strict: bouw afgekeurd (los de fouten en open punten op).'); sys.exit(1)


if __name__ == '__main__':
    main()
