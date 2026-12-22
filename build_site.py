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

try:
    import zhconv  # 繁简转换（道德经原文为繁体）
except ImportError:
    zhconv = None

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tcm-books-data')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dist')
SITE = '中医百草林'
SITE_EN = 'Zhongyi Baicaolin'
SITE_URL = 'https://www.zybcl.com'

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

# ---------------- 国学经典书单 ----------------
# 结构：(部类, [(朝代, 书名, 作者), ...])；书目参照通行经史子集分类
GUOXUE = [
    ('经部', [
        ('周', '诗经', '佚名'), ('周', '尚书', '先秦诸子'), ('西周', '周易', '姬昌'),
        ('春秋', '仪礼', '佚名'), ('春秋', '左传', '左丘明'), ('春秋', '大学', '曾子'),
        ('战国', '中庸', '子思'), ('战国', '孝经', '孔子及弟子'),
        ('春秋战国', '论语', '孔子及弟子'), ('战国', '孟子', '孟轲'),
        ('战国', '尔雅', '佚名'), ('西汉', '礼记', '戴圣'), ('南宋', '大学章句', '朱熹'),
    ]),
    ('史部', [
        ('春秋', '国语', '左丘明'), ('战国', '山海经', '佚名'), ('战国', '穆天子传', '佚名'),
        ('西汉', '史记', '司马迁'), ('西汉', '战国策', '刘向'), ('北魏', '水经注', '郦道元'),
        ('北魏', '洛阳伽蓝记', '杨衒之'), ('唐', '史通', '刘知几'), ('唐', '贞观政要', '吴兢'),
        ('清', '文史通义', '章学诚'), ('清', '书目答问', '张之洞'),
    ]),
    ('子部', [
        ('春秋', '老子', '李耳'), ('春秋', '孙子兵法', '孙武'), ('战国', '墨子', '墨翟'),
        ('战国', '列子', '列御寇'), ('战国', '庄子', '庄周'), ('战国', '尹文子', '尹文'),
        ('战国', '鬼谷子', '王诩'), ('战国', '公孙龙子', '公孙龙'), ('战国', '吕氏春秋', '吕不韦'),
        ('战国', '荀子', '荀况'), ('战国', '韩非子', '韩非'), ('西汉', '新书', '贾谊'),
        ('西汉', '淮南子', '刘安'), ('西汉', '法言', '扬雄'), ('西汉', '九章算术', '张苍等'),
        ('东汉', '四十二章经', '迦叶摩腾等译'), ('东汉', '周易参同契', '魏伯阳'),
        ('东晋', '搜神记', '干宝'), ('东晋', '黄庭经', '魏华存'), ('东晋', '金刚经', '鸠摩罗什译'),
        ('北朝', '阴符经', '旧题黄帝'), ('南朝', '世说新语', '刘义庆'), ('北齐', '颜氏家训', '颜之推'),
        ('唐', '心经', '玄奘译'), ('唐', '六祖坛经', '惠能'), ('唐', '游仙窟', '张鷟'),
        ('战国', '黄帝内经', '佚名'), ('唐', '茶经', '陆羽'), ('唐', '乐府杂录', '段安节'),
        ('北宋', '太上感应篇', '李昌龄'), ('北宋', '洛阳牡丹记', '欧阳修'), ('北宋', '林泉高致', '郭熙'),
        ('北宋', '棋经十三篇', '张拟'), ('南宋', '近思录', '朱熹、吕祖谦'),
        ('元末明初', '水浒传', '施耐庵'), ('元末明初', '三国演义', '罗贯中'), ('元末明初', '西游记', '吴承恩'),
        ('清', '聊斋志异', '蒲松龄'), ('清', '红楼梦', '曹雪芹、高鹗'),
    ]),
    ('集部', [
        ('战国', '楚辞', '屈原'), ('南朝', '文心雕龙', '刘勰'), ('南朝', '诗品', '钟嵘'),
        ('唐', '二十四诗品', '司空图'), ('北宋', '六一诗话', '欧阳修'), ('南宋', '绝妙好词', '周密'),
        ('元', '西厢记', '王实甫'), ('元', '窦娥冤', '关汉卿'), ('明', '牡丹亭', '汤显祖'),
        ('清', '古文观止', '吴楚材、吴调侯'), ('清', '唐诗三百首', '蘅塘退士'),
        ('清', '六朝文絜', '许梿'), ('清', '人间词话', '王国维'),
    ]),
    ('其他', [
        ('南朝梁', '千字文', '周兴嗣'), ('北宋', '百家姓', '佚名'), ('南宋', '千家诗', '刘克庄'),
        ('南宋', '三字经', '王应麟'), ('明', '增广贤文', '佚名'), ('清', '声律启蒙', '车万育'),
    ]),
]
GUOXUE_COUNT = sum(len(v) for _, v in GUOXUE)
# 首页精选（书名 → 为「老子」时指向道德经专页）
GUOXUE_FEATURED = ['老子', '论语', '庄子', '诗经', '史记', '孙子兵法',
                   '楚辞', '黄帝内经', '六祖坛经', '世说新语', '唐诗三百首', '三字经']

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

# 无 <篇名> 标签古籍的兜底章节识别规则（行内标题）
HEADING_PATTERNS = [
    re.compile(r'^伤寒杂病论卷'),                                     # 桂林古本 卷标题
    re.compile(r'^辨.{1,24}病脉证并治.'),                            # 辨XX病脉证并治(上/中/下)
    re.compile(r'^.{1,24}脉证并治'),                                  # 温病/湿病等 脉证并治
    re.compile(r'^[卷篇第].{0,6}[一二三四五六七八九十百〇零A-Za-z0-9]+$'),  # 卷一/篇二/第三
    re.compile(r'^[一二三四五六七八九十百]+[、.．]'),                  # 一、二、
    re.compile(r'^（[一二三四五六七八九十百0-9]+）'),                  # （一）（二）
    re.compile(r'^【[^】]{2,24}】'),                                   # 【XX小传】
    re.compile(r'^.{2,16}(原序|序言|自序|叙|序)$'),                    # 序/原序
    re.compile(r'^(平脉法|六气主客|伤寒例|杂病例)第'),                 # 桂林古本专名
    re.compile(r'^.{2,12}病(证|脉证)文并方$'),                         # 辅行诀 辨XX病证文并方
]
HEADING_EXCLUDE = re.compile(r'[。，、；：？！,.;:]$')                  # 正文句子以标点结尾

def _is_heading(s):
    if not (2 <= len(s) <= 30):
        return False
    if HEADING_EXCLUDE.search(s):
        return False
    return any(p.search(s) for p in HEADING_PATTERNS)

def _split_inline_chapters(raw):
    """按行内标题切分无 <篇名> 标签的古籍，返回 chapters 或 None"""
    lines = raw.split('\n')
    idxs = [i for i, l in enumerate(lines) if _is_heading(l.strip())]
    if len(idxs) < 2:
        return None
    chapters = []
    if idxs[0] > 0:  # 标题前的序言作为「开篇」章
        pre = [l.strip() for l in lines[:idxs[0]] if l.strip()]
        pre = [l for l in pre if not l.startswith('-') and len(l) > 3]
        if pre:
            chapters.append({'t': '开篇', 'p': pre})
    for k, start in enumerate(idxs):
        end = idxs[k + 1] if k + 1 < len(idxs) else len(lines)
        title = lines[start].strip()
        body = [l.strip() for l in lines[start + 1:end] if l.strip() and not l.strip().startswith('-')]
        if body:
            chapters.append({'t': title, 'p': body})
    return chapters if chapters else None

def parse_book(path):
    """解析单本古籍：返回 (meta dict, chapters list, size)"""
    raw = open(path, encoding='gb18030', errors='replace').read()
    raw = clean_text(raw)
    head = raw[:3000]
    meta = {'author': '', 'dynasty': '', 'year': ''}
    for key in ('作者', '朝代', '年份'):
        m = re.search(rf'^{key}[：:](.*)$', head, re.M)
        if m and m.group(1).strip():
            meta[{'作者': 'author', '朝代': 'dynasty', '年份': 'year'}[key]] = m.group(1).strip()
    # 章节切分：优先 <篇名> 标签，其次行内标题，最后整篇兜底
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
        text = '\n'.join(body_lines)
        paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
        chapters.append({'t': title, 'p': paras})
    if not chapters:
        chapters = _split_inline_chapters(raw)
    if not chapters:  # 兜底：整篇作为单章，按空行分段
        paras = [p.strip() for p in re.split(r'\n\s*\n', raw) if p.strip() and not p.strip().startswith('-')]
        if paras:
            chapters = [{'t': '原文', 'p': paras}]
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

# ---------------- 国学经典全文数据（抓取自 qihuang.vip，公有领域古籍） ----------------
GX_BOOKS = []        # [{id, title, chapters:[{t,p,src}]}, ...]
GX_BY_TITLE = {}     # 纯书名 -> book

def load_guoxue_books():
    global GX_BOOKS, GX_BY_TITLE
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
    parts = sorted(glob.glob(os.path.join(base, 'guoxue', 'part-*.json')))
    if parts:
        for p in parts:
            with open(p, encoding='utf-8') as f:
                GX_BOOKS.extend(json.load(f))
    else:
        path = os.path.join(base, 'guoxue_books.json')
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                GX_BOOKS = json.load(f)
    if not GX_BOOKS:
        print('  [提示] 未找到国学全文数据，国学书目将仅有书单', flush=True)
        return
    for b in GX_BOOKS:
        pure = b['title'].split('（')[0].strip()
        hint = b.get('hint', '').split('（')[0].strip()
        b['pure'] = pure
        for k in (pure, hint, b['title']):
            if k and k not in GX_BY_TITLE:
                GX_BY_TITLE[k] = b
    print(f'国学全文：{len(GX_BOOKS)} 部，{sum(len(b["chapters"]) for b in GX_BOOKS)} 章', flush=True)

def gx_local_num(title, books):
    """国学书目的可阅读标记：
    - 'ddj'          → 道德经专页
    - 'gx-<id>'      → qihuang.vip 抓取的国学全文阅读页
    - <int>          → 本地中医古籍编号
    - None           → 暂无全文
    """
    if title == '老子':
        return 'ddj'
    # 优先匹配国学全文（精确 → 前缀）
    if title in GX_BY_TITLE:
        return 'gx-' + str(GX_BY_TITLE[title]['id'])
    if len(title) >= 3:
        for k, b in GX_BY_TITLE.items():
            if k.startswith(title):
                return 'gx-' + str(b['id'])
    # 其次本地中医古籍
    for b in books:
        if b['title'] == title:
            return b['num']
    if len(title) >= 3:
        for b in books:
            if b['title'].startswith(title):
                return b['num']
    return None

def gx_display(title):
    return '老子（道德经）' if title == '老子' else title

def gx_href(num, title):
    """根据 gx_local_num 的标记返回阅读页链接；无全文返回书单锚点"""
    if num == 'ddj':
        return '/guoxue/daodejing.html'
    if isinstance(num, str) and num.startswith('gx-'):
        return f'/guoxue/{num[3:]}.html'
    if isinstance(num, int):
        return f'/book/{num}.html'
    return f'/guoxue.html#gx-{title}'

def gx_is_readable(num):
    return num == 'ddj' or isinstance(num, int) or (isinstance(num, str) and num.startswith('gx-'))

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
/* 国学经典 */
.gx-intro{background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:1.2rem 1.5rem;color:var(--soft);font-size:.95rem;line-height:1.9;margin-bottom:2rem}
.gx-intro b{color:var(--accent)}
.gx-block{margin-top:2.2rem}
.gx-block h2{font-size:1.2rem;color:var(--green);letter-spacing:.1em;border-left:4px solid var(--accent);padding-left:.7rem;margin-bottom:1rem}
.gx-block h2 small{color:var(--soft);font-weight:400;font-size:.8rem;margin-left:.6rem}
.gx-list{display:flex;flex-wrap:wrap;gap:.6rem}
.gx-item{display:inline-flex;align-items:baseline;gap:.45rem;background:var(--card);border:1px solid var(--rule);border-radius:999px;padding:.4rem 1rem;font-size:.92rem;color:var(--ink)}
a.gx-item:hover{border-color:var(--accent);color:var(--accent);text-decoration:none}
.gx-item .dy{color:var(--soft);font-size:.78rem}
.gx-item .au{color:var(--soft);font-size:.76rem}
.gx-item.read{border-color:var(--accent)}
.gx-item.read::after{content:'可读';font-size:.7rem;background:var(--accent);color:#fff;border-radius:999px;padding:0 .45rem;margin-left:.25rem}
.gx-item.soon{opacity:.6}
.ddj-hero{text-align:center;padding:3rem 0 1.5rem;border-bottom:1px solid var(--rule)}
.ddj-hero h1{font-size:2.4rem;letter-spacing:.4em}
.ddj-hero .m{color:var(--soft);margin-top:.8rem;letter-spacing:.1em;font-size:.95rem}
.ddj-toc{columns:2;column-gap:2.4rem;margin-top:.8rem;font-size:.92rem}
.ddj-toc a{display:block;padding:.18rem 0;color:var(--soft)}
.ddj-toc a:hover{color:var(--accent)}
.ddj-chap h2{font-size:1.2rem;color:var(--green);margin:2.2rem 0 1rem;border-left:4px solid var(--accent);padding-left:.7rem}
.ddj-chap p{text-indent:2em;margin:.6rem 0;font-size:1.02rem}
/* 首页：古籍全文检索入口 */
.hero-cta{display:inline-flex;align-items:center;gap:.55rem;margin-top:1.7rem;padding:.8rem 2rem;background:var(--accent);color:#fff;border-radius:999px;font-size:1.05rem;font-weight:700;letter-spacing:.08em;box-shadow:0 6px 18px rgba(158,43,37,.25);transition:transform .15s,box-shadow .15s}
.hero-cta:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(158,43,37,.35);text-decoration:none;color:#fff}
.hero-cta .srch{font-size:1.2rem}
.guji-banner{display:flex;align-items:center;justify-content:space-between;gap:1.8rem;flex-wrap:wrap;background:linear-gradient(120deg,#2f4f4f,#233c3c);color:#fff;border-radius:12px;padding:1.8rem 2rem;margin-top:.4rem}
.guji-banner .gb-txt{flex:1;min-width:260px}
.guji-banner h2{font-size:1.6rem;letter-spacing:.1em;margin-bottom:.5rem}
.guji-banner .gb-desc{color:#cfe0dc;font-size:.95rem;line-height:1.8}
.guji-banner .gb-desc b{color:#f5d98b;font-size:1.05rem}
.guji-banner .gb-btn{flex-shrink:0;display:inline-flex;align-items:center;gap:.4rem;background:#f5d98b;color:#2f4f4f;font-weight:700;font-size:1.02rem;padding:.75rem 1.8rem;border-radius:999px;transition:transform .15s,background .15s}
.guji-banner .gb-btn:hover{transform:translateY(-2px);background:#ffe9a8;color:#2f4f4f;text-decoration:none}
.guji-banner .gb-feats{display:flex;gap:1.4rem;flex-wrap:wrap;margin-top:.8rem;font-size:.85rem;color:#a9c4bf}
.guji-banner .gb-feats span::before{content:'✓ ';color:#f5d98b}
@media(max-width:640px){.guji-banner{padding:1.4rem}.guji-banner h2{font-size:1.3rem}.hero-cta{font-size:.95rem;padding:.7rem 1.5rem}}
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
<a href="/">首页</a><a href="/books.html">全部书目</a><a href="/guoxue.html">国学经典</a><a href="/db/">中医数据库</a><a href="/about.html">关于</a>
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
    load_guoxue_books()
    # 不清空 dist：所有页面均覆盖写入，避免批量删除触发环境安全策略
    os.makedirs(os.path.join(OUT, 'book'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'category'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'guoxue'), exist_ok=True)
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
                'url': SITE_URL, 'description': f'中医古籍在线阅读图书馆，收录 {BOOK_COUNT} 部中医古籍约 1.75 亿字，另有国学经典栏目（含《道德经》全文），免费在线阅读。'},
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
<a class="hero-cta" href="/db/guji.html"><span class="srch">🔍</span> 进入古籍全文检索</a>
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
    # ---- 首页：国学经典板块 ----
    gx_lookup = {name: (dy, au) for _, items in GUOXUE for dy, name, au in items}
    feat_items = []
    for name in GUOXUE_FEATURED:
        dy, au = gx_lookup[name]
        num = gx_local_num(name, books)
        href = gx_href(num, name)
        cls = 'gx-item read' if gx_is_readable(num) else 'gx-item'
        feat_items.append(
            f'<a class="{cls}" href="{href}"><span class="dy">{esc(dy)}</span>'
            f'{esc(gx_display(name))}<span class="au">{esc(au)}</span></a>')
    gx_section = f"""
<section class="block container">
<div class="sec-head"><h2>国学经典</h2><a href="/guoxue.html">共 {GUOXUE_COUNT} 部 · 更多 »</a></div>
<p class="sub">经史子集，中华典籍之源。读《道德经》悟「道法自然」，诵《论语》知仁义礼乐，与中医古籍互为表里。</p>
<div class="gx-list">{''.join(feat_items)}</div>
</section>"""
    # 古籍全文检索统计（动态读取 manifest，失败时回退默认值）
    guji_count, guji_books, guji_dyn = 111150, 0, 0
    try:
        _proj = os.path.dirname(os.path.abspath(__file__))
        _mf = os.path.join(_proj, 'source-data', 'guji_manifest.json')
        if not os.path.exists(_mf):
            _mf = os.path.join(OUT, 'data', 'guji_manifest.json')
        with open(_mf, encoding='utf-8') as _f:
            _m = json.load(_f)
        guji_count = _m.get('count', guji_count)
        guji_books = len(_m.get('books', []))
        guji_dyn = len(_m.get('dynasties', []))
    except Exception as _e:
        print(f'  古籍统计读取失败，使用默认值：{_e}')
    guji_count_str = f'{guji_count/10000:.1f}万' if guji_count >= 10000 else str(guji_count)
    guji_banner = f"""
<section class="block container">
<div class="guji-banner">
<div class="gb-txt">
<h2>古籍全文检索</h2>
<div class="gb-desc">覆盖 <b>{guji_books or '700+'}</b> 部中医古籍、<b>{guji_count_str}</b> 条原文细目，按朝代分组，可按书名、朝代与正文关键词逐条检索。</div>
<div class="gb-feats"><span>{guji_dyn or 10} 个朝代分组</span><span>正文全文检索</span><span>原文出处可溯</span></div>
</div>
<a class="gb-btn" href="/db/guji.html">立即检索 →</a>
</div>
</section>"""
    db_entries = [('guji', '古籍全文检索'), ('fangji', '中医方剂库'), ('herbs', '中药数据库'),
                  ('acupoints', '经络穴位库'), ('zidian', '中医词典'), ('doctors', '历代名医')]
    db_cards = ''.join(f'<a class="gx-item read" href="/db/{s}.html">{n}</a>' for s, n in db_entries)
    db_section = f"""
<section class="block container">
<div class="sec-head"><h2>中医数据库</h2><a href="/db/">进入数据库 »</a></div>
<p class="sub">古籍全文、方剂、中药、穴位、词典、名医——结构化数据，可按名称与内容关键词检索。</p>
<div class="gx-list">{db_cards}</div>
</section>"""
    body = hero + guji_banner + ''.join(sections) + gx_section + db_section
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(page(SITE, f'{SITE}：收录 {BOOK_COUNT} 部中医古籍约 1.75 亿字，另设国学经典栏目（含《道德经》全文）与中医方剂、中药、穴位、词典数据库，本草、方剂、医经、针灸、医案分类在线阅读。', body, SITE_URL + '/', jsonld=site_ld))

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

    # ---- 国学经典页 ----
    gx_blocks = []
    for part, items in GUOXUE:
        rows = []
        for dy, name, au in items:
            num = gx_local_num(name, books)
            tip = esc(f'{gx_display(name)}（{dy}·{au}）')
            aid = f'gx-{name}'
            label = f'<span class="dy">{esc(dy)}</span>{esc(gx_display(name))}<span class="au">{esc(au)}</span>'
            if gx_is_readable(num):
                rows.append(f'<a class="gx-item read" id="{aid}" href="{gx_href(num, name)}" title="{tip}">{label}</a>')
            else:
                rows.append(f'<span class="gx-item soon" id="{aid}" title="整理中">{label}</span>')
        gx_blocks.append(
            f'<section class="gx-block"><h2>{part}<small>共 {len(items)} 部</small></h2>'
            f'<div class="gx-list">{"".join(rows)}</div></section>')
    gx_body = (
        '<div class="container" style="padding-top:1rem"><div class="cat-page">'
        '<h1>国学经典</h1>'
        '<div class="gx-intro">'
        '<p><b>经史子集，中华典籍。</b>国学与中医同源共流——《道德经》言「人法地，地法天，天法道，道法自然」，'
        '《黄帝内经》承其道而论养生；《周易》穷阴阳之变，医理亦由此出。</p>'
        f'<p>本栏目收录 {GUOXUE_COUNT} 部国学典籍，依经、史、子、集四部分类编排；'
        '标有「可读」者已开放全文在线阅读，其余陆续整理上线。</p>'
        '</div>' + ''.join(gx_blocks) + '</div></div>')
    with open(os.path.join(OUT, 'guoxue.html'), 'w', encoding='utf-8') as f:
        f.write(page('国学经典',
                     f'{SITE}国学经典栏目：收录 {GUOXUE_COUNT} 部经史子集典籍，《道德经》全文在线阅读。',
                     gx_body, SITE_URL + '/guoxue.html'))

    # ---- 《道德经》全文页 ----
    ddj_full = []
    ddj_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'daodejing.txt')
    if os.path.exists(ddj_path):
        for line in open(ddj_path, encoding='utf-8'):
            line = line.strip()
            if not line or '|' not in line:
                continue
            parts = line.split('|', 2)
            if len(parts) != 3:
                continue
            no = int(parts[0])
            ctitle = zhconv.convert(parts[1], 'zh-cn') if zhconv else parts[1]
            ctext = zhconv.convert(parts[2], 'zh-cn') if zhconv else parts[2]
            ddj_full.append((no, ctitle, ctext))
    ddj_toc = ''.join(f'<a href="#ch{n}">{t}</a>' for n, t, _ in ddj_full)
    ddj_chaps = ''.join(
        f'<section class="ddj-chap" id="ch{n}"><h2>{t}</h2><p>{esc(x)}</p></section>'
        for n, t, x in ddj_full)
    ddj_ld = {'@context': 'https://schema.org', '@type': 'Book', 'name': '道德经',
              'alternateName': '老子',
              'author': {'@type': 'Person', 'name': '老子（李耳）'},
              'inLanguage': 'zh-CN', 'numberOfPages': len(ddj_full),
              'description': '《道德经》春秋时期老子所著，道家经典，分《道经》《德经》共八十一章。'}
    ddj_body = (
        '<div class="book-page">'
        '<div class="ddj-hero"><h1>道德经</h1>'
        '<div class="m">春秋 · 李耳（老子） · 八十一章 · 约五千言</div></div>'
        '<p class="sub" style="margin-top:1.2rem">《道德经》以「道」为核心，主张道法自然、无为而治，'
        '是中国哲学与养生思想的源头之一。 &nbsp;<a href="/guoxue.html">← 返回国学经典</a></p>'
        f'<details class="toc" open><summary>章节目录（共 {len(ddj_full)} 章）</summary><div class="ddj-toc">{ddj_toc}</div></details>'
        + ddj_chaps +
        '<div class="book-nav"><a href="/guoxue.html">← 国学经典</a><a href="#ch1">回到第一章 ↑</a></div>'
        '</div>')
    with open(os.path.join(OUT, 'guoxue', 'daodejing.html'), 'w', encoding='utf-8') as f:
        f.write(page('道德经全文 · 八十一章',
                     '《道德经》全文八十一章在线阅读：春秋老子著，道家经典，道法自然、无为而治。',
                     ddj_body, SITE_URL + '/guoxue/daodejing.html', ogtype='article', jsonld=ddj_ld))
    print(f'国学经典：{GUOXUE_COUNT} 部书单，《道德经》{len(ddj_full)} 章')

    # ---- 82 部国学经典全文阅读页 ----
    gx_pages = 0
    for b in GX_BOOKS:
        chapters = b['chapters']
        if not chapters:
            continue
        pure = b['pure']
        # 老子指向道德经专页，避免重复；其余生成独立阅读页
        if pure == '老子':
            continue
        # 提取朝代/作者信息（若有）
        hint = b.get('hint', '')
        meta_line = hint.replace('（', ' · ').replace('）', '').strip(' ·')
        toc_items = []
        chap_html = []
        for ci, ch in enumerate(chapters):
            anchor = f'ch{ci}'
            toc_items.append(f'<li><a href="#{anchor}">{esc(ch["t"])}</a></li>')
            paras_html = para_html(ch['p'])
            chap_html.append(f'<div class="chap" id="{anchor}"><h2>{esc(ch["t"])}</h2>{paras_html}</div>')
        toc = f'<details class="toc" open><summary>章节目录（共 {len(chapters)} 章，点击展开/收起）</summary><ol>{"".join(toc_items)}</ol></details>'
        ld = {'@context': 'https://schema.org', '@type': 'Book', 'name': pure,
              'inLanguage': 'zh-CN', 'numberOfPages': len(chapters),
              'description': f'《{pure}》全文在线阅读，共 {len(chapters)} 章。'}
        gxbody = (
            '<div class="book-page">'
            f'<h1>{esc(pure)}</h1>'
            f'<div class="book-meta"><span class="cat-tag">国学经典</span><span>{esc(meta_line)} · {len(chapters)} 章</span></div>'
            '<p class="sub" style="margin:0 0 1.4rem"><a href="/guoxue.html">← 返回国学经典</a></p>'
            + toc + ''.join(chap_html) +
            '<div class="book-nav"><a href="/guoxue.html">← 国学经典</a><a href="#ch0">回到开头 ↑</a></div>'
            '</div>')
        with open(os.path.join(OUT, 'guoxue', f'{b["id"]}.html'), 'w', encoding='utf-8') as f:
            f.write(page(f'{pure}全文', f'《{pure}》全文在线阅读，共 {len(chapters)} 章，国学经典典籍。',
                         gxbody, f'{SITE_URL}/guoxue/{b["id"]}.html', ogtype='article', jsonld=ld))
        gx_pages += 1
        if gx_pages % 20 == 0:
            print(f'  已生成 {gx_pages} 部国学阅读页', flush=True)
    print(f'国学全文阅读页：{gx_pages} 部')

    # ---- 404 ----
    p404 = '<div class="books-page container"><h1>404</h1><p class="sub">页面不存在，<a href="/">返回首页</a></p></div>'
    with open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8') as f:
        f.write(page('页面不存在', '页面不存在', p404, SITE_URL + '/404.html'))

    # ---- sitemap / robots ----
    urls = [SITE_URL + '/', SITE_URL + '/books.html', SITE_URL + '/guoxue.html',
            SITE_URL + '/guoxue/daodejing.html', SITE_URL + '/db/', SITE_URL + '/about.html']
    urls += [f'{SITE_URL}/db/{s}.html' for s in (
        'fangji', 'herbs', 'acupoints', 'zidian', 'doctors', 'fangji-classic',
        'chengyao', 'yaojiu', 'yaoshan', 'paojiu', 'guji')]
    urls += [f'{SITE_URL}/category/{s}.html' for s, _, _ in CATEGORIES if by_cat[s]]
    urls += [f'{SITE_URL}/book/{b["num"]}.html' for b in books]
    urls += [f'{SITE_URL}/guoxue/{b["id"]}.html' for b in GX_BOOKS if b['chapters'] and b['pure'] != '老子']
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
