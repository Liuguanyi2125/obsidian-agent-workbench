#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const SOURCE_ROOT = path.join(ROOT, "outputs/elevenlabs/luoyao-s89-video-pdf-20260427");
const TRANSCRIPT_DIR = path.join(SOURCE_ROOT, "transcripts");
const PDF_DIR = path.join(SOURCE_ROOT, "pdfs");
const THEME_DIR = path.join(ROOT, "主题/罗耀S89版式设计原理");
const ATOM_DIR = path.join(THEME_DIR, "知识点");
const RAW_DIR = path.join(ROOT, "原始资料/罗耀S89");
const OUTPUT_DIR = path.join(ROOT, "outputs/luoyao_s89_knowledge_network");
const COURSE_INDEX = "课程PDF/罗耀S89版式设计原理/索引.md";
const CASE_SCREENSHOT_DIR = "附件/罗耀S89案例截图";

const clusters = [
  ["学习路径与设计认知", "把版式设计从表层视觉技能，推进到审美、思维融合和跨学科认知。"],
  ["信息传达与基础组织", "把商业目的、受众、信息优先级、元素关系和阅读路径整理成可传达的版面结构。"],
  ["空间层次与视觉平衡", "用留白、重心、重量、边界、退底和立体关系控制页面的层次与稳定感。"],
  ["对比与强调机制", "通过尺寸、形状、明暗、虚实、字体、孤立、放射、软硬、面孔等机制制造注意力。"],
  ["形式构成与材质图形", "把节奏、比例、数量、变形、纹理、肌理和拟态转化成可识别的图形语言。"],
  ["故事性与色彩可用性", "让视觉元素承载故事、主题和功能，同时让色彩在识别、强调和可访问性上成立。"],
];

const rows = `
版式设计知识树|学习路径与设计认知|罗耀把版式学习拆成视觉期、过渡期和认知期：先掌握视觉表现，再提升审美与思维融合，最后进入底层理论和跨学科认知。|视觉期;过渡期;认知期;线性成长;知识闭环|视觉期,过渡期,认知期,设计法则,设计构成|版式设计知识树,视觉期,过渡期,认知期
视觉期|学习路径与设计认知|以视觉表现为主的基础阶段，关注图片、文字、色彩、版式、图表、视觉动线、构成法则和空间层次等可见形式。|视觉表现;形式知识;设计法则;空间层次|版式设计知识树,视觉形式,设计法则,比例规则,设计构成|视觉期,视觉表现
过渡期|学习路径与设计认知|从表象形式走向审美判断和思维融合的阶段，通过艺术设计鉴赏、审美分析和找模型、找原型来突破纯技术模仿。|艺术鉴赏;高审美;模型原型;思维融合|版式设计知识树,审美,形式美与功能美,认知期|过渡期,艺术设计鉴赏,审美,思维融合
认知期|学习路径与设计认知|用现代设计理论、色彩心理学、设计心理学、传播学、符号学和美学解释设计为什么成立。|底层理论;交叉学科;客观逻辑;设计语言|版式设计知识树,形式美与功能美,设计法则,设计构成|认知期,底层逻辑,交叉学科
视觉形式|学习路径与设计认知|图片、文字、色彩、版式和图表等直接呈现给观众的形式层，是版式设计最先被感知的部分。|图片;文字;色彩;版式;图表|视觉期,信息的传达,文字易读性,色彩基本原理|视觉形式,图片,文字,色彩,图表
设计法则|学习路径与设计认知|用于组织视觉的原则集合，包括视觉动线、视觉原则、构成法则和空间层次等。|动线;原则;构成;空间层次|视觉期,视觉动线,重心与平衡,重复与构成|设计法则,视觉原则,构成法则
比例规则|学习路径与设计认知|通过网格、空间划分、黄金比例、音乐比例和构图结构来建立版面秩序。|网格系统;比例;构图;结构|版式设计知识树,排列与秩序,比例,边界|比例规则,网格,黄金比例,构图
设计构成|学习路径与设计认知|把平面构成、色彩构成、立体构成和形态构成合在一起，解释元素如何组合成形式。|平面构成;色彩构成;立体构成;形态构成|版式设计知识树,重复与构成,视觉形式,形式构成|设计构成,平面构成,色彩构成,立体构成
形式美与功能美|学习路径与设计认知|形式美解决审美和秩序，功能美解决传达和使用；成熟设计需要二者共同成立。|形式;功能;审美;传达目的|过渡期,认知期,信息的传达,色彩可访问性|形式美,功能美,审美
信息的传达|信息传达与基础组织|商业设计不是自我表现，必须先理解目的和受众，再组织信息并产生明确传播效果。|目的;受众;信息整理;传播效果|理解-提炼-布置,视觉形式,文字易读性,故事性|信息的传达,视觉传达,设计目的
理解-提炼-布置|信息传达与基础组织|处理设计需求的三步法：先理解受众、展示方式和目的，再提炼关键词，最后按重要程度布置视觉元素。|理解需求;提炼关键词;放大重要信息;弱化低权重信息|信息的传达,视觉动线,视觉重量,强调色|理解,提炼,布置,关键词
亲密与远离|信息传达与基础组织|元素间距离决定它们被看成一个组还是多个组；亲密形成聚合，远离形成分区和留白。|距离;聚合;分区;空间关系|留白,排列与秩序,留白与对象关系,边界|亲密,远离,元素组
排列与秩序|信息传达与基础组织|通过对齐、轴线、栏目、列宽、边界和重复关系建立秩序，同时允许不对称制造张力。|对齐;轴线;秩序;不对称|重复与构成,边界,比例规则,视觉张力|排列和秩序,排列,秩序,对齐
重复与构成|信息传达与基础组织|将元素按间隔、尺寸、倍数和模块规则组合起来，使零散元素变成有结构的构成。|重复;组合;间隔;隐性规则|排列与秩序,比例规则,节奏,设计构成|重复与构成,构成,重复
视觉动线|信息传达与基础组织|设计观众视线进入、移动和停留的路径，让信息按预期顺序被读取。|入口;路径;停留点;导向|信息的传达,重心与平衡,视觉重量,强调色|视觉动线,导向性视觉
重心与平衡|信息传达与基础组织|每个形状和元素组都有重心，倾斜、位置和重量变化会打破或重建视觉平衡。|重心;倾斜;平衡;位置关系|视觉动线,视觉重量,排列与秩序,动势|重心与平衡,重心,视觉平衡
字体与字形|信息传达与基础组织|字体和字形不仅承载文字内容，也通过历史感、形态、粗细和结构参与版面的视觉表达。|字体历史;字形结构;风格语义;文字形态|文字易读性,字体对比,视觉形式,信息的传达|字体与字形,字体,字形
文字易读性|信息传达与基础组织|文字必须让观众顺利识别和阅读；字号、行距、层级、对比和版面位置都会影响易读性。|识别;阅读;层级;对比|字体与字形,字体对比,信息的传达,视觉动线|文字的易读性,易读性,阅读
留白|信息传达与基础组织|留白不是空缺，而是用于区隔、呼吸、组织关系和保护重点的空间元素。|空白;呼吸;区隔;重点保护|亲密与远离,留白与版面关系,留白与对象关系,视觉重量|留白,空白
留白与版面关系|空间层次与视觉平衡|留白影响版面整体结构：它决定页面是否拥挤、是否稳定，以及主要信息有没有呼吸空间。|版面空间;呼吸;稳定;整体结构|留白,留白与对象关系,视觉重量,亲密与远离|留白与版面关系,版面关系
留白与对象关系|空间层次与视觉平衡|留白在对象之间建立远近、主次和分组关系，使元素不是简单摆放，而是互相解释。|对象间距;远近;主次;分组|留白,亲密与远离,边界,视觉动线|留白与对象关系,对象关系
视觉重量|空间层次与视觉平衡|元素的大小、深浅、纹理、肌理、密度、虚实和物理联想都会形成重量，并影响版面平衡。|大小;深浅;纹理肌理;物理重量;平衡|重心与平衡,视觉张力,纹理,肌理|视觉重量,重量
尺寸关系|空间层次与视觉平衡|元素之间的大小关系决定张力和主次；没有大小对比，就很难产生可感知的尺寸关系。|大小关系;主次;张力;对比|尺寸对比,版面跳跃率,视觉重量,比例|尺寸关系,视觉张力
版面跳跃率|空间层次与视觉平衡|通过图片、文字和模块尺寸的大小变化制造类似音乐节奏的跳跃感。|尺寸变化;节奏;大中小;跳跃|尺寸关系,节奏,尺寸对比,视觉张力|版面的跳跃率,跳跃律,跳跃率
退底|空间层次与视觉平衡|通过抠图、裁剪和轮廓处理让图片脱离原背景，再与文字、完形和蒙太奇结合制造张力。|抠图;裁剪;轮廓;完形;蒙太奇|边界,动势,拟态,视觉张力|退底,抠图,裁剪
边界|空间层次与视觉平衡|边界是元素轮廓、对齐线和视觉弥补共同形成的范围，不等同于物理外框。|轮廓;对齐线;视觉弥补;范围|排列与秩序,亲密与远离,留白与对象关系,正负形|边界,视觉弥补,轮廓
点缀|空间层次与视觉平衡|用小面积元素增强版面层级、节奏和兴趣点，但不能抢走主体信息。|小元素;兴趣点;层级;适度|视觉重量,强调色,孤立,视觉动线|点缀
立体|空间层次与视觉平衡|通过透视、光影、厚度、前后关系或物理联想，让平面元素获得空间感。|透视;光影;前后;空间感|视觉重量,肌理,拟态,明暗|立体,空间
尺寸对比|对比与强调机制|通过大小差异建立主次和焦点，是最直接的对比方式之一。|大与小;主次;焦点;张力|尺寸关系,版面跳跃率,视觉重量,差异|尺寸对比
形状对比|对比与强调机制|通过圆、三角、矩形、异形等形状差异制造识别和情绪差异。|圆形;三角形;矩形;异形|软硬,正负形,差异,拟态|形状对比
明暗对比|对比与强调机制|通过亮部和暗部的差异建立焦点、层次和重量关系。|亮部;暗部;层次;焦点|明暗,视觉重量,色彩视觉识别,强调色|明暗对比
虚实对比|对比与强调机制|实体形和虚体形、正形和负形之间形成对比；看得见和看不见的形都参与构成。|实体;虚体;正形;负形|正负形,边界,留白,明暗对比|虚实对比,虚实,正形,负形
字体对比|对比与强调机制|通过字体类型、粗细、大小、风格和字形结构差异强化文字层级。|字体类型;粗细;大小;风格|字体与字形,文字易读性,尺寸对比,差异|字体对比
明暗|对比与强调机制|明暗不仅是亮暗差异，也是元素在空间、材质和视觉重量中的相对关系。|亮暗关系;空间;材质;重量|明暗对比,视觉重量,立体,色彩视觉识别|明暗
差异|对比与强调机制|差异让元素被识别，差异越明确，越容易形成注意力和判断边界。|不同;识别;注意力;边界|尺寸对比,形状对比,字体对比,孤立|差异
孤立|对比与强调机制|当一个元素与其他元素保持明显距离或状态差异时，会因为孤立而成为焦点。|距离;少数;焦点;突显|差异,点缀,放射,视觉动线|孤立
放射|对比与强调机制|通过中心向外或外部向中心的方向关系制造聚焦、扩散或能量感。|中心;方向;聚焦;扩散|视觉动线,孤立,动势,视觉张力|放射
软硬|对比与强调机制|形状、颜色、渐变和密度会让元素产生柔软、锋利或坚硬的心理感受。|圆形柔软;三角锋利;矩形坚硬;渐变过渡|形状对比,肌理,视觉重量,视觉张力|软硬
面孔|对比与强调机制|人物面孔和健康体态会触发魅力偏见，影响观众对产品、品牌和页面的好感。|健康;五官匀称;体态;魅力偏见|吸引力,故事性,信息的传达,视觉重量|面孔,魅力偏见,健康
吸引力|对比与强调机制|眼睛、性感气质、动势和不对称都能提高版面对观众的吸引与停留。|眼睛;性感;动势;不对称|面孔,动势,视觉张力,孤立|吸引力,眼睛,动势
节奏|形式构成与材质图形|视觉元素在大小、方向、重复和间隔上的变化形成节奏，让版面不再平铺直叙。|重复;变化;间隔;节奏|重复与构成,版面跳跃率,比例,数量|节奏
比例|形式构成与材质图形|比例控制元素之间的尺寸、空间和整体结构关系，是秩序和美感的重要来源。|尺寸比例;空间比例;整体结构;秩序|比例规则,尺寸关系,节奏,排列与秩序|比例
数量|形式构成与材质图形|元素数量会改变密度、节奏和视觉重量；数量不是越多越丰富，而要服务结构。|数量;密度;重复;结构|节奏,视觉重量,重复与构成,差异|数量
变形|形式构成与材质图形|通过拉伸、扭曲、切割、错位等方式改变形态，使图形脱离默认状态并产生表现力。|拉伸;扭曲;错位;表现力|拟态,动势,形状对比,视觉张力|变形
纹理|形式构成与材质图形|具有重复性和规律性的纹路或图案，会增加视觉重量、质感和主题气息。|纹路;图案;重复;质感|肌理,视觉重量,形式构成,数量|纹理
肌理|形式构成与材质图形|物体表面的物理属性在视觉中的再现，会唤起触摸经验并强化视感。|物理属性;触感记忆;颗粒;材质|纹理,视觉重量,软硬,立体|肌理
拟态|形式构成与材质图形|通过模拟某些事物或形态来表现其机能和结构，让观众更快识别设计意图。|模拟形态;机能;结构;高效识别|变形,退底,故事性,形式美与功能美|拟态
正负形|形式构成与材质图形|正形是看得见的实体形，负形是由空白或缺口形成的隐性形；二者共同决定构成。|正形;负形;可见;不可见|虚实对比,边界,留白,排列与秩序|正负形,负形,正形
动势|形式构成与材质图形|元素的不稳定角度、运动趋势和方向暗示，会让静态版面出现运动感。|不稳定;方向;运动趋势;能量|吸引力,放射,退底,视觉张力|动势,运动趋势
视觉张力|形式构成与材质图形|对比、失衡、跳跃、动势和材质联想共同形成让人愿意继续看的张力。|对比;失衡;跳跃;动势;吸引|视觉重量,版面跳跃率,软硬,吸引力|视觉张力
故事性|故事性与色彩可用性|视觉元素必须让观众产生联想和思考；有故事的图形比纯形式更容易传达主题。|联想;主题相关;视觉叙事;感染力|拟态,面孔,信息的传达,形式美与功能美|故事性,视觉故事
色彩基本原理|故事性与色彩可用性|理解色相、明度、纯度、色彩对比和色彩心理，是建立色彩判断的基础。|色相;明度;纯度;对比;心理|色彩视觉识别,强调色,色彩功能,色彩可访问性|色彩的基本原理,色相,明度,纯度
色彩视觉识别|故事性与色彩可用性|颜色要承担识别任务，让观众能区分信息类别、状态和视觉层级。|识别;类别;状态;层级|色彩基本原理,强调色,色盲模式,明暗对比|色彩的视觉识别,色彩识别
强调色|故事性与色彩可用性|强调色用来引导注意、区分重点和建立状态，面积和位置都要克制。|注意力;重点;状态;克制|色彩视觉识别,点缀,视觉动线,色彩功能|强调色,强调色的应用
色盲模式|故事性与色彩可用性|用色盲模拟检查颜色在特殊视觉人群中的可区分性，避免功能状态被误读。|红色盲;绿色盲;蓝黄色盲;全色盲;模拟检查|色彩可访问性,色彩视觉识别,色彩功能,强调色|色盲模式,色盲,色弱
色彩可访问性|故事性与色彩可用性|颜色设计要照顾色盲、色弱等用户，让不同功能和状态即使在异常视觉模式下也能被区分。|特殊人群;功能区分;误读风险;用户体验|色盲模式,色彩视觉识别,形式美与功能美,信息的传达|色彩可访问性,色弱,用户体验
色彩功能|故事性与色彩可用性|色彩不是装饰，它承担分组、强调、状态、情绪、品牌和可访问性功能。|分组;强调;状态;情绪;品牌|色彩基本原理,强调色,色彩视觉识别,色彩可访问性|色彩功能,颜色功能
`.trim();

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function sanitizeFileName(name) {
  return name.replace(/[\\/]/g, "／").replace(/:/g, "：").trim();
}

function rel(file) {
  return path.relative(ROOT, file).replaceAll(path.sep, "/");
}

function wikiConcept(title) {
  return `[[主题/罗耀S89版式设计原理/知识点/${sanitizeFileName(title)}|${title}]]`;
}

function wikiCluster(name) {
  return `[[主题/罗耀S89版式设计原理/${sanitizeFileName(name)}|${name}]]`;
}

function caseImageRel(concept) {
  return `${CASE_SCREENSHOT_DIR}/${sanitizeFileName(concept.title)}.jpg`;
}

function walk(dir, predicate, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, predicate, out);
    else if (!predicate || predicate(full)) out.push(full);
  }
  return out;
}

function groupBy(items, keyFn) {
  const grouped = new Map();
  for (const item of items) {
    const key = keyFn(item);
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key).push(item);
  }
  return grouped;
}

function parseConcepts() {
  return rows.split("\n").map((line) => {
    const [title, cluster, definition, atoms, related, queries] = line.split("|");
    return {
      title: title.trim(),
      fileName: sanitizeFileName(title.trim()),
      cluster: cluster.trim(),
      definition: definition.trim(),
      atoms: atoms.split(";").map((x) => x.trim()).filter(Boolean),
      related: related.split(",").map((x) => x.trim()).filter(Boolean),
      queries: (queries || title).split(",").map((x) => x.trim()).filter(Boolean),
    };
  });
}

function parseTranscript(file) {
  const base = path.basename(file, ".txt");
  const pdf = path.join(PDF_DIR, `${base}.pdf`);
  const segmented = file.replace(/\.txt$/, ".segmented.md");
  const match = base.match(/^(\d+)-S89-(\d+)\.(.+)$/);
  const index = match ? Number(match[1]) : 0;
  const lesson = match ? Number(match[2]) : 0;
  const title = match ? match[3] : base;
  const text = fs.readFileSync(file, "utf8");
  return { file, pdf, segmented, relPath: rel(file), pdfRel: rel(pdf), segmentedRel: rel(segmented), index, lesson, title, text };
}

function sourceCandidates(concept, transcripts) {
  const terms = Array.from(new Set([...concept.queries, concept.title, ...concept.atoms.slice(0, 2)]))
    .filter((term) => term.length >= 2);
  const scored = transcripts.map((item) => {
    let score = 0;
    for (const term of terms) {
      if (item.title.includes(term)) score += 12;
      const hits = item.text.split(term).length - 1;
      score += Math.min(hits, 10);
    }
    return { ...item, score };
  }).filter((item) => item.score > 0);
  scored.sort((a, b) => b.score - a.score || a.index - b.index);
  return scored.slice(0, 5);
}

function clusterObservation(concept) {
  const atoms = concept.atoms.slice(0, 3).join("、");
  const shared = `围绕“${concept.title}”观察 ${atoms} 如何改变信息识别、阅读顺序和视觉判断。`;
  const byCluster = {
    学习路径与设计认知: `先判断案例处在视觉期、过渡期还是认知期，再看“${concept.title}”如何把表层形式推到结构和原理。`,
    信息传达与基础组织: `看案例里哪些元素被放大、靠近、远离或重新排序，再判断“${concept.title}”是否让信息更容易被读懂。`,
    空间层次与视觉平衡: `重点看留白、边界、重心、重量和前后关系，判断“${concept.title}”是否让页面更稳定、更有层次。`,
    对比与强调机制: `找出页面中最先被看见的对象，判断它是通过尺寸、形状、明暗、虚实、字体还是孤立形成“${concept.title}”。`,
    形式构成与材质图形: `观察形态、节奏、比例、材质和动势如何共同形成“${concept.title}”，不要只看单个图形效果。`,
    故事性与色彩可用性: `看视觉元素、颜色和状态是否承担故事、识别或功能任务，判断“${concept.title}”是否服务主题传达。`,
  };
  return byCluster[concept.cluster] || shared;
}

function clusterContrastRow(concept) {
  const rowsByCluster = {
    学习路径与设计认知:
      `| 只收集“好看的形式”，没有追到它背后的结构和原理。 | 用“${concept.title}”判断案例处在视觉、审美还是认知层，并写出可迁移的机制。 | 这个案例能否被迁移到另一页 PPT，而不是只能照抄外观？ |`,
    信息传达与基础组织:
      `| 把所有信息平均摆放，导致受众不知道先看哪里。 | 用“${concept.title}”重新安排信息优先级、分组和阅读顺序。 | 受众 3 秒内能否说出页面主信息？ |`,
    空间层次与视觉平衡:
      `| 靠堆满内容获得安全感，页面没有呼吸、远近和重量控制。 | 用“${concept.title}”建立空间层级，让重点、辅助信息和背景各归其位。 | 页面是否有明确主重心，而不是到处都重？ |`,
    对比与强调机制:
      `| 同时强调太多对象，让颜色、大小、形状和字体互相抢焦点。 | 用“${concept.title}”选择一个主强调机制，其他视觉手段降级配合。 | 页面第一眼的焦点是否唯一且服务观点？ |`,
    形式构成与材质图形:
      `| 把形状、纹理、动势或材质当风格装饰，和主题没有关系。 | 用“${concept.title}”让形式解释内容气质、结构关系或情绪方向。 | 这个形式是否帮助受众更快理解主题？ |`,
    故事性与色彩可用性:
      `| 只凭喜好选图选色，忽视识别、状态、故事和可访问性。 | 用“${concept.title}”检查视觉元素是否承担故事、功能或识别任务。 | 去掉这处颜色或图像后，主题表达是否变弱？ |`,
  };
  return rowsByCluster[concept.cluster] || "";
}

function casePracticeBlock(concept, sources) {
  const primary = sources[0];
  const sourceLine = primary
    ? `- 选图说明：截图由 \`scripts/extract_luoyao_s89_case_screenshots.py\` 按知识点标题、定义、最小要素和画面有效性，从候选 PDF 中匹配；实际 PDF、页码和评分见 \`outputs/luoyao_s89_knowledge_network/case_screenshots.json\`。\n- 候选 PDF：\`${primary.pdfRel}\`\n- 候选分段：\`${primary.segmentedRel}\``
    : "- 选图说明：待补充课程来源。";
  const atoms = concept.atoms.slice(0, 4).join("、");
  const clusterRow = clusterContrastRow(concept);
  return `## 案例截图\n\n![[${caseImageRel(concept)}]]\n\n${sourceLine}\n- 观察点：${clusterObservation(concept)}\n\n## 正误对比\n\n| 错误做法 | 正确做法 | 自检问题 |\n|---|---|---|\n| 把“${concept.title}”当成单独的装饰效果，只追求画面变化。 | 先确认它服务的传达目标，再让 ${atoms} 支撑这个目标。 | 这处处理是否让主次、关系或阅读顺序更清楚？ |\n${clusterRow}\n| 只调一个元素，不看它和周围元素的距离、重量、边界和层级。 | 把“${concept.title}”放回整页关系里检查，看它是否改变页面结构。 | 如果去掉这处处理，页面理解是否明显变差？ |\n| 用主观审美下结论，说“好看”或“不好看”，但讲不出机制。 | 用对比、识别、功能、动线或可访问性说明它为什么成立。 | 能否用一句机制语言解释这页为什么这样排？ |\n\n## 练习任务\n\n1. 识别练习：打开上方截图或来源 PDF，用 3 个标记圈出“${concept.title}”最明显的发生位置。\n2. 反向练习：复制一页旧 PPT，故意破坏 ${atoms}，观察页面哪里开始变乱、变弱或变难读。\n3. 改稿练习：找一页真实工作页，只改和“${concept.title}”有关的 1-2 个变量，不同时改字体、配色和内容。\n4. 复盘练习：用一句话写出“我通过什么机制，让什么信息更容易被看见或理解”。\n`;
}

function conceptNote(concept, sources, conceptTitles) {
  const validRelated = concept.related.filter((x) => x !== concept.title && conceptTitles.has(x));
  const relationLines = validRelated.map((title) => `- ${wikiConcept(title)}`);
  const sourceLines = sources.map((source) => {
    return `- S89-${String(source.lesson).padStart(2, "0")}｜${source.title}\n  - PDF：\`${source.pdfRel}\`\n  - 转写：\`${source.relPath}\`\n  - 分段：\`${source.segmentedRel}\``;
  });

  return `---\ntags:\n  - 罗耀S89\n  - 知识点\n  - ${concept.cluster}\ncluster: ${concept.cluster}\nsource: 罗耀 S89 ElevenLabs 转写\n---\n\n# ${concept.title}\n\n上级：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]  \n分区：${wikiCluster(concept.cluster)}\n\n## 精确定义\n\n${concept.definition}\n\n## 最小要素\n\n${concept.atoms.map((atom) => `- ${atom}`).join("\n")}\n\n## 判断问题\n\n- 这个概念解决的是“看不看得懂”“看哪里”“为什么有张力”，还是“能不能被识别使用”？\n- 当前版面里，哪些元素在支持这个概念，哪些元素只是装饰？\n- 如果删掉或弱化这个概念，页面的信息传达会不会变差？\n\n## 常见误区\n\n- 把形式当目的，只追求新潮或好看，而没有回到信息传达。\n- 只看单个元素，不看它和周围元素、留白、边界、重量之间的关系。\n- 把主观审美当结论，没有用对比、层级、识别或功能来验证。\n\n## 关系\n\n${relationLines.join("\n")}\n\n## 跨图谱连接\n\n- 与 [[主题/自由的晶体/自由的晶体知识网络|自由的晶体知识网络]] 的连接：罗耀这套偏视觉机制和审美原理，自由的晶体偏商业表达和交付结构。\n\n## 图谱边界\n\n- 不链接 don 哥 4.24 图谱；两套网络在 Obsidian 全局图谱中保持独立。\n\n${casePracticeBlock(concept, sources)}\n## 来源线索\n\n${sourceLines.join("\n")}\n\n相关课程入口：[[课程PDF/罗耀S89版式设计原理/索引|罗耀 S89 版式设计原理 PDF 索引]]\n`;
}

function clusterPage(clusterName, description, concepts) {
  const lines = concepts.map((concept) => `- ${wikiConcept(concept.title)}：${concept.definition}`);
  return `---\ntags:\n  - 罗耀S89\n  - 主题\n---\n\n# ${clusterName}\n\n上级：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]\n\n${description}\n\n## 知识点\n\n${lines.join("\n")}\n`;
}

function networkIndex(concepts) {
  const byCluster = groupBy(concepts, (concept) => concept.cluster);
  const sections = Array.from(byCluster.entries()).map(([clusterName, items]) => {
    return `## ${clusterName}\n\n${items.map((concept) => `- ${wikiConcept(concept.title)}：${concept.definition}`).join("\n")}`;
  });

  return `---\ntags:\n  - 罗耀S89\n  - 知识网络\n---\n\n# 罗耀 S89 版式设计原理知识网络\n\n这是一张从罗耀 S89 版式设计原理 45 个视频的 ElevenLabs 转写中整理出来的 Obsidian 知识网络。它不是课程目录，而是把课程里的版式判断压缩成可互相引用的原子知识点。\n\n## 怎么看\n\n- 想看全局结构：打开本页的 Local Graph，或打开 [[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.canvas|Canvas 图谱]]。\n- 想按主题学习：从下方 6 个分区进入。\n- 想追溯来源：每个原子笔记底部都有转写路径和 [[课程PDF/罗耀S89版式设计原理/索引|PDF 索引]]。\n- 想把罗耀版式机制用于商业 PPT：打开 [[主题/自由的晶体/罗耀S89交叉索引|罗耀 S89 与自由的晶体交叉索引]]。\n\n## 六个分区\n\n${clusters.map(([name, description]) => `- ${wikiCluster(name)}：${description}`).join("\n")}\n\n## 总主线\n\n\`\`\`text\n[[版式设计知识树]]\n  -> [[信息的传达]]\n  -> [[理解-提炼-布置]]\n  -> [[亲密与远离]] / [[排列与秩序]] / [[重复与构成]]\n  -> [[视觉动线]] / [[重心与平衡]] / [[视觉重量]]\n  -> [[对比与强调机制]]\n  -> [[形式构成与材质图形]]\n  -> [[故事性]] / [[色彩可访问性]]\n\`\`\`\n\n## 关键关系图\n\n\`\`\`mermaid\ngraph TD\n  A[版式设计知识树] --> B[视觉期]\n  A --> C[过渡期]\n  A --> D[认知期]\n  B --> E[信息的传达]\n  E --> F[理解-提炼-布置]\n  F --> G[亲密与远离]\n  G --> H[排列与秩序]\n  H --> I[重复与构成]\n  I --> J[视觉动线]\n  J --> K[重心与平衡]\n  K --> L[视觉重量]\n  L --> M[视觉张力]\n  M --> N[对比与强调机制]\n  N --> O[故事性]\n  O --> P[色彩可访问性]\n\`\`\`\n\n## 和已有图谱的关系\n\n- 罗耀 S89：补“视觉机制、审美原理、版式判断”的底层解释。\n- [[主题/自由的晶体/自由的晶体知识网络|自由的晶体]]：补“商业 PPT、顾问式表达、图表图示交付”的工作方法。\n- 交叉索引：[[主题/自由的晶体/罗耀S89交叉索引|罗耀 S89 与自由的晶体交叉索引]] 把视觉机制和商业交付动作对齐。\n- 图谱边界：不链接 don 哥 4.24 图谱，避免和内容商业 / AI 工作流网络产生 Obsidian 连线。\n\n${sections.join("\n\n")}\n`;
}

function fullIndex(concepts) {
  const byCluster = groupBy(concepts, (concept) => concept.cluster);
  const sections = Array.from(byCluster.entries()).map(([clusterName, items]) => {
    return `## ${clusterName}\n\n${items.map((concept) => `- ${wikiConcept(concept.title)}：${concept.definition}`).join("\n")}`;
  });
  return `---\ntags:\n  - 罗耀S89\n  - 主题\n  - 知识索引\n---\n\n# 全量知识点索引\n\n上级：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]\n\n这不是课程标题列表，而是把 45 节课拆成可复习、可执行、可继续细化的知识点清单。后续整理必须以本页为准：不能只写“版式要好看”“要有对比”，而要拆到定义、边界、判断问题、误区和来源。\n\n## 总主线\n\n[[版式设计知识树]] 是总框架：\n\n\`\`\`text\n视觉期\n  -> [[信息的传达]]\n  -> [[信息传达与基础组织]]\n  -> [[空间层次与视觉平衡]]\n  -> [[对比与强调机制]]\n  -> [[形式构成与材质图形]]\n  -> [[故事性与色彩可用性]]\n  -> 过渡期 / 认知期\n\`\`\`\n\n${sections.join("\n\n")}\n\n## 资料入口\n\n- [[课程PDF/罗耀S89版式设计原理/索引|罗耀 S89 版式设计原理 PDF 索引]]\n- [[原始资料/罗耀S89/转写来源索引|罗耀 S89 转写来源索引]]\n- [[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.canvas|罗耀 S89 Canvas 图谱]]\n`;
}

function sourceIndex(transcripts) {
  const lines = transcripts.map((item) => {
    return `| ${item.lesson} | ${item.title} | \`${item.pdfRel}\` | \`${item.relPath}\` | \`${item.segmentedRel}\` |`;
  });
  return `# 罗耀 S89 转写来源索引\n\n来源权威目录：\`${rel(SOURCE_ROOT)}\`\n\n本索引用于支撑 [[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]。原始转写不在这里重写，只记录可追溯路径。\n\n| # | 视频 | PDF | 转写 | 分段 |\n|---:|---|---|---|---|\n${lines.join("\n")}\n`;
}

function projectPage(concepts) {
  return `---\ntags:\n  - 项目\n  - 罗耀S89\ncreated: 2026-04-27\n---\n\n# 罗耀 S89 版式设计原理知识网络\n\n状态：已生成第一版原子知识网络，已接入自由的晶体交叉索引，并为每个知识点补充案例截图、正误对比和练习任务。\n\n## 入口\n\n- 主题总入口：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络|罗耀 S89 版式设计原理知识网络]]\n- 全量索引：[[主题/罗耀S89版式设计原理/全量知识点索引|罗耀 S89 全量知识点索引]]\n- 交叉索引：[[主题/自由的晶体/罗耀S89交叉索引|罗耀 S89 与自由的晶体交叉索引]]\n- 案例截图目录：\`${CASE_SCREENSHOT_DIR}/\`\n- Canvas：[[主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.canvas|罗耀 S89 Canvas 图谱]]\n- 来源索引：[[原始资料/罗耀S89/转写来源索引|罗耀 S89 转写来源索引]]\n- PDF 入口：[[课程PDF/罗耀S89版式设计原理/索引|罗耀 S89 版式设计原理 PDF 索引]]\n\n## 当前规模\n\n- 视频：45\n- 原子知识点：${concepts.length}\n- 分区：${clusters.length}\n- 交叉索引主题：14\n- 案例截图：${concepts.length}\n\n## 后续可由 Codex 处理\n\n- 人工精修每个知识点的截图页码，替换成更精准的正反案例。\n- 继续补充真实工作页改稿记录和练习反馈。\n`;
}

function canvas() {
  const nodes = [];
  const edges = [];
  nodes.push({
    id: "center",
    type: "file",
    file: "主题/罗耀S89版式设计原理/罗耀S89版式设计原理知识网络.md",
    x: 0,
    y: 0,
    width: 440,
    height: 260,
  });
  clusters.forEach(([name], idx) => {
    const angle = (Math.PI * 2 * idx) / clusters.length;
    const x = Math.round(Math.cos(angle) * 760);
    const y = Math.round(Math.sin(angle) * 460);
    const id = `cluster-${idx + 1}`;
    nodes.push({
      id,
      type: "file",
      file: `主题/罗耀S89版式设计原理/${sanitizeFileName(name)}.md`,
      x,
      y,
      width: 360,
      height: 220,
    });
    edges.push({
      id: `edge-center-${idx + 1}`,
      fromNode: "center",
      fromSide: "right",
      toNode: id,
      toSide: "left",
    });
  });

  const keyTitles = ["版式设计知识树", "信息的传达", "视觉动线", "视觉重量", "视觉张力", "故事性", "色彩可访问性"];
  keyTitles.forEach((title, idx) => {
    const id = `key-${idx + 1}`;
    nodes.push({
      id,
      type: "file",
      file: `主题/罗耀S89版式设计原理/知识点/${sanitizeFileName(title)}.md`,
      x: -900 + (idx % 4) * 420,
      y: 760 + Math.floor(idx / 4) * 230,
      width: 320,
      height: 180,
    });
    edges.push({
      id: `edge-key-${idx + 1}`,
      fromNode: "center",
      fromSide: "bottom",
      toNode: id,
      toSide: "top",
    });
  });
  return JSON.stringify({ nodes, edges }, null, 2);
}

function writeJson(concepts, transcripts) {
  const data = {
    generated_at: new Date().toISOString(),
    source_root: rel(SOURCE_ROOT),
    concept_count: concepts.length,
    transcript_count: transcripts.length,
    clusters: clusters.map(([name, description]) => ({ name, description })),
    concepts: concepts.map((concept) => ({
      title: concept.title,
      cluster: concept.cluster,
      definition: concept.definition,
      atoms: concept.atoms,
      related: concept.related,
      file: `主题/罗耀S89版式设计原理/知识点/${concept.fileName}.md`,
    })),
  };
  fs.writeFileSync(path.join(OUTPUT_DIR, "knowledge_graph.json"), JSON.stringify(data, null, 2), "utf8");
}

function main() {
  ensureDir(THEME_DIR);
  ensureDir(ATOM_DIR);
  ensureDir(RAW_DIR);
  ensureDir(OUTPUT_DIR);

  const concepts = parseConcepts();
  const conceptTitles = new Set(concepts.map((concept) => concept.title));
  const transcripts = walk(TRANSCRIPT_DIR, (file) => file.endsWith(".txt")).sort().map(parseTranscript);

  for (const concept of concepts) {
    const sources = sourceCandidates(concept, transcripts);
    const target = path.join(ATOM_DIR, `${concept.fileName}.md`);
    fs.writeFileSync(target, conceptNote(concept, sources, conceptTitles), "utf8");
  }

  for (const [clusterName, description] of clusters) {
    const items = concepts.filter((concept) => concept.cluster === clusterName);
    fs.writeFileSync(path.join(THEME_DIR, `${sanitizeFileName(clusterName)}.md`), clusterPage(clusterName, description, items), "utf8");
  }

  fs.writeFileSync(path.join(THEME_DIR, "罗耀S89版式设计原理知识网络.md"), networkIndex(concepts), "utf8");
  fs.writeFileSync(path.join(THEME_DIR, "全量知识点索引.md"), fullIndex(concepts), "utf8");
  fs.writeFileSync(path.join(THEME_DIR, "罗耀S89版式设计原理知识网络.canvas"), canvas(), "utf8");
  fs.writeFileSync(path.join(RAW_DIR, "转写来源索引.md"), sourceIndex(transcripts), "utf8");
  fs.writeFileSync(path.join(ROOT, "项目/罗耀S89版式设计原理知识网络.md"), projectPage(concepts), "utf8");
  writeJson(concepts, transcripts);

  console.log(`Generated ${concepts.length} concept notes.`);
  console.log(`Indexed ${transcripts.length} transcripts.`);
  console.log(`Theme entry: ${path.join(THEME_DIR, "罗耀S89版式设计原理知识网络.md")}`);
  console.log(`Graph data: ${path.join(OUTPUT_DIR, "knowledge_graph.json")}`);
}

main();
