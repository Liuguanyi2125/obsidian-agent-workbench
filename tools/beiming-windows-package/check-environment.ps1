#requires -Version 5.1
. (Join-Path $PSScriptRoot "common.ps1")

$checks = @()

function Add-Check([string]$Name, [string]$Status, [string]$Detail) {
    $script:checks += [PSCustomObject]@{ name = $Name; status = $Status; detail = $Detail }
}

Add-Check "Windows" $(if ($env:OS -eq "Windows_NT") { "PASS" } else { "FAIL" }) ([Environment]::OSVersion.VersionString)
Add-Check "PowerShell" $(if ([version]$PSVersionTable.PSVersion -ge [version]"5.1") { "PASS" } else { "FAIL" }) ($PSVersionTable.PSVersion.ToString())

$python = Get-Command python.exe -ErrorAction SilentlyContinue
if ($null -eq $python) { $python = Get-Command python -ErrorAction SilentlyContinue }
if ($null -eq $python) { $python = Get-Command py.exe -ErrorAction SilentlyContinue }
if ($null -eq $python) {
    Add-Check "Python" "OPTIONAL_MISSING" "普通写作可用；运行质检脚本时让 Codex 加载工作区 Python。"
}
else {
    Add-Check "Python" "PASS" $python.Source
}

$pdftoppm = Get-Command pdftoppm.exe -ErrorAction SilentlyContinue
if ($null -eq $pdftoppm) {
    Add-Check "pdftoppm" "OPTIONAL_MISSING" "正式 WPS 全页渲染时让 Codex 加载其 PDF 工具，或安装 Poppler。"
}
else {
    Add-Check "pdftoppm" "PASS" $pdftoppm.Source
}

$wpsType = [type]::GetTypeFromProgID("kwps.application", $false)
if ($null -eq $wpsType) {
    Add-Check "WPS Windows COM" "OPTIONAL_MISSING" "正式可研 WPS 原生导出需要 Windows 版 WPS 文字。"
}
else {
    Add-Check "WPS Windows COM" "PASS" "kwps.application 已注册；实际启动和PDF导出由完整验证执行。"
}

$checks | Format-Table -AutoSize
if (@($checks | Where-Object { $_.status -eq "FAIL" }).Count -gt 0) { exit 1 }
