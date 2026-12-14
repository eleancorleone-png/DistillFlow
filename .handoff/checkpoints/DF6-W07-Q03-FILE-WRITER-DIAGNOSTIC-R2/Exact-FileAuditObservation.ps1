Set-StrictMode -Version Latest

function New-W07FileAuditXPath {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string[]]$ExactPaths,
        [Parameter(Mandatory)][DateTimeOffset]$FromUtc,
        [Parameter(Mandatory)][DateTimeOffset]$ThroughUtc
    )
    $duration = $ThroughUtc - $FromUtc
    if ($duration.TotalSeconds -le 0 -or $duration.TotalSeconds -gt 10) { throw 'Window must be positive and no longer than 10 seconds.' }
    $paths = @($ExactPaths | Select-Object -Unique)
    if ($paths.Count -lt 1 -or $paths.Count -gt 6) { throw 'One to six exact object names are required.' }
    $leaf = $null
    $terms = foreach ($p in $paths) {
        if ($p -notmatch '^(?:[A-Za-z]:\\|\\\?\?\\[A-Za-z]:\\|\\Device\\HarddiskVolume\d+\\|(?:\\\\\?\\|\\\?\?\\)Volume\{[0-9A-Fa-f-]{36}\}\\)' -or
            $p -match '[''"\x00-\x1f*|<>]' -or $p -match '\\(?:\.|\.\.)(?:\\|$)' -or
            $p -notmatch '\\([^\\/:]+\.etl)$') { throw 'Expected an exact ETL object path.' }
        $currentLeaf = $Matches[1]
        if ($null -ne $leaf -and $leaf -cne $currentLeaf) { throw 'Aliases must name the same exact leaf.' }
        $leaf = $currentLeaf
        "Data[@Name='ObjectName']='$p'"
    }
    $fmt = "yyyy-MM-dd'T'HH:mm:ss.fffffff'Z'"
    $lo = $FromUtc.UtcDateTime.ToString($fmt,[Globalization.CultureInfo]::InvariantCulture)
    $hi = $ThroughUtc.UtcDateTime.ToString($fmt,[Globalization.CultureInfo]::InvariantCulture)
    $predicate = $terms -join ' or '
    return "*[System[Provider[@Name='Microsoft-Windows-Security-Auditing'] and EventID=4663 and TimeCreated[@SystemTime >= '$lo' and @SystemTime <= '$hi']]][EventData[$predicate]]"
}

function Get-W07FileAuditObservation {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string[]]$ExactPaths,
        [Parameter(Mandatory)][DateTimeOffset]$FromUtc,
        [Parameter(Mandatory)][DateTimeOffset]$ThroughUtc
    )
    # Caller supplies independently bound aliases. Identical leaf names alone do not prove identity.
    $xpath = New-W07FileAuditXPath -ExactPaths $ExactPaths -FromUtc $FromUtc -ThroughUtc $ThroughUtc
    try {
        $events = @(Get-WinEvent -LogName Security -FilterXPath $xpath -MaxEvents 33 -ErrorAction Stop)
    } catch {
        if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') { throw }
        return [pscustomobject]@{state='NO_EXACT_EVENT';exact_events=0;write_access_events=0;writer_attribution='UNVERIFIED'}
    }
    if ($events.Count -ge 33) {
        return [pscustomobject]@{state='BOUND_EXCEEDED';exact_events=$null;write_access_events=$null;writer_attribution='UNVERIFIED'}
    }
    $pathsFound = 0
    $writeEvents = 0
    foreach ($ev in $events) {
        [xml]$doc = $ev.ToXml()
        $kv = @{}
        foreach ($entry in $doc.SelectNodes("/*[local-name()='Event']/*[local-name()='EventData']/*[local-name()='Data']")) {
            $key = $entry.GetAttribute('Name')
            if ($kv.ContainsKey($key)) { throw 'Duplicate security event field.' }
            $kv[$key] = $entry.InnerText
        }
        if ($kv['ObjectName'] -cnotin $ExactPaths -or $kv['ObjectType'] -cne 'File') { continue }
        ++$pathsFound
        if ($kv['AccessMask'] -match '^0x[0-9a-fA-F]{1,8}$' -and ([Convert]::ToUInt32($kv['AccessMask'].Substring(2),16) -band 6)) {
            ++$writeEvents
        }
    }
    return [pscustomobject]@{state='EXACT_QUERY_DONE';exact_events=$pathsFound;write_access_events=$writeEvents;writer_attribution='UNVERIFIED'}
}
