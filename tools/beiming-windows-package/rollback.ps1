#requires -Version 5.1
param([switch]$Quiet)

. (Join-Path $PSScriptRoot "common.ps1")

function Say([string]$Message) { if (-not $Quiet) { Write-Host $Message } }

$paths = Get-BeimingPaths
$mutex = New-Object Threading.Mutex($false, "Local\BeimingSkillWindowsInstaller")
if (-not $mutex.WaitOne(0)) { throw "另一个北冥 Skill 安装或维护任务正在运行。" }

$installBase = $paths.InstallBase
$stateDir = Join-Path (Join-Path $installBase "state") "last-install"
$statePath = Join-Path $stateDir "state.json"
$currentPath = Join-Path $installBase "current.json"
$managedPath = Join-Path $installBase "managed.json"
if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) { throw "没有找到可回滚的上一次安装记录。" }
if (-not (Test-Path -LiteralPath $managedPath -PathType Leaf)) { throw "当前受管状态缺失，回滚前零改动停止。" }

$state = Read-Utf8Text $statePath | ConvertFrom-Json
$managed = Read-Utf8Text $managedPath | ConvertFrom-Json
$currentRelease = Assert-ManagedState $managed $paths
$null = Assert-InstallState $state $paths $currentRelease
$skillsManifest = [string]$managed.skills_manifest_path
Assert-HashManifest (Join-Path $currentRelease "skills") $skillsManifest @() | Out-Null

$backupDir = [string]$state.backup_dir
$separator = [string][IO.Path]::DirectorySeparatorChar
$backupRoot = [IO.Path]::GetFullPath((Join-Path $installBase "backups")).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
$backupFull = [IO.Path]::GetFullPath($backupDir).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
if (-not $backupFull.StartsWith($backupRoot + $separator, [StringComparison]::OrdinalIgnoreCase)) { throw "回滚记录中的备份目录越界。" }

$previousManagedPath = Join-Path $stateDir "previous-managed.json"
if (Test-Path -LiteralPath $previousManagedPath -PathType Leaf) {
    $previousManaged = Read-Utf8Text $previousManagedPath | ConvertFrom-Json
    Assert-ManagedState $previousManaged $paths | Out-Null
}

$managedById = @{}
foreach ($entry in @($managed.skills)) { $managedById[[string]$entry.id] = $entry }
$drifted = @()
$codexConflicts = @()
foreach ($skill in $script:BeimingSkillIds) {
    $target = Join-Path $paths.AgentsRoot $skill
    if ($null -ne (Get-PathEntry $target) -and -not (Test-ManagedRuntime $managedById[$skill] $skillsManifest)) { $drifted += $target }
    $codexTarget = Join-Path $paths.CodexRoot $skill
    if ($null -ne (Get-PathEntry $codexTarget)) { $codexConflicts += $codexTarget }
}
if ($drifted.Count -gt 0) { throw ("当前入口已被人工修改，回滚前零改动停止：" + ($drifted -join "; ")) }
if ($codexConflicts.Count -gt 0) { throw ("检测到安装后新增的 .codex 重复入口，回滚前零改动停止：" + ($codexConflicts -join "; ")) }

$rollbackBackup = Join-Path (Join-Path $installBase "backups") ("rollback-current-" + (New-SafeTimestamp))
$metadataBackup = Join-Path $rollbackBackup "metadata"
New-Item -ItemType Directory -Path $metadataBackup -Force | Out-Null
Copy-Item -LiteralPath $currentPath -Destination (Join-Path $metadataBackup "current-before.json")
Copy-Item -LiteralPath $managedPath -Destination (Join-Path $metadataBackup "managed-before.json")

$movedCurrentIds = @()
$restoredAgentIds = @()
$restoredCodexIds = @()
$rolledBackStateArchive = $null
$previousStateRestored = $false
try {
    foreach ($skill in $script:BeimingSkillIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        if ($null -ne (Get-PathEntry $target)) {
            Move-PathToBackup $target (Join-Path (Join-Path $rollbackBackup "agents") $skill) | Out-Null
            $movedCurrentIds += $skill
        }
    }
    foreach ($skill in $script:BeimingSkillIds) {
        if ($env:BEIMING_PACKAGE_TEST_MODE -eq "1" -and $env:BEIMING_PACKAGE_TEST_FAIL_ROLLBACK_AT -eq $skill) {
            throw "INJECTED_TEST_ROLLBACK_FAILURE_AT_$skill"
        }
        $oldAgent = Join-Path (Join-Path $backupDir "agents") $skill
        $targetAgent = Join-Path $paths.AgentsRoot $skill
        if ($null -ne (Get-PathEntry $oldAgent)) {
            Move-Item -LiteralPath $oldAgent -Destination $targetAgent
            $restoredAgentIds += $skill
        }
        $oldCodex = Join-Path (Join-Path $backupDir "codex") $skill
        $targetCodex = Join-Path $paths.CodexRoot $skill
        if ($null -ne (Get-PathEntry $oldCodex)) {
            New-Item -ItemType Directory -Path $paths.CodexRoot -Force | Out-Null
            Move-Item -LiteralPath $oldCodex -Destination $targetCodex
            $restoredCodexIds += $skill
        }
    }

    $previousCurrentPath = Join-Path $stateDir "previous-current.json"
    if ($env:BEIMING_PACKAGE_TEST_MODE -eq "1" -and $env:BEIMING_PACKAGE_TEST_FAIL_ROLLBACK_STATE -eq "1") {
        throw "INJECTED_TEST_ROLLBACK_STATE_FAILURE"
    }
    if (Test-Path -LiteralPath $previousCurrentPath -PathType Leaf) {
        Write-Utf8Atomic $currentPath (Read-Utf8Text $previousCurrentPath)
    }
    else {
        Move-PathToBackup $currentPath (Join-Path $metadataBackup "rolled-back-current.json") | Out-Null
    }
    if (Test-Path -LiteralPath $previousManagedPath -PathType Leaf) {
        Write-Utf8Atomic $managedPath (Read-Utf8Text $previousManagedPath)
    }
    else {
        Move-PathToBackup $managedPath (Join-Path $metadataBackup "rolled-back-managed.json") | Out-Null
    }

    $historyRoot = Join-Path (Join-Path $installBase "state") "history"
    New-Item -ItemType Directory -Path $historyRoot -Force | Out-Null
    $rolledBackStateArchive = Join-Path $historyRoot ("rolled-back-" + (New-SafeTimestamp))
    Move-Item -LiteralPath $stateDir -Destination $rolledBackStateArchive
    $previousStateProperty = $state.PSObject.Properties["previous_state_archive"]
    $previousStateArchive = if ($null -eq $previousStateProperty) { "" } else { [string]$previousStateProperty.Value }
    if (-not [string]::IsNullOrWhiteSpace($previousStateArchive)) {
        Move-Item -LiteralPath $previousStateArchive -Destination $stateDir
        $previousStateRestored = $true
    }
}
catch {
    $originalError = $_
    if ($previousStateRestored -and (Test-Path -LiteralPath $stateDir) -and (-not (Test-Path -LiteralPath $previousStateArchive))) {
        Move-Item -LiteralPath $stateDir -Destination $previousStateArchive
    }
    if (($null -ne $rolledBackStateArchive) -and (Test-Path -LiteralPath $rolledBackStateArchive) -and (-not (Test-Path -LiteralPath $stateDir))) {
        Move-Item -LiteralPath $rolledBackStateArchive -Destination $stateDir
    }
    if (Test-Path -LiteralPath (Join-Path $metadataBackup "current-before.json") -PathType Leaf) {
        Write-Utf8Atomic $currentPath (Read-Utf8Text (Join-Path $metadataBackup "current-before.json"))
    }
    if (Test-Path -LiteralPath (Join-Path $metadataBackup "managed-before.json") -PathType Leaf) {
        Write-Utf8Atomic $managedPath (Read-Utf8Text (Join-Path $metadataBackup "managed-before.json"))
    }
    foreach ($skill in $restoredCodexIds) {
        $target = Join-Path $paths.CodexRoot $skill
        $old = Join-Path (Join-Path $backupDir "codex") $skill
        if ($null -ne (Get-PathEntry $target)) { Move-Item -LiteralPath $target -Destination $old }
    }
    foreach ($skill in $restoredAgentIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        $old = Join-Path (Join-Path $backupDir "agents") $skill
        if ($null -ne (Get-PathEntry $target)) { Move-Item -LiteralPath $target -Destination $old }
    }
    foreach ($skill in $movedCurrentIds) {
        $saved = Join-Path (Join-Path $rollbackBackup "agents") $skill
        $target = Join-Path $paths.AgentsRoot $skill
        if (($null -ne (Get-PathEntry $saved)) -and ($null -eq (Get-PathEntry $target))) { Move-Item -LiteralPath $saved -Destination $target }
    }
    throw $originalError
}

Say "已恢复上一次安装前的北冥 Skill 入口和旧版 Codex 同名入口。"
Say "刚撤下的版本保存在：$rollbackBackup"
[void]$mutex.ReleaseMutex()
