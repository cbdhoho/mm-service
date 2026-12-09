[CmdletBinding()]
param(
    [ValidateSet('Auto', 'Default', 'Vulkan')]
    [string]$Gpu = 'Auto',
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$ollama = (Get-Command ollama.exe -CommandType Application).Source
$hostUrl = 'http://127.0.0.1:11434'

$displayClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
$adapters = @(
    Get-ChildItem -LiteralPath $displayClass -ErrorAction SilentlyContinue |
        Get-ItemProperty -ErrorAction SilentlyContinue |
        Where-Object { $_.MatchingDeviceId -match '^pci\\ven_(8086|10de|1002)' } |
        ForEach-Object { $_.DriverDesc } |
        Sort-Object -Unique
)
$hasIntel = @($adapters -match '\bIntel\b').Count -gt 0
$hasOtherGpu = @($adapters -match '\b(NVIDIA|AMD|Radeon|GeForce)\b').Count -gt 0
$enableVulkan = $Gpu -eq 'Vulkan' -or ($Gpu -eq 'Auto' -and $hasIntel -and -not $hasOtherGpu)

if ($adapters) { Write-Host "Display adapters: $($adapters -join ', ')" }
if ($enableVulkan) {
    Write-Host 'GPU profile: Vulkan with integrated GPU enabled'
} else {
    Write-Host 'GPU profile: Ollama defaults'
}

$running = $false
try {
    $version = Invoke-RestMethod -Uri "$hostUrl/api/version" -TimeoutSec 2
    $running = [bool]$version.version
} catch {
    if ($Check) { Write-Host 'Ollama is not responding on port 11434.' }
}

$env:OLLAMA_HOST = '127.0.0.1:11434'
if ($running) {
    Write-Host 'Ollama is already running. Its current GPU settings still apply.'
    & $ollama ps
    if ($enableVulkan) {
        Write-Host 'If the loaded model shows CPU, quit the existing Ollama app and run this script again.'
    }
    return
}
if ($Check) { return }

if ($enableVulkan) {
    $env:OLLAMA_VULKAN = '1'
    $env:OLLAMA_IGPU_ENABLE = '1'
} else {
    Remove-Item Env:OLLAMA_VULKAN, Env:OLLAMA_IGPU_ENABLE -ErrorAction SilentlyContinue
}
& $ollama serve
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
