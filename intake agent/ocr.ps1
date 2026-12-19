# OCR with Windows' built-in engine (Windows.Media.Ocr): offline, nothing to install.
# Usage: powershell -File ocr.ps1 -Path <image or pdf>   Prints a JSON array, one text per page.
# An image is one page. A PDF is rendered page by page first. Each page is tried upright and turned
# 90, 180 and 270 degrees, and the reading with the most letters is kept (phone photos are often sideways).
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
foreach ($t in "Windows.Storage.StorageFile,Windows.Storage", "Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams",
               "Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging", "Windows.Graphics.Imaging.BitmapTransform,Windows.Graphics.Imaging",
               "Windows.Media.Ocr.OcrEngine,Windows.Foundation", "Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf") {
    $null = Invoke-Expression "[$($t.Split(',')[0]),$($t.Split(',')[1]),ContentType=WindowsRuntime]"
}
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1" })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq "IAsyncAction" })[0]
function Wait-Action($a) { $t = $asTaskAction.Invoke($null, @($a)); $t.Wait(-1) | Out-Null }

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw "No OCR language is installed in Windows (Settings > Time and language > Language)." }

function Read-Stream($stream) {
    $decoder = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $best = ""
    foreach ($rot in 0, 1, 2, 3) {   # BitmapRotation: 0, 90, 180, 270 degrees clockwise
        $w = $decoder.PixelWidth; $h = $decoder.PixelHeight
        $tf = New-Object Windows.Graphics.Imaging.BitmapTransform
        $tf.Rotation = $rot
        $max = [Windows.Media.Ocr.OcrEngine]::MaxImageDimension
        if ([Math]::Max($w, $h) -gt $max) {
            $k = $max / [double][Math]::Max($w, $h); $tf.ScaledWidth = [uint32]($w * $k); $tf.ScaledHeight = [uint32]($h * $k)
        }
        $bmp = Wait-Op ($decoder.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $tf,
               [Windows.Graphics.Imaging.ExifOrientationMode]::RespectExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $res = Wait-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $text = ($res.Lines | ForEach-Object { $_.Text }) -join "`n"
        if (($text -replace "[^A-Za-z]", "").Length -gt ($best -replace "[^A-Za-z]", "").Length) { $best = $text }
    }
    $best
}

$file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path $Path).Path)) ([Windows.Storage.StorageFile])
$pages = @()
if ($Path -match "\.pdf$") {
    $pdf = Wait-Op ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
    for ($i = 0; $i -lt $pdf.PageCount; $i++) {
        $page = $pdf.GetPage($i)
        $opts = New-Object Windows.Data.Pdf.PdfPageRenderOptions
        $opts.DestinationWidth = 2000   # a larger picture reads better than the page's own size
        $ms = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
        Wait-Action ($page.RenderToStreamAsync($ms, $opts))
        $pages += , (Read-Stream $ms)
    }
} else {
    $pages += , (Read-Stream (Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])))
}
ConvertTo-Json -InputObject @($pages) -Compress
