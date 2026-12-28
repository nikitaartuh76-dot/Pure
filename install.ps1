param(
    [string]$Repo = '',
    [switch]$NoDesktopShortcut,
    [switch]$NoLaunch
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# 1. Check real Python 3.11+ (skip Windows Store alias stub)
$pyCmd = Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch '\\WindowsApps\\' } | Select-Object -First 1
$verOut = ''
if ($pyCmd) {
    $verOut = (& $pyCmd.Source -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null)
}
if (-not $pyCmd -or $LASTEXITCODE -ne 0 -or $verOut -notmatch '^\d+\.\d+$') {
    Write-Host "Для работы Pure нужен Python 3.11+." -ForegroundColor Yellow
    Write-Host "Установите его командой: winget install Python.Python.3.12" -ForegroundColor Cyan
    exit 1
}
if ([version]$verOut -lt [version]'3.11') {
    Write-Host "Обнаружен Python $verOut, но требуется Python 3.11 или новее." -ForegroundColor Yellow
    Write-Host "Обновите командой: winget install Python.Python.3.12" -ForegroundColor Cyan
    exit 1
}

# 2. Check WebView2 Evergreen Runtime
$wvKeys = @(
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
    'HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
    'HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
)
$hasWv2 = $wvKeys | Where-Object { (Get-ItemPropertyValue -LiteralPath $_ -Name pv -ErrorAction SilentlyContinue) -gt [string]"0.0.0.0" } | Select-Object -First 1
if (-not $hasWv2) {
    Write-Host "Внимание: Microsoft Edge WebView2 Runtime не обнаружен." -ForegroundColor Yellow
    Write-Host "Если окно не откроется, установите: winget install Microsoft.EdgeWebView2Runtime" -ForegroundColor Cyan
}

$installDir = Join-Path $env:LOCALAPPDATA 'Programs\Pure'
$srcDir = $null
$tempDir = $null

try {
    if ($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'Pure.exe'))) {
        $srcDir = $PSScriptRoot
    } elseif ($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'build.ps1'))) {
        Write-Host "Собираю Pure.exe из исходников..."
        & (Join-Path $PSScriptRoot 'build.ps1')
        $srcDir = $PSScriptRoot
    } else {
        if ($Repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {
            throw "Укажите корректный репозиторий GitHub, например: .\install.ps1 -Repo 'username/pure'"
        }
        $tempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("pure-install-" + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
        $zip = Join-Path $tempDir 'Pure-win-x64.zip'
        $url = "https://github.com/$Repo/releases/latest/download/Pure-win-x64.zip"
        Write-Host "Скачиваю последний релиз Pure ($url)..."
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -LiteralPath $zip -DestinationPath $tempDir -Force
        $srcDir = $tempDir
    }

    if (Get-Process -Name Pure -ErrorAction SilentlyContinue) {
        throw 'Сохраните изменения, закройте Pure и повторите установку.'
    }

    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    foreach ($subdir in @('ui','parsers')) { New-Item -ItemType Directory -Force -Path (Join-Path $installDir $subdir) | Out-Null }
    $files = @(
        'integrations.py', 'Connect-Claude.cmd',
        'Pure.exe', 'core.py', 'mcp_server.py', 'session_event.py', 'harness.py', 'ru_desc.py', 'icon_resolver.py', 'ui\index.html', 'ui\styles.css', 'ui\app.js',
        'parsers\__init__.py', 'parsers\common.py', 'parsers\evidence.py', 'parsers\codex.py', 'parsers\claude.py', 'parsers\antigravity.py',
        'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll'
    )
    foreach ($f in $files) {
        $from = Join-Path $srcDir $f
        if (-not (Test-Path -LiteralPath $from)) { throw "Не найден обязательный файл: $f" }
        Copy-Item -LiteralPath $from -Destination (Join-Path $installDir $f) -Force
    }
    $iconsSrc = Join-Path $srcDir 'icons'
    if (-not (Test-Path -LiteralPath $iconsSrc)) { throw "Не найдена папка icons" }
    foreach ($notice in @('LICENSE','THIRD_PARTY_NOTICES.md','licenses')) {
        Copy-Item -LiteralPath (Join-Path $srcDir $notice) -Destination $installDir -Recurse -Force
    }
    $iconsDst = Join-Path $installDir 'icons'
    if (Test-Path -LiteralPath $iconsDst) { Remove-Item -LiteralPath $iconsDst -Recurse -Force }
    Copy-Item -LiteralPath $iconsSrc -Destination $iconsDst -Recurse -Force

    # Safe uninstaller (validates exact Pure dir, zero cmd.exe interpolation, OneDrive-safe Desktop path)
    $uninstallScript = @'
$ErrorActionPreference = 'SilentlyContinue'
$expected = [System.IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Programs\Pure'))
$selfDir = if ($PSScriptRoot) { [System.IO.Path]::GetFullPath($PSScriptRoot) } else { '' }
if ($selfDir -ne $expected -or -not (Test-Path -LiteralPath (Join-Path $expected 'Pure.exe'))) {
    Write-Host "Отмена удаления: скрипт должен запускаться из $expected" -ForegroundColor Red
    exit 1
}
if (Get-Process -Name Pure -ErrorAction SilentlyContinue) {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show('Сохраните изменения, закройте Pure и повторите удаление.', 'Pure')
    exit 1
}
& python -I -B (Join-Path $expected 'integrations.py') disable codex antigravity claude
if (-not $?) { throw 'Failed to detach Pure hooks' }
Remove-Item -LiteralPath (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Pure.lnk') -Force
Remove-Item -LiteralPath (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Pure.lnk') -Force
Remove-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Pure' -Recurse -Force
$env:PURE_UNINSTALL_DIR = $expected
$psExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
Start-Process -FilePath $psExe -ArgumentList '-NoProfile','-WindowStyle','Hidden','-Command','Start-Sleep -Seconds 2; if ($env:PURE_UNINSTALL_DIR -and (Test-Path -LiteralPath $env:PURE_UNINSTALL_DIR)) { Remove-Item -LiteralPath $env:PURE_UNINSTALL_DIR -Recurse -Force }' -WindowStyle Hidden
'@
    $uninstallPath = Join-Path $installDir 'uninstall.ps1'
    Set-Content -LiteralPath $uninstallPath -Value $uninstallScript -Encoding UTF8

    $wsh = New-Object -ComObject WScript.Shell
    $exePath = Join-Path $installDir 'Pure.exe'
    $startLnk = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Pure.lnk'
    $sc = $wsh.CreateShortcut($startLnk)
    $sc.TargetPath = $exePath; $sc.WorkingDirectory = $installDir; $sc.Description = 'Pure — инспектор контекста и инструментов ИИ-агентов'
    $sc.Save()

    if (-not $NoDesktopShortcut) {
        $deskLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Pure.lnk'
        $sc2 = $wsh.CreateShortcut($deskLnk)
        $sc2.TargetPath = $exePath; $sc2.WorkingDirectory = $installDir; $sc2.Description = 'Pure — инспектор контекста ИИ-агентов'
        $sc2.Save()
    }

    $psExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $uninstCmd = "`"$psExe`" -NoProfile -ExecutionPolicy Bypass -File `"$uninstallPath`""
    $regKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Pure'
    New-Item -Path $regKey -Force | Out-Null
    Set-ItemProperty $regKey -Name DisplayName -Value 'Pure — Инспектор контекста ИИ-агентов'
    Set-ItemProperty $regKey -Name DisplayVersion -Value '0.3.0'
    Set-ItemProperty $regKey -Name Publisher -Value 'Pure'
    Set-ItemProperty $regKey -Name InstallLocation -Value $installDir
    Set-ItemProperty $regKey -Name DisplayIcon -Value "`"$exePath`",0"
    Set-ItemProperty $regKey -Name UninstallString -Value $uninstCmd
    Set-ItemProperty $regKey -Name QuietUninstallString -Value $uninstCmd
    Set-ItemProperty $regKey -Name NoModify -Type DWord -Value 1
    Set-ItemProperty $regKey -Name NoRepair -Type DWord -Value 1

    Write-Host "Pure установлен в $installDir" -ForegroundColor Green
    if (-not $NoLaunch) {
        Start-Process -FilePath $exePath -WorkingDirectory $installDir
    }
} finally {
    if ($tempDir) { Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue }
}
