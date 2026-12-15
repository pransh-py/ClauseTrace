# Run interactively on the operator's Windows machine. No network listener outside loopback.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$KeyFile,
    [string]$Folder = (Join-Path $env:LOCALAPPDATA 'ClauseTrace\reader-b13171'),
    [ValidateRange(0,36)][int]$GpuLayers = 18,
    [switch]$Prepare
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$baseUrl = 'https://github.com/ggml-org/llama.cpp/releases/download/b13171'
$model = 'Qwen3-8B-Q4_K_M.gguf'
$assets = @(
    @{ Name='llama-b13171-bin-win-cuda-12.4-x64.zip'; Hash='eeb76673d161f9711eccc069628d922ed2e21447f9204908a8b51c48bf07207b' },
    @{ Name='cudart-llama-bin-win-cuda-12.4-x64.zip'; Hash='8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6' },
    @{ Name=$model; Hash='d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785' }
)
if (-not (Test-Path -LiteralPath $Folder -PathType Container)) {
    New-Item -ItemType Directory -Path $Folder | Out-Null
}
foreach ($asset in $assets) {
    $path = Join-Path $Folder $asset.Name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        if (-not $Prepare) { throw "Missing pinned input. Use -Prepare first." }
        $url = "$baseUrl/$($asset.Name)"
        if ($asset.Name -eq $model) {
            $url = "https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/7c41481f57cb95916b40956ab2f0b139b296d974/$model"
        }
        & curl.exe --fail --location --retry 3 --output "$path.partial" $url
        if ($LASTEXITCODE -ne 0) { throw 'Download failed.' }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath "$path.partial").Hash -ne $asset.Hash) {
            throw 'Download hash mismatch.'
        }
        Move-Item -LiteralPath "$path.partial" -Destination $path
    }
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash -ne $asset.Hash) {
        throw "Unexpected file hash for $($asset.Name)."
    }
}
if ($Prepare) {
    Write-Output 'Inputs verified. Run without -Prepare to serve locally.'
    return
}
$credential = (Resolve-Path -LiteralPath $KeyFile).Path
if ((Get-Content -Raw -LiteralPath $credential).Trim() -cnotmatch '^[A-Za-z0-9_-]{32,128}$') {
    throw 'Expected one private API key in a plain text file.'
}
$directory = Join-Path $Folder ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $directory | Out-Null
try {
    foreach ($asset in $assets) {
        if ($asset.Name -like '*.zip') {
            Expand-Archive -LiteralPath (Join-Path $Folder $asset.Name) -DestinationPath $directory -Force
        }
    }
    $server = @(Get-ChildItem -LiteralPath $directory -Recurse -Filter llama-server.exe -File)
    if ($server.Count -ne 1) { throw 'Expected one verified llama-server executable.' }
    $oldPath = $env:PATH
    $dllPaths = Get-ChildItem -LiteralPath $directory -Recurse -Filter '*.dll' -File |
        Select-Object -ExpandProperty DirectoryName -Unique
    $env:PATH = ($dllPaths -join ';') + ';' + $oldPath
    & $server[0].FullName --model (Join-Path $Folder $model) --alias ct-qwen3-8b --host 127.0.0.1 --port 18081 --ctx-size 4096 --parallel 1 --n-gpu-layers $GpuLayers --batch-size 256 --ubatch-size 128 --api-key-file $credential --no-webui --no-slots --cache-ram 0 --no-cache-prompt --log-disable
    if ($LASTEXITCODE -ne 0) { throw 'Reader exited with an error. Check the CUDA driver and GPU layer count.' }
}
finally {
    if (Get-Variable -Name oldPath -Scope Local -ErrorAction SilentlyContinue) { $env:PATH = $oldPath }
    Remove-Item -LiteralPath $directory -Recurse -Force
}
