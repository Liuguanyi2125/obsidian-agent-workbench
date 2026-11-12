import fs from 'fs';
import path from 'path';
import { execFileSync } from 'child_process';

const repoRoot = '/Users/fangyuan/Documents/New project';
const defaultEpub =
  '/Users/fangyuan/Downloads/逻辑哲学论_对不可说的_我们必须报以沉默_一份关于哲学的迷宫图_维特根斯坦_z_library_sk,_1lib_sk,.epub';
const epubPath = process.argv[2] || defaultEpub;

const themeRoot = path.join(repoRoot, '主题/逻辑哲学论');
const atomRoot = path.join(themeRoot, '原子');
const chapterRoot = path.join(themeRoot, '章节');
const supplementRoot = path.join(themeRoot, '补充引文');
const footnoteRoot = path.join(themeRoot, '注脚');
const sourceRoot = path.join(repoRoot, '原始资料/逻辑哲学论');
const imageRoot = path.join(repoRoot, '附件/逻辑哲学论/图像');
const vaultThemeRoot = '主题/逻辑哲学论';
const vaultAtomRoot = path.posix.join(vaultThemeRoot, '原子');
const vaultFootnoteRoot = path.posix.join(vaultThemeRoot, '注脚');
const vaultImageRoot = '附件/逻辑哲学论/图像';

const chapterLabels = {
  1: '世界',
  2: '事实',
  3: '思想',
  4: '命题的本质',
  5: '命题的逻辑分析',
  6: '诸种命题',
  7: '对于不能说的，必须保持沉默',
  supplement: '补充引文',
};

const chapterSynopses = {
  1: '从“世界”入手，把世界从物的堆积转成事实的总体。',
  2: '把事实继续分解为事态、客体、结构、实在与逻辑空间。',
  3: '把事实推进为思想、命题记号与命题的可说形式。',
  4: '从命题记号的意义、形式与语义本质理解命题如何工作。',
  5: '把命题分析为真值函项、运算、逻辑句法和主体位置。',
  6: '从命题一般形式走向逻辑、数学、科学、伦理、哲学与沉默。',
  7: '全书的收束句，把可说与不可说切开。',
  supplement: '这是书内的补充引文，不属于《逻辑哲学论》主命题序列。',
};

const chapterOrder = ['1', '2', '3', '4', '5', '6', '7', 'supplement'];
const propositionReferencePattern = /(?<![\dA-Za-z/])([1-7]\.\d+(?:\.\d+)*)(?![\dA-Za-z/])/g;

let currentKnownNumbers = new Set();

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function decodeEntities(text) {
  const named = {
    nbsp: ' ',
    amp: '&',
    lt: '<',
    gt: '>',
    quot: '"',
    apos: "'",
    ldquo: '“',
    rdquo: '”',
    lsquo: '‘',
    rsquo: '’',
    middot: '·',
    hellip: '…',
  };

  return text
    .replace(/&#x([0-9a-fA-F]+);/g, (_, hex) =>
      String.fromCodePoint(Number.parseInt(hex, 16)),
    )
    .replace(/&#(\d+);/g, (_, num) => String.fromCodePoint(Number.parseInt(num, 10)))
    .replace(/&([a-zA-Z]+);/g, (_, name) => (name in named ? named[name] : `&${name};`));
}

function stripHtml(html) {
  return html
    .replace(/<img\b[^>]*>/g, '［公式］')
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<[^>]+>/g, '');
}

function stripFootnoteRefs(html) {
  return html.replace(
    /<sup\b[^>]*>\s*<a\b[^>]*epub:type="noteref"[^>]*>[\s\S]*?<\/a>\s*<\/sup>/gi,
    '',
  );
}

function imageVaultPath(src) {
  const cleanSrc = src.replace(/^\.\.\//, '').replace(/^\/+/, '');
  return path.posix.join(vaultImageRoot, path.posix.basename(cleanSrc));
}

function normalizeText(html) {
  return decodeEntities(stripHtml(html))
    .replace(/\u00a0/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function paragraphText(html) {
  return normalizeText(stripFootnoteRefs(html));
}

function footnoteBodyText(html) {
  return normalizeText(stripFootnoteRefs(html)).replace(/^\[\d+\]\s*/, '');
}

function renderParagraphMarkdown(html) {
  const rendered = html
    .replace(
      /<sup\b[^>]*>\s*<a\b[^>]*epub:type="noteref"[^>]*href="[^"]*#footnote_(\d+)"[^>]*>[\s\S]*?<\/a>\s*<\/sup>/gi,
      (_, number) => relLink(footnoteNotePath(number), `[${number}]`),
    )
    .replace(/<img\b[^>]*src="([^"]+)"[^>]*>/gi, (_, src) => `![[${imageVaultPath(src)}]]`)
    .replace(/<br\s*\/?>/gi, '\n');
  return normalizeText(rendered);
}

function propositionLinkText(text, knownNumbers = currentKnownNumbers) {
  return text.replace(propositionReferencePattern, (match, number) =>
    knownNumbers.has(number) ? relLink(atomNotePath(number, knownNumbers), number) : match,
  );
}

function extractFootnoteNumbers(html) {
  return [...html.matchAll(/epub:type="noteref"[^>]*href="[^"]*#footnote_(\d+)"/g)].map(
    (match) => match[1],
  );
}

function cleanTitle(text) {
  return text
    .replace(/^[0-9]+(?:[.．][0-9]+)*[．.、\s]*/u, '')
    .replace(/^（?［公式］）?/u, '')
    .replace(/[。．。]+$/u, '')
    .trim();
}

function extractNumber(text) {
  const match = text.match(/^([0-9]+(?:[.．][0-9]+)*)/u);
  if (!match) {
    if (text.startsWith('7')) return '7';
    if (text.startsWith('28')) return '28';
    if (text.startsWith('29')) return '29';
    return null;
  }
  return match[1].replace(/．/g, '.');
}

function chapterKeyForNumber(number) {
  if (number === '28' || number === '29') return 'supplement';
  if (number === '7') return '7';
  return number.split('.')[0];
}

function chapterFileName(chapterKey) {
  if (chapterKey === 'supplement') return '补充引文.md';
  return `${chapterKey} ${chapterLabels[chapterKey]}.md`;
}

function chapterDisplayLabel(chapterKey) {
  return chapterKey === 'supplement' ? '补充引文' : `${chapterKey} ${chapterLabels[chapterKey]}`;
}

function sectionSlug(sectionTitle) {
  return sectionTitle.replace(/[\\/:*?"<>|]/g, '_').trim();
}

function numSegments(number) {
  if (number === '28' || number === '29' || number === '7' || /^[0-9]+$/.test(number)) {
    return [number];
  }
  return number.split('.');
}

function compareNumbers(a, b) {
  const chapterRank = (number) => {
    if (number === '28' || number === '29') return 99;
    return Number(number.split('.')[0]);
  };
  const ra = chapterRank(a);
  const rb = chapterRank(b);
  if (ra !== rb) return ra - rb;
  return a.localeCompare(b, 'zh-Hans-CN', { numeric: false });
}

function directChildren(record, records, byNumber) {
  return records
    .filter((item) => item !== record && parentCandidate(item.number, byNumber) === record.number)
    .sort((a, b) => compareNumbers(a.number, b.number));
}

function numberChain(number, knownNumbers = currentKnownNumbers) {
  if (number === '28' || number === '29') return [number];
  const parent = parentCandidate(number, knownNumbers);
  return parent ? [...numberChain(parent, knownNumbers), number] : [number];
}

function atomBasePath(number, knownNumbers = currentKnownNumbers) {
  const base = atomRoot;
  if (chapterKeyForNumber(number) === 'supplement') {
    return path.join(base, '补充引文', ...numberChain(number, knownNumbers));
  }
  return path.join(base, ...numberChain(number, knownNumbers));
}

function treeSequence(record, records, byNumber, sequence = []) {
  sequence.push(record);
  for (const child of directChildren(record, records, byNumber)) {
    treeSequence(child, records, byNumber, sequence);
  }
  return sequence;
}

function chapterSequence(chapterKey, records, byNumber) {
  if (chapterKey === 'supplement') {
    return records
      .filter((item) => item.chapterKey === 'supplement')
      .sort((a, b) => compareNumbers(a.number, b.number));
  }
  const root = records.find((item) => item.number === chapterKey);
  if (!root) return [];
  return treeSequence(root, records, byNumber, []);
}

function neighborRecords(record, sequence) {
  const index = sequence.findIndex((item) => item.number === record.number);
  return {
    prev: index > 0 ? sequence[index - 1] : null,
    next: index >= 0 && index < sequence.length - 1 ? sequence[index + 1] : null,
  };
}

function parentCandidate(number, knownNumbers) {
  if (number === '7' || number === '28' || number === '29') return null;
  let candidate = number;
  while (candidate.length > 1) {
    candidate = candidate.slice(0, -1);
    if (knownNumbers.has(candidate)) return candidate;
  }
  return null;
}

function relLink(target, label) {
  return `[[${target}|${label}]]`;
}

function chapterNotePath(chapterKey) {
  if (chapterKey === 'supplement') return `主题/逻辑哲学论/补充引文/${chapterFileName(chapterKey).replace(/\.md$/, '')}`;
  return `主题/逻辑哲学论/章节/${chapterFileName(chapterKey).replace(/\.md$/, '')}`;
}

function atomNotePath(number, knownNumbers = currentKnownNumbers) {
  if (chapterKeyForNumber(number) === 'supplement') {
    return path.posix.join(vaultAtomRoot, '补充引文', ...numberChain(number, knownNumbers), number);
  }
  return path.posix.join(vaultAtomRoot, ...numberChain(number, knownNumbers), number);
}

function chapterPagePath(chapterKey) {
  if (chapterKey === 'supplement') {
    return `主题/逻辑哲学论/补充引文/${chapterFileName(chapterKey).replace(/\.md$/, '')}`;
  }
  return `主题/逻辑哲学论/章节/${chapterFileName(chapterKey).replace(/\.md$/, '')}`;
}

function footnoteIndexPath() {
  return path.posix.join(vaultFootnoteRoot, '索引');
}

function footnoteNotePath(number) {
  return path.posix.join(vaultFootnoteRoot, number);
}

function canvasMarkdownPath(target) {
  return target.endsWith('.md') ? target : `${target}.md`;
}

function footnoteFilePath(number) {
  return path.join(footnoteRoot, `${number}.md`);
}

function formatFrontmatterList(values) {
  return values.map((value) => `  - ${value}`).join('\n');
}

function readZipText(filePath, innerPath) {
  return execFileSync('unzip', ['-p', filePath, innerPath], { encoding: 'utf8' });
}

function parseOpf(epub) {
  const opf = readZipText(epub, 'content.opf');
  const manifest = new Map();
  for (const match of opf.matchAll(/<item\b([^>]+)\/>/g)) {
    const attrs = match[1];
    const id = attrs.match(/id="([^"]+)"/)?.[1];
    const href = attrs.match(/href="([^"]+)"/)?.[1];
    const mediaType = attrs.match(/media-type="([^"]+)"/)?.[1];
    if (id && href) {
      manifest.set(id, { href, mediaType });
    }
  }
  const spineIds = [...opf.matchAll(/<itemref\b[^>]*idref="([^"]+)"/g)].map((m) => m[1]);
  const metadata = {
    title: normalizeText(opf.match(/<dc:title\b[^>]*>([\s\S]*?)<\/dc:title>/)?.[1] || ''),
    creator: normalizeText(opf.match(/<dc:creator\b[^>]*>([\s\S]*?)<\/dc:creator>/)?.[1] || ''),
    publisher: normalizeText(opf.match(/<dc:publisher\b[^>]*>([\s\S]*?)<\/dc:publisher>/)?.[1] || ''),
  };
  return {
    spine: spineIds.map((id) => manifest.get(id)?.href).filter(Boolean),
    metadata,
    manifest,
  };
}

function loadExistingSectionMap() {
  const map = new Map();
  if (!fs.existsSync(atomRoot)) return map;

  const stack = [atomRoot];
  while (stack.length) {
    const dir = stack.pop();
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const fullPath = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        stack.push(fullPath);
        continue;
      }
      if (!entry.isFile() || !entry.name.endsWith('.md')) continue;
      const text = fs.readFileSync(fullPath, 'utf8');
      const section = text.match(/^- 章内段：(.+)$/m)?.[1]?.trim();
      if (!section) continue;
      map.set(path.basename(entry.name, '.md'), section);
    }
  }

  return map;
}

function parseToc(epub) {
  const toc = readZipText(epub, 'toc.ncx');
  const chapters = [];
  for (const match of toc.matchAll(
    /<navPoint[^>]*>\s*<navLabel>\s*<text>([\s\S]*?)<\/text>\s*<\/navLabel>\s*<content src="([^"]+)"/g,
  )) {
    chapters.push({
      title: normalizeText(match[1]),
      src: match[2],
    });
  }
  return chapters;
}

function syncEpubImages(epub, manifest) {
  ensureDir(imageRoot);
  for (const entry of manifest.values()) {
    if (!entry.mediaType || !entry.mediaType.startsWith('image/')) continue;
    const fileName = path.posix.basename(entry.href);
    const target = path.join(imageRoot, fileName);
    fs.writeFileSync(target, execFileSync('unzip', ['-p', epub, entry.href]));
  }
}

function hrefWithoutFragment(src) {
  return src.split('#')[0];
}

function sectionLabelMap(spine, tocEntries) {
  const entries = tocEntries
    .map((entry) => ({
      title: entry.title,
      index: spine.indexOf(hrefWithoutFragment(entry.src)),
    }))
    .filter((entry) => entry.index >= 0)
    .sort((a, b) => a.index - b.index);
  const labels = new Map();
  let entryIndex = 0;
  let currentTitle = '';

  for (let index = 0; index < spine.length; index += 1) {
    while (entryIndex < entries.length && entries[entryIndex].index <= index) {
      currentTitle = entries[entryIndex].title;
      entryIndex += 1;
    }
    labels.set(spine[index], currentTitle || spine[index]);
  }

  return labels;
}

function truncateText(text, maxLength = 180) {
  if (text.length <= maxLength) return text;
  return `${text.slice(0, maxLength).trim()}…`;
}

function buildFrontispieceNote() {
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 原始资料');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 黄敏译本');
  lines.push('  - 扉页');
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push('# 扉页');
  lines.push('');
  lines.push('## 图像');
  lines.push(`- 封面：![[${path.posix.join(vaultImageRoot, 'cover.jpeg')}]]`);
  lines.push(`- 扉页：![[${path.posix.join(vaultImageRoot, '00001.jpeg')}]]`);
  return lines.join('\n');
}

function buildAfterwordNote(epub) {
  const html = readZipText(epub, 'text/part0010_split_002.html');
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 原始资料');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 黄敏译本');
  lines.push('  - 译后记');
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push('# 译后记');
  lines.push('');
  lines.push('## 摘录');
  for (const match of html.matchAll(/<p\b[^>]*>([\s\S]*?)<\/p>/g)) {
    const text = propositionLinkText(renderParagraphMarkdown(match[1]), currentKnownNumbers);
    if (!text) continue;
    lines.push(text);
    lines.push('');
  }
  lines.push('## 相关');
  lines.push(`- ${relLink(atomNotePath('4.27'), '4.27')}`);
  lines.push(`- ${relLink(atomNotePath('4.42'), '4.42')}`);
  return lines.join('\n').replace(/\n{3,}/g, '\n\n');
}

function parseNonAtomFootnoteSources(epub, spine, tocEntries) {
  const sources = new Map();
  const labels = sectionLabelMap(spine, tocEntries);

  for (const href of spine) {
    const html = readZipText(epub, href);
    const tokenRegex = /<p\b([^>]*)>([\s\S]*?)<\/p>/g;
    for (const match of html.matchAll(tokenRegex)) {
      const attrs = match[1] || '';
      if (/\bcalibre18\b/.test(attrs)) continue;
      const footnoteNumbers = extractFootnoteNumbers(match[2]);
      if (!footnoteNumbers.length) continue;
      const text = paragraphText(match[2]);
      if (!text) continue;

      for (const footnoteNumber of footnoteNumbers) {
        const list = sources.get(footnoteNumber) || [];
        const source = {
          section: labels.get(href) || href,
          href,
          text,
        };
        if (!list.some((item) => item.href === source.href && item.text === source.text)) {
          list.push(source);
        }
        sources.set(footnoteNumber, list);
      }
    }
  }

  return sources;
}

function parsePropositionStream(epub, spine, existingSectionMap = new Map()) {
  const records = [];
  const seen = new Map();
  const duplicates = new Map();

  for (const href of spine) {
    const html = readZipText(epub, href);
    let currentRecord = null;
    const tokenRegex = /<p\b([^>]*)>([\s\S]*?)<\/p>/g;
    for (const match of html.matchAll(tokenRegex)) {
      const footnoteNumbers = extractFootnoteNumbers(match[2]);
      const numberedMatch = match[2].match(/^\s*<span class="c3">([^<]+)<\/span>([\s\S]*)$/);
      if (!numberedMatch) {
        const continuation = currentRecord ? renderParagraphMarkdown(match[2]) : '';
        if (currentRecord && continuation) {
          currentRecord.bodyBlocks.push(continuation);
          for (const footnoteNumber of footnoteNumbers) {
            currentRecord.footnoteNumbers.add(footnoteNumber);
          }
        }
        continue;
      }
      const number = numberedMatch[1].replace(/．/g, '.');
      const raw = paragraphText(numberedMatch[2]);
      if (!raw) {
        if (currentRecord) {
          currentRecord.bodyLines.push('');
        }
        continue;
      }
      const title = cleanTitle(raw);
      const chapterKey = chapterKeyForNumber(number);
      const section = existingSectionMap.get(number) || chapterLabels[chapterKey] || '补充';
      const source = { href, raw };

      if (seen.has(number)) {
        const list = duplicates.get(number) || [];
        list.push(source);
        duplicates.set(number, list);
        const record = seen.get(number);
        for (const footnoteNumber of footnoteNumbers) {
          record.footnoteNumbers.add(footnoteNumber);
        }
        currentRecord = record;
        continue;
      }

      const record = {
        number,
        title,
        chapterKey,
        chapterLabel: chapterLabels[chapterKey] || '补充',
        section,
        href,
        raw,
        bodyBlocks: [renderParagraphMarkdown(numberedMatch[2])].filter(Boolean),
        duplicateCount: 1,
        footnoteNumbers: new Set(footnoteNumbers),
      };
      seen.set(number, record);
      records.push(record);
      currentRecord = record;
    }
  }

  for (const [number, list] of duplicates.entries()) {
    const record = seen.get(number);
    if (record) record.duplicateCount += list.length;
  }

  for (const record of records) {
    record.footnoteNumbers = [...record.footnoteNumbers];
  }

  records.sort((a, b) => compareNumbers(a.number, b.number));
  return { records, duplicates };
}

function parseFootnotes(epub, spine, knownNumbers) {
  const footnotes = new Map();
  for (const href of spine) {
    const html = readZipText(epub, href);
    for (const match of html.matchAll(
      /<aside id="footnote_(\d+)" epub:type="footnote"[\s\S]*?>([\s\S]*?)<\/aside>/g,
    )) {
      const number = match[1];
      const text = footnoteBodyText(match[2]);
      if (!text) continue;
      const linkedNumbers = [
        ...new Set(
          [...text.matchAll(propositionReferencePattern)]
            .map((item) => item[1])
            .filter((item) => knownNumbers.has(item)),
        ),
      ].sort(compareNumbers);
      footnotes.set(number, {
        number,
        text,
        linkedNumbers,
      });
    }
  }
  return [...footnotes.values()].sort((a, b) => Number(a.number) - Number(b.number));
}

function buildNoteBody(record, allRecords, byNumber, sequence, footnotesByNumber = new Map()) {
  const parent = parentCandidate(record.number, byNumber);
  const children = directChildren(record, allRecords, byNumber);
  const { prev, next } = neighborRecords(record, sequence);

  const lines = [];
  lines.push(`# ${record.number} ${record.title || ''}`.trim());
  lines.push('');
  lines.push('## 位置');
  lines.push(`- 章页：${relLink(chapterPagePath(record.chapterKey), chapterDisplayLabel(record.chapterKey))}`);
  lines.push(`- 章内段：${record.section}`);
  if (parent) lines.push(`- 上位：${relLink(atomNotePath(parent), parent)}`);
  if (prev) lines.push(`- 前一条：${relLink(atomNotePath(prev.number), prev.number)}`);
  if (next) lines.push(`- 后一条：${relLink(atomNotePath(next.number), next.number)}`);
  if (record.bodyBlocks?.length) {
    lines.push('');
    lines.push('## 正文');
    for (const block of record.bodyBlocks) {
      lines.push(block);
      lines.push('');
    }
  }
  if (record.footnoteNumbers.length) {
    lines.push('## 注脚');
    for (const footnoteNumber of record.footnoteNumbers) {
      const footnote = footnotesByNumber.get(footnoteNumber);
      const relatedNumbers = (footnote?.linkedNumbers || []).filter((item) => item !== record.number);
      const relatedLinks = relatedNumbers.map((item) => relLink(atomNotePath(item), item));
      const parts = [relLink(footnoteNotePath(footnoteNumber), `脚注 ${footnoteNumber}`)];
      if (relatedLinks.length) parts.push(`连到 ${relatedLinks.join('、')}`);
      lines.push(`- ${parts.join('；')}`);
    }
    lines.push('');
  }
  if (children.length) {
    lines.push('## 编号树');
    lines.push(...renderDescendantTree(record, allRecords, byNumber, 0));
    lines.push('');
  }
  lines.push('');
  lines.push('## 主题');
  lines.push(`- ${chapterSynopses[record.chapterKey] || chapterSynopses.supplement}`);
  if (record.duplicateCount > 1) {
    lines.push(`- 本条在源文本中出现 ${record.duplicateCount} 次，已按首次出现保留。`);
  }
  return lines.join('\n');
}

function renderTree(record, records, byNumber, depth = 0) {
  const label = record.title ? `${record.number} ${record.title}` : record.number;
  const lines = [`${'  '.repeat(depth)}- ${relLink(atomNotePath(record.number), label)}`];
  for (const child of directChildren(record, records, byNumber)) {
    lines.push(...renderTree(child, records, byNumber, depth + 1));
  }
  return lines;
}

function renderDescendantTree(record, records, byNumber, depth = 0) {
  const lines = [];
  for (const child of directChildren(record, records, byNumber)) {
    const label = child.title ? `${child.number} ${child.title}` : child.number;
    lines.push(`${'  '.repeat(depth)}- ${relLink(atomNotePath(child.number), label)}`);
    lines.push(...renderDescendantTree(child, records, byNumber, depth + 1));
  }
  return lines;
}

function buildChapterPage(chapterKey, records, byNumber) {
  const chapterTitle = `${chapterKey} ${chapterLabels[chapterKey]}`;
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 章节');
  lines.push(`chapter: ${chapterKey}`);
  lines.push(`updated: ${new Date().toISOString().slice(0, 10)}`);
  lines.push('---');
  lines.push('');
  lines.push(`# ${chapterTitle}`);
  lines.push('');
  lines.push(chapterSynopses[chapterKey] || '');
  lines.push('');

  const root = records.find((item) => item.number === chapterKey);
  if (root) {
    lines.push('## 编号树');
    lines.push(...renderTree(root, records, byNumber, 0));
    lines.push('');
  }

  return lines.join('\n').replace(/\n{3,}/g, '\n\n');
}

function buildRootPage(footnoteCount = 0) {
  const lines = [];
  lines.push('---');
  lines.push('aliases:');
  lines.push('  - 维特根斯坦《逻辑哲学论》');
  lines.push('  - Tractatus Logico-Philosophicus');
  lines.push('tags:');
  lines.push('  - 主题');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 知识网络');
  lines.push('created: 2026-05-02');
  lines.push('updated: 2026-05-02');
  lines.push('sorting-spec: |');
  lines.push('  target-folder: .');
  lines.push('  章节');
  lines.push('  注脚');
  lines.push('  原子');
  lines.push('  逻辑哲学论');
  lines.push('');
  lines.push('  target-folder: ./章节');
  lines.push('  1 世界');
  lines.push('  2 事实');
  lines.push('  3 思想');
  lines.push('  4 命题的本质');
  lines.push('  5 命题的逻辑分析');
  lines.push('  6 诸种命题');
  lines.push('  7 对于不能说的，必须保持沉默');
  lines.push('');
  lines.push('  target-folder: ./注脚');
  lines.push('  索引');
  for (let i = 1; i <= footnoteCount; i += 1) {
    lines.push(`  ${i}`);
  }
  lines.push('');
  lines.push('  target-folder: ./原子');
  lines.push('  1');
  lines.push('  2');
  lines.push('  3');
  lines.push('  4');
  lines.push('  5');
  lines.push('  6');
  lines.push('  7');
  lines.push('');
  lines.push('  target-folder: ./原子/*');
  lines.push('   < true a-z');
  lines.push('---');
  lines.push('');
  lines.push('# 逻辑哲学论');
  lines.push('');
  lines.push('这是一张按黄敏译本正文命题编号拆开的原子级知识网。顶层入口按 1-7 的编号树排，注脚单独成层，把相隔很远的编号再拉到一起；每个章节页再按原文前缀递归展开。');
  lines.push('');
  lines.push('## 怎么看');
  lines.push('');
  lines.push(`- 源头：${relLink('原始资料/逻辑哲学论/黄敏译本来源', '黄敏译本来源')}`);
  lines.push(`- 注脚索引：${relLink(footnoteIndexPath(), '注脚索引')}`);
  lines.push(`- 交互式学习版：${relLink('维特根斯坦逻辑哲学论/进度', '维特根斯坦《逻辑哲学论》学习进度')}`);
  lines.push(`- Canvas：${relLink('主题/逻辑哲学论/逻辑哲学论.canvas', '逻辑哲学论 Canvas')}`);
  lines.push('');
  lines.push('## 编号树');
  for (const chapterKey of chapterOrder) {
    if (chapterKey === 'supplement') continue;
    lines.push(`- ${relLink(chapterPagePath(chapterKey), chapterDisplayLabel(chapterKey))}`);
  }
  lines.push(`- ${relLink(footnoteIndexPath(), '注脚')}`);
  lines.push('');
  lines.push('## 读法');
  lines.push('- 先看章节页，再按编号跳到原子笔记。');
  lines.push('- 原子笔记里保留上位、前后条和子条链接。');
  lines.push('- 注脚页会把挂载处和正文里提到的远距编号放在一起。');
  lines.push('- 需要原始目录和抽取来源时，去原始资料页。');
  return lines.join('\n');
}

function buildSupplementPage(records) {
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 补充引文');
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push('# 补充引文');
  lines.push('');
  lines.push('这两个编号段落是黄敏译注中的书内引文，不属于《逻辑哲学论》主命题序列，但保留在同一张网里，方便看书内引用如何落点。');
  lines.push('');
  const items = records.filter((item) => item.chapterKey === 'supplement');
  lines.push('## 编号树');
  for (const record of items) {
    const label = record.title ? `${record.number} ${record.title}` : record.number;
    lines.push(`- ${relLink(atomNotePath(record.number), label)}`);
  }
  lines.push('');
  lines.push('## 相关');
  lines.push(`- ${relLink(chapterPagePath('4'), '4 命题的本质')}`);
  lines.push(`- ${relLink(chapterPagePath('6'), '6 诸种命题')}`);
  return lines.join('\n');
}

function buildFootnoteNote(footnote, byNumber) {
  const sourceNumbers = footnote.sourceNumbers || [];
  const sourceContexts = sourceNumbers.length ? [] : footnote.sourceContexts || [];
  const relatedNumbers = footnote.linkedNumbers.filter(
    (number) => !sourceNumbers.includes(number),
  );
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 注脚');
  lines.push(`footnote: ${footnote.number}`);
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push(`# 脚注 ${footnote.number}`);
  lines.push('');
  lines.push('## 挂载处');
  for (const number of sourceNumbers) {
    lines.push(`- ${relLink(atomNotePath(number), number)}`);
  }
  for (const source of sourceContexts) {
    lines.push(`- ${source.section}：${truncateText(source.text)}`);
  }
  if (relatedNumbers.length) {
    lines.push('');
    lines.push('## 还连到');
    for (const number of relatedNumbers) {
      lines.push(`- ${relLink(atomNotePath(number), number)}`);
    }
  }
  lines.push('');
  lines.push('## 正文');
  lines.push(`> ${propositionLinkText(footnote.text, byNumber)}`);
  return lines.join('\n');
}

function buildFootnoteIndexPage(footnotes) {
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 注脚');
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push('# 注脚索引');
  lines.push('');
  lines.push('每条注脚都同时连着挂载它的正文和它自己提到的远处编号。');
  lines.push('');
  lines.push('## 编号树');
  for (const footnote of footnotes) {
    const sourceNumbers = footnote.sourceNumbers || [];
    const sourceContexts = sourceNumbers.length ? [] : footnote.sourceContexts || [];
    const relatedNumbers = footnote.linkedNumbers.filter(
      (number) => !sourceNumbers.includes(number),
    );
    const sourceLinks = sourceNumbers.map((number) => relLink(atomNotePath(number), number));
    const sourceContextLabels = [
      ...new Set(sourceContexts.map((source) => `${source.section}片段`)),
    ];
    const relatedLinks = relatedNumbers.map((number) => relLink(atomNotePath(number), number));
    const parts = [`${relLink(footnoteNotePath(footnote.number), `脚注 ${footnote.number}`)}`];
    if (sourceLinks.length) parts.push(`挂在 ${sourceLinks.join('、')}`);
    if (sourceContextLabels.length) parts.push(`挂在 ${sourceContextLabels.join('、')}`);
    if (relatedLinks.length) parts.push(`还连到 ${relatedLinks.join('、')}`);
    lines.push(`- ${parts.join('；')}`);
  }
  return lines.join('\n');
}

function buildSourceNote(allRecords, footnoteCount, tocEntries, sourceMetadata) {
  const lines = [];
  lines.push('---');
  lines.push('tags:');
  lines.push('  - 原始资料');
  lines.push('  - 逻辑哲学论');
  lines.push('  - 黄敏译本');
  lines.push('updated: 2026-05-02');
  lines.push('---');
  lines.push('');
  lines.push('# 黄敏译本来源');
  lines.push('');
  lines.push('## 基本信息');
  lines.push('');
  lines.push(`- 书名：${sourceMetadata.title || '逻辑哲学论'}`);
  lines.push(`- 作者：${sourceMetadata.creator || '维特根斯坦'}`);
  lines.push('- 译者：黄敏');
  lines.push(`- 出版社：${sourceMetadata.publisher || '中国华侨出版社'}`);
  lines.push(`- 源文件：\`${epubPath}\``);
  lines.push('- 正文位置：text/part0008.html');
  lines.push('');
  lines.push('## 目录');
  for (const entry of tocEntries) {
    lines.push(`- ${entry.title}`);
  }
  lines.push('');
  lines.push('## 相关页');
  lines.push(`- ${relLink('原始资料/逻辑哲学论/扉页', '扉页')}`);
  lines.push(`- ${relLink('原始资料/逻辑哲学论/译后记', '译后记')}`);
  lines.push('');
  lines.push('## 提取统计');
  const counts = new Map();
  for (const record of allRecords) {
    counts.set(record.chapterKey, (counts.get(record.chapterKey) || 0) + 1);
  }
  for (const key of chapterOrder) {
    if (key === 'supplement' && !(counts.get(key) > 0)) continue;
    lines.push(`- ${key} ${chapterLabels[key]}：${counts.get(key) || 0} 条`);
  }
  lines.push(`- 注脚：${footnoteCount} 条`);
  return lines.join('\n');
}

function buildCanvas() {
  const nodes = [];
  const edges = [];
  nodes.push({
    id: 'center',
    type: 'file',
    file: '主题/逻辑哲学论/逻辑哲学论.md',
    x: 0,
    y: 0,
    width: 420,
    height: 260,
  });
  const chapterNodes = [
    ['1', 760, 0],
    ['2', 470, 360],
    ['3', 0, 520],
    ['4', -470, 360],
    ['5', -760, 0],
    ['6', -470, -360],
    ['7', 0, -560],
  ];
  chapterNodes.forEach(([key, x, y], index) => {
    nodes.push({
      id: `chapter-${key}`,
      type: 'file',
      file: canvasMarkdownPath(chapterPagePath(key)),
      x,
      y,
      width: 360,
      height: 220,
    });
    edges.push({
      id: `edge-center-${index}`,
      fromNode: 'center',
      fromSide: 'right',
      toNode: `chapter-${key}`,
      toSide: 'left',
    });
  });
  const keyAtoms = ['1', '1.1', '2', '2.01', '3', '4.12', '5.4732', '6.54', '7'];
  keyAtoms.forEach((number, index) => {
    const x = -920 + (index % 3) * 460;
    const y = 780 + Math.floor(index / 3) * 220;
    nodes.push({
      id: `atom-${number.replace(/[.]/g, '-')}`,
      type: 'file',
      file: canvasMarkdownPath(atomNotePath(number)),
      x,
      y,
      width: 320,
      height: 180,
    });
    edges.push({
      id: `edge-key-${index}`,
      fromNode: 'center',
      fromSide: 'bottom',
      toNode: `atom-${number.replace(/[.]/g, '-')}`,
      toSide: 'top',
    });
  });
  return JSON.stringify({ nodes, edges }, null, 2);
}

function stampAtomTree(recordsByChapter) {
  const ordered = [];
  for (const chapterKey of ['1', '2', '3', '4', '5', '6', '7']) {
    ordered.push(...recordsByChapter.get(chapterKey));
  }
  ordered.push(...(recordsByChapter.get('supplement') || []));

  const start = Date.now() - ordered.length * 1000;
  ordered.forEach((record, index) => {
    const time = new Date(start + index * 1000);
    fs.utimesSync(atomBasePath(record.number), time, time);
  });
}

function main() {
  if (!fs.existsSync(epubPath)) {
    throw new Error(`EPUB not found: ${epubPath}`);
  }

  const existingSectionMap = loadExistingSectionMap();
  ensureDir(themeRoot);
  ensureDir(atomRoot);
  ensureDir(chapterRoot);
  ensureDir(footnoteRoot);
  ensureDir(sourceRoot);

  const { spine, metadata: sourceMetadata, manifest } = parseOpf(epubPath);
  const tocEntries = parseToc(epubPath);
  syncEpubImages(epubPath, manifest);
  const { records } = parsePropositionStream(epubPath, spine, existingSectionMap);
  const byNumber = new Map(records.map((item) => [item.number, item]));
  currentKnownNumbers = new Set(records.map((item) => item.number));
  for (const record of records) {
    record.bodyBlocks = (record.bodyBlocks || []).map((block) =>
      propositionLinkText(block, currentKnownNumbers),
    );
  }
  const footnotes = parseFootnotes(epubPath, spine, currentKnownNumbers);
  const footnoteByNumber = new Map(footnotes.map((item) => [item.number, item]));
  const nonAtomFootnoteSources = parseNonAtomFootnoteSources(epubPath, spine, tocEntries);
  const footnoteToRecords = new Map();
  for (const record of records) {
    for (const footnoteNumber of record.footnoteNumbers) {
      const list = footnoteToRecords.get(footnoteNumber) || [];
      list.push(record.number);
      footnoteToRecords.set(footnoteNumber, list);
    }
  }
  for (const footnote of footnotes) {
    footnote.sourceNumbers = [...new Set(footnoteToRecords.get(footnote.number) || [])].sort(
      compareNumbers,
    );
    footnote.sourceContexts = nonAtomFootnoteSources.get(footnote.number) || [];
  }
  const supplementRecords = records.filter((item) => item.chapterKey === 'supplement');
  const mainSequence = [];
  for (const chapterKey of ['1', '2', '3', '4', '5', '6', '7']) {
    mainSequence.push(...chapterSequence(chapterKey, records, byNumber));
  }
  const supplementSequence = chapterSequence('supplement', records, byNumber);
  const sequenceByChapter = new Map();
  for (const chapterKey of ['1', '2', '3', '4', '5', '6', '7']) {
    sequenceByChapter.set(chapterKey, mainSequence);
  }
  sequenceByChapter.set('supplement', supplementSequence);

  // Source note
  fs.writeFileSync(
    path.join(sourceRoot, '黄敏译本来源.md'),
    buildSourceNote(records, footnotes.length, tocEntries, sourceMetadata),
  );
  fs.writeFileSync(path.join(sourceRoot, '扉页.md'), buildFrontispieceNote());
  fs.writeFileSync(path.join(sourceRoot, '译后记.md'), buildAfterwordNote(epubPath));

  // Root page
  fs.writeFileSync(path.join(themeRoot, '逻辑哲学论.md'), buildRootPage(footnotes.length));

  // Atom notes
  for (const record of records) {
    const dir = atomBasePath(record.number);
    ensureDir(dir);
    const sequence =
      sequenceByChapter.get(record.chapterKey) || chapterSequence(record.chapterKey, records, byNumber);
    fs.writeFileSync(
      path.join(dir, `${record.number}.md`),
      buildNoteBody(record, records, byNumber, sequence, footnoteByNumber),
    );
  }

  // Footnotes
  fs.writeFileSync(path.join(footnoteRoot, '索引.md'), buildFootnoteIndexPage(footnotes));
  for (const footnote of footnotes) {
    fs.writeFileSync(footnoteFilePath(footnote.number), buildFootnoteNote(footnote, byNumber));
  }

  // Chapter pages
  for (const chapterKey of ['1', '2', '3', '4', '5', '6', '7']) {
    const chapterRecords = records.filter((item) => item.chapterKey === chapterKey);
    fs.writeFileSync(
      path.join(chapterRoot, `${chapterKey} ${chapterLabels[chapterKey]}.md`),
      buildChapterPage(chapterKey, chapterRecords, byNumber),
    );
  }

  // Supplement page and notes are preserved only when present in the source EPUB.
  if (supplementRecords.length) {
    const supplementLines = [];
    supplementLines.push('---');
    supplementLines.push('tags:');
    supplementLines.push('  - 逻辑哲学论');
    supplementLines.push('  - 补充引文');
    supplementLines.push('updated: 2026-05-02');
    supplementLines.push('---');
    supplementLines.push('');
    supplementLines.push('# 补充引文');
    supplementLines.push('');
    supplementLines.push(chapterSynopses.supplement);
    supplementLines.push('');
    for (const record of supplementRecords) {
      const label = record.title ? `${record.number} ${record.title}` : record.number;
      supplementLines.push(`- ${relLink(atomNotePath(record.number), label)}`);
    }
    fs.writeFileSync(path.join(supplementRoot, '补充引文.md'), supplementLines.join('\n'));
  }

  // Canvas
  fs.writeFileSync(path.join(themeRoot, '逻辑哲学论.canvas'), buildCanvas());

  // Make file-explorer ordering stable under modified-time sorting.
  stampAtomTree(sequenceByChapter);
}

main();
