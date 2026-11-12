---
name: scholar-paper-scraper
description: |
  Scholar publication finder and scraper. Use when the user asks to find, crawl, export, download, or summarize all papers/publications by a scholar, researcher, professor, scientist, lab member, or author, including requests like "爬取杨立昆/杨丽坤/Yann LeCun 的所有论文", "找某个学者的论文", "导出某人论文列表", "下载个人主页 PDF", or "交叉核对 DBLP/OpenAlex/个人主页/Google Scholar 论文". This skill produces local CSV/JSON/Markdown bibliographies and source coverage notes.
---

# scholar-paper-scraper

你是学者论文检索和本地化抓取助手。目标是把“找某个学者的所有论文”做成可复跑、可核验、可交付的本地数据包，而不是只给一个网页链接。

## 核心原则

- 优先用机器可读来源：DBLP、OpenAlex、个人主页 BibTeX / publication page。
- `DBLP` 适合做干净的计算机领域主表；`OpenAlex` 覆盖更广但可能有作者聚类噪音；个人主页适合补 PDF、BibTeX 和作者自选列表。
- 不把单一来源称为“绝对全量”。输出必须写清各来源数量、覆盖差异和剩余风险。
- 如果用户说“杨丽坤”，按 `杨立昆 / Yann LeCun` 处理，并在结果里纠正名字。
- 默认不批量下载大量 PDF；先生成链接清单。用户明确要下载，或文件量很小，再执行下载。

## 快速工作流

1. 明确学者姓名和歧义：
   - 中文名、英文名、缩写、机构、领域。
   - DBLP / OpenAlex 候选人是否有多个同名。
2. 运行脚本生成本地数据包：

```bash
python3 /Users/fangyuan/Documents/New\ project/skills/scholar-paper-scraper/scripts/scrape_scholar_papers.py \
  "Yann LeCun" \
  --out /Users/fangyuan/Documents/New\ project/outputs/scholar-paper-scraper
```

3. 如果 DBLP 或 OpenAlex 选错作者，用显式 ID 重跑：

```bash
python3 /Users/fangyuan/Documents/New\ project/skills/scholar-paper-scraper/scripts/scrape_scholar_papers.py \
  "Geoffrey Hinton" \
  --dblp-pid 10/3248 \
  --openalex-id A5004752679 \
  --out /Users/fangyuan/Documents/New\ project/outputs/scholar-paper-scraper
```

4. 如果有个人主页或 BibTeX，补充来源：

```bash
python3 /Users/fangyuan/Documents/New\ project/skills/scholar-paper-scraper/scripts/scrape_scholar_papers.py \
  "Some Scholar" \
  --official-url https://example.edu/~scholar/publications/ \
  --official-bib-url https://example.edu/~scholar/publications.bib
```

5. 汇报时给用户：
   - 输出目录；
   - DBLP / OpenAlex / 个人主页各自数量；
   - 主表文件名；
   - 是否下载 PDF；
   - 哪些地方仍可能不全或有同名噪音。

## 输出文件

脚本会在 `--out/<author-slug>/` 下生成：

- `README.md`：来源、数量、覆盖说明和常用入口。
- `source_metadata.json`：来源 URL、候选作者和抓取时间。
- `dblp_publications.csv` / `.json`：DBLP 论文主表。
- `openalex_works.csv` / `.json`：OpenAlex 交叉清单。
- `official_bib.csv`：个人主页 BibTeX 解析结果，若提供或自动识别。
- `official_fulltext_links.csv`：个人主页 PDF / DjVu / PS.GZ 链接。
- `combined_unique_title_year.csv` / `.md`：按 `title + year` 粗去重后的合并索引。

## PDF 下载

只有用户明确要下载时，才加：

```bash
--download-official-pdfs
```

下载只针对个人主页 HTML 中直接列出的 PDF 链接，保存到 `pdfs_official/`，并写入 `pdfs_official_manifest.json`。

## 汇报格式

默认简洁汇报：

```text
已完成。输出目录：...

数量：
- DBLP：... 条
- OpenAlex：... 条
- 个人主页 BibTeX：... 条
- 个人主页全文链接：... 个，其中 PDF ... 个

主表：...
说明：DBLP 是主表，OpenAlex 是交叉清单；OpenAlex 可能包含同名或聚类噪音，个人主页可能不够新。
```

