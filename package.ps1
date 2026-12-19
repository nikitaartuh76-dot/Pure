$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

& .\build.ps1
python test_prism.py
if ($LASTEXITCODE -ne 0) { throw "Тесты не прошли" }

$dist = Join-Path $PSScriptRoot 'dist'
$stage = Join-Path $dist 'stage'
$zip = Join-Path $dist 'Prism-win-x64.zip'

Remove-Item $stage, $zip -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $stage | Out-Null

$items = @(
    'Prism.exe', 'core.py', 'harness.py', 'ru_desc.py', 'icon_resolver.py', 'index.html', 'icons',
    'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll',
    'install.ps1', 'Install.cmd', 'LICENSE', 'README.md'
)
foreach ($item in $items) {
    if (Test-Path $item) { Copy-Item $item (Join-Path $stage $item) -Recurse -Force }
}

Compress-Archive -Path "$stage\*" -DestinationPath $zip -Force
Remove-Item $stage -Recurse -Force
$sizeMb = [math]::Round((Get-Item $zip).Length / 1MB, 2)
Write-Host "Готово: $zip ($sizeMb МБ)" -ForegroundColor Green
