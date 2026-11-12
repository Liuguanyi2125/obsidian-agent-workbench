# Windows 兼容说明

## 两级验证

- `验证北冥Skill.cmd`：验证解压包内部清单、10 个 Skill、中文显示名、当前包与已安装版本绑定及 Codex 发现入口。它证明日常写作路由可以使用。外层 ZIP 传输哈希由同名 `.zip.sha256` 校验。
- `验证完整运行环境.cmd`：在上述基础上检查 Python 3.10+、`pypdf`、`reportlab`、`pdftoppm`、Windows 版 WPS COM，并实际生成一份中文路径 DOCX 的 WPS PDF，再运行北冥 408 项模式回归。只有这一步通过，才表示本机具备完整质检能力。

Codex 自带的工作区依赖通常包含 Python 和 PDF 工具。如果第二级验证找不到它们，可以把本包拖入 Codex，让它先加载工作区依赖，再用具体 Python 路径运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\verify.ps1 -FullRuntime -PythonPath "Codex返回的python.exe绝对路径" -PdfToPpmPath "Codex返回的pdftoppm.exe绝对路径"
```

## Windows WPS

可研原生导出使用 WPS 官方自动化对象 `kwps.application` 和 `Document.ExportAsFixedFormat(..., 17)`。其中 `17` 为 WPS 官方定义的 PDF 格式值。完整验证会实际启动 WPS、打开临时中文 DOCX、输出 PDF、检查 Creator、文本层和版本回执，不会使用客户文件。

若电脑没有 Windows 版 WPS，商业计划书、资料整理、大纲和普通文稿仍可使用；需要正式可研的 WPS 原生全页验收时必须安装 WPS，并重新运行完整验证。

## 外置校准资料

本包包含 Skill 运行所需的规则、模板、脚本和匿名回归夹具，但不包含课程原始录音、客户电话原文、客户文件、微信目录和历史项目输出。`client-liaison-corpus-release.json` 只保留研发签发记录；外置语料未迁移，因此新电脑不得声称重新完成了语料库发布验证。逐个客户项目使用的 `validate_client_liaison.py` 不依赖原始语料包。
