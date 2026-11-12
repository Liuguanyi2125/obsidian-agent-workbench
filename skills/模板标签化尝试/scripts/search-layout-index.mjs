#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const skillRoot = path.resolve(__dirname, "..");
const defaultIndex = path.join(skillRoot, "assets", "indexes", "business-section.layout-index.json");
const defaultRegistry = path.join(skillRoot, "assets", "indexes", "library-registry.json");
const defaultExternalPreviewRoot =
  "/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/business-section";

const FAMILY_HINTS = [
  ["cover", 34, ["封面", "标题页", "开场", "主标题", "年度汇报"]],
  ["agenda", 34, ["目录", "议程", "大纲", "章节", "contents", "agenda"]],
  ["cover_section", 30, ["章节页", "过渡页", "分隔页", "part", "篇章"]],
  ["about_us", 38, ["关于我们", "公司介绍", "企业介绍", "品牌介绍", "我们是谁", "公司简介", "使命", "愿景"]],
  ["project_product_intro", 34, ["项目介绍", "产品介绍", "方案介绍", "功能", "卖点", "产品矩阵", "应用场景"]],
  ["ai_industry_report", 34, ["人工智能", "大模型", "智能制造", "机器人", "算法", "智能化", "ai"]],
  ["data_chart", 34, ["数据", "指标", "kpi", "图表", "趋势", "增长", "占比", "同比", "环比", "转化率"]],
  ["finance_data", 34, ["财务", "营收", "收入", "利润", "现金流", "成本", "预算", "费用", "毛利"]],
  ["strategy_report", 32, ["战略", "规划", "目标", "策略", "打法", "增长路径", "路线图"]],
  ["timeline_history", 38, ["时间线", "发展历程", "里程碑", "阶段", "年份", "历史", "大事记"]],
  ["service_system", 32, ["服务体系", "服务流程", "交付流程", "售后", "服务能力", "服务矩阵"]],
  ["production_operation", 32, ["生产", "运营", "制造", "工厂", "设备", "产线", "产能", "供应链"]],
  ["procurement", 36, ["采购", "供应商", "招采", "招标", "谈判", "合同", "物料"]],
  ["quality_inspection", 36, ["质量", "品控", "质检", "检测", "检验", "标准", "认证", "iso"]],
  ["team_member", 34, ["团队", "成员", "高管", "创始人", "负责人", "专家", "顾问"]],
  ["org_architecture", 34, ["组织架构", "架构图", "部门", "管理体系", "汇报关系", "矩阵"]],
  ["honors", 34, ["荣誉", "奖项", "证书", "资质", "认证", "专利"]],
  ["clients_partners", 34, ["客户", "伙伴", "合作伙伴", "合作案例", "案例", "logo墙", "客户墙"]],
  ["financing_plan", 38, ["融资", "投资", "估值", "资金用途", "股权", "商业计划书"]],
  ["social_value", 30, ["社会价值", "公益", "社会责任", "esg", "可持续", "环保"]],
  ["human_resources", 30, ["人力", "招聘", "人才", "培训", "绩效", "员工"]],
  ["closing", 34, ["谢谢", "感谢", "结尾", "联系方式", "q&a", "thanks"]],
];

function usage() {
  return `Usage:
  node search-layout-index.mjs "query text" [--top 8] [--family about_us]
  node search-layout-index.mjs "query text" --library ppt-resource-pack
  node search-layout-index.mjs --query "query text" --json
  node search-layout-index.mjs --list-libraries
  node search-layout-index.mjs --list-families

Options:
  --index <path>         Layout index JSON. Default: built-in business-section index.
  --library <name>       Resolve an index and preview root from the library registry.
  --registry <path>      Library registry JSON. Default: assets/indexes/library-registry.json.
  --top <number>         Number of candidates. Default: 8.
  --family <name>        Filter to one layout_family.
  --collection <text>    Filter by source collection / top-level folder.
  --deck <text>          Filter by deck id, name, or source path.
  --asset-kind <name>    Filter by asset_kind, such as layout_library or template_deck.
  --include-duplicates   Include byte-identical duplicate deck paths.
  --no-diversity         Keep raw score order instead of diversifying decks/layout variants.
  --warnings-free        Return only candidates whose capacity_match has no warnings.
  --preview-root <path>  Root for relative preview paths.
  --json                 Output JSON.
  --list-libraries       Print registered libraries and exit.
  --list-families        Print family counts and exit.
`;
}

function parseArgs(argv) {
  const args = {
    index: "",
    library: "",
    registry: defaultRegistry,
    top: 8,
    family: "",
    collection: "",
    deck: "",
    assetKind: "",
    includeDuplicates: false,
    diversity: true,
    warningsFree: false,
    previewRoot: "",
    json: false,
    listLibraries: false,
    listFamilies: false,
    queryParts: [],
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--index") {
      args.index = requireValue(argv, ++i, arg);
    } else if (arg === "--library") {
      args.library = requireValue(argv, ++i, arg);
    } else if (arg === "--registry") {
      args.registry = requireValue(argv, ++i, arg);
    } else if (arg === "--top") {
      args.top = Number(requireValue(argv, ++i, arg));
    } else if (arg === "--family") {
      args.family = requireValue(argv, ++i, arg);
    } else if (arg === "--collection") {
      args.collection = requireValue(argv, ++i, arg);
    } else if (arg === "--deck") {
      args.deck = requireValue(argv, ++i, arg);
    } else if (arg === "--asset-kind") {
      args.assetKind = requireValue(argv, ++i, arg);
    } else if (arg === "--include-duplicates") {
      args.includeDuplicates = true;
    } else if (arg === "--no-diversity") {
      args.diversity = false;
    } else if (arg === "--warnings-free") {
      args.warningsFree = true;
    } else if (arg === "--preview-root") {
      args.previewRoot = requireValue(argv, ++i, arg);
    } else if (arg === "--query") {
      args.queryParts.push(requireValue(argv, ++i, arg));
    } else if (arg === "--json") {
      args.json = true;
    } else if (arg === "--list-libraries") {
      args.listLibraries = true;
    } else if (arg === "--list-families") {
      args.listFamilies = true;
    } else if (arg === "--help" || arg === "-h") {
      console.log(usage());
      process.exit(0);
    } else if (arg.startsWith("--")) {
      throw new Error(`Unknown option: ${arg}`);
    } else {
      args.queryParts.push(arg);
    }
  }

  if (!Number.isFinite(args.top) || args.top <= 0) {
    throw new Error("--top must be a positive number");
  }
  args.top = Math.floor(args.top);
  args.query = args.queryParts.join(" ").trim();
  return args;
}

function requireValue(argv, index, flag) {
  const value = argv[index];
  if (!value || value.startsWith("--")) {
    throw new Error(`${flag} requires a value`);
  }
  return value;
}

function loadIndex(indexPath) {
  const resolved = path.resolve(indexPath);
  const raw = fs.readFileSync(resolved, "utf8");
  const data = JSON.parse(raw);
  let pages = Array.isArray(data) ? data : data.page_tags || data.pages || data.slides || [];
  if (!Array.isArray(pages) || pages.length === 0) {
    throw new Error(`No page records found in ${resolved}`);
  }
  if (!Array.isArray(data) && Array.isArray(data.decks)) {
    const decks = new Map(data.decks.map((deck) => [deck.deck_id, deck]));
    pages = pages.map((page) => {
      const deck = decks.get(page.deck_id) || {};
      return {
        ...page,
        deck_name: page.deck_name || deck.deck_name || deck.filename || "",
        source_pptx: page.source_pptx || deck.absolute_path || "",
        relative_path: page.relative_path || page.deck_relative_path || deck.relative_path || "",
        collection: page.collection || deck.collection || "",
        asset_kind: page.asset_kind || deck.asset_kind || "",
        deck_preview: page.deck_preview || deck.preview || "",
        preview_kind: page.preview_kind || deck.preview_kind || "",
        theme_colors: page.theme_colors || deck.theme_colors || {},
        theme_fonts: page.theme_fonts || deck.theme_fonts || {},
        aspect_label: page.aspect_label || deck.aspect_label || "",
        is_duplicate_deck: page.is_duplicate_deck ?? deck.is_duplicate ?? false,
        duplicate_of_deck_id: page.duplicate_of_deck_id || deck.duplicate_of_deck_id || "",
      };
    });
  }
  return { indexPath: resolved, data, pages };
}

function loadRegistry(registryPath) {
  const resolved = path.resolve(registryPath);
  const raw = fs.readFileSync(resolved, "utf8");
  const data = JSON.parse(raw);
  const libraries = data.libraries || data;
  if (!libraries || typeof libraries !== "object" || Array.isArray(libraries)) {
    throw new Error(`No libraries found in ${resolved}`);
  }
  return { registryPath: resolved, data, libraries };
}

function resolveLibrary(args) {
  if (args.index) {
    return { index: path.resolve(args.index), previewRoot: args.previewRoot, library: "" };
  }
  if (!args.library) {
    return { index: defaultIndex, previewRoot: args.previewRoot, library: "business-section" };
  }
  const { registryPath, libraries } = loadRegistry(args.registry);
  const config = libraries[args.library];
  if (!config) {
    throw new Error(`Unknown library '${args.library}' in ${registryPath}`);
  }
  const registryDir = path.dirname(registryPath);
  const index = path.isAbsolute(config.index) ? config.index : path.resolve(registryDir, config.index);
  const configuredPreview = config.preview_root || config.previewRoot || "";
  const previewRoot = args.previewRoot || (path.isAbsolute(configuredPreview)
    ? configuredPreview
    : configuredPreview
      ? path.resolve(registryDir, configuredPreview)
      : "");
  return { index, previewRoot, library: args.library, config };
}

function normalize(value) {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.map(normalize).join(" ");
  if (typeof value === "object") return Object.values(value).map(normalize).join(" ");
  return String(value).toLowerCase();
}

function asciiWordPattern(word) {
  return new RegExp(`(^|[^a-z0-9])${escapeRegExp(word.toLowerCase())}([^a-z0-9]|$)`, "i");
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function includesToken(haystack, token) {
  if (!token) return false;
  const lower = token.toLowerCase();
  if (/^[a-z0-9][a-z0-9_-]*$/i.test(lower) && lower.length <= 4) {
    return asciiWordPattern(lower).test(haystack);
  }
  return haystack.includes(lower);
}

function queryTokens(query) {
  const lower = query.toLowerCase();
  const raw = lower
    .split(/[\s,，。.;；:：、/\\|()[\]{}<>《》"'“”‘’!?！？+-]+/u)
    .map((item) => item.trim())
    .filter((item) => item.length >= 2);

  const cjk = lower.match(/[\p{Script=Han}]{2,}/gu) || [];
  const grams = [];
  for (const seq of cjk) {
    const max = Math.min(6, seq.length);
    for (let size = 2; size <= max; size += 1) {
      for (let i = 0; i <= seq.length - size; i += 1) {
        grams.push(seq.slice(i, i + size));
      }
    }
  }

  return unique([...raw, ...grams]).slice(0, 180);
}

function unique(items) {
  return Array.from(new Set(items.filter(Boolean)));
}

function familyHints(query) {
  const lower = query.toLowerCase();
  const hints = new Map();
  const addHint = (family, weight, matched) => {
    const current = hints.get(family) || { family, weight: 0, matched: [] };
    current.weight += weight;
    current.matched = unique([...current.matched, ...matched]);
    hints.set(family, current);
  };

  for (const [family, weight, keywords] of FAMILY_HINTS) {
    const matched = keywords.filter((keyword) => {
      const token = keyword.toLowerCase();
      if (/^[a-z0-9][a-z0-9_-]*$/i.test(token)) {
        return asciiWordPattern(token).test(lower);
      }
      return lower.includes(token);
    });
    if (matched.length) {
      addHint(family, weight, matched);
    }
  }

  if (/(19|20)\d{2}/.test(query)) {
    addHint("timeline_history", 22, ["year"]);
  }
  if (/[0-9０-９]+(\s?%|%|万|亿|元|人|家|次|项|个)?/.test(query)) {
    addHint("data_chart", 12, ["number"]);
  }
  return Array.from(hints.values());
}

function parseSmallCount(rawValue) {
  const raw = String(rawValue || "").trim().replace(/[０-９]/g, (item) => String(item.charCodeAt(0) - 0xff10));
  if (/^\d{1,2}$/.test(raw)) {
    const value = Number(raw);
    return value >= 1 && value <= 20 ? value : 0;
  }
  const digits = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9 };
  if (raw === "十") return 10;
  if (raw.length === 1 && digits[raw]) return digits[raw];
  const tenIndex = raw.indexOf("十");
  if (tenIndex >= 0) {
    const tens = tenIndex === 0 ? 1 : digits[raw.slice(0, tenIndex)] || 0;
    const ones = tenIndex === raw.length - 1 ? 0 : digits[raw.slice(tenIndex + 1)] || 0;
    const value = tens * 10 + ones;
    return value >= 1 && value <= 20 ? value : 0;
  }
  return 0;
}

function firstRequestedCount(query, expressions) {
  const normalized = String(query || "").replace(/[０-９]/g, (item) => String(item.charCodeAt(0) - 0xff10));
  for (const expression of expressions) {
    const match = normalized.match(expression);
    const value = parseSmallCount(match?.[1]);
    if (value) return value;
  }
  return 0;
}

function requestedCapacity(query) {
  const count = "([0-9]{1,2}|[一二两三四五六七八九十]{1,3})";
  const normalized = String(query || "").toLowerCase();
  const requestedChartSeries = /双\s*(?:折线|线)|dual\s*line/i.test(normalized)
    ? 2
    : firstRequestedCount(query, [
      new RegExp(`${count}\\s*(?:条|组|个)?\\s*(?:数据)?\\s*(?:折线|曲线|系列|series)`, "i"),
    ]);
  return {
    years: firstRequestedCount(query, [
      new RegExp(`(?:近|最近|过去|未来)?\\s*${count}\\s*(?:个)?\\s*(?:年度|年份)`),
      new RegExp(`(?:近|最近|过去|未来)?\\s*${count}\\s*年\\s*(?:营业收入|销售收入|营收|利润|财务|经营|数据|趋势|走势|变化|对比|增长|发展|历程)`),
    ]),
    people: firstRequestedCount(query, [
      new RegExp(`${count}\\s*(?:名|位|个)?\\s*(?:核心|主要|关键|团队)?\\s*(?:团队)?\\s*(?:成员|人物|员工|高管|专家|人)(?!民)`),
    ]),
    items: firstRequestedCount(query, [
      new RegExp(`${count}\\s*(?:个|项|组)?\\s*(?:核心)?\\s*(?:指标|数字|数据点|要点|节点|步骤|模块|卡片|内容块)`),
    ]),
    item_kind: /指标|数字|数据点|核心数据|关键数据/.test(normalized) ? "metric" : "",
    about_us: /关于我们|公司介绍|企业介绍|品牌介绍|公司简介/.test(normalized),
    chart_type: /折线图|折线|曲线图|line\s*chart/.test(normalized)
      ? "line"
      : /柱形图|柱状图|条形图|bar\s*chart|column\s*chart/.test(normalized)
        ? "bar"
        : /饼图|pie\s*chart/.test(normalized)
          ? "pie"
          : "",
    chart_series: requestedChartSeries,
    trend: /趋势|走势|变化|增长|对比/.test(normalized),
    revenue: /营收|营业收入|销售收入|收入/.test(normalized),
    profit: /利润|盈利|毛利/.test(normalized),
  };
}

function explicitCounts(text, suffix) {
  const expression = new RegExp(`([0-9]{1,2}|[一二两三四五六七八九十]{1,3})\\s*${suffix}`, "giu");
  const values = [];
  for (const match of String(text || "").matchAll(expression)) {
    const value = parseSmallCount(match[1]);
    if (value) values.push(value);
  }
  return unique(values);
}

function pageCapacity(page) {
  const visible = String(page.visible_text || page.visible_text_sample || "");
  const stats = page.stats || {};
  const chartDetails = Array.isArray(page.chart_details) ? page.chart_details : [];
  const chartSeriesNames = unique(chartDetails.flatMap((detail) => detail.series_names || []));
  const chartCategoryLabels = unique(chartDetails.flatMap((detail) => detail.category_labels || []));
  const chartSemanticText = [...chartSeriesNames, ...chartCategoryLabels].join("\n");
  const titleAndText = `${page.title_guess || ""}\n${visible}\n${chartSemanticText}`;
  const uniqueYears = unique(titleAndText.match(/(?:19|20)\d{2}/g) || []);
  const explicitPeople = explicitCounts(
    titleAndText,
    "(?:位|名|人)\\s*(?:人物|成员|团队|介绍)",
  );
  const explicitItems = explicitCounts(
    titleAndText,
    "(?:个|项|组)?\\s*(?:核心)?\\s*(?:指标|数字|数据点|要点|节点|步骤|模块|卡片)",
  );
  const metricLabels = unique(
    titleAndText.match(
      /(?:成立时间|成立年份|公司地址|总部地址|团队规模|员工人数|客户数量|服务客户|覆盖国家|覆盖地区|市场份额|营业收入|销售收入|营收|净利润|利润|融资金额|公司估值|门店数量|项目数量|累计项目|专利数量|用户数量|用户规模|增长率|转化率|满意度|复购率)/giu,
    ) || [],
  );
  const personSemantics = /人物介绍|团队介绍|团队成员展示|成员介绍|姓名|职位|岗位|ceo|总监|经理|创始人|专家/i.test(titleAndText);
  const roleMatches = titleAndText.match(/(?:首席|总监|经理|工程师|设计师|科学家|架构师|专家|主管|负责人|创始人|CEO|CTO|CFO|COO)/giu) || [];
  const genericSeries = unique(titleAndText.match(/(?:系列|series)\s*[1-9]\d*/giu) || []);
  const chartTypes = unique([
    ...(Array.isArray(page.chart_types) ? page.chart_types : []),
    ...(Array.isArray(stats.chart_types) ? stats.chart_types : []),
    ...chartDetails.flatMap((detail) => Array.isArray(detail.types) ? detail.types : []),
  ]);
  const chartTypeSeriesMax = {};
  for (const detail of chartDetails) {
    for (const [chartType, rawCount] of Object.entries(detail.type_series_counts || {})) {
      chartTypeSeriesMax[chartType] = Math.max(Number(rawCount || 0), Number(chartTypeSeriesMax[chartType] || 0));
    }
  }
  return {
    distinct_years: uniqueYears.length,
    years: uniqueYears,
    explicit_people: explicitPeople,
    inferred_people: explicitPeople[0] || (personSemantics ? Number(stats.image_count || stats.group_count || 0) : 0),
    person_semantics: personSemantics,
    role_mentions: roleMatches.length,
    generic_series_count: genericSeries.length,
    chart_types: chartTypes,
    chart_type_series_max: chartTypeSeriesMax,
    chart_series_names: chartSeriesNames,
    chart_category_labels: chartCategoryLabels,
    explicit_items: explicitItems,
    metric_items: metricLabels.length,
    metric_labels: metricLabels,
    about_us_semantics: page.layout_family === "about_us"
      || /关于我们|公司介绍|企业介绍|品牌介绍|公司简介|about us|company profile/i.test(titleAndText),
    meaningful_text_blocks: Number(stats.meaningful_text_count || stats.text_count || 0),
    images: Number(stats.image_count || 0),
    groups: Number(stats.group_count || 0),
    charts: Number(stats.chart_count || 0),
    tables: Number(stats.table_count || 0),
    maximum_image_coverage: Number(stats.max_image_coverage || 0),
  };
}

function scoreCapacity(page, requested) {
  const observed = pageCapacity(page);
  const candidateText = [
    page.visible_text || page.visible_text_sample || "",
    page.title_guess || "",
    observed.chart_series_names,
    observed.chart_category_labels,
  ].flat().join("\n");
  const adaptableDualSeries = Boolean(
    requested.years
    && observed.distinct_years === requested.years
    && observed.charts > 0
    && (
      requested.chart_type
        ? Number(observed.chart_type_series_max[requested.chart_type] || 0) >= (requested.chart_series || 2)
        : observed.generic_series_count >= 2 || Number(page.chart_series_max || 0) >= 2
    )
  );
  let score = 0;
  const reasons = [];
  const warnings = [];

  if (requested.about_us) {
    if (observed.about_us_semantics) {
      score += 30;
      reasons.push("about-us/company-introduction semantics");
    } else {
      score -= 52;
      warnings.push("no about-us/company-introduction semantics detected");
    }
  }

  if (requested.chart_type) {
    const relevantSeries = Number(observed.chart_type_series_max[requested.chart_type] || 0);
    if (observed.chart_types.includes(requested.chart_type)) {
      score += 54;
      reasons.push(`${requested.chart_type} chart detected`);
      if (requested.chart_series) {
        if (relevantSeries === requested.chart_series) {
          score += 64;
          reasons.push(`exact ${relevantSeries}-${requested.chart_type}-series capacity`);
        } else if (relevantSeries > requested.chart_series) {
          score += 12;
          warnings.push(`${relevantSeries} ${requested.chart_type} series detected; requested exactly ${requested.chart_series}`);
        } else {
          score -= 48;
          warnings.push(`only ${relevantSeries}/${requested.chart_series} ${requested.chart_type} series detected`);
        }
      }
      const otherChartTypes = observed.chart_types.filter((chartType) => chartType !== requested.chart_type);
      if (requested.chart_series && otherChartTypes.length) {
        score -= 20;
        warnings.push(`additional chart types detected: ${otherChartTypes.join("/")}`);
      }
    } else {
      score -= 72;
      warnings.push(`requested ${requested.chart_type} chart but detected ${observed.chart_types.join("/") || "no typed chart"}`);
    }
  }

  if (requested.years) {
    if (observed.distinct_years === requested.years) {
      score += 48;
      reasons.push(`exact ${requested.years}-year capacity`);
    } else if (observed.distinct_years > requested.years) {
      score += Math.max(22, 40 - (observed.distinct_years - requested.years) * 3);
      reasons.push(`${observed.distinct_years}-year capacity`);
    } else if (observed.distinct_years > 0) {
      score -= 18 + (requested.years - observed.distinct_years) * 9;
      warnings.push(`only ${observed.distinct_years}/${requested.years} distinct years detected`);
    } else {
      score -= 42;
      warnings.push(`no explicit years detected for ${requested.years}-year request`);
    }
    if (/趋势|走势|变化|增长|对比/.test(candidateText)) {
      score += 10;
    }
    if (/趋势|走势|变化|增长|对比/.test(String(page.query_tags || "")) && observed.charts > 0) {
      score += 8;
    }
  }

  if (requested.trend && (requested.years || requested.revenue || requested.profit)) {
    if (observed.charts > 0) {
      score += 34;
      reasons.push("native chart for trend request");
    } else if (observed.tables > 0) {
      score += 16;
      reasons.push("table capacity for trend request");
    } else {
      score -= 30;
      warnings.push("trend request but no native chart/table detected");
    }
  }

  if (requested.revenue) {
    if (/营收|营业收入|销售收入|总收入|(?:^|\n)收入(?:\n|$)/.test(candidateText)) {
      score += 22;
      reasons.push("revenue field detected");
    } else if (adaptableDualSeries) {
      score += 10;
      reasons.push("generic chart series can be renamed to revenue");
    } else {
      score -= 30;
      warnings.push("no revenue field detected");
    }
  }

  if (requested.profit) {
    if (/利润|盈利|毛利/.test(candidateText)) {
      score += 22;
      reasons.push("profit field detected");
    } else if (adaptableDualSeries) {
      score += 10;
      reasons.push("generic chart series can be renamed to profit");
    } else {
      score -= 30;
      warnings.push("no profit field detected");
    }
  }
  if (requested.revenue && requested.profit && adaptableDualSeries) {
    score += 40;
    reasons.push("exact-period dual-series chart capacity");
  }

  if (requested.people) {
    if (observed.explicit_people.includes(requested.people)) {
      score += 72;
      reasons.push(`exact ${requested.people}-person layout`);
    } else if (observed.inferred_people === requested.people) {
      score += 34;
      reasons.push(`inferred ${requested.people}-person capacity`);
    } else if (observed.inferred_people > requested.people) {
      score += Math.max(4, 24 - (observed.inferred_people - requested.people) * 5);
      warnings.push(`${observed.inferred_people} person/image slots may need reduction`);
    } else if (observed.inferred_people > 0) {
      score -= 24 + (requested.people - observed.inferred_people) * 8;
      warnings.push(`only ${observed.inferred_people}/${requested.people} person slots inferred`);
    } else {
      score -= 48;
      warnings.push(`no person-card structure detected for ${requested.people}-person request`);
    }
    if (observed.person_semantics) {
      score += 18;
    } else {
      score -= 24;
      warnings.push("team keyword found without person/name/role semantics");
    }
    if (observed.meaningful_text_blocks < requested.people * 2) {
      score -= 34;
      warnings.push("too few text blocks for names and roles");
    }
    if (observed.role_mentions >= requested.people) {
      score += 16;
      reasons.push(`${observed.role_mentions} role labels detected`);
    } else if (observed.explicit_people.includes(requested.people)) {
      warnings.push(`only ${observed.role_mentions}/${requested.people} role labels detected`);
    }
    if (observed.images >= requested.people && observed.images <= requested.people + 1) {
      score += 12;
      reasons.push(`${observed.images} image slots for ${requested.people} people`);
    } else if (observed.images < requested.people) {
      score -= 34;
      warnings.push(`only ${observed.images}/${requested.people} image slots detected`);
    } else if (observed.images > requested.people + 2) {
      score -= 24;
      warnings.push(`${observed.images} images may not be a ${requested.people}-person layout`);
    }
    if (observed.tables > 0 && observed.maximum_image_coverage < 0.01) {
      score -= 38;
      warnings.push("table/icon-heavy page has no reliable portrait-image evidence");
    }
  }

  if (requested.items) {
    const inferredItems = requested.item_kind === "metric" ? observed.metric_items : 0;
    const observedItemCounts = requested.item_kind === "metric"
      ? (inferredItems ? [inferredItems] : [])
      : unique([...observed.explicit_items, ...(inferredItems ? [inferredItems] : [])]);
    const exact = observedItemCounts.includes(requested.items);
    if (exact) {
      score += requested.item_kind === "metric" ? 64 : 28;
      reasons.push(`exact ${requested.items}-${requested.item_kind || "item"} structure`);
    } else if (observedItemCounts.length) {
      const closest = Math.min(...observedItemCounts.map((value) => Math.abs(value - requested.items)));
      score += Math.max(-24, 12 - closest * 12);
      warnings.push(`detected item capacity ${observedItemCounts.join("/")}, requested ${requested.items}`);
    } else {
      score -= requested.item_kind === "metric" ? 42 : 18;
      warnings.push(`no reliable ${requested.items}-${requested.item_kind || "item"} capacity detected`);
    }
  }

  return { score, reasons, warnings, requested, observed };
}

function compactPageText(page) {
  return {
    family: normalize(page.layout_family),
    type: normalize(page.layout_type),
    section: normalize(page.section),
    title: normalize(page.title_guess),
    tags: normalize(page.query_tags),
    pattern: normalize(page.content_pattern),
    bestFor: normalize(page.best_for),
    badFor: normalize(page.bad_for),
    rewrite: normalize(page.rewrite_hint),
    style: normalize(page.style),
    visuals: normalize(page.visual_slots),
    sample: normalize(page.visible_text_sample || page.visible_text),
    density: normalize(page.density),
    source: normalize([
      page.deck_id,
      page.deck_name,
      page.source_pptx,
      page.source_path,
      page.relative_path,
      page.collection,
      page.asset_kind,
      page.theme_colors,
      page.theme_fonts,
      page.aspect_label,
      page.editability,
    ]),
  };
}

function scorePage(page, query, tokens, hints, capacity, args) {
  if (!args.includeDuplicates && page.is_duplicate_deck) {
    return null;
  }
  if (args.family && page.layout_family !== args.family) {
    return null;
  }
  if (args.collection && !normalize(page.collection).includes(normalize(args.collection))) {
    return null;
  }
  if (args.assetKind && normalize(page.asset_kind) !== normalize(args.assetKind)) {
    return null;
  }
  if (args.deck) {
    const deckText = normalize([
      page.deck_id,
      page.deck_name,
      page.source_pptx,
      page.source_path,
      page.relative_path,
    ]);
    if (!deckText.includes(normalize(args.deck))) return null;
  }

  const text = compactPageText(page);
  let score = 0;
  const reasons = [];

  for (const hint of hints) {
    if (page.layout_family === hint.family) {
      score += hint.weight;
      reasons.push(`family:${hint.family}(${hint.matched.slice(0, 3).join("/")})`);
    } else if (includesToken(text.tags, hint.family) || includesToken(text.type, hint.family)) {
      score += Math.round(hint.weight * 0.35);
    }
  }

  const exactQuery = normalize(query);
  const combinedImportant = [text.family, text.type, text.section, text.tags, text.pattern, text.bestFor, text.source].join(" ");
  if (exactQuery.length >= 4 && combinedImportant.includes(exactQuery)) {
    score += 28;
    reasons.push("exact phrase");
  }

  let tokenHits = 0;
  for (const token of tokens) {
    let tokenScore = 0;
    if (includesToken(text.tags, token)) tokenScore += 8;
    if (includesToken(text.type, token)) tokenScore += 7;
    if (includesToken(text.section, token)) tokenScore += 6;
    if (includesToken(text.pattern, token)) tokenScore += 6;
    if (includesToken(text.bestFor, token)) tokenScore += 5;
    if (includesToken(text.title, token)) tokenScore += 3;
    if (includesToken(text.sample, token)) tokenScore += 2;
    if (includesToken(text.style, token)) tokenScore += 1;
    if (includesToken(text.source, token)) tokenScore += 4;
    if (tokenScore > 0) {
      tokenHits += 1;
      score += Math.min(tokenScore, 14);
    }
  }
  if (tokenHits) {
    reasons.push(`${tokenHits} token hits`);
  }

  const stats = page.stats || {};
  const numberCount = stats.number_token_count || 0;
  const textCount = stats.meaningful_text_count || stats.text_count || 0;
  const queryHasYear = /(19|20)\d{2}/.test(query);
  const queryHasManyNumbers = (query.match(/[0-9０-９]+/g) || []).length >= 3;
  const queryLooksLong = query.length > 180 || /长文|大段|很多文字|详细说明/.test(query);

  if (queryHasYear && page.layout_family === "timeline_history") {
    score += 20;
    reasons.push("year timeline");
  }
  if (queryHasManyNumbers && numberCount >= 3) {
    score += 12;
    reasons.push("number capacity");
  }
  if (queryLooksLong && ["cover", "cover_section", "closing"].includes(page.layout_family)) {
    score -= 24;
    reasons.push("long text risk");
  }
  if (queryLooksLong && ["data_chart", "project_product_intro", "service_system", "strategy_report"].includes(page.layout_family)) {
    score += 6;
  }
  if (/对比|左右|差异|before|after|前后/i.test(query) && /对比|左右|并列|差异/.test(text.pattern + text.type + text.bestFor)) {
    score += 14;
    reasons.push("comparison structure");
  }
  if (/流程|步骤|路径|机制|闭环/.test(query) && /流程|步骤|路径|机制|闭环/.test(text.pattern + text.type + text.bestFor)) {
    score += 14;
    reasons.push("process structure");
  }
  if (page.tag_confidence === "high") score += 3;
  if (page.tag_confidence === "low") score -= 6;
  if (args.family) score += 8;

  const capacityMatch = scoreCapacity(page, capacity);
  score += capacityMatch.score;
  reasons.push(...capacityMatch.reasons);

  if (score <= 0) {
    return null;
  }

  return {
    page,
    score,
    reasons: unique(reasons).slice(0, 5),
    capacityMatch,
  };
}

function layoutSignature(page) {
  const stats = page.stats || {};
  const sample = normalize(page.visible_text || page.visible_text_sample || "").slice(0, 600);
  return normalize([
    page.layout_family,
    page.layout_type,
    page.title_guess,
    page.content_pattern,
    sample,
    stats.meaningful_text_count,
    stats.shape_count,
    stats.image_count,
    stats.chart_count,
    stats.table_count,
    stats.group_count,
  ]);
}

function semanticSignature(page) {
  const stats = page.stats || {};
  return normalize([
    page.layout_family,
    page.layout_type,
    page.title_guess,
    page.content_pattern,
    page.visible_text || page.visible_text_sample || "",
    stats.meaningful_text_count,
    stats.image_count,
    stats.chart_count,
    stats.table_count,
  ]);
}

function textSignature(page) {
  return normalize([page.title_guess, page.visible_text || page.visible_text_sample || ""]);
}

function diversifyMatches(matches, top, args) {
  if (!args.diversity || args.deck) return matches.slice(0, top);
  const remaining = matches.slice();
  const selected = [];
  const deckCounts = new Map();
  const signatureCounts = new Map();
  const semanticCounts = new Map();
  const textCounts = new Map();
  const sourceVariantCounts = new Map();

  while (selected.length < top && remaining.length) {
    const unseenText = remaining.filter((match) => {
      const signature = textSignature(match.page);
      return !signature || !textCounts.has(signature);
    });
    if (selected.length && !unseenText.length) break;
    const unseenSemantic = unseenText.filter((match) => !semanticCounts.has(semanticSignature(match.page)));
    const pool = unseenSemantic.length ? unseenSemantic : unseenText.length ? unseenText : remaining;
    let bestMatch = pool[0];
    let bestAdjusted = Number.NEGATIVE_INFINITY;
    for (const match of pool) {
      const page = match.page;
      const slideKey = page.slide_id || `${page.deck_id || page.source_pptx}:${page.source_slide || page.template_page}`;
      const deckKey = page.deck_id || page.source_pptx || slideKey;
      const signature = layoutSignature(page);
      const semantic = semanticSignature(page);
      const textKey = textSignature(page);
      const capacityWarnings = match.capacityMatch?.warnings?.length || 0;
      const sourceVariant = `${path.basename(page.source_pptx || "").replace(/(?:深蓝|深青|蓝金|紫金|红金|商务蓝|红色|土豪金|灰黑|灰绿色|亮紫色|碧玉青|丹枫红|东方蓝|菖蒲紫|锦茵绿)/giu, "配色")}::${signature}`;
      const adjusted = match.score
        - (deckCounts.get(deckKey) || 0) * 25
        - (signatureCounts.get(signature) || 0) * 38
        - (semanticCounts.get(semantic) || 0) * 75
        - (textCounts.get(textKey) || 0) * 75
        - (sourceVariantCounts.get(sourceVariant) || 0) * 75
        - capacityWarnings * 26;
      if (adjusted > bestAdjusted) {
        bestAdjusted = adjusted;
        bestMatch = match;
      }
    }
    const bestIndex = remaining.indexOf(bestMatch);
    const [chosen] = remaining.splice(bestIndex, 1);
    chosen.diversityAdjustedScore = bestAdjusted;
    selected.push(chosen);
    const page = chosen.page;
    const slideKey = page.slide_id || `${page.deck_id || page.source_pptx}:${page.source_slide || page.template_page}`;
    const deckKey = page.deck_id || page.source_pptx || slideKey;
    const signature = layoutSignature(page);
    const semantic = semanticSignature(page);
    const textKey = textSignature(page);
    const sourceVariant = `${path.basename(page.source_pptx || "").replace(/(?:深蓝|深青|蓝金|紫金|红金|商务蓝|红色|土豪金|灰黑|灰绿色|亮紫色|碧玉青|丹枫红|东方蓝|菖蒲紫|锦茵绿)/giu, "配色")}::${signature}`;
    deckCounts.set(deckKey, (deckCounts.get(deckKey) || 0) + 1);
    signatureCounts.set(signature, (signatureCounts.get(signature) || 0) + 1);
    semanticCounts.set(semantic, (semanticCounts.get(semantic) || 0) + 1);
    textCounts.set(textKey, (textCounts.get(textKey) || 0) + 1);
    sourceVariantCounts.set(sourceVariant, (sourceVariantCounts.get(sourceVariant) || 0) + 1);
  }
  return selected;
}

function resolvePreview(page, indexPath, previewRoot) {
  const exactRoots = unique([
    previewRoot ? path.resolve(previewRoot) : "",
    path.dirname(indexPath),
  ]);
  if (page.slide_id) {
    for (const root of exactRoots) {
      const exact = path.join(root, "previews", "slides", `${page.slide_id}.png`);
      if (fs.existsSync(exact)) return exact;
    }
  }
  const preview = page.preview || page.page_preview || page.deck_preview || "";
  if (!preview) return "";
  if (path.isAbsolute(preview)) return preview;

  const roots = unique([
    previewRoot ? path.resolve(previewRoot) : "",
    path.dirname(indexPath),
    defaultExternalPreviewRoot,
  ]);
  for (const root of roots) {
    const candidate = path.join(root, preview);
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return path.join(roots[0] || path.dirname(indexPath), preview);
}

function compactThemeFonts(value) {
  const fonts = value && typeof value === "object" ? value : {};
  const compactRole = (role) => {
    const item = fonts[role] && typeof fonts[role] === "object" ? fonts[role] : {};
    return {
      latin: item.latin || "",
      east_asian: item.ea || item.east_asian || "",
      complex_script: item.cs || item.complex_script || "",
    };
  };
  return { major: compactRole("major"), minor: compactRole("minor") };
}

function familyCounts(pages) {
  const counts = new Map();
  for (const page of pages) {
    counts.set(page.layout_family, (counts.get(page.layout_family) || 0) + 1);
  }
  return Array.from(counts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

function toResult(match, args, indexPath) {
  const page = match.page;
  const previewPath = resolvePreview(page, indexPath, args.previewRoot);
  const exactPreview = Boolean(
    page.slide_id
    && path.basename(previewPath) === `${page.slide_id}.png`
    && path.basename(path.dirname(previewPath)) === "slides"
  );
  return {
    score: Number(match.score.toFixed(1)),
    selection_score: Number((match.diversityAdjustedScore ?? match.score).toFixed(1)),
    reasons: match.reasons,
    template_page: page.template_page,
    source_slide: page.source_slide,
    slide_id: page.slide_id || "",
    deck_id: page.deck_id || "",
    deck_name: page.deck_name || "",
    source_pptx: page.source_pptx || page.source_path || "",
    relative_path: page.relative_path || "",
    collection: page.collection || "",
    asset_kind: page.asset_kind || "",
    aspect_label: page.aspect_label || "",
    editability: page.editability || "",
    theme_colors: page.theme_colors || {},
    theme_fonts: compactThemeFonts(page.theme_fonts),
    preview_kind: exactPreview ? "libreoffice_exact_slide" : page.preview_kind || "",
    preview_path: previewPath,
    section: page.section,
    layout_family: page.layout_family,
    layout_type: page.layout_type,
    title_guess: page.title_guess,
    content_pattern: page.content_pattern,
    text_capacity: page.text_capacity,
    best_for: page.best_for,
    bad_for: page.bad_for,
    rewrite_hint: page.rewrite_hint,
    risk: page.risk,
    tag_confidence: page.tag_confidence,
    capacity_match: Object.values(match.capacityMatch.requested).some(Boolean)
      ? match.capacityMatch
      : {},
  };
}

function displayValue(value) {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.map(displayValue).join("; ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function mdCell(value) {
  return displayValue(value)
    .replace(/\|/g, "\\|")
    .replace(/\s+/g, " ")
    .trim();
}

function printMarkdown(results, analysis) {
  console.log(`# PPT Layout Candidates`);
  console.log("");
  console.log(`Query: ${analysis.query}`);
  console.log(`Family hints: ${analysis.family_hints.length ? analysis.family_hints.map((h) => h.family).join(", ") : "none"}`);
  console.log("");
  console.log("| Rank | Score | Deck | Slide | Family | Layout | Why | Preview |");
  console.log("|---:|---:|---|---:|---|---|---|---|");
  results.forEach((item, index) => {
    console.log(
      `| ${index + 1} | ${item.selection_score} | ${mdCell(item.deck_name || item.deck_id || analysis.library)} | ${item.source_slide} | ${mdCell(item.layout_family)} | ${mdCell(item.layout_type)} | ${mdCell(item.reasons.join(", "))} | ${mdCell(item.preview_path)} |`,
    );
  });
  console.log("");
  console.log("## Notes");
  for (const item of results.slice(0, 5)) {
    const source = item.source_pptx ? ` Source: ${item.source_pptx}#slide=${item.source_slide}.` : "";
    console.log(`- ${item.deck_name || item.deck_id || "Template"} slide ${item.source_slide}: ${item.best_for} Rewrite: ${item.rewrite_hint} Risk: ${item.risk}.${source}`);
  }
}

function main() {
  const args = parseArgs(process.argv.slice(2));

  if (args.listLibraries) {
    const { registryPath, libraries } = loadRegistry(args.registry);
    const rows = Object.entries(libraries).map(([name, config]) => ({ name, ...config }));
    if (args.json) {
      console.log(JSON.stringify({ registry: registryPath, libraries: rows }, null, 2));
    } else {
      for (const row of rows) {
        console.log(`${row.name}\t${row.title || row.name}\t${row.index || ""}`);
      }
    }
    return;
  }

  const resolvedLibrary = resolveLibrary(args);
  args.previewRoot = resolvedLibrary.previewRoot;
  const { indexPath, data, pages } = loadIndex(resolvedLibrary.index);

  if (args.listFamilies) {
    const rows = familyCounts(pages);
    if (args.json) {
      console.log(JSON.stringify({ index: indexPath, counts: Object.fromEntries(rows) }, null, 2));
    } else {
      for (const [family, count] of rows) {
        console.log(`${family}\t${count}`);
      }
    }
    return;
  }

  if (!args.query) {
    throw new Error(`Missing query.\n${usage()}`);
  }

  const tokens = queryTokens(args.query);
  const hints = familyHints(args.query);
  const capacity = requestedCapacity(args.query);
  const rankedMatches = pages
    .map((page) => scorePage(page, args.query, tokens, hints, capacity, args))
    .filter(Boolean)
    .filter((match) => !args.warningsFree || match.capacityMatch.warnings.length === 0)
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      const deckCompare = normalize(a.page.deck_id || a.page.deck_name).localeCompare(normalize(b.page.deck_id || b.page.deck_name));
      if (deckCompare) return deckCompare;
      return Number(a.page.source_slide || a.page.template_page || 0) - Number(b.page.source_slide || b.page.template_page || 0);
    });
  const matches = diversifyMatches(rankedMatches, args.top, args);

  const analysis = {
    query: args.query,
    index: indexPath,
    library: resolvedLibrary.library,
    source_pptx: data.source_pptx || "",
    source_root: data.source_root || resolvedLibrary.config?.source_root || "",
    page_numbering_rule: data.page_numbering_rule || "",
    family_filter: args.family || "",
    collection_filter: args.collection || "",
    deck_filter: args.deck || "",
    asset_kind_filter: args.assetKind || "",
    family_hints: hints,
    token_count: tokens.length,
    requested_capacity: capacity,
    diversity: args.diversity && !args.deck,
    warnings_free: args.warningsFree,
  };
  const results = matches.map((match, index) => ({ rank: index + 1, ...toResult(match, args, indexPath) }));

  if (args.json) {
    console.log(JSON.stringify({ analysis, results }, null, 2));
  } else {
    printMarkdown(results, analysis);
  }
}

try {
  main();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
