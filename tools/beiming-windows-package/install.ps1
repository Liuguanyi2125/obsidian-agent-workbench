#requires -Version 5.1
param(
    [switch]$Quiet
)

. (Join-Path $PSScriptRoot "common.ps1")

function Say([string]$Message) {
    if (-not $Quiet) { Write-Host $Message }
}

$packageRoot = $PSScriptRoot
$skillsSource = Join-Path $packageRoot "skills"
$packageManifest = Join-Path $packageRoot "MANIFEST.sha256"
$skillsManifest = Join-Path $packageRoot "SKILLS_MANIFEST.sha256"
$packageInfoPath = Join-Path $packageRoot "PACKAGE_INFO.json"

if (-not (Test-Path -LiteralPath $skillsSource -PathType Container)) {
    throw "安装失败：压缩包内缺少 skills 目录。请先完整解压 ZIP。"
}

Assert-HashManifest $packageRoot $packageManifest @("MANIFEST.sha256") | Out-Null
$packageInfo = Read-Utf8Text $packageInfoPath | ConvertFrom-Json
if ([string]$packageInfo.package_name -ne "北冥Skill Windows全量迁移包") {
    throw "安装失败：包名称不受信任。"
}
if ([string]$packageInfo.platform -ne "Windows") {
    throw "安装失败：这不是 Windows 迁移包。"
}
if ([int]$packageInfo.skill_count -ne 10) {
    throw "安装失败：Skill 数量声明不正确。"
}
if ([string]$packageInfo.package_version -notmatch '^20[0-9]{6}_v[1-9][0-9]*$') {
    throw "安装失败：版本号格式不安全。"
}
$paths = Get-BeimingPaths
$installBase = $paths.InstallBase
$releaseDir = Join-Path (Join-Path $installBase "releases") ([string]$packageInfo.package_version)
$backupRoot = Join-Path $installBase "backups"
$stateRoot = Join-Path $installBase "state"
$stateDir = Join-Path $stateRoot "last-install"
$timestamp = New-SafeTimestamp
$backupDir = Join-Path $backupRoot $timestamp
$currentPath = Join-Path $installBase "current.json"
$managedPath = Join-Path $installBase "managed.json"

New-Item -ItemType Directory -Path (Join-Path $installBase "releases") -Force | Out-Null
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
New-Item -ItemType Directory -Path $stateRoot -Force | Out-Null
New-Item -ItemType Directory -Path $paths.AgentsRoot -Force | Out-Null

$mutex = New-Object Threading.Mutex($false, "Local\BeimingSkillWindowsInstaller")
if (-not $mutex.WaitOne(0)) {
    throw "另一个北冥 Skill 安装或维护任务正在运行。"
}

$manifestSha = Get-Sha256 $skillsManifest
$alreadyCurrent = $false
$existingStateHealthy = $false
if ((Test-Path -LiteralPath $currentPath -PathType Leaf) -and (Test-Path -LiteralPath $managedPath -PathType Leaf)) {
    try {
        $existingCurrent = Read-Utf8Text $currentPath | ConvertFrom-Json
        $existingManaged = Read-Utf8Text $managedPath | ConvertFrom-Json
        $safeRelease = Assert-ManagedState $existingManaged $paths
        Assert-HashManifest (Join-Path $safeRelease "skills") ([string]$existingManaged.skills_manifest_path) @() | Out-Null
        $sameVersion = [string]$existingCurrent.package_version -eq [string]$packageInfo.package_version
        $sameManifest = [string]$existingCurrent.skills_manifest_sha256 -eq $manifestSha
        $sameRelease = [string]::Equals([IO.Path]::GetFullPath($safeRelease), [IO.Path]::GetFullPath($releaseDir), [StringComparison]::OrdinalIgnoreCase)
        $existingStatePath = Join-Path $stateDir "state.json"
        if (Test-Path -LiteralPath $existingStatePath -PathType Leaf) {
            $existingState = Read-Utf8Text $existingStatePath | ConvertFrom-Json
            Assert-InstallState $existingState $paths $safeRelease | Out-Null
            $existingStateHealthy = $true
        }
        if ($sameVersion -and $sameManifest -and $sameRelease) {
            $runtimeHealthy = $existingStateHealthy
            foreach ($entry in @($existingManaged.skills)) {
                if (-not (Test-ManagedRuntime $entry ([string]$existingManaged.skills_manifest_path))) { $runtimeHealthy = $false }
                if ($null -ne (Get-PathEntry (Join-Path $paths.CodexRoot ([string]$entry.id)))) { $runtimeHealthy = $false }
            }
            if ($runtimeHealthy) { $alreadyCurrent = $true }
        }
    }
    catch {
        $alreadyCurrent = $false
    }
}
if ($alreadyCurrent) {
    Say "相同版本已经完整安装，无需重复写入。"
    [void]$mutex.ReleaseMutex()
    exit 0
}

foreach ($stateFile in @($currentPath, $managedPath)) {
    $entry = Get-PathEntry $stateFile
    if ($null -ne $entry -and -not (Test-Path -LiteralPath $stateFile -PathType Leaf)) {
        throw "安装状态路径不是普通文件，写入前零改动停止：$stateFile"
    }
}
$stateEntry = Get-PathEntry $stateDir
if ($null -ne $stateEntry -and -not (Test-Path -LiteralPath $stateDir -PathType Container)) {
    throw "上一次安装状态不是目录，写入前零改动停止：$stateDir"
}

$releaseManifestPath = Join-Path $releaseDir "SKILLS_MANIFEST.sha256"
$reuseRelease = $false
if ((Test-Path -LiteralPath $releaseDir -PathType Container) -and (Test-Path -LiteralPath $releaseManifestPath -PathType Leaf)) {
    if ((Get-Sha256 $releaseManifestPath) -eq (Get-Sha256 $skillsManifest)) {
        try {
            Assert-HashManifest (Join-Path $releaseDir "skills") $releaseManifestPath @() | Out-Null
            $reuseRelease = $true
        }
        catch {
            $reuseRelease = $false
        }
    }
}

if (-not $reuseRelease) {
    if (Test-Path -LiteralPath $releaseDir) {
        throw "同一版本号已存在不同或损坏的内容。请使用新的 package_version，安装器已停止。"
    }
    $tempRelease = Join-Path (Join-Path $installBase "releases") (".install-" + $packageInfo.package_version + "-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $tempRelease | Out-Null
    Copy-Item -LiteralPath $skillsSource -Destination (Join-Path $tempRelease "skills") -Recurse -Force
    Copy-Item -LiteralPath $skillsManifest -Destination (Join-Path $tempRelease "SKILLS_MANIFEST.sha256")
    Copy-Item -LiteralPath $packageInfoPath -Destination (Join-Path $tempRelease "PACKAGE_INFO.json")
    Assert-HashManifest (Join-Path $tempRelease "skills") (Join-Path $tempRelease "SKILLS_MANIFEST.sha256") @() | Out-Null
    Move-Item -LiteralPath $tempRelease -Destination $releaseDir
}
else {
    Say "检测到内容完全相同的已安装版本，复用版本库。"
}

$previousStateArchive = $null
$candidateStateDir = Join-Path $stateRoot (".candidate-" + [Guid]::NewGuid().ToString("N"))
$historyRoot = Join-Path $stateRoot "history"
try {
    New-Item -ItemType Directory -Path $candidateStateDir | Out-Null
    $writeProbe = Join-Path $candidateStateDir "write-probe.tmp"
    Write-Utf8Atomic $writeProbe "probe"
    [IO.File]::Delete($writeProbe)
    if (Test-Path -LiteralPath $currentPath -PathType Leaf) {
        Copy-Item -LiteralPath $currentPath -Destination (Join-Path $candidateStateDir "previous-current.json")
    }
    if (Test-Path -LiteralPath $managedPath -PathType Leaf) {
        Copy-Item -LiteralPath $managedPath -Destination (Join-Path $candidateStateDir "previous-managed.json")
    }
    New-Item -ItemType Directory -Path $historyRoot -Force | Out-Null
    if (Test-Path -LiteralPath $stateDir) {
        $previousStateArchive = Join-Path $historyRoot ("superseded-" + $timestamp)
        Move-Item -LiteralPath $stateDir -Destination $previousStateArchive
    }
    Move-Item -LiteralPath $candidateStateDir -Destination $stateDir
}
catch {
    $originalError = $_
    New-Item -ItemType Directory -Path $historyRoot -Force | Out-Null
    if (Test-Path -LiteralPath $candidateStateDir) {
        Move-Item -LiteralPath $candidateStateDir -Destination (Join-Path $historyRoot ("failed-candidate-" + (New-SafeTimestamp)))
    }
    if ($null -ne $previousStateArchive -and (Test-Path -LiteralPath $previousStateArchive) -and -not (Test-Path -LiteralPath $stateDir)) {
        Move-Item -LiteralPath $previousStateArchive -Destination $stateDir
    }
    throw $originalError
}

$installedEntries = @()
$legacyCodexBackups = @()
$backedAgentIds = @()
$backedCodexIds = @()
$activationAttemptIds = @()

function Restore-InstallTransaction {
    foreach ($skill in $activationAttemptIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        if ($null -ne (Get-PathEntry $target)) {
            Move-PathToBackup $target (Join-Path (Join-Path $backupDir "failed-install\agents") $skill) | Out-Null
        }
    }
    foreach ($skill in $backedAgentIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        $oldAgent = Join-Path (Join-Path $backupDir "agents") $skill
        if ($null -ne (Get-PathEntry $oldAgent)) {
            Move-Item -LiteralPath $oldAgent -Destination $target
        }
    }
    foreach ($skill in $backedCodexIds) {
        $legacyCodex = Join-Path $paths.CodexRoot $skill
        $oldCodex = Join-Path (Join-Path $backupDir "codex") $skill
        if ($null -ne (Get-PathEntry $oldCodex)) {
            if ($null -ne (Get-PathEntry $legacyCodex)) {
                Move-PathToBackup $legacyCodex (Join-Path (Join-Path $backupDir "failed-install\codex") $skill) | Out-Null
            }
            New-Item -ItemType Directory -Path $paths.CodexRoot -Force | Out-Null
            Move-Item -LiteralPath $oldCodex -Destination $legacyCodex
        }
    }
    $previousCurrent = Join-Path $stateDir "previous-current.json"
    $previousManaged = Join-Path $stateDir "previous-managed.json"
    if (Test-Path -LiteralPath $previousCurrent -PathType Leaf) {
        Copy-Item -LiteralPath $previousCurrent -Destination $currentPath -Force
    }
    elseif ($null -ne (Get-PathEntry $currentPath)) {
        Move-PathToBackup $currentPath (Join-Path (Join-Path $backupDir "failed-install\metadata") "current.json") | Out-Null
    }
    if (Test-Path -LiteralPath $previousManaged -PathType Leaf) {
        Copy-Item -LiteralPath $previousManaged -Destination $managedPath -Force
    }
    elseif ($null -ne (Get-PathEntry $managedPath)) {
        Move-PathToBackup $managedPath (Join-Path (Join-Path $backupDir "failed-install\metadata") "managed.json") | Out-Null
    }
    $historyRoot = Join-Path $stateRoot "history"
    New-Item -ItemType Directory -Path $historyRoot -Force | Out-Null
    if (Test-Path -LiteralPath $stateDir) {
        Move-Item -LiteralPath $stateDir -Destination (Join-Path $historyRoot ("failed-" + (New-SafeTimestamp)))
    }
    if ($null -ne $previousStateArchive -and (Test-Path -LiteralPath $previousStateArchive)) {
        Move-Item -LiteralPath $previousStateArchive -Destination $stateDir
    }
}
try {
    # Phase 1: move all ten exact legacy entries into the same-volume transaction backup.
    foreach ($skill in $script:BeimingSkillIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        if ($null -ne (Get-PathEntry $target)) {
            Move-PathToBackup $target (Join-Path (Join-Path $backupDir "agents") $skill) | Out-Null
            $backedAgentIds += $skill
        }
        $legacyCodex = Join-Path $paths.CodexRoot $skill
        if ($null -ne (Get-PathEntry $legacyCodex)) {
            Move-PathToBackup $legacyCodex (Join-Path (Join-Path $backupDir "codex") $skill) | Out-Null
            $legacyCodexBackups += $legacyCodex
            $backedCodexIds += $skill
        }
    }

    # Phase 2: activate the complete set as real directories. Copy mode needs no Developer Mode or administrator rights.
    foreach ($skill in $script:BeimingSkillIds) {
        $target = Join-Path $paths.AgentsRoot $skill
        $source = Join-Path (Join-Path $releaseDir "skills") $skill
        if (-not (Test-Path -LiteralPath (Join-Path $source "SKILL.md") -PathType Leaf)) {
            throw "安装版本缺少 $skill/SKILL.md"
        }
        $activationAttemptIds += $skill
        if ($env:BEIMING_PACKAGE_TEST_MODE -eq "1" -and $env:BEIMING_PACKAGE_TEST_FAIL_AT -eq $skill) {
            throw "INJECTED_TEST_FAILURE_AT_$skill"
        }
        $mode = "copy"
        Copy-Item -LiteralPath $source -Destination $target -Recurse -Force
        $installedEntries += [PSCustomObject]@{
            id = $skill
            display_name = $script:BeimingDisplayNames[$skill]
            target = $target
            source = $source
            mode = $mode
        }
    }
}
catch {
    $originalError = $_
    Restore-InstallTransaction
    throw $originalError
}

$current = [ordered]@{
    schema_version = 1
    package_name = [string]$packageInfo.package_name
    package_version = [string]$packageInfo.package_version
    release_dir = $releaseDir
    skills_manifest_sha256 = $manifestSha
    installed_at = (Get-Date).ToUniversalTime().ToString("o")
}
$managed = [ordered]@{
    schema_version = 1
    release_dir = $releaseDir
    skills_manifest_path = $releaseManifestPath
    skills_manifest_sha256 = $manifestSha
    skills = $installedEntries
}
$state = [ordered]@{
    schema_version = 1
    backup_dir = $backupDir
    installed_release_dir = $releaseDir
    installed_targets = @($installedEntries | ForEach-Object { $_.target })
    legacy_codex_backups = $legacyCodexBackups
    previous_state_archive = $(if ($existingStateHealthy -and $null -ne $previousStateArchive) { $previousStateArchive } else { "" })
    created_at = (Get-Date).ToUniversalTime().ToString("o")
}
try {
    if ($env:BEIMING_PACKAGE_TEST_MODE -eq "1" -and $env:BEIMING_PACKAGE_TEST_FAIL_STATE -eq "1") {
        throw "INJECTED_TEST_STATE_WRITE_FAILURE"
    }
    Write-Utf8Atomic (Join-Path $stateDir "state.json") ($state | ConvertTo-Json -Depth 8)
    Write-Utf8Atomic $currentPath ($current | ConvertTo-Json -Depth 8)
    Write-Utf8Atomic $managedPath ($managed | ConvertTo-Json -Depth 8)
}
catch {
    $originalError = $_
    Restore-InstallTransaction
    throw $originalError
}

Say "北冥 Skill 已安装到：$installBase"
if (Test-Path -LiteralPath $backupDir) { Say "同名旧内容已备份到：$backupDir" }
Say "Codex 入口：$($paths.AgentsRoot)"
Say "请运行 verify.cmd；如 Skill 列表未刷新，请完全退出并重启 Codex。"
[void]$mutex.ReleaseMutex()
