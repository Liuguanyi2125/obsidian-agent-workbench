# 把 ZIP 拖进北冥老师 Windows 电脑的 Codex 后发送

```text
请实际安装我附加的“北冥Skill Windows全量迁移包”，不要只讲步骤。

先完整解压到一个临时目录，校验 ZIP 旁边的 SHA256（如附件中包含）以及包内 MANIFEST.sha256。然后运行 install.ps1，再运行 verify.ps1。安装器只允许处理固定清单中的10个 beiming-* Skill；已有同名内容必须进入“文档\北冥Skill工作台\backups”，不得移动、删除或覆盖任何其他 Skill，也不得在 .codex\skills 新建重复入口。

结构验证通过后，请加载 Codex 工作区依赖，找到它提供的 Windows Python 与 PDF 工具，再运行 verify.ps1 -FullRuntime -PythonPath <实际python.exe路径> -PdfToPpmPath <实际pdftoppm.exe路径>。完整验证需要实际检查 pypdf、reportlab、pdftoppm、Windows WPS COM，并用临时中文 DOCX 生成一次真实 WPS PDF；不要上传客户文件，不要替我安装未知软件。

最后告诉我：安装库路径、.agents\skills入口、10个中文显示名、结构验证结果、完整运行验证结果、缺失的可选依赖，以及是否需要重启 Codex。若完整运行环境缺少 WPS 或依赖，保留已完成的结构安装并明确说明，不要冒称全功能通过。
```
