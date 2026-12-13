# Windows PowerShell 5.1+ / PowerShell 7; no admin, writes, network, or host probe.
$ErrorActionPreference = 'Stop'
try {
    $root = [IO.Path]::GetFullPath($PSScriptRoot).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $m = Get-Content -LiteralPath (Join-Path $root 'SHA256SUMS.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $names = @{}
    $count = 0
    foreach ($row in $m.files) {
        $name = [string]$row.path
        if ($name -notmatch '^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$' -or
            $name -match '(^|/)\.\.?($|/)' -or $names.ContainsKey($name) -or
            $row.bytes -lt 0 -or $row.bytes -gt 2097152) { throw 'invalid manifest path' }
        $names[$name] = $true
        $path = $root
        foreach ($part in $name.Split('/')) {
            $path = Join-Path $path $part
            $item = Get-Item -LiteralPath $path -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'reparse point' }
        }
        if ($item.PSIsContainer -or $item.Length -ne $row.bytes -or
           (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ine $row.sha256) { throw 'file mismatch' }
        $count++
    }
    if ($count -eq 0) { throw 'empty' }
    [ordered]@{status='PACKAGE_BYTES_MATCH';files=$count;source_commit=$m.source_commit;
      original_host_probed=$false;dispatch_authorized=$false;personal_acceptance=$false} | ConvertTo-Json -Compress
} catch {
    Write-Output '{"status":"HOLD_PACKAGE_INTEGRITY","dispatch_authorized":false}'
    exit 2
}
