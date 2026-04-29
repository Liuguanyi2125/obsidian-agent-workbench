#!/usr/bin/env node

import fs from "node:fs";
import fsp from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { chromium } from "playwright";
import * as z from "zod/v4";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(SCRIPT_DIR, "../..");
const COOKIE_PATH = process.env.DOUYIN_COOKIES_PATH || path.join(os.homedir(), ".douyin", "cookies.json");
const HEADLESS = String(process.env.DOUYIN_HEADLESS || "false").toLowerCase() === "true";
const TIMEOUT_MS = Number(process.env.DOUYIN_TIMEOUT_MS || 60000);
const DOUYIN_OUTPUT_ROOT =
  process.env.DOUYIN_OUTPUT_ROOT || path.join(PROJECT_ROOT, "outputs", "douyin-video-pipeline");
const FFMPEG_PATH = process.env.FFMPEG_PATH || path.join(PROJECT_ROOT, "tools", "ffmpeg");
const ELEVENLABS_STT_URL = "https://api.elevenlabs.io/v1/speech-to-text";
const USER_AGENT =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const MOBILE_USER_AGENT =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) EdgiOS/121.0.2277.107 Version/17.0 Mobile/15E148 Safari/604.1";

const server = new McpServer({
  name: "local-douyin-mcp",
  version: "0.2.0",
});

let browser = null;
let context = null;
let page = null;

function successResult(title, data) {
  return {
    content: [
      {
        type: "text",
        text: `${title}\n\n${JSON.stringify(data, null, 2)}`,
      },
    ],
    structuredContent: data,
  };
}

function errorResult(error) {
  return {
    content: [
      {
        type: "text",
        text: error instanceof Error ? error.message : String(error),
      },
    ],
    isError: true,
  };
}

function normalizeText(text) {
  return (text || "").replace(/\s+/g, " ").trim();
}

function timestamp() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return [
    d.getFullYear(),
    pad(d.getMonth() + 1),
    pad(d.getDate()),
    "-",
    pad(d.getHours()),
    pad(d.getMinutes()),
    pad(d.getSeconds()),
  ].join("");
}

function sanitizeFileSegment(value, fallback = "douyin-video") {
  const cleaned = normalizeText(value)
    .replace(/[\\/:*?"<>|]/g, "_")
    .replace(/\s+/g, "-")
    .slice(0, 80);
  return cleaned || fallback;
}

function resolveProjectPath(value) {
  return path.isAbsolute(value) ? value : path.resolve(PROJECT_ROOT, value);
}

function extractFirstUrl(text) {
  const match = String(text || "").match(/https?:\/\/[^\s]+/);
  if (!match) {
    throw new Error("未找到有效抖音分享链接。");
  }
  return match[0].replace(/[，。；、)）\]]+$/, "");
}

function extractVideoId(value) {
  const text = String(value || "");
  return (
    text.match(/\/video\/(\d+)/)?.[1] ||
    text.match(/\/share\/video\/(\d+)/)?.[1] ||
    text.match(/[?&](?:item_id|aweme_id|group_id)=(\d+)/)?.[1] ||
    null
  );
}

async function resolveDouyinUrl(shareText) {
  let currentUrl = extractFirstUrl(shareText);
  const chain = [currentUrl];
  for (let index = 0; index < 8; index += 1) {
    const response = await fetch(currentUrl, {
      redirect: "manual",
      headers: { "User-Agent": MOBILE_USER_AGENT },
    });
    const location = response.headers.get("location");
    if (!location || ![301, 302, 303, 307, 308].includes(response.status)) {
      return {
        shareUrl: chain[0],
        finalUrl: response.url || currentUrl,
        videoId: extractVideoId(currentUrl) || extractVideoId(response.url),
        redirectChain: chain,
      };
    }
    currentUrl = new URL(location, currentUrl).toString();
    chain.push(currentUrl);
    const videoId = extractVideoId(currentUrl);
    if (videoId) {
      return {
        shareUrl: chain[0],
        finalUrl: currentUrl,
        videoId,
        redirectChain: chain,
      };
    }
  }
  return {
    shareUrl: chain[0],
    finalUrl: currentUrl,
    videoId: extractVideoId(currentUrl),
    redirectChain: chain,
  };
}

async function fetchText(url) {
  const response = await fetch(url, {
    redirect: "follow",
    headers: { "User-Agent": MOBILE_USER_AGENT },
  });
  const body = await response.text();
  if (!response.ok) {
    throw new Error(`请求失败：${response.status} ${response.statusText} ${url}`);
  }
  return body;
}

function extractRouterData(html) {
  const match = html.match(/window\._ROUTER_DATA\s*=\s*(\{.*?\})<\/script>/s);
  if (!match) {
    return null;
  }
  try {
    return JSON.parse(match[1]);
  } catch {
    return null;
  }
}

function firstFromList(value) {
  return Array.isArray(value) && value.length ? value[0] : null;
}

function normalizeDownloadUrl(url) {
  if (!url) {
    return null;
  }
  return String(url).replace("playwm", "play");
}

function fallbackCaptionFromShareText(shareText, videoId) {
  return normalizeText(
    String(shareText || "")
      .replace(/https?:\/\/\S+/g, "")
      .replace(/复制此链接.*$/g, "")
      .replace(new RegExp(videoId, "g"), ""),
  );
}

function parseDouyinHtml(html, videoId, sharePageUrl, fallbackCaption = "") {
  const routerData = extractRouterData(html);
  const item =
    routerData?.loaderData?.["video_(id)/page"]?.videoInfoRes?.item_list?.[0] ||
    routerData?.loaderData?.["video_(id)/page"]?.videoInfoRes?.aweme_detail ||
    null;

  if (item) {
    const caption = item.desc || fallbackCaption || "";
    const downloadUrl = normalizeDownloadUrl(firstFromList(item.video?.play_addr?.url_list));
    return {
      videoId: item.aweme_id || videoId,
      title: normalizeText(caption.split(/\r?\n/)[0]) || `douyin_${videoId}`,
      caption,
      author: {
        nickname: item.author?.nickname || null,
        uniqueId: item.author?.unique_id || null,
        secUid: item.author?.sec_uid || null,
        signature: item.author?.signature || null,
      },
      music: {
        id: item.music?.mid || null,
        title: item.music?.title || null,
        author: item.music?.author || null,
      },
      statistics: {
        comments: item.statistics?.comment_count ?? null,
        likes: item.statistics?.digg_count ?? null,
        shares: item.statistics?.share_count ?? null,
        collects: item.statistics?.collect_count ?? null,
      },
      durationMs: item.video?.duration ?? null,
      width: item.video?.width ?? null,
      height: item.video?.height ?? null,
      coverUrl: firstFromList(item.video?.cover?.url_list),
      downloadUrl,
      sharePageUrl,
      canonicalUrl: `https://www.douyin.com/video/${item.aweme_id || videoId}`,
      rawSource: "window._ROUTER_DATA",
    };
  }

  const downloadUrl = normalizeDownloadUrl(
    html.match(/"play_addr"[^}]*"url_list"[^[]*\[\s*"([^"]+)"/)?.[1]?.replaceAll("\\u002F", "/"),
  );
  const title =
    html.match(/<meta[^>]+name=["']description["'][^>]+content=["']([^"']+)/)?.[1] ||
    html.match(/<title>([^<]+)<\/title>/)?.[1] ||
    fallbackCaption ||
    `douyin_${videoId}`;
  return {
    videoId,
    title: normalizeText(title),
    caption: normalizeText(title),
    author: {},
    music: {},
    statistics: {},
    durationMs: null,
    width: null,
    height: null,
    coverUrl: null,
    downloadUrl,
    sharePageUrl,
    canonicalUrl: `https://www.douyin.com/video/${videoId}`,
    rawSource: "html-regex",
  };
}

function bestVideoPlayAddress(video) {
  const candidates = [];
  for (const rate of video?.bit_rate || []) {
    if (rate?.play_addr?.url_list?.length) {
      candidates.push({
        height: rate.play_addr.height || 0,
        bitRate: rate.bit_rate || 0,
        url: firstFromList(rate.play_addr.url_list),
      });
    }
  }
  for (const addr of [video?.play_addr_h264, video?.play_addr, video?.download_addr]) {
    if (addr?.url_list?.length) {
      candidates.push({
        height: addr.height || 0,
        bitRate: 0,
        url: firstFromList(addr.url_list),
      });
    }
  }
  return (
    candidates
      .filter((item) => item.url)
      .sort((a, b) => b.height - a.height || b.bitRate - a.bitRate)
      .find((item) => /video_mp4|douyinvod|aweme\/v1\/play/.test(item.url))?.url || null
  );
}

function awemeDetailToInfo(item, videoId, sharePageUrl, fallbackCaption = "") {
  const caption = item?.desc || fallbackCaption || "";
  const video = item?.video || {};
  return {
    videoId: item?.aweme_id || videoId,
    title: normalizeText(caption.split(/\r?\n/)[0]) || `douyin_${videoId}`,
    caption,
    author: {
      nickname: item?.author?.nickname || null,
      uniqueId: item?.author?.unique_id || null,
      secUid: item?.author?.sec_uid || null,
      signature: item?.author?.signature || null,
    },
    music: {
      id: item?.music?.mid || null,
      title: item?.music?.title || null,
      author: item?.music?.author || null,
    },
    statistics: {
      comments: item?.statistics?.comment_count ?? null,
      likes: item?.statistics?.digg_count ?? null,
      shares: item?.statistics?.share_count ?? null,
      collects: item?.statistics?.collect_count ?? null,
    },
    durationMs: video.duration ?? null,
    width: video.width ?? null,
    height: video.height ?? null,
    coverUrl: firstFromList(video.cover?.url_list),
    downloadUrl: normalizeDownloadUrl(bestVideoPlayAddress(video)),
    sharePageUrl,
    canonicalUrl: `https://www.douyin.com/video/${item?.aweme_id || videoId}`,
    rawSource: "browser-aweme-detail",
  };
}

async function parseDouyinVideoInfoWithBrowser(videoId, shareText, sharePageUrl) {
  await ensureBrowser();
  const activePage = await context.newPage();
  const fallbackCaption = fallbackCaptionFromShareText(shareText, videoId);
  let detail = null;
  const detailPromise = new Promise((resolve) => {
    activePage.on("response", async (response) => {
      if (!response.url().includes("/aweme/v1/web/aweme/detail/")) {
        return;
      }
      try {
        const data = await response.json();
        const item = data?.aweme_detail;
        if (item?.aweme_id === videoId) {
          detail = item;
          resolve(item);
        }
      } catch {}
    });
  });

  try {
    await activePage.goto(`https://www.douyin.com/video/${videoId}`, {
      waitUntil: "domcontentloaded",
      timeout: TIMEOUT_MS,
    });
    await Promise.race([detailPromise, activePage.waitForTimeout(20000)]);
    if (!detail) {
      const title = await activePage.title().catch(() => "");
      throw new Error(`浏览器页面未捕获 aweme detail 响应：${title || activePage.url()}`);
    }
    const info = awemeDetailToInfo(detail, videoId, sharePageUrl, fallbackCaption);
    if (!info.downloadUrl) {
      throw new Error("浏览器页面捕获到视频信息，但没有可下载视频地址。");
    }
    await saveCookies();
    return info;
  } finally {
    await activePage.close().catch(() => {});
  }
}

async function parseDouyinVideoInfo(shareText) {
  const resolved = await resolveDouyinUrl(shareText);
  const videoId = resolved.videoId;
  if (!videoId) {
    throw new Error("无法从抖音分享链接中识别视频 ID。");
  }
  const sharePageUrl = `https://www.iesdouyin.com/share/video/${videoId}`;
  const html = await fetchText(sharePageUrl);
  const info = parseDouyinHtml(html, videoId, sharePageUrl, fallbackCaptionFromShareText(shareText, videoId));
  if (!info.downloadUrl) {
    info.downloadUrl = `https://aweme.snssdk.com/aweme/v1/play/?video_id=${encodeURIComponent(videoId)}`;
  }
  const genericDownloadUrl = `https://aweme.snssdk.com/aweme/v1/play/?video_id=${encodeURIComponent(videoId)}`;
  const needsBrowserFallback = info.rawSource === "html-regex" || info.downloadUrl === genericDownloadUrl;
  const finalInfo = needsBrowserFallback
    ? await parseDouyinVideoInfoWithBrowser(videoId, shareText, sharePageUrl).catch(() => info)
    : info;
  return {
    ...finalInfo,
    inputUrl: resolved.shareUrl,
    finalUrl: resolved.finalUrl,
    redirectChain: resolved.redirectChain,
  };
}

async function downloadFile(url, filePath) {
  await fsp.mkdir(path.dirname(filePath), { recursive: true });
  const response = await fetch(url, {
    redirect: "follow",
    headers: { "User-Agent": MOBILE_USER_AGENT, Referer: "https://www.iesdouyin.com/" },
  });
  if (!response.ok || !response.body) {
    throw new Error(`下载失败：${response.status} ${response.statusText}`);
  }
  const contentType = response.headers.get("content-type") || "";
  if (/text\/html|application\/json/.test(contentType)) {
    const text = await response.text();
    throw new Error(`下载链接没有返回视频文件：${text.slice(0, 300)}`);
  }
  await pipeline(Readable.fromWeb(response.body), fs.createWriteStream(filePath));
  const stat = await fsp.stat(filePath);
  if (stat.size < 1024) {
    throw new Error(`下载结果异常：文件小于 1KB，可能是过期或无效视频地址：${filePath}`);
  }
  return {
    filePath,
    bytes: stat.size,
    contentType,
  };
}

async function downloadDouyinVideo(shareText, outputDir = DOUYIN_OUTPUT_ROOT) {
  const info = await parseDouyinVideoInfo(shareText);
  const filename = `${info.videoId}-${sanitizeFileSegment(info.title)}.mp4`;
  const filePath = path.join(resolveProjectPath(outputDir), filename);
  const downloaded = await downloadFile(info.downloadUrl, filePath);
  return {
    ...info,
    videoPath: downloaded.filePath,
    bytes: downloaded.bytes,
    contentType: downloaded.contentType,
  };
}

function runCommand(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ["ignore", "pipe", "pipe"] });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(new Error(`${path.basename(command)} exited ${code}: ${stderr || stdout}`));
      }
    });
  });
}

async function extractAudio(videoPath, audioPath) {
  const ffmpeg = fs.existsSync(FFMPEG_PATH) ? FFMPEG_PATH : "ffmpeg";
  await runCommand(ffmpeg, [
    "-y",
    "-i",
    videoPath,
    "-vn",
    "-acodec",
    "libmp3lame",
    "-ar",
    "16000",
    "-ac",
    "1",
    "-b:a",
    "64k",
    audioPath,
  ]);
  return audioPath;
}

async function readElevenLabsApiKey() {
  if (process.env.ELEVENLABS_API_KEY) {
    return process.env.ELEVENLABS_API_KEY;
  }
  if (process.env.ELEVENLABS_API_KEY_FILE) {
    const value = await fsp.readFile(process.env.ELEVENLABS_API_KEY_FILE, "utf8").catch(() => "");
    if (value.trim()) {
      return value.trim();
    }
  }
  const defaultPath = path.join(os.homedir(), ".config", "elevenlabs", "api_key");
  const value = await fsp.readFile(defaultPath, "utf8").catch(() => "");
  if (value.trim()) {
    return value.trim();
  }
  throw new Error("缺少 ElevenLabs API key。请设置 ELEVENLABS_API_KEY，或写入 ~/.config/elevenlabs/api_key。");
}

async function transcribeWithElevenLabs(audioPath, jsonPath, options = {}) {
  if (!options.force && fs.existsSync(jsonPath)) {
    const cached = JSON.parse(await fsp.readFile(jsonPath, "utf8"));
    if (cached.text || cached.words) {
      return cached;
    }
  }

  const apiKey = await readElevenLabsApiKey();
  const audioBuffer = await fsp.readFile(audioPath);
  const form = new FormData();
  form.append("model_id", options.modelId || "scribe_v2");
  form.append("file", new Blob([audioBuffer], { type: "audio/mpeg" }), path.basename(audioPath));
  form.append("language_code", options.languageCode || "zh");
  form.append("timestamps_granularity", "word");
  form.append("tag_audio_events", "false");

  const response = await fetch(ELEVENLABS_STT_URL, {
    method: "POST",
    headers: { "xi-api-key": apiKey },
    body: form,
  });
  const text = await response.text();
  if (!response.ok) {
    await fsp.writeFile(jsonPath.replace(/\.json$/, ".error.json"), text, "utf8").catch(() => {});
    throw new Error(`ElevenLabs STT 失败：${response.status} ${response.statusText}`);
  }

  let data;
  try {
    data = JSON.parse(text);
  } catch (error) {
    await fsp.writeFile(jsonPath.replace(/\.json$/, ".raw.txt"), text, "utf8").catch(() => {});
    throw new Error("ElevenLabs 返回了非 JSON 响应。");
  }
  await fsp.writeFile(jsonPath, JSON.stringify(data, null, 2), "utf8");
  return data;
}

function transcriptTextFromElevenLabs(data) {
  if (data?.text) {
    return normalizeText(data.text);
  }
  if (Array.isArray(data?.words)) {
    return normalizeText(data.words.map((word) => word.text || word.word || "").join(""));
  }
  return "";
}

function splitSentences(text) {
  return normalizeText(text)
    .split(/(?<=[。！？!?])\s*|(?<=\.)\s+/)
    .map((item) => item.trim())
    .filter((item) => item.length >= 8);
}

function summarizeTranscript(info, transcript, shareText, maxSentences = 8) {
  const caption = normalizeText(info.caption || shareText);
  const sentences = splitSentences(transcript);
  const priorityPattern =
    /核心|关键|原因|方法|步骤|注意力|权重|模型|提示词|案例|第一|第二|第三|总结|所以|因为|但是|不要|必须|控制|画面|质量|变形|融化/;
  const picked = [];
  for (const sentence of sentences) {
    if (priorityPattern.test(sentence) && !picked.includes(sentence)) {
      picked.push(sentence);
    }
    if (picked.length >= maxSentences) break;
  }
  for (const sentence of sentences) {
    if (!picked.includes(sentence)) {
      picked.push(sentence);
    }
    if (picked.length >= maxSentences) break;
  }

  const hashtags = Array.from(new Set((caption.match(/#[\p{Script=Han}\w-]+/gu) || []).map((item) => item.trim())));
  const chunks = [];
  const chunkSize = 700;
  let currentChunk = "";
  for (const sentence of sentences.length ? sentences : [normalizeText(transcript)]) {
    if (currentChunk && currentChunk.length + sentence.length > chunkSize) {
      chunks.push({
        part: chunks.length + 1,
        summary: splitSentences(currentChunk)[0] || currentChunk.slice(0, 120),
      });
      currentChunk = sentence;
    } else {
      currentChunk = currentChunk ? `${currentChunk}${sentence}` : sentence;
    }
  }
  if (currentChunk) {
    chunks.push({
      part: chunks.length + 1,
      summary: splitSentences(currentChunk)[0] || currentChunk.slice(0, 120),
    });
  }

  return {
    title: info.title,
    author: info.author?.nickname || null,
    videoId: info.videoId,
    durationSeconds: info.durationMs ? Math.round(info.durationMs / 1000) : null,
    caption,
    hashtags,
    transcriptChars: transcript.length,
    coreSummary: picked,
    segmentedSummary: chunks.slice(0, 10),
    reuseIdeas: [
      "先提炼视频里的核心论断，再拆成可复用方法步骤。",
      "保留原案例和术语，但二创时改换场景，避免只复述标题。",
      "如果要做长文或脚本，优先围绕“问题 - 原理 - 案例 - 操作框架 - 常见错误”展开。",
    ],
  };
}

function summaryMarkdown(summary, artifacts) {
  const lines = [
    `# ${summary.title}`,
    "",
    "## 基本信息",
    "",
    `- 视频 ID：${summary.videoId}`,
    `- 作者：${summary.author || "未知"}`,
    `- 时长：${summary.durationSeconds ?? "未知"} 秒`,
    `- 转写字数：${summary.transcriptChars}`,
    "",
    "## 核心摘要",
    "",
    ...summary.coreSummary.map((item) => `- ${item}`),
    "",
    "## 分段概要",
    "",
    ...summary.segmentedSummary.map((item) => `- Part ${item.part}：${item.summary}`),
    "",
    "## 可复用方向",
    "",
    ...summary.reuseIdeas.map((item) => `- ${item}`),
    "",
    "## 产物",
    "",
    `- 视频：${artifacts.videoPath}`,
    `- 音频：${artifacts.audioPath}`,
    `- 转写 JSON：${artifacts.transcriptJsonPath}`,
    `- 转写 TXT：${artifacts.transcriptTextPath}`,
  ];
  return lines.join("\n") + "\n";
}

async function processDouyinVideoLink(params) {
  const info = await parseDouyinVideoInfo(params.shareText);
  const outputRoot = resolveProjectPath(params.outputRoot || DOUYIN_OUTPUT_ROOT);
  const runDir = path.join(
    outputRoot,
    `${timestamp()}-${info.videoId}-${sanitizeFileSegment(info.title)}`,
  );
  await fsp.mkdir(runDir, { recursive: true });

  const videoDownload = await downloadDouyinVideo(params.shareText, runDir);
  const audioPath = path.join(runDir, `${info.videoId}.mp3`);
  await extractAudio(videoDownload.videoPath, audioPath);

  const transcriptJsonPath = path.join(runDir, "transcript.elevenlabs.json");
  const transcriptData = await transcribeWithElevenLabs(audioPath, transcriptJsonPath, {
    force: Boolean(params.force),
    modelId: params.modelId || "scribe_v2",
    languageCode: params.languageCode || "zh",
  });
  const transcript = transcriptTextFromElevenLabs(transcriptData);
  if (!transcript) {
    throw new Error("转写完成，但没有得到可用文本。");
  }

  const transcriptTextPath = path.join(runDir, "transcript.txt");
  await fsp.writeFile(transcriptTextPath, transcript + "\n", "utf8");

  const summary = summarizeTranscript(info, transcript, params.shareText, params.maxSummarySentences || 8);
  const summaryPath = path.join(runDir, "summary.md");
  const artifacts = {
    outputDir: runDir,
    videoPath: videoDownload.videoPath,
    audioPath,
    transcriptJsonPath,
    transcriptTextPath,
    summaryPath,
  };
  await fsp.writeFile(summaryPath, summaryMarkdown(summary, artifacts), "utf8");

  const manifest = {
    status: "success",
    createdAt: new Date().toISOString(),
    source: {
      input: params.shareText,
      canonicalUrl: info.canonicalUrl,
      sharePageUrl: info.sharePageUrl,
    },
    info,
    artifacts,
    summary,
  };
  const manifestPath = path.join(runDir, "manifest.json");
  await fsp.writeFile(manifestPath, JSON.stringify(manifest, null, 2), "utf8");
  return {
    ...manifest,
    artifacts: {
      ...artifacts,
      manifestPath,
    },
  };
}

function parseCompactNumber(value) {
  if (!value) {
    return 0;
  }
  const normalized = String(value).replace(/,/g, "").trim();
  const match = normalized.match(/^([\d.]+)\s*([万千kKmM]?)$/);
  if (!match) {
    return 0;
  }
  const number = Number.parseFloat(match[1]);
  if (!Number.isFinite(number)) {
    return 0;
  }
  const unit = match[2].toLowerCase();
  const multiplier =
    unit === "万" ? 10000 : unit === "千" || unit === "k" ? 1000 : unit === "m" ? 1000000 : 1;
  return Math.round(number * multiplier);
}

function extractProfile(text) {
  const normalized = normalizeText(text);
  const statsMatch = normalized.match(
    /关注\s*([\d,.]+(?:[万千kKmM])?)\s+粉丝\s*([\d,.]+(?:[万千kKmM])?)\s+获赞\s*([\d,.]+(?:[万千kKmM])?)/,
  );
  const name =
    normalized.match(/网址\s+抖音\s+(.+?)\s+抖音号[:：]/)?.[1] ||
    normalized.match(/通知\s+.*?抖音\s+(.+?)\s+抖音号[:：]/)?.[1] ||
    null;
  const douyinId = normalized.match(/抖音号[:：]\s*([^\s]+)/)?.[1] || null;

  return {
    username: name,
    douyinId,
    follows: parseCompactNumber(statsMatch?.[1]),
    fans: parseCompactNumber(statsMatch?.[2]),
    likes: parseCompactNumber(statsMatch?.[3]),
    raw: {
      follows: statsMatch?.[1] || null,
      fans: statsMatch?.[2] || null,
      likes: statsMatch?.[3] || null,
    },
  };
}

function looksLoggedIn(text) {
  const normalized = normalizeText(text);
  return /创作中心|发布视频|发布图文|内容管理|数据中心|抖音号[:：]/.test(normalized);
}

async function ensureBrowser() {
  if (!browser) {
    browser = await chromium.launch({
      headless: HEADLESS,
      args: ["--disable-blink-features=AutomationControlled"],
    });
  }

  if (!context) {
    context = await browser.newContext({
      viewport: { width: 1280, height: 900 },
      userAgent: USER_AGENT,
    });

    if (fs.existsSync(COOKIE_PATH)) {
      const cookies = JSON.parse(fs.readFileSync(COOKIE_PATH, "utf8"));
      if (Array.isArray(cookies) && cookies.length) {
        await context.addCookies(cookies);
      }
    }
  }

  if (!page || page.isClosed()) {
    page = await context.newPage();
  }

  return page;
}

async function saveCookies() {
  if (!context) {
    return;
  }
  await fsp.mkdir(path.dirname(COOKIE_PATH), { recursive: true });
  const cookies = await context.cookies();
  await fsp.writeFile(COOKIE_PATH, JSON.stringify(cookies, null, 2));
}

async function gotoPage(url) {
  const activePage = await ensureBrowser();
  await activePage.goto(url, { waitUntil: "domcontentloaded", timeout: TIMEOUT_MS });
  await activePage.waitForLoadState("networkidle", { timeout: 15000 }).catch(() => {});
  await activePage.waitForTimeout(2000);
  await saveCookies();
  return activePage;
}

async function readBodyText(activePage) {
  return activePage.locator("body").innerText({ timeout: 5000 }).catch(() => "");
}

async function checkLogin() {
  const activePage = await gotoPage("https://creator.douyin.com/creator-micro/home");
  const text = await readBodyText(activePage);
  const profile = extractProfile(text);
  const loggedIn = looksLoggedIn(text);

  return {
    loggedIn,
    username: loggedIn ? profile.username : null,
    douyinId: loggedIn ? profile.douyinId : null,
    url: activePage.url(),
  };
}

async function ensureLoggedIn() {
  const result = await checkLogin();
  if (!result.loggedIn) {
    throw new Error(
      `抖音未登录。请先打开 https://creator.douyin.com/ 登录，或重新运行登录脚本保存 ${COOKIE_PATH}。`,
    );
  }
  return result;
}

async function getAccountStats() {
  await ensureLoggedIn();
  const activePage = await gotoPage("https://creator.douyin.com/creator-micro/home");
  const text = await readBodyText(activePage);
  const profile = extractProfile(text);

  return {
    username: profile.username,
    douyinId: profile.douyinId,
    follows: profile.follows,
    fans: profile.fans,
    likes: profile.likes,
    videos: null,
    raw: profile.raw,
    url: activePage.url(),
  };
}

async function publishArticle(params) {
  await ensureLoggedIn();
  const activePage = await gotoPage("https://creator.douyin.com/creator-micro/content/upload?default-tab=5");

  const publishButton = activePage.locator('button:has-text("我要发文")').first();
  if (await publishButton.count()) {
    await publishButton.click();
    await activePage.waitForTimeout(2000);
  }

  const titleInput = activePage.locator('input[placeholder*="文章标题"], input[placeholder*="标题"]').first();
  if (!(await titleInput.count())) {
    throw new Error("找不到文章标题输入框，抖音发布页面结构可能已变化。");
  }
  await titleInput.fill(params.title);

  const summaryInput = activePage.locator('input[placeholder*="摘要"], input[placeholder*="精彩部分"]').first();
  if (await summaryInput.count()) {
    await summaryInput.fill(params.summary);
  }

  const contentEditor = activePage.locator('.ProseMirror, [contenteditable="true"]').first();
  if (!(await contentEditor.count())) {
    throw new Error("找不到文章正文编辑器，抖音发布页面结构可能已变化。");
  }
  await contentEditor.click();
  await activePage.keyboard.type(params.content, { delay: 10 });

  if (params.music) {
    const musicButton = activePage.locator("text=选择音乐").first();
    if (await musicButton.count()) {
      await musicButton.click();
      await activePage.waitForTimeout(1000);
      const searchInput = activePage.locator('input[placeholder*="搜索音乐"]').first();
      if (await searchInput.count()) {
        await searchInput.fill(params.music);
        await activePage.keyboard.press("Enter");
        await activePage.waitForTimeout(2000);
        const firstResult = activePage.locator('[class*="music-item"]').first();
        if (await firstResult.count()) {
          await firstResult.click();
          const useButton = activePage.locator('button:has-text("使用")').first();
          if (await useButton.count()) {
            await useButton.click();
          }
        }
      }
    }
  }

  const finalPublishButton = activePage.locator('button:has-text("发布")').first();
  if (!(await finalPublishButton.count())) {
    throw new Error("找不到发布按钮，未执行发布。");
  }
  await finalPublishButton.click();
  await activePage.waitForTimeout(3000);
  await saveCookies();

  return { success: true, title: params.title, message: "文章发布操作已提交" };
}

async function publishVideo(params) {
  await ensureLoggedIn();
  const stat = await fsp.stat(params.videoPath).catch(() => null);
  if (!stat?.isFile()) {
    throw new Error(`找不到视频文件：${params.videoPath}`);
  }

  const activePage = await gotoPage("https://creator.douyin.com/creator-micro/content/upload");
  const uploadInput = activePage.locator('input[type="file"]').first();
  if (!(await uploadInput.count())) {
    throw new Error("找不到视频上传控件，未执行发布。");
  }
  await uploadInput.setInputFiles(params.videoPath);
  await activePage.waitForTimeout(5000);

  const titleInput = activePage.locator('input[placeholder*="标题"]').first();
  if (await titleInput.count()) {
    await titleInput.fill(params.title);
  }

  if (params.description) {
    const descriptionInput = activePage.locator('textarea[placeholder*="描述"]').first();
    if (await descriptionInput.count()) {
      await descriptionInput.fill(params.description);
    }
  }

  for (const tag of params.tags || []) {
    const topicButton = activePage.locator("text=添加话题").first();
    if (await topicButton.count()) {
      await topicButton.click();
      await activePage.waitForTimeout(500);
      await activePage.keyboard.type(`#${tag}#`);
      await activePage.keyboard.press("Enter");
    }
  }

  const finalPublishButton = activePage.locator('button:has-text("发布")').first();
  if (!(await finalPublishButton.count())) {
    throw new Error("找不到发布按钮，未执行发布。");
  }
  await finalPublishButton.click();
  await activePage.waitForTimeout(3000);
  await saveCookies();

  return { success: true, title: params.title, message: "视频发布操作已提交" };
}

server.registerTool(
  "douyin_check_login",
  {
    description: "检查抖音账号登录状态，返回是否已登录、用户名和抖音号。",
    inputSchema: {},
  },
  async () => {
    try {
      return successResult("抖音登录状态", await checkLogin());
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_account_stats",
  {
    description: "获取抖音账号数据统计，包括关注、粉丝、获赞等。",
    inputSchema: {},
  },
  async () => {
    try {
      return successResult("抖音账号数据", await getAccountStats());
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_parse_video_info",
  {
    description: "解析抖音分享文本或短链，返回视频 ID、标题、作者、封面、统计数据和可下载视频链接。只读取公开分享页，不登录、不发布。",
    inputSchema: {
      shareText: z.string().min(1).describe("抖音分享文本、短链或视频页链接"),
    },
  },
  async (params) => {
    try {
      return successResult("抖音视频信息", await parseDouyinVideoInfo(params.shareText));
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_get_download_link",
  {
    description: "解析抖音分享文本或短链，获取视频下载链接。只返回链接，不下载文件。",
    inputSchema: {
      shareText: z.string().min(1).describe("抖音分享文本、短链或视频页链接"),
    },
  },
  async (params) => {
    try {
      const info = await parseDouyinVideoInfo(params.shareText);
      return successResult("抖音视频下载链接", {
        videoId: info.videoId,
        title: info.title,
        author: info.author,
        downloadUrl: info.downloadUrl,
        canonicalUrl: info.canonicalUrl,
      });
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_download_video",
  {
    description: "解析抖音分享文本或短链，并把视频下载到本地 outputs/douyin-video-pipeline/。只下载公开分享视频，不做转写。",
    inputSchema: {
      shareText: z.string().min(1).describe("抖音分享文本、短链或视频页链接"),
      outputDir: z.string().optional().describe("可选输出目录，默认 outputs/douyin-video-pipeline/"),
    },
  },
  async (params) => {
    try {
      return successResult("抖音视频下载", await downloadDouyinVideo(params.shareText, params.outputDir || DOUYIN_OUTPUT_ROOT));
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_transcribe_and_summarize",
  {
    description:
      "完整处理抖音分享链接：解析 → 下载视频 → 用 ffmpeg 提取音频 → ElevenLabs Scribe 转写 → 生成本地总结和 manifest。只读公开视频，不发布、不评论。",
    inputSchema: {
      shareText: z.string().min(1).describe("抖音分享文本、短链或视频页链接"),
      outputRoot: z.string().optional().describe("可选输出根目录，默认 outputs/douyin-video-pipeline/"),
      force: z.boolean().optional().describe("是否强制重新转写，默认 false"),
      modelId: z.string().optional().describe("ElevenLabs STT 模型，默认 scribe_v2"),
      languageCode: z.string().optional().describe("转写语言，默认 zh"),
      maxSummarySentences: z.number().int().min(3).max(20).optional().describe("核心摘要句数，默认 8"),
    },
  },
  async (params) => {
    try {
      return successResult("抖音视频转写总结", await processDouyinVideoLink(params));
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_publish_article",
  {
    description: "发布抖音文章。会真实提交发布，请只在用户明确确认后调用。",
    inputSchema: {
      title: z.string().min(1).max(30).describe("文章标题（最多30字）"),
      summary: z.string().min(1).max(30).describe("文章摘要（最多30字）"),
      content: z.string().min(1).describe("文章正文内容"),
      music: z.string().optional().describe("配乐名称，如“战马”"),
      topics: z.array(z.string()).optional().describe("话题标签列表，当前页面自动化暂不强制填写"),
    },
  },
  async (params) => {
    try {
      return successResult("抖音文章发布", await publishArticle(params));
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_publish_video",
  {
    description: "发布抖音视频。会真实提交发布，请只在用户明确确认后调用。",
    inputSchema: {
      videoPath: z.string().min(1).describe("视频文件路径"),
      title: z.string().min(1).describe("视频标题"),
      description: z.string().optional().describe("视频描述"),
      tags: z.array(z.string()).optional().describe("话题标签"),
      coverPath: z.string().optional().describe("封面图片路径，当前页面自动化暂不处理"),
      schedule: z.string().optional().describe("定时发布时间，当前页面自动化暂不处理"),
    },
  },
  async (params) => {
    try {
      return successResult("抖音视频发布", await publishVideo(params));
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "douyin_get_comments",
  {
    description: "获取指定视频的评论列表。当前本地 MCP 未实现可靠评论抓取，会明确返回错误。",
    inputSchema: {
      videoId: z.string().min(1).describe("视频ID"),
      limit: z.number().int().min(1).max(100).optional().describe("获取数量，默认20"),
    },
  },
  async () =>
    errorResult(new Error("douyin_get_comments 暂未实现可靠抓取，未访问或修改抖音评论。")),
);

server.registerTool(
  "douyin_reply_comment",
  {
    description: "回复指定评论。当前本地 MCP 未实现可靠回复，会明确返回错误。",
    inputSchema: {
      videoId: z.string().min(1).describe("视频ID"),
      commentId: z.string().min(1).describe("评论ID"),
      reply: z.string().min(1).describe("回复内容"),
    },
  },
  async () =>
    errorResult(new Error("douyin_reply_comment 暂未实现可靠回复，未发送任何评论回复。")),
);

async function shutdown() {
  await saveCookies().catch(() => {});
  await browser?.close().catch(() => {});
}

process.on("SIGINT", () => {
  shutdown().finally(() => process.exit(0));
});
process.on("SIGTERM", () => {
  shutdown().finally(() => process.exit(0));
});

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("local-douyin-mcp is running on stdio");
}

main().catch((error) => {
  console.error("local-douyin-mcp failed to start:", error);
  process.exit(1);
});
