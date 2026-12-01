# -*- coding: utf-8 -*-
"""从 qihuang.vip 抓取 82 部国学经典全文，存为 data/guoxue_books.json（并发抓取）"""
import json, os, re, time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = 'https://qihuang.vip/'
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'

def fetch(url, retry=3):
    for i in range(retry):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8', errors='replace')
        except Exception:
            if i == retry - 1:
                raise
            time.sleep(0.8)

def strip_tags(s):
    s = re.sub(r'<[^>]+>', '', s)
    for a, b in [('&nbsp;', ' '), ('&amp;', '&'), ('&quot;', '"'), ('&ldquo;', '“'),
                 ('&rdquo;', '”'), ('&mdash;', '—'), ('&uacute;', 'ú'), ('&igrave;', 'ì'),
                 ('&ograve;', 'ò'), ('&eacute;', 'é'), ('&aacute;', 'á'), ('#39;', "'")]:
        s = s.replace(a, b)
    s = re.sub(r'&[a-zA-Z#0-9]+;', '', s)  # 清除剩余 HTML 实体
    return s.strip()

def parse_catalog(html_text):
    mt = re.search(r'<title>(.*?)</title>', html_text)
    title = strip_tags(mt.group(1)).replace(' - 国学典籍数据库', '').strip() if mt else ''
    reads = re.findall(r'href="(read-\d+\.html)"[^>]*>([^<]+)</a>', html_text)
    return title, reads

def parse_chapter(html_text):
    """解析 read-M.html 正文：优先 <div id="view">，回退 <div id="content">"""
    seg = None
    m = re.search(r'<div id="view">(.*?)</div>', html_text, re.S)
    if m:
        seg = m.group(1)
    else:
        m = re.search(r'<div id="content">(.*?)</div>', html_text, re.S)
        if m:
            seg = m.group(1)
    if not seg:
        return []
    ps = re.findall(r'<p[^>]*>(.*?)</p>', seg, re.S)
    paras = []
    for p in ps:
        t = strip_tags(p)
        if not t or len(t) < 3:
            continue
        # 去掉“译文/注释/赏析”等附属标题行，保留原文为主（去标题标签后残留的短词）
        if t in ('译文', '注释', '赏析', '原文', '译文：', '注释：'):
            continue
        if any(k in t for k in ('qihuang.vip', '国学典籍数据库', '上一篇', '下一篇', '返回目录', '版权所有')):
            continue
        paras.append(t)
    return paras

def fetch_one_book(gid, url, hint_title):
    try:
        cat = fetch(BASE + url)
        title, reads = parse_catalog(cat)
        if not title:
            title = hint_title.split('（')[0].strip()
    except Exception as e:
        return {'id': int(gid), 'title': hint_title.split('（')[0].strip(), 'hint': hint_title, 'chapters': [], 'err': str(e)}
    chapters = []
    # 并发抓章节
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch, BASE + rurl): (rurl, cname) for rurl, cname in reads}
        for fut in as_completed(futs):
            rurl, cname = futs[fut]
            try:
                paras = parse_chapter(fut.result())
                if paras:
                    chapters.append({'t': strip_tags(cname), 'p': paras, 'src': rurl})
            except Exception:
                pass
    # 按目录顺序排序
    order = {rurl: i for i, (rurl, _) in enumerate(reads)}
    chapters.sort(key=lambda c: order.get(c['src'], 999))
    return {'id': int(gid), 'title': title, 'hint': hint_title, 'chapters': chapters}

def main():
    gx = fetch(BASE + 'guoxue.html')
    book_links = re.findall(r'href="(guoxue-\d+\.html)"[^>]*title="([^"]+)"', gx)
    seen, books = set(), []
    for url, title in book_links:
        gid = re.search(r'guoxue-(\d+)', url).group(1)
        if gid in seen:
            continue
        seen.add(gid)
        books.append((gid, url, title))
    print(f'书目数: {len(books)}', flush=True)

    result = []
    # 书目间也并发（限制 4 本并行，避免压力过大）
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(fetch_one_book, gid, url, hint): gid for gid, url, hint in books}
        done = 0
        for fut in as_completed(futs):
            r = fut.result()
            result.append(r)
            done += 1
            print(f'[{done}/{len(books)}] {r["title"]}: {len(r["chapters"])} 章', flush=True)
    result.sort(key=lambda b: b['id'])
    # 分片输出（每 4 本一片），避免单文件过大无法推送到 GitHub
    outdir = os.path.join(DATA, 'guoxue')
    os.makedirs(outdir, exist_ok=True)
    for p in os.listdir(outdir):
        if p.startswith('part-') and p.endswith('.json'):
            os.remove(os.path.join(outdir, p))
    n = 0
    for i in range(0, len(result), 4):
        with open(os.path.join(outdir, f'part-{n:02d}.json'), 'w', encoding='utf-8') as f:
            json.dump(result[i:i+4], f, ensure_ascii=False, indent=1)
        n += 1
    total = sum(len(b['chapters']) for b in result)
    print(f'完成！{len(result)} 部书，{total} 章，输出 {n} 个分片到 {outdir}', flush=True)

if __name__ == '__main__':
    main()
