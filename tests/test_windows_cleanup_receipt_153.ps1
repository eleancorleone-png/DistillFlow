$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $root 'tools/windows_cleanup_receipt_153.ps1')
function Assert-DF153([bool]$Condition, [string]$Case) {
    if (!$Condition) { throw ('DF153_TEST_FAILURE:' + $Case) }
}
$keys=@('direct_process','process_handle','checkout_acl','profile','local_account','fixture_root',
        'password_buffer','credential_handle','runner_identity_handle')
$r=New-DF153CleanupReceipt
Assert-DF153 ((Get-DF153CleanupReceipt $r).overall -ceq 'HOLD') 'UNCHECKED'
Invoke-DF153CleanupCheck $r direct_process { 'VERIFIED' }
Invoke-DF153CleanupCheck $r process_handle { throw [TimeoutException]::new('secret-path') }
Invoke-DF153CleanupCheck $r checkout_acl { throw [UnauthorizedAccessException]::new('secret-path') }
Invoke-DF153CleanupCheck $r profile { throw 'secret-path' }
Invoke-DF153CleanupCheck $r local_account { throw [System.IO.IOException]::new('secret-path') }
Invoke-DF153CleanupCheck $r fixture_root { 'NOT_CREATED' }
Invoke-DF153CleanupCheck $r password_buffer { 'UNKNOWN' }
Invoke-DF153CleanupCheck $r credential_handle { 'VERIFIED'; 'VERIFIED' }
Invoke-DF153CleanupCheck $r runner_identity_handle { 'secret-path' }
$summary=Get-DF153CleanupReceipt $r
Assert-DF153 ($summary.overall -ceq 'HOLD') 'MIXED'
Assert-DF153 ($r.direct_process.status -ceq 'VERIFIED' -and $r.process_handle.reason -ceq 'TIMEOUT' -and
    $r.checkout_acl.reason -ceq 'ACCESS_DENIED' -and $r.profile.reason -ceq 'OPERATION_OR_READBACK_FAILED' -and
    $r.local_account.reason -ceq 'IO_ERROR' -and $r.fixture_root.status -ceq 'NOT_APPLICABLE' -and
    $r.password_buffer.reason -ceq 'UNCONFIRMED' -and $r.credential_handle.reason -ceq 'UNCONFIRMED' -and
    $r.runner_identity_handle.reason -ceq 'INVALID_RESULT') 'PER_RESOURCE'
Assert-DF153 (($summary | ConvertTo-Json -Depth 5 -Compress) -cnotmatch 'secret-path') 'REDACTED'
$r=New-DF153CleanupReceipt
foreach ($key in $keys) {
    if ($key -cin @('process_handle','credential_handle','runner_identity_handle')) {
        Invoke-DF153CleanupCheck $r $key { 'DISPOSE_COMPLETED' }
    } else { Invoke-DF153CleanupCheck $r $key { 'VERIFIED' } }
}
Assert-DF153 ((Get-DF153CleanupReceipt $r).overall -ceq 'VERIFIED') 'ALL_VERIFIED'
$r.checkout_acl=[ordered]@{status='VERIFIED';reason='UNCHECKED'}
$invalid=Get-DF153CleanupReceipt $r
Assert-DF153 ($invalid.overall -ceq 'HOLD' -and
              $invalid.resources.checkout_acl.reason -ceq 'INVALID_OR_MISSING_SLOT') 'CONTRADICTORY_SLOT'
$r.checkout_acl=[ordered]@{status='VERIFIED';reason='READBACK_CONFIRMED'}
$r.Remove('profile')
$r['private-swapped-key']=[ordered]@{status='VERIFIED';reason='private-payload'}
$invalid=Get-DF153CleanupReceipt $r
Assert-DF153 ($invalid.overall -ceq 'HOLD' -and $invalid.resources.profile.reason -ceq 'INVALID_OR_MISSING_SLOT' -and
              ($invalid | ConvertTo-Json -Depth 5 -Compress) -cnotmatch 'private-') 'SWAPPED_SLOT_SCRUBBED'
Invoke-DF153CleanupCheck $r direct_process { 'VERIFIED' }
Assert-DF153 ($r.direct_process.reason -ceq 'DUPLICATE' -and
              (Get-DF153CleanupReceipt $r).overall -ceq 'HOLD') 'DUPLICATE'
$r=New-DF153CleanupReceipt
foreach ($key in $keys) { Invoke-DF153CleanupCheck $r $key { 'NOT_CREATED' } }
Assert-DF153 ((Get-DF153CleanupReceipt $r).overall -ceq 'HOLD' -and $r.profile.status -ceq 'NOT_APPLICABLE') 'ALL_NOT_CREATED'
$r=New-DF153CleanupReceipt
foreach ($key in ($keys | Select-Object -Skip 1)) { Invoke-DF153CleanupCheck $r $key { 'VERIFIED' } }
Assert-DF153 ((Get-DF153CleanupReceipt $r).overall -ceq 'HOLD' -and $r.direct_process.reason -ceq 'UNCHECKED') 'PARTIAL'
# Parse deployed supervisor without invoking it. Exact ordered resource integration,
# module load and fail-closed overall gate must exist in the production source.
$tokens=$null
$parseErrors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $root 'tools/run_windows_ordinary_companion_origin_152.ps1'),[ref]$tokens,[ref]$parseErrors)
Assert-DF153 ($parseErrors.Count -eq 0) 'SUPERVISOR_PARSE'
$calls=@($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.CommandAst] -and
        $node.GetCommandName() -ceq 'Invoke-DF153CleanupCheck'
},$true))
$actual=@($calls | ForEach-Object { $_.CommandElements[2].Value })
Assert-DF153 (($actual -join ',') -ceq ($keys -join ',')) 'SUPERVISOR_ORDERED_SLOTS'
Assert-DF153 ($ast.Extent.Text.Contains('. (Join-Path $PSScriptRoot ''windows_cleanup_receipt_153.ps1'')') -and
    $ast.Extent.Text.Contains('if ($cleanupReceipt.overall -cne ''VERIFIED'')')) 'SUPERVISOR_AGGREGATE'
# Execute actual supervisor cleanup block against portable test doubles only.
# This exercises readback failures for ACL/profile/account and later cleanup continuation.
$aclCmd=$calls[2].CommandElements[3].ScriptBlock.GetScriptBlock()
$profileCmd=$calls[3].CommandElements[3].ScriptBlock.GetScriptBlock()
$accountCmd=$calls[4].CommandElements[3].ScriptBlock.GetScriptBlock()
function Set-Acl { param($LiteralPath,$AclObject); throw [UnauthorizedAccessException]::new('secret-path') }
function Get-CimInstance { param($ClassName,$Filter,$OperationTimeoutSec); throw 'secret-path' }
function Remove-LocalUser { param($SID) }
function Get-LocalUser { $account }
$aclAttempted=$true
$checkoutAcl='synthetic'
$checkoutSddl='synthetic'
$repository='synthetic-never-accessed'
$accountAttempted=$true
$profilePathPlanned=$true
$expectedProfile='synthetic-never-accessed'
$account=[pscustomobject]@{SID=[pscustomobject]@{Value='synthetic-sid'}}
$filter='synthetic'
$r=New-DF153CleanupReceipt
Invoke-DF153CleanupCheck $r checkout_acl $aclCmd
Invoke-DF153CleanupCheck $r profile $profileCmd
Invoke-DF153CleanupCheck $r local_account $accountCmd
Invoke-DF153CleanupCheck $r runner_identity_handle { 'DISPOSE_COMPLETED' }
Assert-DF153 ($r.checkout_acl.reason -ceq 'ACCESS_DENIED' -and
              $r.profile.reason -ceq 'OPERATION_OR_READBACK_FAILED' -and
              $r.local_account.reason -ceq 'STILL_PRESENT' -and
              $r.runner_identity_handle.status -ceq 'VERIFIED') 'ACTUAL_BLOCKS_MIXED'
$processCmd=$calls[0].CommandElements[3].ScriptBlock.GetScriptBlock()
$disposeCmd=$calls[1].CommandElements[3].ScriptBlock.GetScriptBlock()
$p1=[pscustomobject]@{HasExited=$false}
$p1 | Add-Member ScriptMethod Kill { param($Tree); throw 'private-stop-failure' }
$p1 | Add-Member ScriptMethod Dispose { throw 'private-dispose-failure' }
$p2=[pscustomobject]@{HasExited=$false; Disposed=$false}
$p2 | Add-Member ScriptMethod Kill { param($Tree); $this.HasExited=$true }
$p2 | Add-Member ScriptMethod WaitForExit { param($Milliseconds); return $this.HasExited }
$p2 | Add-Member ScriptMethod Dispose { $this.Disposed=$true }
$procs=@([pscustomobject]@{P=$p1;Started=$true},[pscustomobject]@{P=$p2;Started=$true})
$r=New-DF153CleanupReceipt
Invoke-DF153CleanupCheck $r direct_process $processCmd
Invoke-DF153CleanupCheck $r process_handle $disposeCmd
Assert-DF153 ($p2.HasExited -and $p2.Disposed -and $r.direct_process.status -ceq 'HOLD' -and
              $r.process_handle.status -ceq 'HOLD') 'MULTI_HANDLE_CONTINUES'
$r=New-DF153CleanupReceipt
$streams=@(& {
    Invoke-DF153CleanupCheck $r checkout_acl {
        Write-Warning 'private-warning'
        Write-Information 'private-information' -InformationAction Continue
        Write-Host 'private-host'
        'VERIFIED'
    }
    Invoke-DF153CleanupCheck $r profile {
        Write-Error 'private-nonterminating'
        'VERIFIED'
    }
} *>&1)
Assert-DF153 ($streams.Count -eq 0 -and $r.checkout_acl.status -ceq 'VERIFIED' -and
              $r.profile.status -ceq 'HOLD') 'STREAMS_REDACTED_ERROR_FAILS_CLOSED'
Write-Output 'DF153_PORTABLE_RECEIPT_AND_SUPERVISOR_INTEGRATION_OK'

