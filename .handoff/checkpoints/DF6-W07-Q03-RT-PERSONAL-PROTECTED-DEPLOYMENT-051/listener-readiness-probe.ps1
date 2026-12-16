# Metadata only, no inference and no OD02 reservation. Requires the protected manifests and manifests-v2 directories to exist before starting as the standard observer.
& {
    $ErrorActionPreference = 'Stop'
    if ($env:USERNAME -ne 'DFR51Observer') { throw '请在 DFR51Observer 的 PowerShell 运行。' }
    $r = Join-Path $env:ProgramFiles 'DistillFlow-R51'
    $exe = Join-Path $r 'Runtime\Backend\ollama.exe'
    $models = Join-Path $r 'Runtime\Models'
    $man = Join-Path $models 'manifests\registry.ollama.ai\library\qwen3\4b'
    $want = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
    if ((Get-FileHash -LiteralPath $man -Algorithm SHA256).Hash -ne $want) { throw '模型清单摘要不符。' }
    function Get-Listener {
        netstat.exe -ano -p tcp | Where-Object { $_ -match '^\s*TCP\s+\S+:11434\s+\S+\s+LISTENING\s+\d+\s*$' }
    }
    if (@(Get-Listener).Count) { throw '11434 已有监听，不覆盖。' }
    $env:OLLAMA_HOST = '127.0.0.1:11434'
    $env:OLLAMA_NO_CLOUD = '1'
    $env:OLLAMA_NOPRUNE = 'true'
    $env:OLLAMA_MODELS = $models
    $tag = Join-Path $r ('Custody\listener-' + [guid]::NewGuid().ToString('N'))
    $p = Start-Process -FilePath $exe -ArgumentList 'serve' -WorkingDirectory (Split-Path $exe) -WindowStyle Hidden -RedirectStandardOutput "$tag.out.txt" -RedirectStandardError "$tag.err.txt" -PassThru
    try {
        $rows = @()
        $ready = $false
        for ($i=0; $i -lt 150; $i++) {
            $p.Refresh()
            if ($p.HasExited) { throw "Ollama 提前退出。日志：$tag.err.txt" }
            $rows = @(Get-Listener)
            if ($rows.Count -and (Select-String -LiteralPath @("$tag.out.txt","$tag.err.txt") -SimpleMatch 'vram-based default context' -Quiet -ErrorAction SilentlyContinue)) { $ready = $true; break }
            Start-Sleep -Milliseconds 500
        }
        if (-not $ready) { Get-Content -LiteralPath "$tag.err.txt" -Tail 8; throw '75 秒内启动未就绪。' }
        if ($rows.Count -ne 1 -or $rows[0] -notmatch ('^\s*TCP\s+127\.0\.0\.1:11434\s+\S+\s+LISTENING\s+' + $p.Id + '\s*$')) { throw '监听地址或 PID 不匹配。' }
        $curl = "$env:windir\System32\curl.exe"
        $meta = & $curl --noproxy '*' --max-time 15 -fsS 'http://127.0.0.1:11434/api/tags'
        if ($LASTEXITCODE -ne 0) { Get-Content -LiteralPath "$tag.err.txt" -Tail 8; throw '启动就绪后，模型清单仍未响应。' }
        $m = @(($meta | ConvertFrom-Json).models | Where-Object { $_.name -eq 'qwen3:4b' })
        if ($m.Count -ne 1 -or ($m[0].digest -replace '^sha256:', '') -ne $want) { throw '实际加载器的模型摘要不匹配。' }
        if (-not (Select-String -LiteralPath @("$tag.out.txt","$tag.err.txt") -SimpleMatch 'Ollama cloud disabled: true' -Quiet)) { throw '日志未确认云端功能已关闭。' }
        $info = [ordered]@{ observer=$env:USERNAME; pid=$p.Id; listen='127.0.0.1:11434'; cloud_disabled=$true; model_manifest_sha256=$want; executable_sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant(); requests=@('GET /api/tags'); model_dispatched=$false }
    } finally {
        $p.Refresh()
        if (-not $p.HasExited) { $p.Kill(); if (-not $p.WaitForExit(5000)) { throw '启动的进程未在 5 秒内退出。' } }
    }
    if (@(Get-Listener).Count) { throw '验证后仍有 11434 监听，停止推进。' }
    $info['listener_stopped'] = $true
    $receipt = "$tag.json"
    $info | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $receipt -Encoding UTF8
    'R51_LISTENER_OK_STOPPED_NO_DISPATCH ' + (Get-FileHash -LiteralPath $receipt -Algorithm SHA256).Hash.ToLowerInvariant()
}
