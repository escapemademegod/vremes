param([string]$GameDir)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$InstallDir = Join-Path $env:LOCALAPPDATA 'ArxUnifiedRT'

function Test-Game([string]$Path) {
    return $Path -and (Test-Path -LiteralPath (Join-Path $Path 'data.pak')) -and (Test-Path -LiteralPath (Join-Path $Path 'data2.pak'))
}
function Find-Game {
    $candidates = @()
    foreach ($key in 'HKCU:\Software\Valve\Steam', 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam') {
        $steam = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        foreach ($root in @($steam.SteamPath, $steam.InstallPath)) {
            if (-not $root) { continue }
            $libraries = @($root)
            $vdf = Join-Path $root 'steamapps\libraryfolders.vdf'
            if (Test-Path -LiteralPath $vdf) {
                $raw = Get-Content -LiteralPath $vdf -Raw -Encoding UTF8
                foreach ($match in [regex]::Matches($raw, '"path"\s+"([^"]+)"')) {
                    $libraries += $match.Groups[1].Value.Replace('\\', '\')
                }
            }
            foreach ($library in $libraries) { $candidates += (Join-Path $library 'steamapps\common\Arx Fatalis') }
        }
    }
    foreach ($key in Get-ChildItem -Path 'HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games' -ErrorAction SilentlyContinue) {
        $entry = Get-ItemProperty -Path $key.PSPath -ErrorAction SilentlyContinue
        if ($entry.path) { $candidates += $entry.path }
    }
    $candidates += 'C:\GOG Games\Arx Fatalis'
    foreach ($candidate in $candidates) { if (Test-Game $candidate) { return $candidate } }
    return $null
}
try {
    Write-Host '=== Arx Fatalis Unified RT: установка ===' -ForegroundColor Cyan
    if (-not $GameDir) { $GameDir = Find-Game }
    if (-not (Test-Game $GameDir)) {
        Write-Host 'Выберите папку оригинальной Arx Fatalis, где находятся data.pak и data2.pak.'
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Папка Arx Fatalis (data.pak и data2.pak)'
        if ($dialog.ShowDialog() -ne 'OK') { throw 'Папка игры не выбрана.' }
        $GameDir = $dialog.SelectedPath
        if (-not (Test-Game $GameDir)) { throw "В выбранной папке отсутствуют data.pak и/или data2.pak: $GameDir" }
    }
    $GameDir = (Resolve-Path -LiteralPath $GameDir).Path.TrimEnd('\')
    $AppSource = Join-Path $PSScriptRoot 'app'
    if (-not (Test-Path -LiteralPath (Join-Path $AppSource 'arx.exe'))) { throw 'В архиве отсутствует app\arx.exe.' }
    if (-not (Test-Path -LiteralPath (Join-Path $AppSource 'data\localisation'))) { throw 'В архиве отсутствуют игровые данные app\data.' }
    $savedGames = Join-Path $env:USERPROFILE 'Saved Games\Arx Libertatis'
    $existing = @('save', 'cfg.ini') | ForEach-Object { Join-Path $savedGames $_ } | Where-Object { Test-Path -LiteralPath $_ }
    if ($existing) {
        $backup = "$savedGames backup $(Get-Date -Format 'yyyy-MM-dd_HH-mm-ss')"
        New-Item -ItemType Directory -Path $backup -Force | Out-Null
        foreach ($item in $existing) { Copy-Item -LiteralPath $item -Destination $backup -Recurse -Force }
        Write-Host "Сейвы/настройки сохранены в: $backup"
    }
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
    Copy-Item -Path (Join-Path $AppSource '*') -Destination $InstallDir -Recurse -Force
    Get-ChildItem -LiteralPath $InstallDir -Recurse -File | Unblock-File
    $shortcutPath = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Arx Fatalis Unified RT.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = Join-Path $InstallDir 'arx.exe'
    $shortcut.Arguments = "--data-dir=`"$GameDir`""
    $shortcut.WorkingDirectory = $InstallDir
    $shortcut.Save()
    Write-Host "Установка завершена: $InstallDir" -ForegroundColor Green
    Write-Host 'Запускайте ярлык «Arx Fatalis Unified RT». Рендерер сборки — OpenGL.'
} catch {
    Write-Host "ОШИБКА: $_" -ForegroundColor Red
    exit 1
}
