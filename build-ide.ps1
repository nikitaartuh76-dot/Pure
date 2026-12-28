$ErrorActionPreference = 'Stop'
$out = Join-Path $PSScriptRoot 'dist'
$stage = Join-Path $out ('ide-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage -Force | Out-Null
foreach ($file in @('ide/extension.js','ide/package.json','ide/pure.png','LICENSE','THIRD_PARTY_NOTICES.md','licenses','icons','ui','core.py','session_event.py','harness.py','icon_resolver.py','ru_desc.py')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $stage -Recurse
}
$parsers = New-Item -ItemType Directory -Path (Join-Path $stage 'parsers')
Get-ChildItem (Join-Path $PSScriptRoot 'parsers') -Filter '*.py' -File | Copy-Item -Destination $parsers.FullName
Push-Location $stage
try {
    npm exec --yes --package=@vscode/vsce@4.1.1 -- vsce package --allow-missing-repository --no-dependencies --out (Join-Path $out 'Pure-IDE.vsix')
    if ($LASTEXITCODE -ne 0) { throw 'VSIX packaging failed' }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
}
