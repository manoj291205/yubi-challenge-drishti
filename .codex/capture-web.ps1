param([Parameter(Mandatory)][string]$Page, [Parameter(Mandatory)][string]$Path)

$browserPath = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
$outputDir = Join-Path $PSScriptRoot 'screenshots'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

foreach ($size in @('1366,768', '1920,1080')) {
    $file = Join-Path $outputDir "$Page-$($size.Replace(',', 'x')).png"
    $profile = Join-Path ([System.IO.Path]::GetTempPath()) ('drishti-preview-' + [guid]::NewGuid())
    $arguments = @('--headless', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
        '--virtual-time-budget=5000', "--window-size=$size", "--user-data-dir=`"$profile`"",
        "--screenshot=`"$file`"", "http://127.0.0.1:5199$Path")
    $browser = Start-Process -FilePath $browserPath -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (!$browser.WaitForExit(20000) -or $browser.ExitCode -ne 0 -or !(Test-Path -LiteralPath $file)) {
        throw "Could not capture $Page at $size"
    }
    Get-Item -LiteralPath $file | Select-Object Name, Length
}
