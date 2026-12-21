# Offline evidence only. Never execute a file from the candidate.
# Verify this file against an independently held digest BEFORE invoking it.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Slot)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
function Require-Slot($condition) {
    if (!$condition) { throw 'DF_SLOT_REFUSED' }
}
function Assert-Node([string]$Path,[bool]$Directory,[bool]$Boundary) {
    $item=Get-Item -LiteralPath $Path -Force
    Require-Slot ($item.FullName -ceq $Path -and $item.PSIsContainer -eq $Directory -and
        !($item.Attributes -band [IO.FileAttributes]::ReparsePoint))
    $acl=Get-Acl -LiteralPath $Path
    $sid=[Security.Principal.SecurityIdentifier]
    $owner=$acl.GetOwner($sid)
    $types=[Security.Principal.WellKnownSidType]
    Require-Slot ($owner.IsWellKnown($types::BuiltinAdministratorsSid) -or $owner.IsWellKnown($types::LocalSystemSid))
    Require-Slot ($acl.AreAccessRulesProtected -eq $Boundary)
    $seen=@{}
    foreach ($rule in $acl.GetAccessRules($true,$true,$sid)) {
        Require-Slot ($rule.AccessControlType -eq 'Allow' -and $rule.PropagationFlags -eq 'None' -and
            $rule.IsInherited -ne $Boundary)
        if ($Directory) {Require-Slot ([int]$rule.InheritanceFlags -eq 3)}
        $who=$rule.IdentityReference
        if ($who.IsWellKnown($types::BuiltinUsersSid)) {
            $key='users'
            Require-Slot ([int]$rule.FileSystemRights -eq 0x1200a9)
        } else {
            if ($who.IsWellKnown($types::BuiltinAdministratorsSid)) {$key='admin'}
            elseif ($who.IsWellKnown($types::LocalSystemSid)) {$key='system'}
            else {throw 'DF_SLOT_PRINCIPAL'}
            Require-Slot ($rule.FileSystemRights -eq 'FullControl')
        }
        Require-Slot (!$seen.ContainsKey($key))
        $seen[$key]=$true
    }
    Require-Slot ($seen.Count -eq 3)
}
function Read-Fixed([string]$Path,[long]$Size,[string]$Hash) {
    $f=[IO.File]::Open($Path,'Open','Read','Read')
    try {
        Require-Slot ($f.Length -eq $Size)
        $raw=[byte[]]::new($Size)
        $f.ReadExactly($raw,0,[int]$Size)
        Require-Slot ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw)) -ieq $Hash)
        return ,$raw
    } finally {$f.Dispose()}
}
function Assert-Payload([string]$Root,[string]$Name,[long]$Size,[string]$Hash,[int]$Count) {
    $zip=Join-Path $Root ($Name+'.zip')
    Assert-Node $zip $false $false
    $raw=Read-Fixed $zip $Size $Hash
    $dir=Join-Path $Root $Name
    Assert-Node $dir $true $false
    $memory=[IO.MemoryStream]::new($raw,$false)
    $archive=[IO.Compression.ZipArchive]::new($memory,'Read')
    try {
        $files=@{}
        $dirs=@{}
        foreach ($entry in $archive.Entries) {
            $rel=$entry.FullName
            Require-Slot ($rel -cnotmatch '(^/|\\|:|(^|/)\.{1,2}(/|$)|//|[. ](/|$))' -and $entry.Length -le 67108864)
            if (!$entry.Name) {continue}
            Require-Slot (!$files.ContainsKey($rel))
            $files[$rel]=$entry
            while ($rel.Contains('/')) {
                $rel=$rel.Substring(0,$rel.LastIndexOf('/'))
                $dirs[$rel]=$rel
            }
        }
        Require-Slot ($files.Count -eq $Count)
        $pending=[Collections.Generic.Stack[string]]::new()
        $pending.Push($dir)
        while ($pending.Count) {
            $parent=$pending.Pop()
            foreach ($i in Get-ChildItem -LiteralPath $parent -Force) {
                $rel=[IO.Path]::GetRelativePath($dir,$i.FullName).Replace('\','/')
                Assert-Node $i.FullName $i.PSIsContainer $false
                if ($i.PSIsContainer) {
                    Require-Slot ($dirs[$rel] -ceq $rel)
                    $dirs.Remove($rel)
                    $pending.Push($i.FullName)
                } else {
                    Require-Slot ($files.ContainsKey($rel) -and $files[$rel].FullName -ceq $rel)
                    $e=$files[$rel]
                    $stream=$e.Open()
                    try {$digest=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream))}
                    finally {$stream.Dispose()}
                    $null=Read-Fixed $i.FullName $e.Length $digest
                    $files.Remove($rel)
                }
            }
        }
        Require-Slot ($files.Count -eq 0 -and $dirs.Count -eq 0)
    } finally {$archive.Dispose(); $memory.Dispose()}
}
function Assert-Runtime([string]$Root) {
    Require-Slot ($IsWindows -and [IO.Path]::IsPathFullyQualified($Root))
    Assert-Node $Root $true $true
    Assert-Payload $Root 'python314' 12663205 '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964' 37
}
function Assert-Candidate([string]$Root) {
    Assert-Runtime $Root
    Assert-Payload $Root 'assets' 42632805 '82b220902522d695b64ff28b2734d4486991832a1f177d6f4a0ba11f5df6909f' 1179
    Assert-Payload $Root 'companion' 98666 'e8e1249ce4f8c1366c0bdabd383dae155c7341f68e61459c0cf0f7463132c4fb' 11
    foreach ($row in @(@('product.zip',1259554,'ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11'),
                       @('bundle_installer.py',24820,'6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'))) {
        $path=Join-Path $Root $row[0]
        Assert-Node $path $false $false
        $null=Read-Fixed $path $row[1] $row[2]
    }
    Require-Slot (@(Get-ChildItem -LiteralPath $Root -Force).Count -eq 8)
}
if ($MyInvocation.InvocationName -ne '.') {
    try {
        Assert-Candidate $Slot
        [Console]::Out.WriteLine('DF_SLOT_SNAPSHOT_ONLY')
    } catch {[Console]::Out.WriteLine('DF_SLOT_INCOMPLETE_OR_UNTRUSTED')}
    exit 73
}
