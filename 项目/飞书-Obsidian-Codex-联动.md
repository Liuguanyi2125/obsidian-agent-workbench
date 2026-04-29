# 飞书-Obsidian-Codex-联动

## 状态

已完成本地基础连通：

- `.env.feishu-mcp` 中已有飞书应用凭证。
- app id / app secret 可成功换取 tenant access token。
- OAuth 用户身份已打通，回调端口使用 `3001`。
- 已验证可以按标题搜索 Wiki 节点，并读取 docx 正文。
- 本地 wrapper 位于 `tools/feishu-mcp/server.mjs`。
- 飞书文档导入脚本位于 `tools/feishu-mcp/import-doc-to-obsidian.mjs`。
- 导入后的原始快照进入 `原始资料/飞书/`。

## 使用方式

把飞书文档链接发给 Codex，并说明“整理到 Obsidian”。

Codex 应先运行：

```bash
npm --prefix tools/feishu-mcp run feishu:import-doc -- '<飞书文档链接>'
```

然后读取生成的原始资料页，根据内容提升到 `知识库/`、`项目/` 或 `主题/`。

也可以只给标题或关键词。Codex 会先用用户身份搜索：

```text
docx.builtin.search
wiki.v1.node.search
```

如果命中 Wiki 节点，则解析为 docx 后读取正文，再写入本地 Obsidian。

## 待确认

- 如果新增飞书权限，需要发布应用版本后重新 OAuth 登录。
- OAuth 只能读取登录用户可见的文档，不等于全租户所有文档。
