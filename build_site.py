# -*- coding: utf-8 -*-
"""中医百草林 · 静态站点生成器
数据源：github.com/xiaopangxia/TCM-Ancient-Books（GB18030 编码古籍 txt）
结构参考 qihuang.vip：首页分类导航 → 分类书单页 → 书籍阅读页
"""
import glob
import html
import json
import os
import re
import shutil
import time

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tcm-books-data')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dist')
SITE = '中医百草林'
SITE_EN = 'Zhongyi Baicaolin'
SITE_URL = 'https://zhongyi-baicaolin.pages.dev'

# ---------------- 分类规则 ----------------
CATEGORIES = [
    ('jingdian',  '经典医经', ['伤寒', '金匮', '素问', '灵枢', '内经', '难经', '温病', '温热', '温疫', '瘟疫', '类经', '热病']),
    ('bencao',    '本草药性', ['本草', '药性', '药鉴', '药征', '炮炙', '炮制', '雷公', '食疗', '食鉴', '食治', '饮膳', '珍珠囊', '要药', '汤液', '得配', '食物', '服食']),
    ('zhenjiu',   '针灸经络', ['针灸', '针经', '针方', '经络', '腧穴', '俞穴', '灸', '推拿', '按摩', '小儿推拿']),
    ('zhenfa',    '诊法脉学', ['脉经', '脉学', '脉诀', '脉症', '脉理', '濒湖脉', '诊断', '四诊', '望诊', '舌鉴', '舌诊', '诊家']),
    ('yian',      '医案医话', ['医案', '医话', '医论', '医说', '医评', '医议', '问答', '琐语', '医医', '医话', '心得', '笔花', '医旨', '医径']),
    ('linchuang', '临床各科', ['女科', '妇人', '妇科', '产科', '幼幼', '儿科', '痘疹', '麻疹', '推拿', '外科', '疮疡', '疡科', '正骨', '伤科', '跌打', '眼科', '喉科', '咽喉', '口齿', '耳目', '急救', '济急', '霍乱', '痢', '疟', '瘟疫汇', '瘴']),
    ('fangji',    '方剂汇要', ['医方', '验方', '良方', '奇方', '效方', '丹方', '秘方', '歌括', '歌诀', '汤头', '祖剂', '成方', '局方', '便方', '方解', '方考', '方论', '方宜', '方  鉴']),
    ('zonghe',    '综合医著', []),
]
FAMOUS_ZONGHE = ['千金', '外台秘要', '圣济', '普济方', '太平圣惠', '医心方', '证治准绳', '医统大全',
                 '医学纲目', '医宗金鉴', '景岳全书', '冯氏锦囊', '医述', '张氏医通', '医学入门',
                 '医学正传', '明医杂着', '万病回春', '寿世保元', '济阳纲目', '古今医鉴', '医学汇函',
                 '医垒元戎', '此事难知', '卫生宝鉴', '格致余论', '丹溪心法', '脾胃论', '儒门事亲',
                 '三因极一病证方论', '仁斋直指', '世医得效方', '卫生易简方', '医方集解', '成方切用']

def classify(title):
    if any(k in title for k in FAMOUS_ZONGHE):
        return 'zonghe'
    for slug, _, keys in CATEGORIES:
        if any(k in title for k in keys):
            return slug
    return 'zonghe'

CAT_NAMES = {s: n for s, n, _ in CATEGORIES}
CAT_ORDER = [s for s, _, _ in CATEGORIES]

# ---------------- 文本清洗 ----------------
IMG_REF = re.compile(r'\\p\S*')
CTRL = re.compile(r'\\[rn]')
ATTR = re.compile(r'^属性[：:]\s*', re.M)
NEIRONG = re.compile(r'^内容[：:]\s*', re.M)

def clean_text(s):
    s = IMG_REF.sub('', s)
    s = CTRL.sub('', s)
    s = ATTR.sub('', s)
    s = NEIRONG.sub('', s)
    return s

def parse_book(path):
    """解析单本古籍：返回 (meta dict, chapters list)"""
    raw = open(path, encoding='gb18030', errors='replace').read()
    raw = clean_text(raw)
    head = raw[:3000]
    meta = {'author': '', 'dynasty': '', 'year': ''}
    for key in ('作者', '朝代', '年份'):
        m = re.search(rf'^{key}[：:](.*)$', head, re.M)
        if m and m.group(1).strip():
            meta[{'作者': 'author', '朝代': 'dynasty', '年份': 'year'}[key]] = m.group(1).strip()
    # 章节切分
    parts = raw.split('<篇名>')
    chapters = []
    for i, seg in enumerate(parts[1:]):
        lines = [l.strip() for l in seg.split('\n')]
        if not lines:
            continue
        title = lines[0].strip()
        if not title:
            continue
        body_lines = [l for l in lines[1:] if l and not l.startswith('<目录')]
        # 正文按空行分组为段落，段内硬换行合并
        text = '\n'.join(body_lines)
        paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
        chapters.append({'t': title, 'p': paras})
    return meta, chapters, len(raw)

def esc(s):
    return html.escape(s, quote=False)

def fmt_meta(b):
    bits = []
    if b['dynasty']:
        bits.append(b['dynasty'])
    if b['author']:
        bits.append(f"{b['author']} 撰" if len(b['author']) <= 6 else b['author'])
    return '·'.join(bits) if bits else '佚名'

def para_html(paras):
    return '\n'.join(f'<p>{esc(p)}</p>' for p in paras)

# ---------------- 页面模板 ----------------
CSS = """
:root{--bg:#f7f2e7;--card:#fffdf6;--ink:#2b2620;--soft:#6b5f52;--accent:#9e2b25;--rule:#e3d9c4;--green:#2f4f4f}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font-family:"Source Han Serif SC","Noto Serif SC","Songti SC",SimSun,serif;line-height:1.85}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.container{max-width:1080px;margin:0 auto;padding:0 1.4rem}
header.site{background:var(--card);border-bottom:1px solid var(--rule);position:sticky;top:0;z-index:10}
.nav{display:flex;align-items:center;justify-content:space-between;height:60px}
.brand{font-size:1.3rem;font-weight:700;color:var(--ink);letter-spacing:.15em}
.brand em{font-style:normal;color:var(--accent)}
.nav-links{display:flex;gap:1.6rem;font-size:.95rem}
.nav-links a{color:var(--soft)}
.hero{padding:4.2rem 0 3.2rem;text-align:center;background:linear-gradient(180deg,var(--card),var(--bg))}
.hero h1{font-size:2.8rem;letter-spacing:.3em;font-weight:900}
.hero h1 span{color:var(--accent)}
.hero p{color:var(--soft);margin-top:1rem;letter-spacing:.1em}
.stats{display:flex;justify-content:center;gap:3rem;margin-top:2rem;flex-wrap:wrap}
.stats b{display:block;font-size:1.9rem;color:var(--accent);font-weight:900}
.stats span{font-size:.85rem;color:var(--soft)}
section.block{padding:2.6rem 0 1rem}
.sec-head{display:flex;align-items:baseline;justify-content:space-between;border-bottom:2px solid var(--accent);padding-bottom:.6rem;margin-bottom:1.4rem}
.sec-head h2{font-size:1.4rem;letter-spacing:.12em}
.sec-head a{font-size:.9rem;color:var(--soft)}
.book-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:.7rem}
.book-item{display:block;background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:.65rem .8rem;color:var(--ink);font-size:.92rem;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;transition:border-color .15s,transform .15s}
.book-item:hover{border-color:var(--accent);transform:translateY(-2px);text-decoration:none;color:var(--accent)}
.book-item small{display:block;color:var(--soft);font-size:.75rem}
.cat-page h1,.books-page h1{font-size:1.8rem;letter-spacing:.15em;margin:2.6rem 0 .6rem}
.sub{color:var(--soft);font-size:.92rem;margin-bottom:1.6rem}
.filter-bar{display:flex;gap:.8rem;flex-wrap:wrap;margin-bottom:1.6rem;align-items:center}
.filter-bar input{flex:1;min-width:220px;padding:.6rem 1rem;border:1px solid var(--rule);border-radius:6px;font:inherit;background:var(--card);color:var(--ink)}
.filter-bar input:focus{outline:none;border-color:var(--accent)}
.chip{padding:.3rem .9rem;border:1px solid var(--rule);border-radius:999px;font-size:.85rem;color:var(--soft);background:var(--card);cursor:pointer;user-select:none}
.chip.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.count{color:var(--soft);font-size:.85rem}
.book-page{max-width:52rem;margin:0 auto;padding:2.6rem 1.4rem 4rem}
.book-page h1{font-size:2rem;letter-spacing:.1em;line-height:1.4}
.book-meta{color:var(--soft);margin:.8rem 0 1.6rem;font-size:.95rem;display:flex;gap:.8rem;flex-wrap:wrap;align-items:center}
.cat-tag{background:var(--accent);color:#fff;border-radius:999px;padding:.15rem .8rem;font-size:.8rem}
.toc{background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:1rem 1.3rem;margin-bottom:2rem;font-size:.92rem}
.toc summary{cursor:pointer;font-weight:700;color:var(--green)}
.toc ol{padding-left:1.6rem;columns:2;-webkit-columns:2;column-gap:2.4rem;margin-top:.8rem}
.toc a{color:var(--soft)}
.chap{margin-top:2.4rem}
.chap h2{font-size:1.35rem;color:var(--green);border-left:4px solid var(--accent);padding-left:.7rem;margin-bottom:1.2rem}
.chap p{margin:.9rem 0;text-indent:2em}
.book-nav{display:flex;justify-content:space-between;margin-top:3rem;padding-top:1.4rem;border-top:1px dashed var(--rule);font-size:.92rem}
footer.site{border-top:1px solid var(--rule);margin-top:3rem;padding:2rem 0 3rem;color:var(--soft);font-size:.85rem;text-align:center}
footer.site a{color:var(--soft)}
@media(max-width:640px){.hero h1{font-size:2rem}.toc ol{columns:1}}
"""

HEADER = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" type="image/svg+xml" href="{favicon}">
<link rel="canonical" href="{canonical}">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="{ogtype}">
<script type="application/ld+json">{jsonld}</script>
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="site"><div class="container nav">
<a class="brand" href="/">中医<em>百草林</em></a>
<nav class="nav-links">
<a href="/">首页</a><a href="/books.html">全部书目</a><a href="/about.html">关于</a>
</nav>
</div></header>
"""

FOOTER = """<footer class="site"><div class="container">
<p>{site} · 中医古籍在线阅读 · 收录 {n} 部古籍约 1.75 亿字</p>
<p>古籍文本数据来源：<a href="https://github.com/xiaopangxia/TCM-Ancient-Books" target="_blank" rel="noopener">xiaopangxia/TCM-Ancient-Books</a>（公有领域古籍整理文本）</p>
<p>本站内容仅供学习研究，不能替代专业医疗建议。</p>
</div></footer>
</body>
</html>"""

FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
           '<rect width="64" height="64" rx="12" fill="#9e2b25"/>'
           '<text x="32" y="44" font-size="34" text-anchor="middle" fill="#f7f2e7" '
           'font-family="serif" font-weight="bold">草</text></svg>')

def page(title, desc, body, canonical, ogtype='website', jsonld=None):
    if jsonld is None:
        jsonld = {'@context': 'https://schema.org', '@type': 'WebSite',
                  'name': SITE, 'url': SITE_URL}
    return (HEADER.format(title=esc(title), desc=esc(desc), canonical=canonical,
                          favicon='/favicon.svg', ogtype=ogtype,
                          jsonld=json.dumps(jsonld, ensure_ascii=False))
            + body + FOOTER.format(site=SITE, n=BOOK_COUNT))

# ---------------- 主流程 ----------------
def main():
    global BOOK_COUNT
    t0 = time.time()
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, 'book'))
    os.makedirs(os.path.join(OUT, 'category'))
    with open(os.path.join(OUT, 'favicon.svg'), 'w', encoding='utf-8') as f:
        f.write(FAVICON)
    with open(os.path.join(OUT, 'style.css'), 'w', encoding='utf-8') as f:
        f.write(CSS)

    files = sorted(glob.glob(os.path.join(SRC, '*.txt')))
    books = []
    for path in files:
        fname = os.path.basename(path)[:-4]
        m = re.match(r'^(\d+)[-.](.+)$', fname)
        num = int(m.group(1)) if m else 999
        title = m.group(2).strip() if m else fname
        meta, chapters, size = parse_book(path)
        if not meta['author'] or len(meta['author']) > 12:
            meta['author'] = meta['author'][:12]
        cat = classify(title)
        books.append({'num': num, 'file': fname, 'title': title,
                      'cat': cat, 'size': size,
                      'chap_count': len(chapters),
                      'author': meta['author'], 'dynasty': meta['dynasty'],
                      'year': meta['year'], 'chapters': chapters})
    BOOK_COUNT = len(books)
    print(f'解析完成 {BOOK_COUNT} 本，耗时 {time.time()-t0:.1f}s')

    by_cat = {s: [b for b in books if b['cat'] == s] for s in CAT_ORDER}

    # ---- 首页 ----
    site_ld = [{'@context': 'https://schema.org', '@type': 'WebSite', 'name': SITE,
                'url': SITE_URL, 'description': '中医古籍在线阅读图书馆，收录 701 部中医古籍约 1.75 亿字，免费在线阅读。'},
               {'@context': 'https://schema.org', '@type': 'Organization', 'name': SITE, 'url': SITE_URL}]
    hero = f"""
<div class="hero"><div class="container">
<h1>中医<span>百草林</span></h1>
<p>读中医古籍 · 识百草本源 · 探岐黄薪传</p>
<div class="stats">
<div><b>{BOOK_COUNT}</b><span>部古籍全文</span></div>
<div><b>1.75亿</b><span>字原文</span></div>
<div><b>8</b><span>大分类</span></div>
<div><b>免费</b><span>在线阅读</span></div>
</div>
</div></div>"""
    sections = []
    for slug, name, _ in CATEGORIES:
        bs = by_cat[slug]
        if not bs:
            continue
        items = ''.join(
            f'<a class="book-item" href="/book/{b["num"]}.html" title="{esc(b["title"])}（{esc(fmt_meta(b))}）">'
            f'{esc(b["title"])}<small>{esc(fmt_meta(b))}</small></a>'
            for b in bs[:24])
        sections.append(f"""
<section class="block container">
<div class="sec-head"><h2>{name}</h2><a href="/category/{slug}.html">共 {len(bs)} 部 · 更多 »</a></div>
<div class="book-grid">{items}</div>
</section>""")
    body = hero + ''.join(sections)
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(page(SITE, f'{SITE}：收录 {BOOK_COUNT} 部中医古籍约 1.75 亿字，本草、方剂、医经、针灸、医案分类全文在线阅读。', body, SITE_URL + '/', jsonld=site_ld))

    # ---- 全部书目页（含搜索） ----
    rows = '\n'.join(
        f'<a class="book-item" href="/book/{b["num"]}.html" data-cat="{b["cat"]}" '
        f'title="{esc(b["title"])}（{esc(fmt_meta(b))}）">{esc(b["title"])}'
        f'<small>{esc(fmt_meta(b))}</small></a>'
        for b in books)
    chips = ''.join(
        f'<span class="chip{" on" if s == "all" else ""}" data-cat="{s}">{("全部" if s=="all" else CAT_NAMES[s])}</span>'
        for s in ['all'] + CAT_ORDER)
    books_body = f"""
<div class="books-page container">
<h1>全部书目</h1>
<p class="sub">收录 {BOOK_COUNT} 部中医古籍，支持按书名、作者搜索，按分类筛选。</p>
<div class="filter-bar">{chips}<input id="q" type="search" placeholder="搜索书名或作者，如：本草纲目 / 李时珍"></div>
<p class="count" id="count"></p>
<div class="book-grid" id="grid">{rows}</div>
</div>
<script>
const grid=document.getElementById('grid'),q=document.getElementById('q'),
count=document.getElementById('count'),chips=document.querySelectorAll('.chip');
let cat='all';const items=[...grid.children];
function apply(){{let n=0;for(const a of items){{const t=a.textContent;
const ok=(cat==='all'||a.dataset.cat===cat)&&(!q.value||t.includes(q.value.trim()));
a.style.display=ok?'':'none';if(ok)n++;}}
count.textContent=`共 ${{n}} 部`;}}
chips.forEach(c=>c.onclick=()=>{{chips.forEach(x=>x.classList.remove('on'));c.classList.add('on');cat=c.dataset.cat;apply();}});
q.oninput=apply;apply();
</script>"""
    with open(os.path.join(OUT, 'books.html'), 'w', encoding='utf-8') as f:
        f.write(page('全部书目', f'{SITE}全部书目：{BOOK_COUNT} 部中医古籍，支持搜索与分类筛选。', books_body, SITE_URL + '/books.html'))

    # ---- 分类页 ----
    for slug, name, _ in CATEGORIES:
        bs = by_cat[slug]
        if not bs:
            continue
        items = ''.join(
            f'<a class="book-item" href="/book/{b["num"]}.html" title="{esc(b["title"])}">{esc(b["title"])}<small>{esc(fmt_meta(b))}</small></a>'
            for b in bs)
        cbody = f"""
<div class="cat-page container">
<h1>{name}</h1>
<p class="sub">共 {len(bs)} 部 · <a href="/books.html">返回全部书目</a></p>
<div class="book-grid">{items}</div>
</div>"""
        with open(os.path.join(OUT, 'category', f'{slug}.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'{name} · {SITE}', f'{SITE}「{name}」分类书目，共 {len(bs)} 部中医古籍。', cbody, f'{SITE_URL}/category/{slug}.html'))

    # ---- 书籍阅读页 ----
    for idx, b in enumerate(books):
        meta_bits = []
        if b['dynasty']:
            meta_bits.append(b['dynasty'])
        if b['author']:
            meta_bits.append(b['author'])
        meta_bits.append(f'{b["chap_count"]} 章 · 约 {b["size"]//1000} 千字')
        chap_html, toc_items = [], []
        for ci, ch in enumerate(b['chapters']):
            anchor = f'ch{ci}'
            toc_items.append(f'<li><a href="#{anchor}">{esc(ch["t"])}</a></li>')
            chap_html.append(f'<div class="chap" id="{anchor}"><h2>{esc(ch["t"])}</h2>{para_html(ch["p"])}</div>')
        toc = f'<details class="toc"><summary>目录（{b["chap_count"]} 章，点击展开）</summary><ol>{"".join(toc_items)}</ol></details>' if toc_items else ''
        prev_b = books[idx - 1] if idx > 0 else None
        next_b = books[idx + 1] if idx < len(books) - 1 else None
        nav = f"""
<nav class="book-nav">
<div>{f'<a href="/book/{prev_b["num"]}.html">← {esc(prev_b["title"])}</a>' if prev_b else ''}</div>
<a href="/books.html">返回书目</a>
<div>{f'<a href="/book/{next_b["num"]}.html">{esc(next_b["title"])} →</a>' if next_b else ''}</div>
</nav>"""
        ld = {'@context': 'https://schema.org', '@type': 'Article',
              'headline': b['title'], 'inLanguage': 'zh-CN',
              'author': {'@type': 'Person', 'name': b['author'] or '佚名'},
              'publisher': {'@type': 'Organization', 'name': SITE}}
        desc = f'{b["title"]}{("（" + fmt_meta(b) + "）") if fmt_meta(b) != "佚名" else ""}全文在线阅读，{b["chap_count"]} 章，出自中医古籍文库。'
        bbody = f"""
<article class="book-page">
<h1>{esc(b['title'])}</h1>
<div class="book-meta"><span class="cat-tag">{CAT_NAMES[b['cat']]}</span><span>{esc(' · '.join(meta_bits))}</span></div>
{toc}
{''.join(chap_html)}
{nav}
</article>"""
        with open(os.path.join(OUT, 'book', f'{b["num"]}.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'{b["title"]}（{fmt_meta(b)}）', desc, bbody, f'{SITE_URL}/book/{b["num"]}.html', ogtype='article', jsonld=ld))
        if (idx + 1) % 100 == 0:
            print(f'  已生成 {idx + 1}/{BOOK_COUNT} 本，{time.time()-t0:.0f}s')

    # ---- 关于页 ----
    about = f"""
<div class="books-page container">
<h1>关于中医百草林</h1>
<p class="sub">一座免费开放的中医古籍线上图书馆。</p>
<p>中医百草林收录 <b>{BOOK_COUNT} 部</b>中医古籍的整理文本，涵盖本草、方剂、医经、针灸、诊法、医案医话与临床各科，
原文约 <b>1.75 亿字</b>，全部免费在线阅读，无需注册。</p>
<p>古籍文本整理自开源项目
<a href="https://github.com/xiaopangxia/TCM-Ancient-Books" target="_blank" rel="noopener">TCM-Ancient-Books</a>，
这些作品均为公有领域的古代医籍，整理目的仅为传承与学习。</p>
<p style="margin-top:1.6rem"><b>收录范围</b>：从《神农本草经》《伤寒论》等秦汉经典，到《本草纲目》《景岳全书》《医宗金鉴》等明清巨著，直至近代医话医案。</p>
<p><b>阅读提示</b>：古籍记载的方药基于当时的历史条件，请勿直接照方使用；就医请咨询执业中医师。</p>
</div>"""
    with open(os.path.join(OUT, 'about.html'), 'w', encoding='utf-8') as f:
        f.write(page('关于', f'关于{SITE}：免费开放的中医古籍线上图书馆。', about, SITE_URL + '/about.html'))

    # ---- 404 ----
    p404 = '<div class="books-page container"><h1>404</h1><p class="sub">页面不存在，<a href="/">返回首页</a></p></div>'
    with open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8') as f:
        f.write(page('页面不存在', '页面不存在', p404, SITE_URL + '/404.html'))

    # ---- sitemap / robots ----
    urls = [SITE_URL + '/', SITE_URL + '/books.html', SITE_URL + '/about.html']
    urls += [f'{SITE_URL}/category/{s}.html' for s, _, _ in CATEGORIES if by_cat[s]]
    urls += [f'{SITE_URL}/book/{b["num"]}.html' for b in books]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f'<url><loc>{u}</loc></url>' for u in urls]
    sm.append('</urlset>')
    with open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(sm))
    with open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(f'User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n')

    # ---- 书目索引（供 AI / 外部工具） ----
    idx = [{'num': b['num'], 'title': b['title'], 'cat': CAT_NAMES[b['cat']],
            'author': b['author'], 'dynasty': b['dynasty'], 'chapters': b['chap_count'],
            'url': f'{SITE_URL}/book/{b["num"]}.html'} for b in books]
    with open(os.path.join(OUT, 'books.json'), 'w', encoding='utf-8') as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)

    total = time.time() - t0
    print(f'全部完成：{len(urls)} 个 URL，耗时 {total:.0f}s')
    for slug in CAT_ORDER:
        print(f'  {CAT_NAMES[slug]}: {len(by_cat[slug])} 本')

if __name__ == '__main__':
    main()
