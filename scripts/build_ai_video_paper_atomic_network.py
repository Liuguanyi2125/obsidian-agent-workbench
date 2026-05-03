#!/usr/bin/env python3
import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "outputs" / "ai做视频"
PAPERS_DIR = ROOT / "outputs" / "ai-video-papers-20260430"
PDF_DIR = PAPERS_DIR / "pdfs"
PDF_TEXT_DIR = PAPERS_DIR / "pdf-text-snippets"
FRONTIER_DIR = "05-前沿知识点"
ATOM_DIR = FRONTIER_DIR + "/知识点"
SOURCE_RELATION_DIR = "07-来源与排除/论文来源"
TODAY = "2026-04-30"

THEME_NAMES = {
    "foundation_model": "基础大模型",
    "text_to_video": "文生视频",
    "image_to_video": "图生视频",
    "audio_video": "音画同步",
    "editing_control": "视频编辑与控制",
    "long_video": "长视频与多镜头",
    "human_digital_human": "数字人与角色表演",
    "efficiency_open_source": "开源与效率",
    "misc": "其他相关",
}

ATOM_CATEGORIES = [
    "模型架构",
    "条件控制",
    "一致性与运动",
    "编辑与后期",
    "长视频与叙事",
    "音画与数字人",
    "数据训练评估",
    "效率与开源",
    "创作映射",
]

MAX_ATOMS_PER_PAPER = 12
MATCH_THRESHOLD = 4
WEAK_KEYWORDS = {
    "text",
    "data",
    "human",
    "audio",
    "video",
    "motion",
    "edit",
    "editing",
    "control",
    "reference",
    "prompt",
    "inference",
    "training",
    "tokens",
    "voice",
    "pose",
    "body",
}

ATOMS = [
    {
        "id": "large-video-foundation-model",
        "title": "大规模视频基础模型",
        "category": "模型架构",
        "themes": ["foundation_model"],
        "keywords": ["large video", "foundation model", "large-scale video", "media foundation", "world complexity", "systematic framework", "advanced large-scale"],
        "definition": "把文生视频、图生视频、编辑、声音或角色控制统一到一个大模型体系里的视频生成模型。",
        "why": "它决定一代工具的能力上限：理解复杂世界、动作、主体、声音和编辑指令的综合能力。",
        "creative_use": "判断一个工具是不是主力模型时，看它是否同时覆盖生成、参考控制、编辑、长时一致性和声音，而不是只看样片画质。",
    },
    {
        "id": "diffusion-transformer",
        "title": "Diffusion Transformer（DiT）",
        "category": "模型架构",
        "themes": [],
        "keywords": ["diffusion transformer", "dit", "transformer"],
        "definition": "用 Transformer 作为扩散模型主干，对视频 latent 或 token 做去噪生成。",
        "why": "近年视频生成模型的核心主干之一，常用于承载大规模多模态条件和长时序建模。",
        "creative_use": "看到 DiT 时，要追问它如何接收文本、图片、音频、mask、轨迹和参考图，以及推理速度如何。",
    },
    {
        "id": "flow-matching",
        "title": "Flow Matching",
        "category": "模型架构",
        "themes": [],
        "keywords": ["flow matching", "rectified flow", "flow-based"],
        "definition": "一种把噪声分布连续变换到数据分布的生成建模方法，常用于改进训练或采样效率。",
        "why": "它影响视频模型的采样速度、稳定性和训练目标设计。",
        "creative_use": "把它当作“模型如何从随机噪声走向视频”的路线，不直接等同于创作提示词技巧。",
    },
    {
        "id": "video-latent-representation",
        "title": "视频潜空间表示",
        "category": "模型架构",
        "themes": [],
        "keywords": ["latent", "vae", "3d vae", "latent space", "spatio-temporal latent", "video vae"],
        "definition": "把原始视频压缩到更低维的 latent 表示，再在 latent 空间里生成或编辑。",
        "why": "它决定模型训练和推理成本，也影响细节、运动和长视频稳定性。",
        "creative_use": "当模型容易丢细节或动作发糊时，除了提示词，也要考虑视频表示和压缩带来的上限。",
    },
    {
        "id": "video-tokenizer",
        "title": "视频 Tokenizer",
        "category": "模型架构",
        "themes": [],
        "keywords": ["tokenizer", "video token", "tokens", "tokenization", "patch"],
        "definition": "把视频切成时空 token 或 patch，让模型像处理序列一样处理视频。",
        "why": "它影响长视频、自回归生成、多镜头建模和计算效率。",
        "creative_use": "读自回归视频论文时，重点看 token 如何表示帧、时间和空间，以及是否会造成漂移。",
    },
    {
        "id": "text-to-video-conditioning",
        "title": "文生视频条件控制",
        "category": "条件控制",
        "themes": ["text_to_video"],
        "keywords": ["text-to-video", "text conditioned", "text-conditioned", "t2v", "prompt"],
        "definition": "用文本描述主体、动作、场景、镜头、风格和限制，让模型生成视频。",
        "why": "这是最通用的入口，也是最容易因为抽象词、歧义和变量过多失控的入口。",
        "creative_use": "提示词先写主体、景别、动作、场景，再写风格和情绪；失败时按变量排查。",
    },
    {
        "id": "image-to-video-conditioning",
        "title": "图生视频条件控制",
        "category": "条件控制",
        "themes": ["image_to_video"],
        "keywords": ["image-to-video", "image conditioned", "image-conditioned", "i2v", "single image", "first frame"],
        "definition": "用图片作为首帧、参考图或视觉约束生成视频。",
        "why": "它是稳定角色、场景、风格和构图的关键入口。",
        "creative_use": "首帧已经锁定的信息不要在提示词里重复堆，文字只补动作、镜头和时间变化。",
    },
    {
        "id": "reference-conditioning",
        "title": "参考图与多图参考",
        "category": "条件控制",
        "themes": ["image_to_video"],
        "keywords": ["reference", "multi-reference", "identity-aware references", "reference image", "image reference", "multi-modal conditioning"],
        "definition": "用一张或多张参考图分别定义角色、场景、风格、道具或构图。",
        "why": "多参考是主体一致性和复杂视觉控制的核心，但参考冲突会直接导致漂移。",
        "creative_use": "给每张参考图分配职责，不让多张图同时定义同一角色的脸和衣服。",
    },
    {
        "id": "multimodal-control",
        "title": "多模态条件控制",
        "category": "条件控制",
        "themes": ["audio_video", "editing_control"],
        "keywords": ["multi-modal", "multimodal", "text, image", "audio", "video", "unified multi-modal", "joint audio-video"],
        "definition": "同时使用文本、图片、视频、音频、mask、轨迹等多种条件控制生成。",
        "why": "前沿模型正在从单 prompt 走向多输入协同，控制方式更像专业后期流程。",
        "creative_use": "复杂作品不要指望一条文本完成，应该把角色、动作、声音、镜头和编辑拆成不同条件输入。",
    },
    {
        "id": "subject-consistency",
        "title": "主体一致性",
        "category": "一致性与运动",
        "themes": ["human_digital_human", "image_to_video"],
        "keywords": ["subject consistency", "identity consistency", "identity-consistent", "identity-preserving", "identity stable", "personalized"],
        "definition": "主体在连续帧和多个镜头里保持同一个身份、外观、服装和关键特征。",
        "why": "角色一变脸，观众就会出戏；这是 AI 短片、漫剧和数字人的底层能力。",
        "creative_use": "用角色卡、首帧、多图参考和身份参考控制角色，不靠长段外貌描述硬撑。",
    },
    {
        "id": "temporal-consistency",
        "title": "时序一致性",
        "category": "一致性与运动",
        "themes": ["long_video"],
        "keywords": ["temporal consistency", "spatio-temporal", "long-horizon", "drift", "long video", "motion-consistent"],
        "definition": "连续帧里的动作、材质、身份、光线和空间关系保持稳定。",
        "why": "时序不稳会造成闪烁、变形、身份漂移和动作断裂。",
        "creative_use": "复杂动作要拆短镜头；长镜头要用首尾帧、参考视频或长视频模型控制。",
    },
    {
        "id": "motion-control",
        "title": "运动控制",
        "category": "一致性与运动",
        "themes": ["editing_control"],
        "keywords": ["motion control", "trajectory", "pose", "physical coherence", "motion", "reenactment", "3d pose"],
        "definition": "控制人物、物体或镜头按指定轨迹、姿态、动作或物理约束运动。",
        "why": "AI 视频最常失败的不是静态画质，而是动作执行和物理关系。",
        "creative_use": "动作提示词要少而清楚，复杂动作优先拆镜或使用姿态、轨迹、参考视频。",
    },
    {
        "id": "physical-coherence",
        "title": "物理一致性",
        "category": "一致性与运动",
        "themes": [],
        "keywords": ["physical coherence", "physics", "world complexity", "world model", "hand object interaction", "hoi"],
        "definition": "画面里的运动、接触、遮挡、重力、手物交互和空间关系符合物理直觉。",
        "why": "物理不一致是观众一眼识别 AI 视频的重要原因。",
        "creative_use": "手物交互、打斗、奔跑、拿取等镜头要单独测试，不要和复杂镜头运动一起塞进一个镜头。",
    },
    {
        "id": "video-editing-model",
        "title": "视频编辑模型",
        "category": "编辑与后期",
        "themes": ["editing_control"],
        "keywords": ["video editing", "edit", "editing", "inpainting", "compositing", "all-in-one video creation and editing"],
        "definition": "在已有视频上做局部替换、风格修改、背景变化、物体增删或镜头延展。",
        "why": "它把“整条重抽”变成“局部修正”，更接近专业后期。",
        "creative_use": "一处错优先编辑，多处核心变量错再回到首帧或分镜重做。",
    },
    {
        "id": "video-to-video-generation",
        "title": "视频到视频生成",
        "category": "编辑与后期",
        "themes": ["editing_control"],
        "keywords": ["video-to-video", "video to video", "source video", "existing video"],
        "definition": "以已有视频为输入，生成改变风格、身份、场景或局部内容的新视频。",
        "why": "它适合把实拍素材、粗动画或 AI 初稿升级为可用镜头。",
        "creative_use": "先拿到可用动作和构图，再用视频到视频改风格或角色，会比纯文生视频更稳。",
    },
    {
        "id": "mask-and-inpainting-editing",
        "title": "Mask 与局部重绘",
        "category": "编辑与后期",
        "themes": ["editing_control"],
        "keywords": ["mask", "inpainting", "masked", "local edit", "object", "compositing"],
        "definition": "限定视频中需要修改的空间区域或对象，只在局部生成新内容。",
        "why": "局部编辑能减少全局污染，保留已成功的动作和构图。",
        "creative_use": "换道具、补伤痕、改背景物体时，优先限定区域，不用全局风格词污染整段。",
    },
    {
        "id": "long-video-generation",
        "title": "长视频生成",
        "category": "长视频与叙事",
        "themes": ["long_video"],
        "keywords": ["long video", "infinite-length", "long-form", "long-horizon", "infinite"],
        "definition": "生成超过常规短片段的视频，并尽量保持身份、场景、动作和叙事连续。",
        "why": "AI 做视频要从 5 秒样片走向短片、漫剧和系列内容，长时一致性是关键门槛。",
        "creative_use": "长视频不要只依赖单次生成，应该用分镜、片段生成、延展和剪辑组合。",
    },
    {
        "id": "autoregressive-video-generation",
        "title": "自回归视频生成",
        "category": "长视频与叙事",
        "themes": ["long_video"],
        "keywords": ["autoregressive", "next-frame", "causal", "streaming generator", "frame prediction"],
        "definition": "按时间顺序逐步生成视频帧、片段或 token，让后续内容依赖前文。",
        "why": "它适合长视频、实时互动和流式角色生成，但也容易累积误差和漂移。",
        "creative_use": "适合连续对话、直播角色或长镜头；创作时要设置稳定锚点和阶段性复位。",
    },
    {
        "id": "multi-shot-storyboard",
        "title": "多镜头与故事板",
        "category": "长视频与叙事",
        "themes": ["long_video"],
        "keywords": ["multi-shot", "storyboard", "multi shot", "shot", "director"],
        "definition": "把故事拆成多个镜头或分镜，并控制镜头之间的角色、场景和节奏关系。",
        "why": "短片靠镜头组织而不是单镜头炫技，多镜头一致性决定成片感。",
        "creative_use": "先做故事板和视觉锚点，再逐镜生成；剪辑时只保留有信息增量的镜头。",
    },
    {
        "id": "audio-video-generation",
        "title": "音画同步生成",
        "category": "音画与数字人",
        "themes": ["audio_video"],
        "keywords": ["audio-video generation", "audio-visual", "audio visual", "synchronized audio", "joint audio-video", "audio and video"],
        "definition": "同时生成或联合建模画面与声音，让动作、口型、环境声和音乐相互匹配。",
        "why": "AI 视频从“无声画面素材”走向可发布内容，声音必须进入生成链路。",
        "creative_use": "脚本阶段按声音长度拆镜；生成后检查口型、停顿、音效和字幕是否对齐。",
    },
    {
        "id": "talking-portrait",
        "title": "Talking Portrait 与口型生成",
        "category": "音画与数字人",
        "themes": ["human_digital_human", "audio_video"],
        "keywords": ["talking portrait", "talking", "audio-driven", "lip", "portrait"],
        "definition": "用音频、文本或参考视频驱动人物头像说话，并保持口型、表情和身份稳定。",
        "why": "这是数字人口播、多语言分发和虚拟角色的核心能力。",
        "creative_use": "口播视频要优先检查音频节奏、口型闭合、停顿和字幕，而不是只看脸像不像。",
    },
    {
        "id": "character-performance-model",
        "title": "角色表演模型",
        "category": "音画与数字人",
        "themes": ["human_digital_human"],
        "keywords": ["character performance", "performance model", "speak", "listen", "react", "emote", "npc", "conversational agents"],
        "definition": "让角色在说话、倾听、反应和表达情绪时保持身份、动作和声音一致。",
        "why": "它把数字人从口型工具推进到实时互动角色和游戏 NPC。",
        "creative_use": "设计数字人时要分别定义说话状态、倾听状态、反应状态和情绪状态。",
    },
    {
        "id": "full-duplex-interaction",
        "title": "全双工音画交互",
        "category": "音画与数字人",
        "themes": ["human_digital_human", "audio_video"],
        "keywords": ["full-duplex", "listening", "speaking", "real-time", "low-latency", "streaming", "interaction"],
        "definition": "角色能在实时对话中同时处理用户声音、生成回应声音和对应表演。",
        "why": "这是 AI 角色从离线短视频走向实时直播、陪伴和游戏交互的关键。",
        "creative_use": "评估实时角色时看延迟、身份稳定、听说切换和长时一致性。",
    },
    {
        "id": "voice-cloning",
        "title": "声音克隆与角色声音",
        "category": "音画与数字人",
        "themes": ["audio_video"],
        "keywords": ["voice cloning", "voice", "audio", "speech", "synthesized audio"],
        "definition": "生成或克隆与角色身份匹配的声音，并与画面动作和口型同步。",
        "why": "角色一致性不只在脸和服装，也在声音、语气和停顿。",
        "creative_use": "做系列角色时，声音风格卡要和角色卡一起沉淀。",
    },
    {
        "id": "human-motion-video",
        "title": "人体动作视频生成",
        "category": "音画与数字人",
        "themes": ["human_digital_human"],
        "keywords": ["human motion", "human video", "human animation", "articulated", "pose", "body"],
        "definition": "生成或控制人体姿态、动作、表情和镜头中的身体运动。",
        "why": "人物动作是短剧、漫剧、舞蹈、口播和角色表演的基础。",
        "creative_use": "人体动作镜头应单独测试姿态、手部、身体重心和镜头运动，不要过度堆叙事。",
    },
    {
        "id": "human-object-interaction",
        "title": "手物交互与人体物体关系",
        "category": "一致性与运动",
        "themes": ["long_video"],
        "keywords": ["hand object interaction", "hand-object", "hoi", "object interaction", "reenactment"],
        "definition": "人物和物体之间的抓取、触碰、遮挡、受力和动作关系。",
        "why": "手物交互是 AI 视频最容易露馅的高难细节。",
        "creative_use": "拿手机、开门、握杯、打斗等镜头要缩短时长，并用参考姿态或实拍视频辅助。",
    },
    {
        "id": "dataset-curation",
        "title": "视频数据过滤与标注",
        "category": "数据训练评估",
        "themes": [],
        "keywords": ["dataset", "data", "filtering", "caption", "captioning", "human-centric dataset", "strict filtering"],
        "definition": "清洗、筛选、标注和组织视频训练数据，让模型学到动作、审美、身份和声音关系。",
        "why": "数据质量决定模型能否理解真实动作、电影镜头和复杂场景。",
        "creative_use": "模型样片好不等于泛化好；要看它是否覆盖真实动作、真实镜头、复杂场景和足够清晰的 caption。",
    },
    {
        "id": "training-stages",
        "title": "训练阶段与课程学习",
        "category": "数据训练评估",
        "themes": [],
        "keywords": ["training", "pre-training", "finetuning", "fine-tuning", "distill", "distillation", "curriculum"],
        "definition": "模型从大规模预训练到高质量微调、指令控制、蒸馏和特定任务优化的训练流程。",
        "why": "不同训练阶段对应不同能力：画质、动作、指令遵循、编辑和实时性。",
        "creative_use": "判断模型能力时，不只看参数量，还要看训练阶段和针对任务的优化。",
    },
    {
        "id": "evaluation-benchmark",
        "title": "视频生成评估基准",
        "category": "数据训练评估",
        "themes": [],
        "keywords": ["benchmark", "evaluation", "bench", "vbench", "judge", "human-aligned", "metric"],
        "definition": "用自动指标、人类偏好或多模态评审模型评价视频质量、指令遵循、运动和音画同步。",
        "why": "没有评估就容易被样片骗，尤其是模型横评和工具选择。",
        "creative_use": "选工具时看真实任务、人工偏好、运动质量、主体一致性和音画同步，不只看 demo。",
    },
    {
        "id": "omni-judge",
        "title": "Omni-LLM 评审",
        "category": "数据训练评估",
        "themes": ["audio_video"],
        "keywords": ["omni-llm", "judge", "omni-judge", "human-aligned judges", "text-conditioned audio-video"],
        "definition": "用多模态大模型作为接近人类偏好的视频 / 音画生成评审器。",
        "why": "音画视频很难只靠传统指标判断，自动评审可能成为工具横评的重要补充。",
        "creative_use": "可以借鉴为创作复盘：让模型标注主体、动作、声音、字幕和情绪是否对齐，但最终由人判断。",
    },
    {
        "id": "inference-efficiency",
        "title": "推理效率与实时生成",
        "category": "效率与开源",
        "themes": ["efficiency_open_source"],
        "keywords": ["efficient", "inference", "fast", "real-time", "low-latency", "streaming", "mobile"],
        "definition": "在可接受成本、时间和显存下生成视频，甚至支持实时流式输出。",
        "why": "创作能不能规模化，取决于质量和速度的平衡。",
        "creative_use": "批量试镜头时用草稿 / 快速模式，定稿再用高质量模式。",
    },
    {
        "id": "open-source-video-model",
        "title": "开源视频模型",
        "category": "效率与开源",
        "themes": ["efficiency_open_source"],
        "keywords": ["open-source", "open source", "democratizing", "commercial-level", "training cost", "$200k"],
        "definition": "公开模型、代码、权重或训练方案的视频生成系统。",
        "why": "开源模型让研究和本地工作流可复现，也影响成本和生态扩散。",
        "creative_use": "开源模型适合做可控实验和私有流程，但要评估部署成本、显存和维护成本。",
    },
    {
        "id": "frame-context-packing",
        "title": "Frame Context Packing",
        "category": "长视频与叙事",
        "themes": ["long_video", "efficiency_open_source"],
        "keywords": ["frame context packing", "context packing", "drift prevention", "next-frame-prediction"],
        "definition": "在下一帧预测或视频扩展中组织上下文帧，减少长期漂移。",
        "why": "长视频生成最怕上下文丢失，frame context 决定模型记住哪些历史信息。",
        "creative_use": "做长片时要定期用关键帧、角色卡和场景锚点帮助模型复位。",
    },
    {
        "id": "reward-feedback",
        "title": "奖励反馈与自我演化",
        "category": "数据训练评估",
        "themes": [],
        "keywords": ["reward feedback", "self-evolution", "mutual forcing", "feedback"],
        "definition": "用反馈信号、奖励或双模式自我演化机制改进生成质量或一致性。",
        "why": "这类方法试图让模型从生成结果中继续优化，而不是只靠静态训练集。",
        "creative_use": "创作侧对应的是系统化复盘：把成功镜头、失败原因和偏好反馈沉淀成下一轮条件。",
    },
    {
        "id": "creative-constraint-decomposition",
        "title": "创作约束拆分",
        "category": "创作映射",
        "themes": ["editing_control"],
        "keywords": ["controllable", "control", "condition", "reference", "editing", "trajectory", "mask"],
        "definition": "把一个视频目标拆成角色、场景、动作、镜头、声音、风格和后期编辑等约束分别控制。",
        "why": "论文里的多条件控制映射到创作，就是不要把所有要求塞进一个 prompt。",
        "creative_use": "复杂作品先拆条件：角色用参考图，动作用视频或姿态，镜头用分镜，局部问题用编辑。",
    },
    {
        "id": "prompt-to-visible-action",
        "title": "抽象意图转可见动作",
        "category": "创作映射",
        "themes": ["text_to_video"],
        "keywords": ["prompt", "text", "motion", "conditioned", "control"],
        "definition": "把悲伤、压迫、震撼、黑化等抽象词翻译成表情、姿态、光线、构图和事件。",
        "why": "视频模型需要可见条件，抽象词容易让模型随机联想。",
        "creative_use": "写提示词时少写感觉，多写镜头能看到的东西。",
    },
    {
        "id": "model-selection-by-shot",
        "title": "按镜头选择模型",
        "category": "创作映射",
        "themes": ["editing_control", "audio_video", "human_digital_human"],
        "keywords": ["unified", "audio-video", "human", "motion", "editing", "long video"],
        "definition": "根据镜头任务选择模型，而不是把整部片交给同一个工具。",
        "why": "强动作、文戏、数字人、局部编辑和音画同步对模型能力要求不同。",
        "creative_use": "把镜头分成强动作、情绪文戏、口播、转场、局部修复，再选不同工具处理。",
    },
]


def slug(text, max_len=80):
    text = re.sub(r"[\\/:*?\"<>|#\n\r\t]+", "-", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len].strip(" .-_")


def wikilink(path_without_ext, label=None):
    return "[[" + path_without_ext + ("|" + label if label else "") + "]]"


def file_link(label, path):
    return "[" + label + "](<" + str(path) + ">)"


def frontmatter(title, tags, source=""):
    tag_lines = "\n".join("  - " + tag for tag in tags)
    source_line = "\nsource: " + json.dumps(source, ensure_ascii=False) if source else ""
    return "---\ntitle: " + json.dumps(title, ensure_ascii=False) + "\ncreated: " + TODAY + "\nupdated: " + TODAY + "\ntags:\n" + tag_lines + source_line + "\n---\n"


def paper_note_name(paper):
    title = re.sub(r"[:：]", "", paper["title"])
    title = re.sub(r"\s+", " ", title)
    return paper["arxiv_id"] + "-" + slug(title, 70)


def local_pdf_for(paper):
    arxiv_id = paper["arxiv_id"].replace("/", "_")
    direct = PDF_DIR / (arxiv_id + ".pdf")
    if direct.exists():
        return direct
    candidates = sorted(PDF_DIR.glob(arxiv_id + "*.pdf"))
    return candidates[0] if candidates else direct


def try_extract_pdf_text(pdf_path, max_pages=8):
    try:
        from pypdf import PdfReader
    except Exception:
        return ""
    try:
        reader = PdfReader(str(pdf_path))
        chunks = []
        for page in reader.pages[:max_pages]:
            chunks.append(page.extract_text() or "")
        return "\n".join(chunks)
    except Exception:
        return ""


def load_papers(extract_pdf=False, max_pages=8):
    papers = json.loads((PAPERS_DIR / "papers.json").read_text(encoding="utf-8"))
    PDF_TEXT_DIR.mkdir(parents=True, exist_ok=True)
    for paper in papers:
        pdf = local_pdf_for(paper)
        snippet_path = PDF_TEXT_DIR / (paper["arxiv_id"].replace("/", "_") + ".txt")
        snippet = ""
        if snippet_path.exists():
            snippet = snippet_path.read_text(encoding="utf-8", errors="replace")
        elif extract_pdf and pdf.exists():
            snippet = try_extract_pdf_text(pdf, max_pages=max_pages)
            if snippet.strip():
                snippet_path.write_text(snippet, encoding="utf-8")
        paper["_pdf_text_snippet"] = snippet
    return papers


def paper_text(paper):
    parts = [
        paper.get("title", ""),
        paper.get("abstract", ""),
        " ".join(paper.get("positive_hits", [])),
        " ".join(paper.get("themes", [])),
        paper.get("_pdf_text_snippet", ""),
    ]
    return "\n".join(parts).lower()


def score_atom_for_paper(atom, paper):
    text = paper_text(paper)
    title_text = paper.get("title", "").lower()
    score = 0
    hits = []
    for theme in atom.get("themes", []):
        if theme in paper.get("themes", []):
            score += 4
            hits.append(theme)
    for kw in atom.get("keywords", []):
        if kw.lower() in text:
            score += 1 if kw.lower() in WEAK_KEYWORDS else 4
            hits.append(kw)
            if kw.lower() in title_text and kw.lower() not in WEAK_KEYWORDS:
                score += 6
    return score, sorted(set(hits))


def build_mappings(papers):
    atoms_by_id = {atom["id"]: dict(atom, papers=[], paper_hits={}) for atom in ATOMS}
    papers_by_id = {}
    for paper in papers:
        matched = []
        for atom in ATOMS:
            score, hits = score_atom_for_paper(atom, paper)
            if score >= MATCH_THRESHOLD:
                matched.append((atom["id"], score, hits))
        if not matched:
            for theme in paper.get("themes", []):
                for atom in ATOMS:
                    if theme in atom.get("themes", []):
                        matched.append((atom["id"], 1, [theme]))
        matched.sort(key=lambda item: item[1], reverse=True)
        matched = matched[:MAX_ATOMS_PER_PAPER]
        papers_by_id[paper["arxiv_id"]] = {"paper": paper, "atoms": matched}
        for atom_id, score, hits in matched:
            atoms_by_id[atom_id]["papers"].append(paper)
            atoms_by_id[atom_id]["paper_hits"][paper["arxiv_id"]] = {"score": score, "hits": hits}
    return atoms_by_id, papers_by_id


def write(path, content):
    target = VAULT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content.rstrip() + "\n", encoding="utf-8")


def upsert_marker(path, marker, block):
    target = VAULT / path
    text = target.read_text(encoding="utf-8") if target.exists() else ""
    start = "<!-- " + marker + ":start -->"
    end = "<!-- " + marker + ":end -->"
    wrapped = start + "\n" + block.rstrip() + "\n" + end
    pattern = re.escape(start) + r".*?" + re.escape(end)
    if re.search(pattern, text, flags=re.S):
        text = re.sub(pattern, wrapped, text, flags=re.S)
    else:
        text = text.rstrip() + "\n\n" + wrapped + "\n"
    target.write_text(text, encoding="utf-8")


def write_atom_notes(atoms_by_id):
    category_groups = {cat: [] for cat in ATOM_CATEGORIES}
    for atom_id, atom in atoms_by_id.items():
        note_name = atom_id + "-" + slug(atom["title"], 64)
        atom["note_path"] = ATOM_DIR + "/" + note_name
        category_groups.setdefault(atom["category"], []).append(atom)

    for atom_id, atom in atoms_by_id.items():
        related = []
        for other_id, other in atoms_by_id.items():
            if other_id == atom_id:
                continue
            shared = {p["arxiv_id"] for p in atom["papers"]} & {p["arxiv_id"] for p in other["papers"]}
            if len(shared) >= max(2, math.ceil(len(atom["papers"]) * 0.2)):
                related.append((len(shared), other))
        related.sort(key=lambda item: item[0], reverse=True)
        related_links = "\n".join("- " + wikilink(item[1]["note_path"], item[1]["title"]) for item in related[:8]) or "- 暂无。"
        content = frontmatter(atom["title"], ["ai做视频/前沿知识点", "ai做视频/前沿知识点/" + atom["category"]]) + f"""# {atom['title']}

## 定义

{atom['definition']}

## 为什么重要

{atom['why']}

## 对 AI 做视频的用法

{atom['creative_use']}

## 使用时检查

- 它解决的是哪个创作变量：主体、动作、镜头、声音、风格、编辑还是一致性？
- 这个变量能不能用参考图、首尾帧、视频参考、mask、轨迹或后期编辑来约束？
- 如果生成失败，是这个知识点没做到，还是模型本身不擅长？

## 相关知识点

{related_links}
"""
        write(atom["note_path"] + ".md", content)

    index_lines = [frontmatter("前沿知识点索引", ["ai做视频/前沿知识点"]), "# 前沿知识点索引", "", "这里是直接可读的知识点，不需要先读任何论文。每个节点都只保留定义、重要性、用法和相关知识。", ""]
    for category, atoms in category_groups.items():
        atoms = sorted(atoms, key=lambda a: a["title"])
        if not atoms:
            continue
        index_lines += [f"## {category}", ""]
        for atom in atoms:
            index_lines.append(f"- {wikilink(atom['note_path'], atom['title'])}")
        index_lines.append("")
    write(FRONTIER_DIR + "/知识点索引.md", "\n".join(index_lines))


def update_paper_notes(papers_by_id, atoms_by_id):
    for paper_id, info in papers_by_id.items():
        paper = info["paper"]
        note_path = "05-论文前沿/论文/" + paper_note_name(paper) + ".md"
        target = VAULT / note_path
        if not target.exists():
            continue
        links = []
        for atom_id, score, hits in info["atoms"][:14]:
            atom = atoms_by_id[atom_id]
            links.append("- " + wikilink(atom["note_path"], atom["title"]) + "：命中 `" + "`, `".join(hits[:5]) + "`")
        block = "## 关联原子知识点\n\n" + ("\n".join(links) if links else "- 暂无。")
        upsert_marker(note_path, "atomic-links", block)


def strip_old_paper_atomic_markers():
    paper_dir = VAULT / "05-论文前沿" / "论文"
    if not paper_dir.exists():
        return
    start = "<!-- atomic-links:start -->"
    end = "<!-- atomic-links:end -->"
    pattern = re.escape(start) + r".*?" + re.escape(end)
    for path in paper_dir.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        cleaned = re.sub(pattern, "", text, flags=re.S).rstrip() + "\n"
        if cleaned != text:
            path.write_text(cleaned, encoding="utf-8")


def write_relation_json(papers_by_id, atoms_by_id):
    edges = []
    paper_items = []
    atom_items = []
    for paper_id, info in papers_by_id.items():
        paper = info["paper"]
        atom_ids = [item[0] for item in info["atoms"]]
        paper_items.append({
            "id": paper_id,
            "title": paper["title"],
            "abs_url": paper.get("abs_url", ""),
            "pdf": str(local_pdf_for(paper)),
            "themes": paper.get("themes", []),
            "atoms": atom_ids,
        })
        for atom_id, score, hits in info["atoms"]:
            edges.append({"source": paper_id, "source_type": "paper", "target": atom_id, "target_type": "atom", "relation": "uses_or_mentions", "weight": score, "hits": hits})
    for atom_id, atom in atoms_by_id.items():
        atom_items.append({
            "id": atom_id,
            "title": atom["title"],
            "category": atom["category"],
            "note": atom["note_path"] + ".md",
            "papers": [p["arxiv_id"] for p in atom["papers"]],
        })
    data = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "papers": paper_items,
        "atoms": atom_items,
        "edges": edges,
    }
    path = VAULT / SOURCE_RELATION_DIR / "论文概念关系.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_network_canvas(atoms_by_id):
    nodes = []
    edges = []
    nodes.append({"id": "index", "type": "file", "file": FRONTIER_DIR + "/知识点索引.md", "x": 0, "y": 0, "width": 360, "height": 220})
    category_positions = {}
    radius_x = 520
    radius_y = 360
    for idx, category in enumerate(ATOM_CATEGORIES):
        angle = 2 * math.pi * idx / len(ATOM_CATEGORIES)
        x = int(math.cos(angle) * radius_x)
        y = int(math.sin(angle) * radius_y)
        cid = "cat-" + slug(category, 24)
        category_positions[category] = (cid, x, y)
        nodes.append({"id": cid, "type": "text", "text": category, "x": x, "y": y, "width": 240, "height": 120})
        edges.append({"id": "edge-index-" + cid, "fromNode": "index", "fromSide": "right", "toNode": cid, "toSide": "left"})
    counters = {cat: 0 for cat in ATOM_CATEGORIES}
    for atom_id, atom in atoms_by_id.items():
        cid, cx, cy = category_positions[atom["category"]]
        n = counters[atom["category"]]
        counters[atom["category"]] += 1
        x = cx + 300 + (n % 2) * 280
        y = cy + (n // 2) * 150 - 120
        nid = "atom-" + atom_id
        nodes.append({"id": nid, "type": "file", "file": atom["note_path"] + ".md", "x": x, "y": y, "width": 260, "height": 120})
        edges.append({"id": "edge-" + cid + "-" + nid, "fromNode": cid, "fromSide": "right", "toNode": nid, "toSide": "left"})
    canvas = {"nodes": nodes, "edges": edges}
    write(FRONTIER_DIR + "/知识网络.canvas", json.dumps(canvas, ensure_ascii=False, indent=2))


def write_network_home(atoms_by_id, papers_by_id):
    rows = []
    for category in ATOM_CATEGORIES:
        atoms = [a for a in atoms_by_id.values() if a["category"] == category]
        if atoms:
            rows.append("| " + category + " | " + str(len(atoms)) + " | " + "、".join(wikilink(a["note_path"], a["title"]) for a in sorted(atoms, key=lambda x: x["title"])[:5]) + " |")
    content = frontmatter("前沿知识网络", ["ai做视频/前沿知识点"]) + f"""# 前沿知识网络

这里是 AI 做视频的前沿知识点层。后台技术资料已经被消化成概念节点，正常阅读不需要打开论文。

## 入口

- {wikilink(FRONTIER_DIR + "/知识点索引", "知识点索引")}
- {file_link("知识网络.canvas", VAULT / FRONTIER_DIR / "知识网络.canvas")}

## 统计

- 知识点：{len(atoms_by_id)}
- 知识关系：{sum(len(info['atoms']) for info in papers_by_id.values())}

## 分类

| 分类 | 节点数 | 示例 |
|---|---:|---|
{chr(10).join(rows)}

## 使用方式

1. 从 {wikilink(FRONTIER_DIR + "/知识点索引", "知识点索引")} 找概念。
2. 打开一个知识点，看定义、重要性和用法。
3. 沿着“相关知识点”继续读。
4. 把知识点映射到创作流程，例如提示词、参考图、分镜、视频编辑和数字人。
"""
    write(FRONTIER_DIR + "/前沿知识网络.md", content)


def update_navigation():
    block = """## 前沿知识点

- [[05-前沿知识点/前沿知识网络|前沿知识网络]]
- [[05-前沿知识点/知识点索引|知识点索引]]
- [[05-前沿知识点/知识网络.canvas|知识网络 Canvas]]
"""
    for path in ["入口.md", "00-导航/学习地图.md", "00-导航/总索引.md"]:
        upsert_marker(path, "paper-atomic-network", block)


def update_manifest(atoms_by_id, papers_by_id):
    path = VAULT / "_系统" / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data["paper_atomic_network"] = {
        "atoms": len(atoms_by_id),
        "papers": len(papers_by_id),
        "edges": sum(len(info["atoms"]) for info in papers_by_id.values()),
        "index": str(VAULT / FRONTIER_DIR / "知识点索引.md"),
        "relations": str(VAULT / SOURCE_RELATION_DIR / "论文概念关系.json"),
        "canvas": str(VAULT / FRONTIER_DIR / "知识网络.canvas"),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def archive_old_paper_frontier():
    old = VAULT / "05-论文前沿"
    if not old.exists():
        return
    trash_root = ROOT / ".trash"
    trash_root.mkdir(parents=True, exist_ok=True)
    dest = trash_root / (TODAY + "_ai做视频_论文级笔记")
    if dest.exists():
        idx = 2
        while (trash_root / f"{TODAY}_ai做视频_论文级笔记-{idx}").exists():
            idx += 1
        dest = trash_root / f"{TODAY}_ai做视频_论文级笔记-{idx}"
    old.rename(dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-pdf", action="store_true", help="extract first pages with pypdf when available")
    parser.add_argument("--max-pages", type=int, default=8)
    args = parser.parse_args()
    papers = load_papers(extract_pdf=args.extract_pdf, max_pages=args.max_pages)
    atoms_by_id, papers_by_id = build_mappings(papers)
    write_atom_notes(atoms_by_id)
    strip_old_paper_atomic_markers()
    write_relation_json(papers_by_id, atoms_by_id)
    write_network_canvas(atoms_by_id)
    write_network_home(atoms_by_id, papers_by_id)
    update_navigation()
    update_manifest(atoms_by_id, papers_by_id)
    archive_old_paper_frontier()
    print(json.dumps({
        "papers": len(papers_by_id),
        "atoms": len(atoms_by_id),
        "edges": sum(len(info["atoms"]) for info in papers_by_id.values()),
        "vault": str(VAULT),
        "pdf_text_snippets": len(list(PDF_TEXT_DIR.glob("*.txt"))),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
