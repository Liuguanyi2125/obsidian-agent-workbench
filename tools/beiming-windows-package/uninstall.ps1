#requires -Version 5.1
param(
    [switch]$Quiet,
    [switch]$Purge
)

. (Join-Path $PSScriptRoot "common.ps1")

function Say([string]$Message) { if (-not $Quiet) { Write-Host $Message } }

$paths = Get-BeimingPaths
$installBase = $paths.InstallBase
$managedPath = Join-Path $installBase "managed.json"
$mutex = New-Object Threading.Mutex($false, "Local\BeimingSkillWindowsInstaller")
if (-not $mutex.WaitOne(0)) { throw "另一个北冥 Skill 安装或维护任务正在运行。" }
if (-not (Test-Path -LiteralPath $managedPath -PathType Leaf)) {
    if ($Purge -and (Test-Path -LiteralPath $installBase -PathType Container)) {
        $expected = [IO.Path]::GetFullPath($paths.InstallBase).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        $actual = [IO.Path]::GetFullPath($installBase).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        $item = Get-Item -LiteralPath $actual -Force
        if (-not [string]::Equals($actual, $expected, [StringComparison]::OrdinalIgnoreCase) -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw "拒绝清理非固定安装库或重解析目录。"
        }
        Add-Type -AssemblyName Microsoft.VisualBasic
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($actual, [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs, [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
        Say "北冥 Skill 安装库已移入 Windows 回收站。"
    }
    else {
        Say "没有发现北冥 Skill 的受管安装记录。"
    }
    [void]$mutex.ReleaseMutex()
    exit 0
}

$managed = Read-Utf8Text $managedPath | ConvertFrom-Json
$releaseDir = Assert-ManagedState $managed $paths
$skillsManifest = [string]$managed.skills_manifest_path
$uninstallBackup = Join-Path (Join-Path $installBase "backups") ("uninstalled-" + (New-SafeTimestamp))
$drifted = @()
$codexDuplicates = @()
foreach ($entry in @($managed.skills)) {
    $skill = [string]$entry.id
    $target = Join-Path $paths.AgentsRoot $skill
    if ($null -ne (Get-PathEntry $target) -and -not (Test-ManagedRuntime $entry $skillsManifest)) { $drifted += $target }
    $codexDuplicate = Join-Path $paths.CodexRoot $skill
    if ($null -ne (Get-PathEntry $codexDuplicate)) { $codexDuplicates += $codexDuplicate }
}
if ($drifted.Count -gt 0) {
    throw ("检测到被人工修改的受管入口，卸载前零改动停止：" + ($drifted -join "; "))
}
if ($codexDuplicates.Count -gt 0) {
    throw ("检测到安装后新增的 .codex 重复入口，卸载前零改动停止：" + ($codexDuplicates -join "; "))
}

foreach ($entry in @($managed.skills)) {
    $skill = [string]$entry.id
    $target = Join-Path $paths.AgentsRoot $skill
    if ($null -ne (Get-PathEntry $target)) {
        Move-PathToBackup $target (Join-Path (Join-Path $uninstallBackup "agents") $skill) | Out-Null
    }
}

$currentPath = Join-Path $installBase "current.json"
$metadataBackup = Join-Path $uninstallBackup "metadata"
New-Item -ItemType Directory -Path $metadataBackup -Force | Out-Null
if (Test-Path -LiteralPath $managedPath -PathType Leaf) {
    Move-Item -LiteralPath $managedPath -Destination (Join-Path $metadataBackup "managed.json")
}
if (Test-Path -LiteralPath $currentPath -PathType Leaf) {
    Move-Item -LiteralPath $currentPath -Destination (Join-Path $metadataBackup "current.json")
}

Say "已移除未被修改的北冥 Skill 受管入口；其他 Skill 未受影响。"
Say "撤下内容保存在：$uninstallBackup"

if ($Purge) {
    $expected = [IO.Path]::GetFullPath($paths.InstallBase).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $actual = [IO.Path]::GetFullPath($installBase).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $item = Get-Item -LiteralPath $actual -Force
    if (-not [string]::Equals($actual, $expected, [StringComparison]::OrdinalIgnoreCase) -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "拒绝清理非固定安装库或重解析目录。"
    }
    Add-Type -AssemblyName Microsoft.VisualBasic
    [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory(
        $actual,
        [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
        [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin
    )
    Say "北冥 Skill 安装库已移入 Windows 回收站。"
}
[void]$mutex.ReleaseMutex()
