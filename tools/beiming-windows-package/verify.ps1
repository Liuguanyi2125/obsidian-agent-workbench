#requires -Version 5.1
param(
    [switch]$Quiet,
    [switch]$PackageOnly,
    [switch]$FullRuntime,
    [string]$PythonPath,
    [string]$PdfToPpmPath
)

. (Join-Path $PSScriptRoot "common.ps1")

$failures = New-Object System.Collections.Generic.List[string]
$warnings = New-Object System.Collections.Generic.List[string]

function Fail([string]$Message) { $failures.Add($Message) }
function Warn([string]$Message) { $warnings.Add($Message) }

try {
    Assert-HashManifest $PSScriptRoot (Join-Path $PSScriptRoot "MANIFEST.sha256") @("MANIFEST.sha256") | Out-Null
}
catch {
    Fail ("压缩包完整性失败：" + $_.Exception.Message)
}

$packageSkills = Join-Path $PSScriptRoot "skills"
$packageSkillsManifest = Join-Path $PSScriptRoot "SKILLS_MANIFEST.sha256"
$packageInfoPath = Join-Path $PSScriptRoot "PACKAGE_INFO.json"
$packageInfo = $null
try {
    $packageInfo = Read-Utf8Text $packageInfoPath | ConvertFrom-Json
}
catch {
    Fail ("PACKAGE_INFO 无效：" + $_.Exception.Message)
}
try {
    Assert-HashManifest $packageSkills $packageSkillsManifest @() | Out-Null
}
catch {
    Fail ("Skill 文件完整性失败：" + $_.Exception.Message)
}

foreach ($skill in $script:BeimingSkillIds) {
    $skillRoot = Join-Path $packageSkills $skill
    $skillMd = Join-Path $skillRoot "SKILL.md"
    $openAiYaml = Join-Path (Join-Path $skillRoot "agents") "openai.yaml"
    if (-not (Test-Path -LiteralPath $skillMd -PathType Leaf)) { Fail "缺少 $skill/SKILL.md" }
    else {
        $skillText = Read-Utf8Text $skillMd
        if ($skillText -notmatch ("(?m)^name:\s*" + [regex]::Escape($skill) + "\s*$")) {
            Fail "$skill 的 frontmatter name 与目录名不一致"
        }
    }
    if (-not (Test-Path -LiteralPath $openAiYaml -PathType Leaf)) {
        Fail "缺少 $skill/agents/openai.yaml"
    }
    else {
        $yaml = Read-Utf8Text $openAiYaml
        $expected = 'display_name: "' + $script:BeimingDisplayNames[$skill] + '"'
        if (-not $yaml.Contains($expected)) { Fail "$skill 中文显示名不正确" }
        if (-not $yaml.Contains("allow_implicit_invocation: true")) { Fail "$skill 未启用隐式调用" }
    }
}

$actualTopDirs = @(Get-ChildItem -LiteralPath $packageSkills -Force -Directory | ForEach-Object { $_.Name } | Sort-Object)
$expectedTopDirs = @($script:BeimingSkillIds | Sort-Object)
if (($actualTopDirs -join "|") -ne ($expectedTopDirs -join "|")) {
    Fail "skills 顶层目录必须恰好是固定的 10 个北冥 Skill"
}
if (@(Get-ChildItem -LiteralPath $packageSkills -Force -File).Count -gt 0) {
    Fail "skills 根目录不允许存在额外文件"
}

$pythonCacheName = "__py" + "cache__"
$forbiddenFiles = @(Get-ChildItem -LiteralPath $packageSkills -Recurse -Force -File | Where-Object {
    $_.Name -eq ".DS_Store" -or $_.Extension -eq ".pyc" -or $_.DirectoryName -match ("[\\/]" + [regex]::Escape($pythonCacheName) + "([\\/]|$)")
})
if ($forbiddenFiles.Count -gt 0) { Fail "包中包含缓存或系统垃圾文件" }

$sourceMacLeaks = @()
foreach ($file in Get-ChildItem -LiteralPath $packageSkills -Recurse -Force -File | Where-Object {
    $_.Extension -in @(".md", ".json", ".yaml", ".yml", ".py", ".txt")
}) {
    $text = Read-Utf8Text $file.FullName
    $sourceIdentityPattern = "/Users/" + "fangyuan/"
    if ($text.Contains($sourceIdentityPattern)) { $sourceMacLeaks += $file.FullName }
}
if ($sourceMacLeaks.Count -gt 0) { Fail "包中仍包含源 Mac 用户绝对路径" }

if (-not $PackageOnly) {
    $paths = Get-BeimingPaths
    $currentPath = Join-Path $paths.InstallBase "current.json"
    $managedPath = Join-Path $paths.InstallBase "managed.json"
    if (-not (Test-Path -LiteralPath $currentPath -PathType Leaf)) { Fail "缺少安装状态 current.json" }
    if (-not (Test-Path -LiteralPath $managedPath -PathType Leaf)) { Fail "缺少安装状态 managed.json" }
    if ($failures.Count -eq 0) {
        try {
            $current = Read-Utf8Text $currentPath | ConvertFrom-Json
            $managed = Read-Utf8Text $managedPath | ConvertFrom-Json
            $safeRelease = Assert-ManagedState $managed $paths
            $installStatePath = Join-Path (Join-Path (Join-Path $paths.InstallBase "state") "last-install") "state.json"
            if (-not (Test-Path -LiteralPath $installStatePath -PathType Leaf)) {
                Fail "缺少可用的回滚状态 state.json"
            }
            else {
                $installState = Read-Utf8Text $installStatePath | ConvertFrom-Json
                Assert-InstallState $installState $paths $safeRelease | Out-Null
            }
            $packageSkillsManifestSha = Get-Sha256 $packageSkillsManifest
            $expectedRelease = Join-Path (Join-Path $paths.InstallBase "releases") ([string]$packageInfo.package_version)
            if ([string]$current.package_version -ne [string]$packageInfo.package_version) {
                Fail "当前安装版本不是本包版本；请先运行 install.ps1"
            }
            if ([string]$current.skills_manifest_sha256 -ne $packageSkillsManifestSha) {
                Fail "当前安装内容不是本包内容；请先运行 install.ps1"
            }
            if (-not [string]::Equals([IO.Path]::GetFullPath($safeRelease), [IO.Path]::GetFullPath($expectedRelease), [StringComparison]::OrdinalIgnoreCase)) {
                Fail "当前安装版本目录与本包不一致"
            }
            $releaseSkills = Join-Path $safeRelease "skills"
            $releaseManifest = Join-Path $safeRelease "SKILLS_MANIFEST.sha256"
            Assert-HashManifest $releaseSkills $releaseManifest @() | Out-Null
            if ((Get-Sha256 $releaseManifest) -ne [string]$current.skills_manifest_sha256) {
                Fail "当前安装版本与清单 SHA 不一致"
            }
            $managedById = @{}
            foreach ($entry in @($managed.skills)) { $managedById[[string]$entry.id] = $entry }
            foreach ($skill in $script:BeimingSkillIds) {
                if (-not $managedById.ContainsKey($skill)) {
                    Fail "安装状态漏报 $skill"
                    continue
                }
                $entry = $managedById[$skill]
                if (-not (Test-ManagedRuntime $entry $releaseManifest)) {
                    Fail "$skill 的 Codex 入口损坏或已被修改"
                }
                if (-not (Test-Path -LiteralPath (Join-Path ([string]$entry.target) "SKILL.md") -PathType Leaf)) {
                    Fail "$skill 是悬空入口"
                }
                $duplicate = Join-Path $paths.CodexRoot $skill
                if ($null -ne (Get-PathEntry $duplicate)) {
                    Fail "检测到重复的 Codex 专用入口：$duplicate"
                }
            }
        }
        catch {
            Fail ("安装验证异常：" + $_.Exception.Message)
        }
    }

    $pythonCommand = $null
    $pythonPrefix = @()
    if (-not [string]::IsNullOrWhiteSpace($PythonPath)) {
        if (Test-Path -LiteralPath $PythonPath -PathType Leaf) { $pythonCommand = $PythonPath }
        else { Fail "指定的 PythonPath 不存在：$PythonPath" }
    }
    if ($null -eq $pythonCommand) {
        $python = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($null -eq $python) { $python = Get-Command python -ErrorAction SilentlyContinue }
        if ($null -eq $python) {
            $python = Get-Command py.exe -ErrorAction SilentlyContinue
            if ($null -ne $python) { $pythonPrefix = @("-3") }
        }
        if ($null -ne $python) { $pythonCommand = $python.Source }
    }
    if ($null -eq $pythonCommand) {
        Warn "未在 PATH 中发现 Python；普通写作可用，运行高级验证器时请让 Codex 加载其工作区 Python。"
    }
    $pdftoppm = $null
    if (-not [string]::IsNullOrWhiteSpace($PdfToPpmPath)) {
        if (Test-Path -LiteralPath $PdfToPpmPath -PathType Leaf) {
            $pdftoppm = Get-Item -LiteralPath $PdfToPpmPath
        }
        else {
            Fail "指定的 PdfToPpmPath 不存在：$PdfToPpmPath"
        }
    }
    if ($null -eq $pdftoppm) { $pdftoppm = Get-Command pdftoppm.exe -ErrorAction SilentlyContinue }
    if ($null -eq $pdftoppm) {
        Warn "未在 PATH 中发现 pdftoppm；正式 WPS 全页图像绑定时需让 Codex 加载其 PDF 运行工具。"
    }
    $pdftoppmResolved = $null
    if ($null -ne $pdftoppm) {
        $sourceProperty = $pdftoppm.PSObject.Properties["Source"]
        $pdftoppmResolved = if ($null -ne $sourceProperty) { [string]$sourceProperty.Value } else { [string]$pdftoppm.FullName }
    }

    if ($FullRuntime) {
        if ($null -eq $pythonCommand) { Fail "完整运行验证需要 Python 3.10 或更高版本" }
        if ($null -eq $pdftoppm) { Fail "完整运行验证需要 pdftoppm" }
        if ($null -eq ([type]::GetTypeFromProgID("kwps.application", $false))) { Fail "完整运行验证需要 Windows 版 WPS 文字 COM" }
        if ($null -ne $pythonCommand) {
            $oldPythonUtf8 = $env:PYTHONUTF8
            $oldNoBytecode = $env:PYTHONDONTWRITEBYTECODE
            $oldPath = $env:PATH
            try {
                $env:PYTHONUTF8 = "1"
                $env:PYTHONDONTWRITEBYTECODE = "1"
                if ($null -ne $pdftoppmResolved) { $env:PATH = (Split-Path -Parent $pdftoppmResolved) + ";" + $oldPath }
                $probeArgs = @($pythonPrefix + @("-c", "import sys,pypdf,reportlab; assert sys.version_info >= (3,10); print(sys.version)"))
                $probe = & $pythonCommand @probeArgs 2>&1
                if ($LASTEXITCODE -ne 0) { Fail ("Python/pypdf/reportlab 环境验证失败：" + ($probe -join " ")) }
                if ($failures.Count -eq 0) {
                    $smoke = Join-Path $PSScriptRoot "maintenance\windows-runtime-smoke.py"
                    $smokeArgs = @($pythonPrefix + @($smoke, "--skills-root", $packageSkills))
                    $smokeOutput = & $pythonCommand @smokeArgs 2>&1
                    if ($LASTEXITCODE -ne 0) { Fail ("Windows WPS 实际导出冒烟测试失败：" + ($smokeOutput -join " ")) }
                }
                if ($failures.Count -eq 0) {
                    $modeValidator = Join-Path $packageSkills "beiming-writing\scripts\validate_mode_isolation.py"
                    $modeArgs = @($pythonPrefix + @($modeValidator))
                    $modeOutput = & $pythonCommand @modeArgs 2>&1
                    if ($LASTEXITCODE -ne 0) { Fail ("北冥 408 项模式回归失败：" + (($modeOutput | Select-Object -Last 8) -join " ")) }
                }
            }
            finally {
                $env:PYTHONUTF8 = $oldPythonUtf8
                $env:PYTHONDONTWRITEBYTECODE = $oldNoBytecode
                $env:PATH = $oldPath
            }
        }
    }
}

foreach ($warning in $warnings) { Write-Warning $warning }
if ($failures.Count -gt 0) {
    foreach ($failure in $failures) { [Console]::Error.WriteLine("失败：" + $failure) }
    Write-Host "北冥 Skill 验证未通过，共 $($failures.Count) 项。"
    exit 1
}

if (-not $Quiet) {
    if ($PackageOnly) {
        Write-Host "验证通过：Windows 迁移包完整，10 个北冥 Skill 和中文显示配置齐全。"
    }
    else {
        if ($FullRuntime) {
            Write-Host "完整验证通过：安装、Python依赖、pdftoppm、Windows WPS COM和实际PDF导出均正常。"
        }
        else {
            Write-Host "验证通过：10 个北冥 Skill 已安装到通用 Agents/Codex 发现目录。"
        }
    }
}
