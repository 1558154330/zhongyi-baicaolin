# -*- coding: utf-8 -*-
"""中医百草林 · 结构化数据库查询栏目生成器
数据源：source-data/*.json（由 E:\\zy\\normalize_data.py 规范化）
输出：dist/db/*.html + dist/data/*.json，纳入导航与 sitemap
"""
import glob, json, os, shutil, re

import build_site as core

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'source-data')
OUT = os.path.join(ROOT, 'dist')
DB_OUT = os.path.join(OUT, 'db')
DATA_OUT = os.path.join(OUT, 'data')

# 栏目定义：slug -> (标题, 描述, 数据文件名前缀, 搜索字段keys, 卡片主字段, 副字段, 详情字段列表(label,key))
DBS = [
    ('fangji', '中医方剂库', '历代方剂配方、出处、功效、用法，收录 4 万余首。',
     'fangji', ['n', 'f', 's', 'e'], 'n', 's',
     [('配方', 'f'), ('出处', 's'), ('炮制', 'p'), ('功效', 'e'), ('用法', 'u'), ('注意', 'a')]),
    ('herbs', '中药数据库', '中药药用、药性、功效、应用、用法用量，收录 560 味。',
     'herbs', ['n', 'pinyin', 'latin', 'eff', 'prop', 'cat'], 'n', 'cat',
     [('药用', 'med'), ('药性', 'prop'), ('功效', 'eff'), ('应用', 'app'), ('用法用量', 'use'), ('鉴别用药', 'id'), ('拉丁名', 'latin')]),
    ('acupoints', '经络穴位库', '经穴、经络穴位、头针、腹针、董氏奇穴，收录 685 个。',
     'acupoints', ['n', 'mer', 'loc', 'ind', 'cat'], 'n', 'mer',
     [('所属经脉', 'mer'), ('类别', 'cat'), ('腧穴释义', 'mean'), ('腧穴功用', 'eff'), ('腧穴定位', 'loc'), ('主治病证', 'ind'), ('腧穴操作', 'op')]),
    ('zidian', '中医词典', '中医名词术语、医家、医著、病证释义，收录 21955 条。',
     'zidian', ['n', 'd'], 'n', '',
     [('释义', 'd')]),
    ('doctors', '历代名医', '近现代名医的朝代、流派、地域、擅长与代表著作。',
     'doctors', ['姓名', '朝代', '流派', '地域', '擅长', '代表著作'], '姓名', '流派',
     [('朝代', '朝代'), ('流派', '流派'), ('地域', '地域'), ('擅长', '擅长'), ('代表著作', '代表著作')]),
    ('fangji-classic', '经典方剂', '按功效分类的经典方剂（祛湿剂、解表剂等），含组成与主治。',
     'fangji_classic', ['n', 'py', 'cat', 'comp', 'ind'], 'n', 'cat',
     [('拼音', 'py'), ('分类', 'cat'), ('组成', 'comp'), ('用法', 'use'), ('功用', 'eff'), ('主治', 'ind')]),
    ('chengyao', '中成药', '常用中成药的功用、成分、规格、用法与禁忌。',
     'chengyao', ['n', 'e', 'c'], 'n', '',
     [('功用', 'e'), ('成分', 'c'), ('规格', 'spec'), ('用法', 'u'), ('禁忌', 'taboo')]),
    ('yaojiu', '药酒方', '传统药酒的功用、组成、用法与制备。',
     'yaojiu', ['n', 'e', 'c'], 'n', '',
     [('功用', 'e'), ('组成', 'c'), ('用法', 'u'), ('制备', 'prep'), ('提示', 'tip')]),
    ('yaoshan', '药膳食疗', '传统药膳的功用、组成、用法与制备。',
     'yaoshan', ['n', 'e', 'c'], 'n', '',
     [('功用', 'e'), ('组成', 'c'), ('用法', 'u'), ('制备', 'prep'), ('提示', 'tip')]),
    ('paojiu', '炮炙酒方', '中药炮炙与药酒古方的功用、组成与制备。',
     'paojiu', ['n', 'e', 'c'], 'n', '',
     [('功用', 'e'), ('组成', 'c'), ('用法', 'u'), ('制备', 'prep'), ('提示', 'tip')]),
]

GUJI_CSS = """
.g-full{display:none;white-space:pre-wrap;line-height:1.9;font-size:.95rem;color:var(--ink);margin-top:.7rem;padding:.8rem 1rem;background:#fbf7f2;border-left:3px solid var(--accent);border-radius:0 6px 6px 0;max-height:32rem;overflow-y:auto}
.g-item.open .g-full{display:block}
.g-tabs{display:flex;flex-wrap:wrap;gap:.45rem;margin:1.1rem 0 .3rem}
.g-tab{padding:.4rem .9rem;border:1px solid var(--rule);border-radius:999px;background:var(--card);color:var(--soft);font:inherit;font-size:.85rem;cursor:pointer;transition:all .15s}
.g-tab:hover{border-color:var(--accent);color:var(--accent)}
.g-tab.active{background:var(--accent);border-color:var(--accent);color:#fff}
.g-group{margin:1.7rem 0 2.2rem}
.g-group-head{display:flex;align-items:baseline;gap:.7rem;border-bottom:2px solid var(--green);padding-bottom:.45rem;margin-bottom:.9rem}
.g-group-head h2{font-size:1.2rem;color:var(--green);margin:0}
.g-group-num{font-size:.85rem;color:var(--soft)}
.g-group-list{display:flex;flex-direction:column;gap:.7rem}
.g-group-more{display:block;margin:.9rem auto 0;padding:.5rem 1.5rem;background:var(--card);border:1px solid var(--accent);border-radius:6px;color:var(--accent);font:inherit;font-size:.85rem;cursor:pointer}
.g-group-more:hover{background:var(--accent);color:#fff}
.g-filter{display:flex;align-items:center;gap:.4rem;font-size:.85rem;color:var(--soft)}
.g-filter input{accent-color:var(--accent)}
.g-book{color:var(--green);font-weight:600}
.g-progress{color:var(--accent);font-size:.85rem}
.g-context em{color:var(--accent);font-style:normal;font-weight:700}
"""

DB_CSS = """
.db-hero{text-align:center;padding:2.6rem 0 1.5rem}
.db-hero h1{font-size:2rem;letter-spacing:.15em;color:var(--ink)}
.db-hero p{color:var(--soft);margin-top:.8rem;font-size:.95rem}
.db-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:1rem;margin:1.5rem 0 3rem}
.db-card{display:block;background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:1.2rem 1.3rem;color:var(--ink);transition:border-color .15s,transform .15s}
.db-card:hover{border-color:var(--accent);transform:translateY(-3px);text-decoration:none}
.db-card h3{font-size:1.1rem;color:var(--green);margin-bottom:.4rem}
.db-card p{font-size:.82rem;color:var(--soft);line-height:1.6}
.db-card .dbnum{display:inline-block;margin-top:.7rem;font-size:.78rem;color:var(--accent);background:#f7ece9;border-radius:999px;padding:.15rem .7rem}
/* 查询页 */
.q-wrap{max-width:60rem;margin:0 auto;padding:2.2rem 1.4rem 4rem}
.q-wrap h1{font-size:1.9rem;letter-spacing:.1em;color:var(--ink)}
.q-bar{display:flex;gap:.7rem;flex-wrap:wrap;margin:1.4rem 0 1rem;position:sticky;top:60px;background:var(--bg);padding:.8rem 0;z-index:5}
.q-bar input{flex:1;min-width:240px;padding:.7rem 1.1rem;border:1px solid var(--rule);border-radius:6px;font:inherit;background:var(--card);color:var(--ink);font-size:1rem}
.q-bar input:focus{outline:none;border-color:var(--accent)}
.q-bar select{padding:.7rem;border:1px solid var(--rule);border-radius:6px;background:var(--card);color:var(--ink);font:inherit;max-width:160px}
.q-count{color:var(--soft);font-size:.88rem;margin:.4rem 0 1rem}
.q-list{display:flex;flex-direction:column;gap:.7rem}
.q-item{background:var(--card);border:1px solid var(--rule);border-radius:8px;padding:.9rem 1.1rem}
.q-item h3{font-size:1.05rem;color:var(--green);cursor:pointer;margin:0}
.q-item h3::before{content:'▸ ';color:var(--accent)}
.q-item.open h3::before{content:'▾ '}
.q-item .q-sub{color:var(--soft);font-size:.82rem;margin-top:.2rem}
.q-detail{display:none;margin-top:.8rem;padding-top:.8rem;border-top:1px dashed var(--rule);font-size:.92rem;line-height:1.8}
.q-item.open .q-detail{display:block}
.q-detail .row{margin:.3rem 0}
.q-detail .row b{color:var(--accent);font-weight:600;margin-right:.5rem}
.q-more{text-align:center;margin:1.6rem 0}
.q-more button{padding:.6rem 1.6rem;background:var(--accent);color:#fff;border:none;border-radius:6px;font:inherit;cursor:pointer}
.q-more button:hover{opacity:.85}
.q-loading{text-align:center;color:var(--soft);padding:2rem}
.q-empty{text-align:center;color:var(--soft);padding:3rem;font-size:1rem}
@media(max-width:640px){.q-bar{position:static}}
"""

def esc(s):
    return core.esc(str(s)) if s is not None else ''

def build_query_page(slug, title, desc, prefix, search_keys, main_key, sub_key, detail_fields, count):
    """生成单个查询页"""
    cfg = {
        'searchKeys': search_keys, 'mainKey': main_key, 'subKey': sub_key,
        'detailFields': detail_fields, 'count': count, 'prefix': prefix,
    }
    body = f"""
<div class="q-wrap">
<h1>{esc(title)}</h1>
<p class="sub">{esc(desc)} 共 <b>{count}</b> 条。支持按名称、内容关键词检索。</p>
<div class="q-bar">
<input id="q" type="search" placeholder="输入关键词搜索，如：桂枝 / 活血 / 肺经" autocomplete="off">
<select id="sort"><option value="0">默认排序</option><option value="1">名称升序</option></select>
</div>
<p class="q-count" id="cnt">正在载入数据…</p>
<div class="q-list" id="list"></div>
<div class="q-more" id="more" style="display:none"><button id="moreBtn">加载更多</button></div>
</div>
<script>
const CFG = {json.dumps(cfg, ensure_ascii=False)};
const PAGE = 40;
let ALL = [], shown = 0, filtered = [];
const $q=document.getElementById('q'), $list=document.getElementById('list'),
      $cnt=document.getElementById('cnt'), $more=document.getElementById('more'),
      $moreBtn=document.getElementById('moreBtn'), $sort=document.getElementById('sort');
async function loadData(){{
  // 读取 manifest 列出的全部分片
  const mf = await fetch('/data/{slug}_manifest.json').then(r=>r.json());
  const chunks = await Promise.all(mf.map(f=>fetch('/data/'+f).then(r=>r.json())));
  ALL = [].concat(...chunks);
  $q.placeholder = '搜索 ' + ALL.length + ' 条记录…';
  apply();
}}
function textOf(o,keys){{return keys.map(k=>o[k]||'').join(' ').toLowerCase();}}
function render(){{}}
function makeItem(o){{
  const div=document.createElement('div'); div.className='q-item';
  const main=esc(o[CFG.mainKey]||'未命名');
  const sub=CFG.subKey&&o[CFG.subKey]?esc(o[CFG.subKey]):'';
  let h='<h3>'+main+'</h3>';
  if(sub) h+='<div class="q-sub">'+sub+'</div>';
  let d='';
  for(const [label,key] of CFG.detailFields){{
    if(o[key]) d+='<div class="row"><b>'+esc(label)+'：</b>'+esc(o[key])+'</div>';
  }}
  if(d) h+='<div class="q-detail">'+d+'</div>';
  div.innerHTML=h;
  div.querySelector('h3').onclick=()=>div.classList.toggle('open');
  return div;
}}
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));}}
function draw(reset){{
  if(reset){{$list.innerHTML='';shown=0;}}
  const end=Math.min(shown+PAGE, filtered.length);
  const frag=document.createDocumentFragment();
  for(let i=shown;i<end;i++) frag.appendChild(makeItem(filtered[i]));
  $list.appendChild(frag);
  shown=end;
  $cnt.textContent='找到 '+filtered.length+' 条'+(filtered.length>ALL.length?'':' / 共 '+ALL.length+' 条');
  $more.style.display=shown<filtered.length?'block':'none';
  if(filtered.length===0 && reset) $list.innerHTML='<div class="q-empty">没有匹配的记录，换个关键词试试</div>';
}}
function apply(){{
  const kw=$q.value.trim().toLowerCase();
  filtered = kw ? ALL.filter(o=>textOf(o,CFG.searchKeys).includes(kw)) : ALL.slice();
  if($sort.value==='1') filtered.sort((a,b)=>String(a[CFG.mainKey]||'').localeCompare(String(b[CFG.mainKey]||''),'zh'));
  draw(true);
}}
$q.oninput=apply;
$sort.onchange=apply;
$moreBtn.onclick=()=>draw(false);
loadData();
</script>"""
    ld = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': title,
          'url': core.SITE_URL + f'/db/{slug}.html', 'description': desc}
    return core.page(title, desc, body, core.SITE_URL + f'/db/{slug}.html', jsonld=ld)

def build_guji_page(mf):
    """古籍细条目全文检索页：朝代按钮切换 + 按朝代分组显示 + 全文分片按需加载"""
    n = mf['count']
    books = mf['books']
    dynasties = mf.get('dynasties', [])
    book_opts = ''.join(f'<option value="{esc(b)}">{esc(b)}</option>' for b in books)
    dyn_btns = '<button class="g-tab active" data-dyn="">全部朝代</button>' + ''.join(
        f'<button class="g-tab" data-dyn="{esc(d)}">{esc(d)}</button>' for d in dynasties)
    body = f"""
<div class="q-wrap">
<h1>古籍全文检索</h1>
<p class="sub">从上古医籍中拆出的 <b>{n:,}</b> 条细条目（含书名 · 朝代 · 卷篇 · 正文），可按朝代切换、书名、篇名、摘要即时检索；勾选「全文检索」后可搜正文任意字句，点开条目即读原文。</p>
<div class="g-tabs" id="dynTabs">{dyn_btns}</div>
<div class="q-bar">
<input id="q" type="search" placeholder="输入关键词，如：桂枝汤 / 阴阳 / 黄帝 / 脉证" autocomplete="off">
<select id="book"><option value="">全部书名（{len(books)}部）</option>{book_opts}</select>
<label class="g-filter"><input type="checkbox" id="fullsearch"> 全文检索</label>
</div>
<p class="q-count" id="cnt">正在载入索引…</p>
<div class="q-list" id="list"></div>
</div>
<script>
const MF = {json.dumps({'count': n, 'shards': mf['shards'], 'indexParts': mf.get('indexParts', ['guji_index.json']), 'dynasties': dynasties}, ensure_ascii=False)};
const GRP_PAGE = 15;
let INDEX = [], filtered = [], fullMode = false, activeDyn = '';
let groupShown = {{}}, groupCache = {{}};
const cache = {{}};
const $q=document.getElementById('q'), $book=document.getElementById('book'),
      $full=document.getElementById('fullsearch'), $list=document.getElementById('list'),
      $cnt=document.getElementById('cnt'), $tabs=document.getElementById('dynTabs');
function esc(s){{return String(s==null?'':s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));}}
async function loadIndex(){{
  const parts = await Promise.all(MF.indexParts.map(f=>fetch('/data/'+f).then(r=>r.json())));
  INDEX = [].concat(...parts);
  $q.placeholder = '搜索 ' + INDEX.length.toLocaleString() + ' 条古籍条目…';
  apply();
}}
function findShard(id){{
  let lo=0, hi=MF.shards.length-1;
  while(lo<=hi){{const m=(lo+hi)>>1, s=MF.shards[m];
    if(id<s[0]) hi=m-1; else if(id>s[1]) lo=m+1; else return s[2];}}
  return null;
}}
async function getFull(id){{
  const name=findShard(id); if(!name) return '';
  if(!cache[name]) cache[name]=await fetch('/data/'+name).then(r=>r.json());
  return cache[name][String(id)]||'';
}}
function makeItem(row){{
  const id=row[0], book=row[1], title=row[2], sum=row[3];
  const div=document.createElement('div'); div.className='q-item g-item'; div.dataset.id=id;
  let h='<h3>'+(title?esc(title):esc(book))+'</h3>';
  h+='<div class="q-sub"><span class="g-book">'+esc(book)+'</span> · '+esc(sum)+'…</div>';
  h+='<div class="g-full"></div>';
  div.innerHTML=h;
  div.querySelector('h3').onclick=async()=>{{
    div.classList.toggle('open');
    const d=div.querySelector('.g-full');
    if(div.classList.contains('open') && !d.dataset.loaded){{
      d.textContent='正在载入原文…';
      d.dataset.loaded='1';
      d.textContent=await getFull(id);
    }}
  }};
  return div;
}}
function regroup(){{
  groupCache = {{}}; groupShown = {{}};
  for(const r of filtered){{
    const d = r[4]||'年代不详';
    (groupCache[d] = groupCache[d]||[]).push(r);
  }}
}}
function draw(){{
  $list.innerHTML='';
  const order = MF.dynasties.filter(d=>groupCache[d] && groupCache[d].length);
  if(!order.length){{ $list.innerHTML='<div class="q-empty">没有匹配的条目，换个关键词试试</div>'; return; }}
  const frag=document.createDocumentFragment();
  for(const d of order){{
    const rows=groupCache[d];
    const grp=document.createElement('div'); grp.className='g-group';
    const head=document.createElement('div'); head.className='g-group-head';
    head.innerHTML='<h2>'+esc(d)+'</h2><span class="g-group-num">'+rows.length.toLocaleString()+' 条</span>';
    grp.appendChild(head);
    const list=document.createElement('div'); list.className='g-group-list';
    const shown=groupShown[d]||GRP_PAGE;
    for(let i=0;i<Math.min(shown,rows.length);i++) list.appendChild(makeItem(rows[i]));
    grp.appendChild(list);
    if(shown<rows.length){{
      const btn=document.createElement('button'); btn.className='g-group-more';
      btn.textContent='展开更多（已显示 '+Math.min(shown,rows.length)+' / '+rows.length.toLocaleString()+'）';
      btn.onclick=()=>{{
        const next=Math.min(shown+GRP_PAGE,rows.length);
        for(let i=shown;i<next;i++) list.appendChild(makeItem(rows[i]));
        groupShown[d]=next;
        if(next>=rows.length) btn.remove();
        else btn.textContent='展开更多（已显示 '+next+' / '+rows.length.toLocaleString()+'）';
      }};
      grp.appendChild(btn);
    }}
    frag.appendChild(grp);
  }}
  $list.appendChild(frag);
  $cnt.textContent='找到 '+filtered.length.toLocaleString()+' 条，分 '+order.length+' 个朝代'+(fullMode?'（全文）':'');
}}
function apply(){{
  const kw=$q.value.trim(); const book=$book.value;
  let pool = activeDyn ? INDEX.filter(r=>(r[4]||'年代不详')===activeDyn) : INDEX;
  if(book) pool = pool.filter(r=>r[1]===book);
  if(!kw){{ filtered=pool; regroup(); draw(); return; }}
  const k=kw.toLowerCase();
  if(!fullMode){{
    filtered=pool.filter(r=>(r[1]+' '+r[2]+' '+r[3]+' '+(r[4]||'')).toLowerCase().includes(k));
    regroup(); draw(); return;
  }}
  // 全文检索：需要所有分片
  filtered=[]; let done=0;
  $cnt.innerHTML='<span class="g-progress">正在全文检索，已扫描 '+done+'/'+MF.shards.length+' 片…</span>';
  (async()=>{{
    for(const s of MF.shards){{
      if(!cache[s[2]]) cache[s[2]]=await fetch('/data/'+s[2]).then(r=>r.json());
      done++;
    }}
    for(const r of pool){{
      const c=cache[findShard(r[0])]?.[String(r[0])]||'';
      if((r[1]+' '+r[2]+' '+c).toLowerCase().includes(k)) filtered.push(r);
    }}
    regroup(); draw();
  }})();
}}
function setDyn(d){{
  activeDyn=d;
  $tabs.querySelectorAll('.g-tab').forEach(b=>b.classList.toggle('active', b.dataset.dyn===d));
  apply();
}}
let timer=null;
$q.oninput=()=>{{clearTimeout(timer);timer=setTimeout(apply,220);}};
$book.onchange=apply;
$full.onchange=()=>{{fullMode=$full.checked;apply();}};
$tabs.onclick=(e)=>{{const b=e.target.closest('.g-tab');if(b) setDyn(b.dataset.dyn);}};
loadIndex();
</script>"""
    ld = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': '古籍全文检索',
          'url': core.SITE_URL + '/db/guji.html', 'description': f'中医古籍细条目全文检索，收录 {n:,} 条。'}
    return core.page('古籍全文检索 · ' + f'{n:,} 条细条目',
                     f'中医百草林古籍全文检索库，收录 {n:,} 条古籍细条目，可按朝代切换、书名、正文关键词检索。',
                     body, core.SITE_URL + '/db/guji.html', jsonld=ld)

def build_index(counts, guji_count=0):
    cards = []
    for slug, title, desc, *_ in DBS:
        n = counts.get(slug, 0)
        cards.append(f'<a class="db-card" href="/db/{slug}.html"><h3>{esc(title)}</h3>'
                     f'<p>{esc(desc)}</p><span class="dbnum">{n:,} 条</span></a>')
    if guji_count:
        cards.append(f'<a class="db-card" href="/db/guji.html"><h3>古籍全文检索</h3>'
                     f'<p>从上古医籍拆出的细条目，含书名、卷篇与正文，支持全文关键词检索。</p>'
                     f'<span class="dbnum">{guji_count:,} 条</span></a>')
    body = f"""
<div class="db-hero"><div class="container">
<h1>中医数据库</h1>
<p>中药 · 方剂 · 穴位 · 词典 · 名医 —— 结构化中医数据，免费检索</p>
</div></div>
<section class="block container">
<div class="sec-head"><h2>选择数据库</h2></div>
<div class="db-grid">{''.join(cards)}</div>
<p class="sub">数据整理自公开的中医典籍与数据库资源，仅供学习研究参考，不能替代专业医疗建议。</p>
</section>"""
    ld = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': '中医数据库',
          'url': core.SITE_URL + '/db/', 'description': '中药、方剂、穴位、词典、名医结构化数据库检索。'}
    return core.page('中医数据库 · 中药方剂穴位词典检索',
                     '中医百草林中医数据库：中药、方剂、穴位、中医词典、名医、药膳食疗结构化数据免费检索。',
                     body, core.SITE_URL + '/db/', jsonld=ld)

def main():
    print('生成中医数据库栏目...', flush=True)
    # 供 core.page() 的页脚使用
    core.BOOK_COUNT = 701
    os.makedirs(DB_OUT, exist_ok=True)
    os.makedirs(DATA_OUT, exist_ok=True)
    # 复制数据 + 生成 manifest
    counts = {}
    for slug, title, desc, prefix, *_ in DBS:
        parts = sorted(glob.glob(os.path.join(SRC, prefix + '*.json')))
        # 精确匹配前缀（避免 fangji 匹配到 fangji_classic）
        parts = [p for p in parts if re.match(re.escape(prefix) + r'(_\d+)?\.json$', os.path.basename(p))]
        names = []
        total = 0
        for p in parts:
            fname = os.path.basename(p)
            dst = os.path.join(DATA_OUT, fname)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(p):
                shutil.copy2(p, dst)
            names.append(fname)
            total += len(json.load(open(p, encoding='utf-8')))
        with open(os.path.join(DATA_OUT, f'{slug}_manifest.json'), 'w', encoding='utf-8') as f:
            json.dump(names, f, ensure_ascii=False)
        counts[slug] = total
        print(f'  {title}: {total} 条, {len(names)} 片', flush=True)
    # 复制古籍细条目数据（索引 + 全文分片 + manifest）
    guji_count = 0
    mf_src = os.path.join(SRC, 'guji_manifest.json')
    if os.path.exists(mf_src):
        mf = json.load(open(mf_src, encoding='utf-8'))
        guji_count = mf['count']
        gfiles = mf.get('indexParts', ['guji_index.json']) + ['guji_manifest.json'] + [s[2] for s in mf['shards']]
        for gf in gfiles:
            sp = os.path.join(SRC, gf)
            dp = os.path.join(DATA_OUT, gf)
            if os.path.exists(sp) and (not os.path.exists(dp) or os.path.getsize(dp) != os.path.getsize(sp)):
                shutil.copy2(sp, dp)
        print(f'  古籍全文检索: {guji_count} 条, {len(mf["shards"])} 片', flush=True)
    # 写补充 CSS（追加到 style.css）
    with open(os.path.join(OUT, 'style.css'), 'a', encoding='utf-8') as f:
        f.write('\n' + DB_CSS + '\n' + GUJI_CSS)
    # 生成查询页
    for slug, title, desc, prefix, skeys, mkey, subkey, fields in DBS:
        with open(os.path.join(DB_OUT, f'{slug}.html'), 'w', encoding='utf-8') as f:
            f.write(build_query_page(slug, title, desc, prefix, skeys, mkey, subkey, fields, counts[slug]))
    if guji_count:
        with open(os.path.join(DB_OUT, 'guji.html'), 'w', encoding='utf-8') as f:
            f.write(build_guji_page(mf))
    with open(os.path.join(DB_OUT, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(build_index(counts, guji_count))
    print(f'数据库栏目完成：{len(DBS)} 个数据库 + 古籍检索 + 首页', flush=True)

if __name__ == '__main__':
    main()
