$ErrorActionPreference = 'Stop'
$bin = Join-Path $PSScriptRoot '..\cache\coding-tools'
New-Item -Path $bin -ItemType Directory -Force | Out-Null
& npm.cmd install --prefix $bin '@anthropic-ai/claude-code@2.1.357' --no-audit --no-fund
if ($LASTEXITCODE) { throw 'Claude Code installation failed' }
$url = 'https://storage.googleapis.com/antigravity-public/antigravity-cli/1.6.3-6436761342181376/windows-x64/cli_windows_x64.exe'
$sha = 'b9948976bc16b9afd21d15c049c57402741eabf16510ed892760c706e2474d82004bdf1f72a9adf730b9ace56e01fffd60005a4f11e00f691210c0d87d1b06f8'
$exe = Join-Path $bin 'agy.exe'
if (!(Test-Path $exe) -or (Get-FileHash $exe -Algorithm SHA512).Hash -ne $sha) {
    $tmp = Join-Path $bin 'agy.download'
    curl.exe -fsSL $url -o $tmp
    if ($LASTEXITCODE -or (Get-FileHash $tmp -Algorithm SHA512).Hash -ne $sha) {
        throw 'Antigravity download or checksum failed'
    }
    Move-Item -LiteralPath $tmp -Destination $exe -Force
}
& $exe --help
if ($LASTEXITCODE) { throw 'Antigravity CLI check failed' }
& (Join-Path $bin 'node_modules\@anthropic-ai\claude-code\bin\claude.exe') --version
if ($LASTEXITCODE) { throw 'Claude Code check failed' }
