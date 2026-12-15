[CmdletBinding()]
param(
    [string]$DesktopDirectory = "",
    [switch]$Silent
)

$ErrorActionPreference = "Stop"
$appRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$startPath = Join-Path $appRoot "start.bat"
$nativePath = Join-Path $appRoot "native-ui.py"
$iconPath = Join-Path $appRoot "assets\es-moon.ico"

if (-not (Test-Path -LiteralPath $startPath -PathType Leaf)) {
    throw "找不到程序启动文件：$startPath"
}
if (-not (Test-Path -LiteralPath $iconPath -PathType Leaf)) {
    throw "找不到程序图标：$iconPath"
}

if (-not $DesktopDirectory) {
    $DesktopDirectory = [Environment]::GetFolderPath(
        [Environment+SpecialFolder]::DesktopDirectory
    )
}
if (-not $DesktopDirectory) {
    throw "无法取得当前用户的桌面目录"
}

$desktopPath = [IO.Path]::GetFullPath($DesktopDirectory)
if (-not (Test-Path -LiteralPath $desktopPath -PathType Container)) {
    New-Item -ItemType Directory -Path $desktopPath -Force | Out-Null
}

function Test-AppShortcut($link) {
    return ($link.TargetPath -eq $startPath -or
        ([IO.Path]::GetFileName($link.TargetPath) -in @("pythonw.exe", "python.exe") -and
         $link.Arguments.Trim('"') -eq $nativePath))
}

$shortcutPath = Join-Path $desktopPath "EasySell.lnk"
$legacyPath = Join-Path $desktopPath "efficent_sell.lnk"
$shell = New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $shortcutPath) {
    if (-not (Test-AppShortcut ($shell.CreateShortcut($shortcutPath)))) {
        throw "EasySell.lnk already points to another application: $shortcutPath"
    }
} elseif ((Test-Path -LiteralPath $legacyPath -PathType Leaf) -and
          (Test-AppShortcut ($shell.CreateShortcut($legacyPath)))) {
    Rename-Item -LiteralPath $legacyPath -NewName "EasySell.lnk"
}

$shortcut = $shell.CreateShortcut($shortcutPath)
$pythonw = Get-Command -Name pythonw.exe -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1
$dependencyPath = Join-Path $appRoot "node_modules\playwright-core\package.json"
if ($pythonw -and (Test-Path -LiteralPath $nativePath -PathType Leaf) -and
    (Test-Path -LiteralPath $dependencyPath -PathType Leaf)) {
    $shortcut.TargetPath = $pythonw.Source
    $shortcut.Arguments = '"' + $nativePath + '"'
    $shortcut.WindowStyle = 1
} else {
    $shortcut.TargetPath = $startPath
    $shortcut.Arguments = ""
    $shortcut.WindowStyle = 7
}
$shortcut.WorkingDirectory = $appRoot
$shortcut.IconLocation = "$iconPath,0"
$shortcut.Description = "EasySell"
$shortcut.Save()

if (-not $Silent) {
    Write-Host "桌面快捷方式已创建：$shortcutPath"
}
