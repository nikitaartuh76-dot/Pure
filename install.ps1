param(
    [string]$Repo = '',
    [switch]$NoDesktopShortcut,
    [switch]$NoLaunch
)
$ErrorActionPreference = 'Stop'

# 1. Check Python 3.11+ (needed for stdlib tomllib)
$py = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "Для работы Prism нужен Python 3.11+." -ForegroundColor Yellow
    Write-Host "Установите его командой: winget install Python.Python.3.12" -ForegroundColor Cyan
    exit 1
}
$verOut = & python.exe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
if ([version]$verOut -lt [version]'3.11') {
    Write-Host "Обнаружен Python $verOut, но требуется Python 3.11 или новее." -ForegroundColor Yellow
    exit 1
}

$installDir = Join-Path $env:LOCALAPPDATA 'Programs\Prism'
$srcDir = $null
$tempDir = $null

try {
    if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot 'Prism.exe'))) {
        $srcDir = $PSScriptRoot
    } elseif ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot 'build.ps1'))) {
        Write-Host "Собираю Prism.exe из исходников..."
        & (Join-Path $PSScriptRoot 'build.ps1')
        $srcDir = $PSScriptRoot
    } else {
        if (-not $Repo) {
            throw "Укажите репозиторий GitHub, например: .\install.ps1 -Repo 'username/prism'"
        }
        $tempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("prism-install-" + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
        $zip = Join-Path $tempDir 'Prism-win-x64.zip'
        $url = "https://github.com/$Repo/releases/latest/download/Prism-win-x64.zip"
        Write-Host "Скачиваю последний релиз Prism ($url)..."
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $tempDir -Force
        $srcDir = $tempDir
    }

    # Stop running Prism before updating files
    Get-Process Prism -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Milliseconds 300

    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    $files = @(
        'Prism.exe', 'core.py', 'harness.py', 'ru_desc.py', 'icon_resolver.py', 'index.html',
        'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll'
    )
    foreach ($f in $files) {
        $from = Join-Path $srcDir $f
        if (-not (Test-Path $from)) { throw "Не найден обязательный файл: $f" }
        Copy-Item $from (Join-Path $installDir $f) -Force
    }
    Copy-Item (Join-Path $srcDir 'icons') (Join-Path $installDir 'icons') -Recurse -Force

    # Write uninstaller
    $uninstallScript = @'
$ErrorActionPreference = 'SilentlyContinue'
Get-Process Prism | Stop-Process -Force
Start-Sleep -Milliseconds 300
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Prism.lnk" -Force
Remove-Item "$env:USERPROFILE\Desktop\Prism.lnk" -Force
Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Prism" -Recurse -Force
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process cmd.exe -ArgumentList "/c ping 127.0.0.1 -n 2 >nul & rmdir /s /q `"$dir`"" -WindowStyle Hidden
'@
    $uninstallPath = Join-Path $installDir 'uninstall.ps1'
    Set-Content -Path $uninstallPath -Value $uninstallScript -Encoding UTF8

    # Create shortcuts
    $wsh = New-Object -ComObject WScript.Shell
    $exePath = Join-Path $installDir 'Prism.exe'
    $startLnk = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Prism.lnk'
    $sc = $wsh.CreateShortcut($startLnk)
    $sc.TargetPath = $exePath; $sc.WorkingDirectory = $installDir; $sc.Description = 'Prism — инспектор контекста и инструментов ИИ-агентов'
    $sc.Save()

    if (-not $NoDesktopShortcut) {
        $deskLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Prism.lnk'
        $sc2 = $wsh.CreateShortcut($deskLnk)
        $sc2.TargetPath = $exePath; $sc2.WorkingDirectory = $installDir; $sc2.Description = 'Prism — инспектор контекста ИИ-агентов'
        $sc2.Save()
    }

    # Register in Windows Apps & Features (per-user, no admin required)
    $regKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Prism'
    New-Item -Path $regKey -Force | Out-Null
    Set-ItemProperty $regKey -Name DisplayName -Value 'Prism — Инспектор контекста ИИ-агентов'
    Set-ItemProperty $regKey -Name DisplayVersion -Value '1.0.0'
    Set-ItemProperty $regKey -Name Publisher -Value 'Prism'
    Set-ItemProperty $regKey -Name InstallLocation -Value $installDir
    Set-ItemProperty $regKey -Name DisplayIcon -Value $exePath
    Set-ItemProperty $regKey -Name UninstallString -Value "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$uninstallPath`""
    Set-ItemProperty $regKey -Name NoModify -Type DWord -Value 1
    Set-ItemProperty $regKey -Name NoRepair -Type DWord -Value 1

    Write-Host "Prism установлен в $installDir" -ForegroundColor Green
    if (-not $NoLaunch) {
        Start-Process -FilePath $exePath -WorkingDirectory $installDir
    }
} finally {
    if ($tempDir) { Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue }
}
