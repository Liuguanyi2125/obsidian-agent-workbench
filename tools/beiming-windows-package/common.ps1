#requires -Version 5.1
Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"

$script:BeimingSkillIds = @(
    "beiming-writing",
    "beiming-order-triage",
    "beiming-client-liaison",
    "beiming-source-intake",
    "beiming-outline-planning",
    "beiming-business-plan",
    "beiming-financing-plan",
    "beiming-feasibility-study",
    "beiming-finance-review",
    "beiming-delivery-qa"
)

$script:BeimingDisplayNames = [ordered]@{
    "beiming-writing" = "北冥商业文案总控"
    "beiming-order-triage" = "北冥订单识别"
    "beiming-client-liaison" = "北冥客户对接"
    "beiming-source-intake" = "北冥资料整理"
    "beiming-outline-planning" = "北冥大纲规划"
    "beiming-business-plan" = "北冥商业计划书"
    "beiming-financing-plan" = "北冥融资计划书"
    "beiming-feasibility-study" = "北冥可行性研究"
    "beiming-finance-review" = "北冥财务复核"
    "beiming-delivery-qa" = "北冥交付质检"
}

function Get-BeimingPaths {
    $userProfile = $env:USERPROFILE
    if ($env:BEIMING_PACKAGE_TEST_MODE -eq "1") {
        if ([string]::IsNullOrWhiteSpace($env:BEIMING_TEST_USERPROFILE) -or [string]::IsNullOrWhiteSpace($env:BEIMING_TEST_DOCUMENTS)) {
            throw "测试模式必须提供隔离的用户与文档目录。"
        }
        $userProfile = $env:BEIMING_TEST_USERPROFILE
        $documents = $env:BEIMING_TEST_DOCUMENTS
    }
    else {
        $documents = [Environment]::GetFolderPath([Environment+SpecialFolder]::MyDocuments)
        if ([string]::IsNullOrWhiteSpace($documents)) {
            $documents = Join-Path $userProfile "Documents"
        }
    }
    [PSCustomObject]@{
        InstallBase = Join-Path $documents "北冥Skill工作台"
        AgentsRoot = Join-Path (Join-Path $userProfile ".agents") "skills"
        CodexRoot = Join-Path (Join-Path $userProfile ".codex") "skills"
    }
}

function Write-Utf8Text([string]$Path, [string]$Text) {
    $parent = Split-Path -Parent $Path
    if ($parent) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    [IO.File]::WriteAllText($Path, $Text, (New-Object Text.UTF8Encoding($false)))
}

function Write-Utf8Atomic([string]$Path, [string]$Text) {
    $parent = Split-Path -Parent $Path
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    $temporary = Join-Path $parent ((Split-Path -Leaf $Path) + ".tmp-" + [Guid]::NewGuid().ToString("N"))
    $replaceBackup = Join-Path $parent ((Split-Path -Leaf $Path) + ".replace-" + [Guid]::NewGuid().ToString("N"))
    Write-Utf8Text $temporary $Text
    try {
        if (Test-Path -LiteralPath $Path -PathType Leaf) {
            [IO.File]::Replace($temporary, $Path, $replaceBackup)
        }
        elseif ($null -ne (Get-PathEntry $Path)) {
            throw "状态目标不是普通文件：$Path"
        }
        else {
            [IO.File]::Move($temporary, $Path)
        }
    }
    finally {
        if (Test-Path -LiteralPath $temporary -PathType Leaf) {
            [IO.File]::Delete($temporary)
        }
        if (Test-Path -LiteralPath $replaceBackup -PathType Leaf) {
            [IO.File]::Delete($replaceBackup)
        }
    }
}

function Read-Utf8Text([string]$Path) {
    return [IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8)
}

function Get-Sha256([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-ManifestEntries([string]$ManifestPath) {
    $entries = @()
    $seen = @{}
    foreach ($line in [IO.File]::ReadAllLines($ManifestPath, [Text.Encoding]::UTF8)) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        if ($line -notmatch '^([0-9a-fA-F]{64})  (.+)$') {
            throw "校验清单格式无效：$line"
        }
        $normalized = $Matches[2].Replace('\', '/')
        $folded = $normalized.ToLowerInvariant()
        if ($seen.ContainsKey($folded)) {
            throw "校验清单包含大小写冲突或重复路径：$normalized"
        }
        $seen[$folded] = $true
        $entries += [PSCustomObject]@{
            Hash = $Matches[1].ToLowerInvariant()
            RelativePath = $normalized
        }
    }
    return @($entries)
}

function Assert-HashManifest([string]$Root, [string]$ManifestPath, [string[]]$ExcludedRelativePaths) {
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        throw "缺少校验清单：$ManifestPath"
    }
    $separator = [string][IO.Path]::DirectorySeparatorChar
    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $entries = @(Get-ManifestEntries $ManifestPath)
    $expected = @{}
    foreach ($entry in $entries) {
        $relative = $entry.RelativePath.Replace('/', $separator)
        $candidate = [IO.Path]::GetFullPath((Join-Path $rootFull $relative))
        if (-not $candidate.StartsWith($rootFull + $separator, [StringComparison]::OrdinalIgnoreCase)) {
            throw "校验清单包含越界路径：$($entry.RelativePath)"
        }
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            throw "校验文件缺失：$($entry.RelativePath)"
        }
        $actual = Get-Sha256 $candidate
        if ($actual -ne $entry.Hash) {
            throw "校验失败：$($entry.RelativePath)"
        }
        $expected[$entry.RelativePath.Replace('\', '/')] = $true
    }
    $excluded = @{}
    foreach ($item in $ExcludedRelativePaths) { $excluded[$item.Replace('\', '/')] = $true }
    $actualPaths = @(
        Get-ChildItem -LiteralPath $rootFull -Recurse -Force -File | ForEach-Object {
            $_.FullName.Substring($rootFull.Length + 1).Replace($separator, '/')
        } | Where-Object { -not $excluded.ContainsKey($_) }
    )
    foreach ($relative in $actualPaths) {
        if (-not $expected.ContainsKey($relative)) {
            throw "发现未登记文件：$relative"
        }
    }
    if ($actualPaths.Count -ne $entries.Count) {
        throw "校验文件数量不一致：清单 $($entries.Count)，实际 $($actualPaths.Count)"
    }
    $reparseEntries = @(Get-ChildItem -LiteralPath $rootFull -Recurse -Force | Where-Object {
        ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0
    })
    if ($reparseEntries.Count -gt 0) {
        throw "校验目录包含链接或重解析点，不接受：$($reparseEntries[0].FullName)"
    }
    return $entries
}

function Get-PathEntry([string]$Path) {
    $parent = Split-Path -Parent $Path
    $leaf = Split-Path -Leaf $Path
    if (-not (Test-Path -LiteralPath $parent -PathType Container)) { return $null }
    return Get-ChildItem -LiteralPath $parent -Force | Where-Object { $_.Name -eq $leaf } | Select-Object -First 1
}

function Get-JunctionTarget([string]$Path) {
    $item = Get-PathEntry $Path
    if ($null -eq $item) { return $null }
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) { return $null }
    $linkTypeProperty = $item.PSObject.Properties["LinkType"]
    if ($null -eq $linkTypeProperty -or [string]$linkTypeProperty.Value -ne "Junction") { return $null }
    $targetProperty = $item.PSObject.Properties["Target"]
    if ($null -eq $targetProperty) { return $null }
    $target = $targetProperty.Value
    if ($target -is [array]) { $target = $target[0] }
    if ([string]::IsNullOrWhiteSpace([string]$target)) { return $null }
    if (-not [IO.Path]::IsPathRooted([string]$target)) {
        $target = Join-Path (Split-Path -Parent $Path) ([string]$target)
    }
    return [IO.Path]::GetFullPath([string]$target).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
}

function Test-JunctionTarget([string]$Path, [string]$ExpectedTarget) {
    $actual = Get-JunctionTarget $Path
    if ($null -eq $actual) { return $false }
    $expected = [IO.Path]::GetFullPath($ExpectedTarget).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    return [string]::Equals($actual, $expected, [StringComparison]::OrdinalIgnoreCase)
}

function Move-PathToBackup([string]$Source, [string]$Destination) {
    if ($null -eq (Get-PathEntry $Source)) { return $false }
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    if (Test-Path -LiteralPath $Destination) {
        throw "备份目标已存在：$Destination"
    }
    Move-Item -LiteralPath $Source -Destination $Destination
    return $true
}

function Test-SkillCopy([string]$SkillId, [string]$RuntimePath, [string]$SkillsManifestPath) {
    if (-not (Test-Path -LiteralPath $RuntimePath -PathType Container)) { return $false }
    $rootItem = Get-Item -LiteralPath $RuntimePath -Force
    if (($rootItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { return $false }
    $nestedReparse = @(Get-ChildItem -LiteralPath $RuntimePath -Recurse -Force | Where-Object {
        ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0
    })
    if ($nestedReparse.Count -gt 0) { return $false }
    $entries = @(Get-ManifestEntries $SkillsManifestPath | Where-Object {
        $_.RelativePath.Replace('\', '/').StartsWith($SkillId + '/', [StringComparison]::Ordinal)
    })
    foreach ($entry in $entries) {
        $relative = $entry.RelativePath.Replace('\', '/').Substring($SkillId.Length + 1).Replace('/', [string][IO.Path]::DirectorySeparatorChar)
        $candidate = Join-Path $RuntimePath $relative
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) { return $false }
        if ((Get-Sha256 $candidate) -ne $entry.Hash) { return $false }
    }
    $actualCount = @(Get-ChildItem -LiteralPath $RuntimePath -Recurse -Force -File).Count
    return $actualCount -eq $entries.Count
}

function Test-ManagedRuntime([object]$Entry, [string]$SkillsManifestPath) {
    if ($Entry.mode -eq "junction") {
        return Test-JunctionTarget ([string]$Entry.target) ([string]$Entry.source)
    }
    if ($Entry.mode -eq "copy") {
        return Test-SkillCopy ([string]$Entry.id) ([string]$Entry.target) $SkillsManifestPath
    }
    return $false
}

function Assert-ManagedState([object]$Managed, [object]$Paths) {
    $separator = [string][IO.Path]::DirectorySeparatorChar
    $releaseRoot = [IO.Path]::GetFullPath((Join-Path $Paths.InstallBase "releases")).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $releaseDir = [IO.Path]::GetFullPath([string]$Managed.release_dir).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not $releaseDir.StartsWith($releaseRoot + $separator, [StringComparison]::OrdinalIgnoreCase)) {
        throw "受管状态的版本目录越界。"
    }
    $expectedManifest = [IO.Path]::GetFullPath((Join-Path $releaseDir "SKILLS_MANIFEST.sha256"))
    if (-not [string]::Equals($expectedManifest, [IO.Path]::GetFullPath([string]$Managed.skills_manifest_path), [StringComparison]::OrdinalIgnoreCase)) {
        throw "受管状态的清单路径不可信。"
    }
    $entries = @($Managed.skills)
    if ($entries.Count -ne $script:BeimingSkillIds.Count) {
        throw "受管状态必须恰好包含 10 个北冥 Skill。"
    }
    $seen = @{}
    foreach ($entry in $entries) {
        $id = [string]$entry.id
        if ($id -notin $script:BeimingSkillIds -or $seen.ContainsKey($id)) {
            throw "受管状态包含未知或重复 Skill：$id"
        }
        $seen[$id] = $true
        $expectedTarget = [IO.Path]::GetFullPath((Join-Path $Paths.AgentsRoot $id)).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        $expectedSource = [IO.Path]::GetFullPath((Join-Path (Join-Path $releaseDir "skills") $id)).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        if (-not [string]::Equals($expectedTarget, [IO.Path]::GetFullPath([string]$entry.target).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar), [StringComparison]::OrdinalIgnoreCase)) {
            throw "受管入口路径越界：$id"
        }
        if (-not [string]::Equals($expectedSource, [IO.Path]::GetFullPath([string]$entry.source).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar), [StringComparison]::OrdinalIgnoreCase)) {
            throw "受管真源路径越界：$id"
        }
        if ([string]$entry.mode -notin @("junction", "copy")) {
            throw "受管入口模式无效：$id"
        }
    }
    return $releaseDir
}

function Assert-InstallState([object]$State, [object]$Paths, [string]$ExpectedReleaseDir) {
    if ([int]$State.schema_version -ne 1) { throw "安装回滚状态版本无效。" }
    $separator = [string][IO.Path]::DirectorySeparatorChar
    $installBase = [IO.Path]::GetFullPath($Paths.InstallBase).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $backupRoot = [IO.Path]::GetFullPath((Join-Path $installBase "backups")).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $backupDir = [IO.Path]::GetFullPath([string]$State.backup_dir).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not $backupDir.StartsWith($backupRoot + $separator, [StringComparison]::OrdinalIgnoreCase)) { throw "安装回滚备份目录越界。" }
    $expectedRelease = [IO.Path]::GetFullPath($ExpectedReleaseDir).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $actualRelease = [IO.Path]::GetFullPath([string]$State.installed_release_dir).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not [string]::Equals($actualRelease, $expectedRelease, [StringComparison]::OrdinalIgnoreCase)) { throw "安装回滚版本目录不一致。" }
    $targets = @($State.installed_targets | ForEach-Object { [IO.Path]::GetFullPath([string]$_).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar) })
    $expectedTargets = @($script:BeimingSkillIds | ForEach-Object { [IO.Path]::GetFullPath((Join-Path $Paths.AgentsRoot $_)).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar) })
    if ($targets.Count -ne $expectedTargets.Count) { throw "安装回滚目标数量不正确。" }
    foreach ($target in $expectedTargets) {
        if (-not ($targets | Where-Object { [string]::Equals($_, $target, [StringComparison]::OrdinalIgnoreCase) })) { throw "安装回滚目标清单不完整。" }
    }
    foreach ($legacy in @($State.legacy_codex_backups)) {
        $legacyFull = [IO.Path]::GetFullPath([string]$legacy).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        $allowed = $false
        foreach ($skill in $script:BeimingSkillIds) {
            $expectedLegacy = [IO.Path]::GetFullPath((Join-Path $Paths.CodexRoot $skill)).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
            if ([string]::Equals($legacyFull, $expectedLegacy, [StringComparison]::OrdinalIgnoreCase)) { $allowed = $true; break }
        }
        if (-not $allowed) { throw "安装回滚 Codex 旧入口越界。" }
    }
    $previousStateProperty = $State.PSObject.Properties["previous_state_archive"]
    $previousState = if ($null -eq $previousStateProperty) { "" } else { [string]$previousStateProperty.Value }
    if (-not [string]::IsNullOrWhiteSpace($previousState)) {
        $historyRoot = [IO.Path]::GetFullPath((Join-Path (Join-Path $installBase "state") "history")).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        $previousStateFull = [IO.Path]::GetFullPath($previousState).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
        if (-not $previousStateFull.StartsWith($historyRoot + $separator, [StringComparison]::OrdinalIgnoreCase)) { throw "上一层回滚状态路径越界。" }
        if (-not (Test-Path -LiteralPath (Join-Path $previousStateFull "state.json") -PathType Leaf)) { throw "上一层回滚状态不存在或不完整。" }
    }
    return $true
}

function New-SafeTimestamp {
    return (Get-Date).ToString("yyyyMMdd-HHmmss-fff")
}
