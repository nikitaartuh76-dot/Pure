$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$wvVersion = '1.0.4402.50'
$required = @('Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.Wpf.dll', 'WebView2Loader.dll')
$missing = $required | Where-Object { -not (Test-Path $_) }

if ($missing.Count -gt 0) {
    Write-Host "Скачиваю WebView2 SDK ($wvVersion) с NuGet..."
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("prism-wv2-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    try {
        $zip = Join-Path $tmp 'webview2.zip'
        Invoke-WebRequest -Uri "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$wvVersion/microsoft.web.webview2.$wvVersion.nupkg" -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $tmp -Force
        Copy-Item "$tmp\lib\net462\Microsoft.Web.WebView2.Core.dll" . -Force
        Copy-Item "$tmp\lib\net462\Microsoft.Web.WebView2.Wpf.dll" . -Force
        Copy-Item "$tmp\runtimes\win-x64\native\WebView2Loader.dll" . -Force
    } finally {
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$f = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319'
if (-not (Test-Path "$f\csc.exe")) { throw "Не найден компилятор .NET Framework ($f\csc.exe)" }

& "$f\csc.exe" /nologo /target:winexe /platform:x64 /out:Prism.exe `
    /r:System.Drawing.dll `
    /r:Microsoft.Web.WebView2.Core.dll `
    /r:Microsoft.Web.WebView2.Wpf.dll `
    /r:"$f\WPF\PresentationCore.dll" `
    /r:"$f\WPF\WindowsBase.dll" `
    /r:"$f\WPF\PresentationFramework.dll" `
    /r:System.Xaml.dll `
    /r:"$f\WPF\UIAutomationClient.dll" `
    /r:"$f\WPF\UIAutomationTypes.dll" `
    Prism.cs Dock.cs

if ($LASTEXITCODE -ne 0) { throw "Сборка завершилась с ошибкой ($LASTEXITCODE)" }
Write-Host "Prism.exe успешно собран."
