# 中医百草林（Zhongyi Baicaolin）

免费开放的中医古籍在线阅读站，收录 **701 部中医古籍、约 1.75 亿字**，含本草、方剂、医经、针灸、诊法、医案医话、临床各科等分类。

- 线上地址：https://zhongyi-baicaolin.pages.dev
- 结构参考：qihuang.vip（首页分类导航 → 分类书单 → 阅读页）
- 数据来源：[xiaopangxia/TCM-Ancient-Books](https://github.com/xiaopangxia/TCM-Ancient-Books)（GB18030 编码古籍整理文本，公有领域）
- 部署：Cloudflare Pages（直传部署，`wrangler pages deploy dist`）

## 目录结构

```
build_site.py   # 静态站点生成器（Python，无需依赖）
dist/           # 生成产物（gitignore，不进仓库）
```

## 重新生成

1. 克隆书籍数据仓库到同级目录：
   ```bash
   git clone https://github.com/xiaopangxia/TCM-Ancient-Books.git tcm-books-data
   ```
2. 生成站点：
   ```bash
   python build_site.py     # 约 10 秒，产出 dist/（~234MB，712 个 URL）
   ```
3. 部署：
   ```bash
   npx wrangler pages deploy dist --project-name=zhongyi-baicaolin
   ```

## 站点结构

| 页面 | 说明 |
| --- | --- |
| `/` | 首页：8 大分类导航，每类展示 24 部 |
| `/books.html` | 全部书目：JS 搜索（书名/作者）+ 分类筛选 |
| `/category/<slug>.html` | 单分类完整书单（8 页） |
| `/book/<n>.html` | 阅读页：章节目录（可折叠锚点）、上下篇导航、JSON-LD Article |
| `/books.json` | 全部书目结构化索引（书名/作者/朝代/章节/URL），供 AI 与外部工具调用 |
| `/sitemap.xml` · `/robots.txt` | SEO |

## 生成器特性

- 自动识别 GB18030 编码与文本内建元数据（书名/作者/朝代/年份）
- 按 `<篇名>` 标记切分章节（如《本草纲目》切出 1922 章）
- 清理图片占位符（`\p*.bmp`）与控制标记，段落重排（硬换行合并、空行分段）
- 关键词规则自动分类（可调整 `CATEGORIES` / `FAMOUS_ZONGHE`）

## 免责声明

古籍内容仅供学习研究，不能替代专业医疗建议。
