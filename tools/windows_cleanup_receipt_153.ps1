# Shared receipt logic: platform-neutral and no filesystem/process operations.
function Get-DF153CleanupResources {
    'direct_process','process_handle','checkout_acl','profile','local_account',
    'fixture_root','password_buffer','credential_handle','runner_identity_handle'
}

function New-DF153CleanupReceipt {
    $slots=[ordered]@{}
    foreach ($key in (Get-DF153CleanupResources)) {
        $slots[$key]=[ordered]@{status='HOLD'; reason='UNCHECKED'}
    }
    return $slots
}

function Invoke-DF153CleanupCheck {
    param(
        [Parameter(Mandatory)][System.Collections.Specialized.OrderedDictionary]$Receipt,
        [Parameter(Mandatory)][string]$Resource,
        [Parameter(Mandatory)][scriptblock]$Check
    )
    if (!$Receipt.Contains($Resource)) { throw 'DF153_UNRECOGNIZED_RESOURCE' }
    if ($Receipt[$Resource].reason -cne 'UNCHECKED') {
        $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='DUPLICATE'}
        return
    }
    $ErrorActionPreference='Stop'
    try {
        $tokens=@(& $Check 2>$null 3>$null 4>$null 5>$null 6>$null)
        if ($tokens.Count -ne 1 -or $tokens[0] -isnot [string]) {
            $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='UNCONFIRMED'}
            return
        }
        switch -CaseSensitive ($tokens[0]) {
            VERIFIED { $Receipt[$Resource]=[ordered]@{status='VERIFIED'; reason='READBACK_CONFIRMED'} }
            DISPOSE_COMPLETED { $Receipt[$Resource]=[ordered]@{status='VERIFIED'; reason='DISPOSE_COMPLETED'} }
            STILL_PRESENT { $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='STILL_PRESENT'} }
            RESTORE_MISMATCH { $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='RESTORE_MISMATCH'} }
            UNSAFE_OBJECT { $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='UNSAFE_OBJECT'} }
            NOT_CREATED { $Receipt[$Resource]=[ordered]@{status='NOT_APPLICABLE'; reason='NOT_CREATED'} }
            UNKNOWN { $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='UNCONFIRMED'} }
            default { $Receipt[$Resource]=[ordered]@{status='HOLD'; reason='INVALID_RESULT'} }
        }
    } catch {
        # Only typed allowlist members escape; no exception texts, IDs, paths or stack traces.
        $reason = switch ($_.Exception) {
            {$_ -is [UnauthorizedAccessException]} { 'ACCESS_DENIED'; break }
            {$_ -is [TimeoutException]} { 'TIMEOUT'; break }
            {$_ -is [System.IO.IOException]} { 'IO_ERROR'; break }
            default { 'OPERATION_OR_READBACK_FAILED' }
        }
        $Receipt[$Resource]=[ordered]@{status='HOLD'; reason=$reason}
    }
}

function Get-DF153CleanupReceipt {
    param([Parameter(Mandatory)][System.Collections.Specialized.OrderedDictionary]$Receipt)
    $canonical=[ordered]@{}
    $keys=@(Get-DF153CleanupResources)
    $invalidShape=$Receipt.Count -ne $keys.Count
    $verifiedCount=0
    $hold=$false
    foreach ($key in $keys) {
        $pair=$null
        if ($key -cin @($Receipt.Keys)) { $pair=$Receipt[$key] }
        $valid=$false
        if ($pair -is [System.Collections.IDictionary] -and $pair.Count -eq 2 -and
            'status' -cin @($pair.Keys) -and 'reason' -cin @($pair.Keys) -and
            $pair['status'] -is [string] -and $pair['reason'] -is [string]) {
            $st=$pair['status']
            $why=$pair['reason']
            switch -CaseSensitive ($st) {
                VERIFIED {
                    $disposable=$key -cin @('process_handle','credential_handle','runner_identity_handle')
                    $valid=($disposable -and $why -ceq 'DISPOSE_COMPLETED') -or
                           (!$disposable -and $why -ceq 'READBACK_CONFIRMED')
                }
                NOT_APPLICABLE {
                    $valid=$why -ceq 'NOT_CREATED' -and $key -cnotin @(
                        'password_buffer','credential_handle','runner_identity_handle')
                }
                HOLD {
                    $valid=$why -cin @('UNCHECKED','DUPLICATE','UNCONFIRMED','INVALID_RESULT','STILL_PRESENT',
                        'RESTORE_MISMATCH','UNSAFE_OBJECT','ACCESS_DENIED','TIMEOUT','IO_ERROR','OPERATION_OR_READBACK_FAILED')
                }
            }
        }
        if ($valid) {
            $canonical[$key]=[ordered]@{status=$st; reason=$why}
            if ($st -ceq 'VERIFIED') { $verifiedCount++ }
            if ($st -ceq 'HOLD') { $hold=$true }
        } else {
            $canonical[$key]=[ordered]@{status='HOLD'; reason='INVALID_OR_MISSING_SLOT'}
            $invalidShape=$true
        }
    }
    $overall=if ($invalidShape -or $hold -or $verifiedCount -eq 0) { 'HOLD' } else { 'VERIFIED' }
    return [ordered]@{schema='DF153-CLEANUP-1'; overall=$overall; resources=$canonical}
}
