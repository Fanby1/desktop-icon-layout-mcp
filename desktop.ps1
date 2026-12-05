param([string]$Layout)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -Path (Join-Path $PSScriptRoot 'Desktop.cs')
$shell = New-Object -ComObject Shell.Application
$windows = $shell.Windows()
$location = 0
$root = $null
$handle = 0
$desktop = $windows.FindWindowSW([ref]$location,[ref]$root,8,[ref]$handle,1)
if (!$desktop) { throw 'Desktop Shell view unavailable. Run in the signed-in Windows desktop session.' }
if ($Layout) {
    $items = Get-Content -Raw -Encoding UTF8 -LiteralPath $Layout | ConvertFrom-Json
    [Desktop]::Place($desktop,[string[]]$items.id,[int[]]$items.x,[int[]]$items.y)
}
[Desktop]::Read($desktop) | ConvertTo-Json -Depth 5 -Compress

