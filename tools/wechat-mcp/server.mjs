#!/usr/bin/env node

import fs from "node:fs";
import fsp from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import * as z from "zod/v4";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WORKSPACE_ROOT = path.resolve(__dirname, "../..");
const DEFAULT_ENV_FILE = path.join(WORKSPACE_ROOT, ".env.wechat-mcp");
const USER_AGENT = "wechat-mcp/1.0";

const server = new McpServer({
  name: "wechat-mcp",
  version: "1.0.0",
});

const draftArticleSchema = z.object({
  article_type: z.enum(["news", "newspic"]).optional().describe("文章类型，默认 news"),
  title: z.string().min(1).max(32).describe("标题，不超过 32 个字"),
  author: z.string().max(16).optional().describe("作者，不超过 16 个字"),
  digest: z.string().max(128).optional().describe("摘要，不超过 128 个字"),
  content: z.string().min(1).describe("正文 HTML。正文图片必须先用 wechat_mp_upload_article_image 上传后再引用 URL"),
  content_source_url: z.string().url().optional().describe("阅读原文 URL"),
  thumb_media_id: z.string().optional().describe("封面永久素材 media_id"),
  cover_image_path: z.string().optional().describe("本地封面图路径；若未提供 thumb_media_id，会自动按 thumb 上传"),
  need_open_comment: z.boolean().optional().describe("是否打开评论"),
  only_fans_can_comment: z.boolean().optional().describe("是否仅粉丝可评论"),
  pic_crop_235_1: z.string().optional().describe("2.35:1 裁剪坐标，格式 X1_Y1_X2_Y2"),
  pic_crop_1_1: z.string().optional().describe("1:1 裁剪坐标，格式 X1_Y1_X2_Y2"),
});

let tokenCache = null;

function mask(value, head = 4, tail = 4) {
  if (!value) {
    return "";
  }
  if (value.length <= head + tail) {
    return "*".repeat(value.length);
  }
  return `${value.slice(0, head)}...${value.slice(-tail)}`;
}

function coerceBoolean(value, defaultValue) {
  if (value == null || value === "") {
    return defaultValue;
  }
  const normalized = String(value).trim().toLowerCase();
  if (["1", "true", "yes", "on"].includes(normalized)) {
    return true;
  }
  if (["0", "false", "no", "off"].includes(normalized)) {
    return false;
  }
  return defaultValue;
}

function parseEnvFile(raw) {
  const result = {};
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) {
      continue;
    }
    const eq = trimmed.indexOf("=");
    if (eq === -1) {
      continue;
    }
    const key = trimmed.slice(0, eq).trim();
    let value = trimmed.slice(eq + 1).trim();
    if (
      (value.startsWith("\"") && value.endsWith("\"")) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    result[key] = value;
  }
  return result;
}

function loadConfig() {
  const envFilePath = process.env.WECHAT_MCP_ENV_FILE || DEFAULT_ENV_FILE;
  let fileEnv = {};
  if (fs.existsSync(envFilePath)) {
    const raw = fs.readFileSync(envFilePath, "utf8");
    fileEnv = parseEnvFile(raw);
  }

  const merged = { ...fileEnv, ...process.env };
  const appId = merged.WECHAT_APP_ID || merged.WECHAT_APPID || "";
  const appSecret =
    merged.WECHAT_APP_SECRET || merged.WECHAT_SECRET || merged.WECHAT_APPSECRET || "";

  return {
    envFilePath,
    accountName: merged.WECHAT_ACCOUNT_NAME || "",
    appId,
    appSecret,
    useStableToken: coerceBoolean(merged.WECHAT_USE_STABLE_TOKEN, true),
    apiBaseUrl: merged.WECHAT_API_BASE_URL || "https://api.weixin.qq.com",
  };
}

function ensureConfigured(config) {
  const missing = [];
  if (!config.appId) {
    missing.push("WECHAT_APP_ID");
  }
  if (!config.appSecret) {
    missing.push("WECHAT_APP_SECRET");
  }
  if (missing.length) {
    throw new Error(
      `缺少公众号配置：${missing.join(", ")}。请先编辑 ${config.envFilePath}，再重试。`,
    );
  }
}

function resolveWorkspacePath(inputPath) {
  if (!inputPath) {
    return inputPath;
  }
  return path.isAbsolute(inputPath) ? inputPath : path.resolve(WORKSPACE_ROOT, inputPath);
}

async function readUploadFile(filePath) {
  const resolvedPath = resolveWorkspacePath(filePath);
  const stat = await fsp.stat(resolvedPath).catch(() => null);
  if (!stat || !stat.isFile()) {
    throw new Error(`找不到文件：${resolvedPath}`);
  }
  const buffer = await fsp.readFile(resolvedPath);
  return {
    resolvedPath,
    filename: path.basename(resolvedPath),
    buffer,
    size: stat.size,
  };
}

function guessMimeType(filename) {
  switch (path.extname(filename).toLowerCase()) {
    case ".jpg":
    case ".jpeg":
      return "image/jpeg";
    case ".png":
      return "image/png";
    case ".gif":
      return "image/gif";
    case ".bmp":
      return "image/bmp";
    case ".mp4":
      return "video/mp4";
    case ".mp3":
      return "audio/mpeg";
    case ".wav":
      return "audio/wav";
    case ".amr":
      return "audio/amr";
    default:
      return "application/octet-stream";
  }
}

function createErrorMessage(label, payload) {
  const code = payload?.errcode;
  const msg = payload?.errmsg || "未知错误";
  const hints = [];

  if (code === 40164) {
    hints.push("当前调用出口 IP 不在公众号接口 IP 白名单里。去公众平台“设置与开发 -> 基本配置 -> IP白名单”添加当前公网 IP。");
  }
  if (code === 40243) {
    hints.push("AppSecret 目前被冻结了，需要先在公众平台后台解冻。");
  }
  if (code === 50004) {
    hints.push("当前账号禁止使用 token 接口。请确认账号权限或改用稳定版 token。");
  }
  if ([89503, 89506, 89507].includes(code)) {
    hints.push("这次调用需要公众号管理员确认，或该 IP 被管理员暂时拒绝。");
  }
  if (code === 40007) {
    hints.push("media_id 无效，通常是素材类型不对，或者不是永久素材。");
  }

  const hintText = hints.length ? `\n提示：${hints.join(" ")}` : "";
  return `${label} 失败：errcode=${code}, errmsg=${msg}${hintText}`;
}

async function parseResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  const text = await response.text();
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

async function wechatRequest({ label, url, method = "POST", jsonBody, formData }) {
  const headers = { "User-Agent": USER_AGENT };
  const init = { method, headers };

  if (jsonBody !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(jsonBody);
  } else if (formData) {
    init.body = formData;
  }

  const response = await fetch(url, init);
  const data = await parseResponse(response);

  if (!response.ok) {
    throw new Error(`${label} HTTP ${response.status}: ${typeof data === "string" ? data : JSON.stringify(data)}`);
  }

  if (data && typeof data === "object" && "errcode" in data && data.errcode !== 0) {
    throw new Error(createErrorMessage(label, data));
  }

  return data;
}

async function getAccessToken({ forceRefresh = false } = {}) {
  const config = loadConfig();
  ensureConfigured(config);

  const mode = config.useStableToken ? "stable" : "legacy";
  const cacheKey = `${config.appId}:${mode}`;

  if (
    tokenCache &&
    tokenCache.cacheKey === cacheKey &&
    !forceRefresh &&
    tokenCache.expiresAt > Date.now() + 60_000
  ) {
    return tokenCache;
  }

  let data;
  if (config.useStableToken) {
    data = await wechatRequest({
      label: "获取稳定版 access_token",
      url: `${config.apiBaseUrl}/cgi-bin/stable_token`,
      method: "POST",
      jsonBody: {
        grant_type: "client_credential",
        appid: config.appId,
        secret: config.appSecret,
        force_refresh: Boolean(forceRefresh),
      },
    });
  } else {
    const url = new URL(`${config.apiBaseUrl}/cgi-bin/token`);
    url.searchParams.set("appid", config.appId);
    url.searchParams.set("secret", config.appSecret);
    url.searchParams.set("grant_type", "client_credential");
    data = await wechatRequest({
      label: "获取 access_token",
      url: url.toString(),
      method: "GET",
    });
  }

  tokenCache = {
    cacheKey,
    token: data.access_token,
    expiresIn: Number(data.expires_in || 0),
    expiresAt: Date.now() + Number(data.expires_in || 0) * 1000,
    mode,
  };

  return tokenCache;
}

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

async function uploadArticleImage(filePath) {
  const { token } = await getAccessToken();
  const file = await readUploadFile(filePath);
  const form = new FormData();
  form.set(
    "media",
    new File([file.buffer], file.filename, { type: guessMimeType(file.filename) }),
    file.filename,
  );

  const data = await wechatRequest({
    label: "上传图文正文图片",
    url: `${loadConfig().apiBaseUrl}/cgi-bin/media/uploadimg?access_token=${encodeURIComponent(token)}`,
    formData: form,
  });

  return {
    file_path: file.resolvedPath,
    url: data.url,
  };
}

async function uploadPermanentMaterial(filePath, type) {
  const { token } = await getAccessToken();
  const file = await readUploadFile(filePath);
  const form = new FormData();
  form.set(
    "media",
    new File([file.buffer], file.filename, { type: guessMimeType(file.filename) }),
    file.filename,
  );

  const url = `${loadConfig().apiBaseUrl}/cgi-bin/material/add_material?access_token=${encodeURIComponent(token)}&type=${encodeURIComponent(type)}`;
  const data = await wechatRequest({
    label: `上传永久素材(${type})`,
    url,
    formData: form,
  });

  return {
    file_path: file.resolvedPath,
    type,
    media_id: data.media_id,
    url: data.url || null,
    size_bytes: file.size,
  };
}

function normalizeCommentFlag(value) {
  if (value === undefined) {
    return undefined;
  }
  return value ? 1 : 0;
}

async function createDraft(articles) {
  const normalizedArticles = [];
  const uploadedThumbs = [];

  for (const article of articles) {
    const articleType = article.article_type || "news";
    const nextArticle = {
      article_type: articleType,
      title: article.title,
      content: article.content,
    };

    if (article.author !== undefined) nextArticle.author = article.author;
    if (article.digest !== undefined) nextArticle.digest = article.digest;
    if (article.content_source_url !== undefined) nextArticle.content_source_url = article.content_source_url;
    if (article.pic_crop_235_1 !== undefined) nextArticle.pic_crop_235_1 = article.pic_crop_235_1;
    if (article.pic_crop_1_1 !== undefined) nextArticle.pic_crop_1_1 = article.pic_crop_1_1;

    const needOpenComment = normalizeCommentFlag(article.need_open_comment);
    const onlyFansCanComment = normalizeCommentFlag(article.only_fans_can_comment);
    if (needOpenComment !== undefined) nextArticle.need_open_comment = needOpenComment;
    if (onlyFansCanComment !== undefined) nextArticle.only_fans_can_comment = onlyFansCanComment;

    if (articleType === "news") {
      let thumbMediaId = article.thumb_media_id;
      if (!thumbMediaId && article.cover_image_path) {
        const uploaded = await uploadPermanentMaterial(article.cover_image_path, "thumb");
        thumbMediaId = uploaded.media_id;
        uploadedThumbs.push({
          title: article.title,
          cover_image_path: uploaded.file_path,
          thumb_media_id: thumbMediaId,
        });
      }
      if (!thumbMediaId) {
        throw new Error(`文章《${article.title}》缺少封面。请提供 thumb_media_id 或 cover_image_path。`);
      }
      nextArticle.thumb_media_id = thumbMediaId;
    }

    normalizedArticles.push(nextArticle);
  }

  const { token } = await getAccessToken();
  const data = await wechatRequest({
    label: "新增公众号草稿",
    url: `${loadConfig().apiBaseUrl}/cgi-bin/draft/add?access_token=${encodeURIComponent(token)}`,
    jsonBody: { articles: normalizedArticles },
  });

  return {
    media_id: data.media_id,
    article_count: normalizedArticles.length,
    uploaded_thumbs: uploadedThumbs,
  };
}

async function listDrafts({ offset, count, noContent }) {
  const { token } = await getAccessToken();
  const data = await wechatRequest({
    label: "获取草稿列表",
    url: `${loadConfig().apiBaseUrl}/cgi-bin/draft/batchget?access_token=${encodeURIComponent(token)}`,
    jsonBody: {
      offset,
      count,
      no_content: noContent ? 1 : 0,
    },
  });

  return data;
}

async function publishDraft(mediaId) {
  const { token } = await getAccessToken();
  const data = await wechatRequest({
    label: "发布草稿",
    url: `${loadConfig().apiBaseUrl}/cgi-bin/freepublish/submit?access_token=${encodeURIComponent(token)}`,
    jsonBody: { media_id: mediaId },
  });

  return data;
}

async function getPublishStatus(publishId) {
  const { token } = await getAccessToken();
  const data = await wechatRequest({
    label: "查询发布状态",
    url: `${loadConfig().apiBaseUrl}/cgi-bin/freepublish/get?access_token=${encodeURIComponent(token)}`,
    jsonBody: { publish_id: publishId },
  });

  return data;
}

server.registerTool(
  "wechat_mp_check_config",
  {
    description: "检查微信公众号 MCP 的本地配置，并可选验证 access_token 是否可用。",
    inputSchema: {
      verify_token: z.boolean().optional().describe("默认 true。是否实际向微信换取 token"),
      force_refresh: z.boolean().optional().describe("仅稳定版 token 支持强制刷新，默认 false"),
    },
  },
  async ({ verify_token, force_refresh }) => {
    try {
      const config = loadConfig();
      const base = {
        env_file: config.envFilePath,
        env_file_exists: fs.existsSync(config.envFilePath),
        account_name: config.accountName || null,
        app_id_masked: config.appId ? mask(config.appId, 6, 4) : null,
        app_secret_present: Boolean(config.appSecret),
        token_mode: config.useStableToken ? "stable" : "legacy",
        api_base_url: config.apiBaseUrl,
      };

      ensureConfigured(config);

      if (verify_token !== false) {
        const token = await getAccessToken({ forceRefresh: Boolean(force_refresh) });
        return successResult("公众号配置可用", {
          ...base,
          token_ok: true,
          token_preview: mask(token.token, 8, 6),
          expires_in_seconds: token.expiresIn,
          note: "如果后续调用报 40164，说明还需要把当前公网 IP 加到公众号接口 IP 白名单。",
        });
      }

      return successResult("公众号配置已读取", {
        ...base,
        token_ok: null,
      });
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_upload_article_image",
  {
    description: "上传公众号正文中的图片，返回可放进 HTML content 里的微信图片 URL。",
    inputSchema: {
      file_path: z.string().describe("本地图片路径，支持相对当前工作区或绝对路径"),
    },
  },
  async ({ file_path }) => {
    try {
      const data = await uploadArticleImage(file_path);
      return successResult("正文图片上传成功", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_upload_permanent_material",
  {
    description: "上传公众号永久素材，当前最常用的是 image 和 thumb。封面图一般用 thumb。",
    inputSchema: {
      file_path: z.string().describe("本地文件路径，支持相对当前工作区或绝对路径"),
      type: z.enum(["image", "thumb"]).describe("素材类型。封面图请用 thumb"),
    },
  },
  async ({ file_path, type }) => {
    try {
      const data = await uploadPermanentMaterial(file_path, type);
      return successResult("永久素材上传成功", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_create_draft",
  {
    description: "创建公众号草稿。若未提供 thumb_media_id，但提供了 cover_image_path，会自动把封面按 thumb 上传。",
    inputSchema: {
      articles: z.array(draftArticleSchema).min(1).describe("草稿中的文章列表"),
    },
  },
  async ({ articles }) => {
    try {
      const data = await createDraft(articles);
      return successResult("公众号草稿创建成功", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_list_drafts",
  {
    description: "分页列出公众号草稿。",
    inputSchema: {
      offset: z.number().int().min(0).optional().describe("起始偏移，默认 0"),
      count: z.number().int().min(1).max(20).optional().describe("返回数量，1 到 20，默认 10"),
      no_content: z.boolean().optional().describe("是否不返回正文内容，默认 false"),
    },
  },
  async ({ offset, count, no_content }) => {
    try {
      const data = await listDrafts({
        offset: offset ?? 0,
        count: count ?? 10,
        noContent: Boolean(no_content),
      });
      return successResult("草稿列表获取成功", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_publish_draft",
  {
    description: "提交发布公众号草稿。返回 publish_id 后，还需要再查发布状态。",
    inputSchema: {
      media_id: z.string().describe("草稿 media_id"),
    },
  },
  async ({ media_id }) => {
    try {
      const data = await publishDraft(media_id);
      return successResult("草稿已提交发布", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

server.registerTool(
  "wechat_mp_get_publish_status",
  {
    description: "查询 publish_id 对应的公众号发布状态与文章永久链接。",
    inputSchema: {
      publish_id: z.string().describe("发布任务 publish_id"),
    },
  },
  async ({ publish_id }) => {
    try {
      const data = await getPublishStatus(publish_id);
      return successResult("发布状态查询成功", data);
    } catch (error) {
      return errorResult(error);
    }
  },
);

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("wechat-mcp is running on stdio");
}

main().catch((error) => {
  console.error("wechat-mcp failed to start:", error);
  process.exit(1);
});
