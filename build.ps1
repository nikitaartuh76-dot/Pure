$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Push-Location -LiteralPath $PSScriptRoot
try {
    $wvVersion = '1.0.4402.50'
    $required = @('Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll')
    $missing = $required | Where-Object { -not (Test-Path -LiteralPath $_) }

    if ($missing.Count -gt 0) {
        Write-Host "Скачиваю WebView2 SDK ($wvVersion) с NuGet..."
        $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("prism-wv2-" + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        try {
            $zip = Join-Path $tmp 'webview2.zip'
            Invoke-WebRequest -Uri "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$wvVersion/microsoft.web.webview2.$wvVersion.nupkg" -OutFile $zip -UseBasicParsing
            if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne 'CE932A5FC2E49A050839434EEC3D31F8FF0B7CB8E2FFCC79CB541B256F4B1F2B') { throw 'WebView2 SDK checksum mismatch' }
            Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
            Copy-Item -LiteralPath "$tmp\lib\net462\Microsoft.Web.WebView2.Core.dll" -Destination . -Force
            Copy-Item -LiteralPath "$tmp\lib\net462\Microsoft.Web.WebView2.Wpf.dll" -Destination . -Force
            Copy-Item -LiteralPath "$tmp\runtimes\win-x64\native\WebView2Loader.dll" -Destination . -Force
        } finally {
            Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    $f = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
    $csc = Join-Path $f 'csc.exe'
    if (-not (Test-Path -LiteralPath $csc)) { throw "Не найден компилятор .NET Framework ($csc)" }

    & $csc /nologo /target:winexe /platform:x64 /out:Prism.exe /win32icon:Prism.ico `
        /r:System.Drawing.dll `
        /r:Microsoft.Web.WebView2.Core.dll `
        /r:Microsoft.Web.WebView2.Wpf.dll `
        /r:"$f\WPF\PresentationCore.dll" `
        /r:"$f\WPF\WindowsBase.dll" `
        /r:"$f\WPF\PresentationFramework.dll" `
        /r:System.Xaml.dll `
        Prism.cs Dock.cs

    if ($LASTEXITCODE -ne 0) { throw "Сборка завершилась с ошибкой ($LASTEXITCODE)" }
    Write-Host "Prism.exe успешно собран."
} finally {
    Pop-Location
}
