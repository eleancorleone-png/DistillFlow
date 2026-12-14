[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$CandidateId)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$profileDir=Get-Item -LiteralPath $env:USERPROFILE -Force
if($profileDir.FullName -notmatch '^[A-Za-z]:\\Users\\[A-Za-z0-9_. -]+$' -or ($profileDir.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Unexpected local profile'}
$active=Join-Path $profileDir.FullName 'DF-W07-ProjectCaptureSlot-V1\w07-etw.slot'
$it=Get-Item -LiteralPath $active -Force
if($it.PSIsContainer -or ($it.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($it.Directory.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Unexpected original slot object'}
$name=Join-Path $profileDir.FullName ('DF-W07-Isolated-Slot-Candidate-'+$CandidateId)
$sourceSlot=[IO.File]::Open($active,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
try{
 if($sourceSlot.Length -gt 4096){throw 'Unexpected journal size for this review'}
 $snapshot=[byte[]]::new([int]$sourceSlot.Length)
 $sourceSlot.ReadExactly($snapshot)
 $before=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($snapshot))
 $text=[Text.UTF8Encoding]::new($false,$true).GetString($snapshot)
 $m=[regex]::Match($text,'\ADF-W07-LOCAL-SLOT-V1 (?<slot>[a-f0-9]{32})\nHELD Q03_FILE (?<old>[a-f0-9]{32} [a-f0-9]{32})\nSETTLED Q03_FILE \k<old>\nHELD Q03_FILE (?<unresolved>[a-f0-9]{32} [a-f0-9]{32})\n\z')
 if(!$m.Success -or $m.Groups['slot'].Value -ceq $CandidateId){throw 'Old journal did not match the acknowledged unresolved attempt'}
 if(Test-Path -LiteralPath $name){throw 'Candidate path already exists'}
 $null=New-Item -ItemType Directory -Path $name
 $snapshotPath=Join-Path $name 'original-slot.private.snapshot'
 $candidatePath=Join-Path $name 'w07-etw.slot'
 $header='DF-W07-LOCAL-SLOT-V1 '+$CandidateId+[char]10
 function Write-NewDurable([string]$Path,[byte[]]$Bytes){
  $s=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try{$s.Write($Bytes,0,$Bytes.Length);$s.Flush($true)}finally{$s.Dispose()}
 }
 Write-NewDurable $snapshotPath $snapshot
 Write-NewDurable $candidatePath ([Text.Encoding]::ASCII.GetBytes($header))
 $proof=Join-Path $name 'cutover.private.json'
 $blockers=@('PROSPECTIVE_RULE_REVIEW','VERIFIED_FENCING_OF_OLD_DISPATCHERS','ATOMIC_ROUTING_ALL_THREE_LANES','SEPARATE_AUTHORIZED_ACTIVATION')
 $ticket=[ordered]@{type='W07_SLOT_MIGRATION_CANDIDATE_ONLY';active=$false;capture_permitted=$false;old_journal_sha256=$before;candidate_id=$CandidateId;held_attempt_preserved=true;blockers=$blockers}
 Write-NewDurable $proof ([Text.UTF8Encoding]::new($false).GetBytes(($ticket|ConvertTo-Json -Compress)))
 if((Get-FileHash -LiteralPath $snapshotPath -Algorithm SHA256).Hash -ne $before -or
   [IO.File]::ReadAllText($candidatePath) -cne $header -or
   ((Get-Content -LiteralPath $proof -Raw|ConvertFrom-Json).capture_permitted -ne $false)){
   throw 'Candidate or retained old bytes readback failed'
 }
 $sourceSlot.Position=0
 $after=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($sourceSlot))
 if($before -ne $after){throw 'Prior slot changed'}
 [ordered]@{status='CANDIDATE_ONLY';old_journal_unchanged=$true;old_held_attempt_preserved=$true;private_snapshot_byte_verified=$true;fresh_distinct_anchor_verified=$true;production_routing_changed=$false;capture_permitted=$false;etw_started=$false;remaining=$blockers}|ConvertTo-Json -Compress
}finally{$sourceSlot.Dispose()}
