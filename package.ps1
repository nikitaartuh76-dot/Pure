param([switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not $SkipBuild) {
        & .\build.ps1
        python -B test_prism.py
        if ($LASTEXITCODE -ne 0) { throw "Тесты не прошли" }
    }

    $dist = Join-Path $PSScriptRoot 'dist'
    $stage = Join-Path $dist 'stage'
    $zip = Join-Path $dist 'Pure-win-x64.zip'
    $sha = Join-Path $dist 'Pure-win-x64.zip.sha256'

    foreach ($p in @($stage, $zip, $sha)) {
        if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Recurse -Force }
    }
    New-Item -ItemType Directory -Force -Path $stage | Out-Null

    $items = @(
        'integrations.py', 'Connect-Claude.cmd',
        'Pure.exe', 'core.py', 'mcp_server.py', 'session_event.py', 'harness.py', 'ru_desc.py', 'icon_resolver.py', 'ui', 'icons',
        'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll',
        'install.ps1', 'Install.cmd', 'LICENSE', 'README.md', 'README.ru.md', 'THIRD_PARTY_NOTICES.md', 'licenses', 'docs', 'RELEASING.md'
    )
    foreach ($item in $items) {
        if (-not (Test-Path -LiteralPath $item)) { throw "Отсутствует обязательный файл релиза: $item" }
        Copy-Item -LiteralPath $item -Destination (Join-Path $stage $item) -Recurse -Force
    }

    $parserStage = Join-Path $stage 'parsers'
    New-Item -ItemType Directory -Path $parserStage | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'parsers') -Filter '*.py' -File | Copy-Item -Destination $parserStage

    Push-Location -LiteralPath $stage
    try {
        Compress-Archive -Path * -DestinationPath $zip -Force
    } finally {
        Pop-Location
    }
    Remove-Item -LiteralPath $stage -Recurse -Force
    $hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath $sha -Value "$hash  Pure-win-x64.zip" -Encoding Ascii
    $sizeMb = [math]::Round((Get-Item -LiteralPath $zip).Length / 1MB, 2)
    Write-Host "Готово: $zip ($sizeMb МБ, SHA256: $hash)" -ForegroundColor Green
} finally {
    Pop-Location
}
