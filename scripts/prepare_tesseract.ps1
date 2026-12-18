$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$vendor = Join-Path $root "vendor\tesseract"
$temp = Join-Path $env:TEMP "ifrs-tesseract"
$installer = Join-Path $temp "tesseract-setup.exe"
$installDir = Join-Path $temp "installed"

New-Item -ItemType Directory -Force -Path $temp | Out-Null
if (Test-Path $vendor) { Remove-Item $vendor -Recurse -Force }
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

$installerUrl = "https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.4.0.20240606.exe"
Invoke-WebRequest -Uri $installerUrl -OutFile $installer
$process = Start-Process -FilePath $installer -ArgumentList @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=$installDir") -Wait -PassThru -NoNewWindow
if ($process.ExitCode -ne 0) { throw "Tesseract installer failed with exit code $($process.ExitCode)" }

$exe = Join-Path $installDir "tesseract.exe"
if (!(Test-Path $exe)) { throw "Tesseract installer did not create tesseract.exe at $exe" }
Copy-Item $exe $vendor
Get-ChildItem $installDir -Filter "*.dll" -File -Recurse | Copy-Item -Destination $vendor
Get-ChildItem $installDir -Directory | Where-Object { $_.Name -in @("configs", "tessconfigs") } | Copy-Item -Destination $vendor -Recurse

$tessdata = Join-Path $vendor "tessdata"
New-Item -ItemType Directory -Force -Path $tessdata | Out-Null
$commit = "923915d4ced2a7235221788285785a29c4a42d4a"
foreach ($language in @("eng", "rus")) {
    $url = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/$commit/$language.traineddata"
    Invoke-WebRequest -Uri $url -OutFile (Join-Path $tessdata "$language.traineddata")
}
if (!(Test-Path (Join-Path $tessdata "eng.traineddata")) -or !(Test-Path (Join-Path $tessdata "rus.traineddata"))) {
    throw "Required Tesseract language data was not downloaded"
}
$languages = & (Join-Path $vendor "tesseract.exe") --list-langs --tessdata-dir $tessdata
if ($LASTEXITCODE -ne 0) { throw "Bundled Tesseract verification failed" }
if (($languages -notcontains "eng") -or ($languages -notcontains "rus")) {
    throw "Tesseract is missing one of required language models: rus, eng"
}
Write-Host "Bundled Tesseract prepared: $vendor"
