# Windows OCR helper for screenshots.
# Output: one line per recognized line, "<Y>`t<X>`t<text>".
# Y/X are approximate pixel coordinates of the first word in each line.
# Requires Windows 10/11 with an installed OCR language pack.
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

try {
    $Path = (Resolve-Path -LiteralPath $Path -ErrorAction Stop).Path
} catch {
    Write-Error "Image not found: $Path"
    exit 2
}

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Foundation, ContentType = WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    })[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) {
    Write-Output 'NO_OCR_ENGINE'
    exit 1
}

$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
Write-Output ("LANG=" + $engine.RecognizerLanguage.LanguageTag)
foreach ($line in $result.Lines) {
    $first = $line.Words[0]
    $ys = @($first.BoundingRect.Y)
    $xs = @($first.BoundingRect.X)
    $y = [math]::Round(($ys | Measure-Object -Average).Average)
    $x = [math]::Round(($xs | Measure-Object -Minimum).Minimum)
    Write-Output ("{0}`t{1}`t{2}" -f $y, $x, $line.Text)
}
