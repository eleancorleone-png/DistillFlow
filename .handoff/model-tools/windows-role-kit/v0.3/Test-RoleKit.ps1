[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
function Assert-True([bool]$Value,[string]$Name) { if(-not $Value){throw "FAIL: $Name"}; "PASS: $Name" }
function Parse-Script([string]$Name) {
    $tokens=$null; $errors=$null
    $ast=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $root $Name),[ref]$tokens,[ref]$errors)
    if($errors.Count -ne 0){throw ($errors | Out-String)}
    return $ast
}
$init=Parse-Script 'Initialize-DistillFlowRole.ps1'
$run=Parse-Script 'Invoke-DistillFlowDevChecks.ps1'
$launcher=Parse-Script 'Start-DistillFlowDevChecks.ps1'
$wizard=Parse-Script 'Open-DistillFlowDevWizard.ps1'
Assert-True ($null -ne $init -and $null -ne $run -and $null -ne $launcher -and $null -ne $wizard) 'all four scripts parse'
$assign=$init.Find({ param($node)
  $node -is [System.Management.Automation.Language.AssignmentStatementAst] -and $node.Left.Extent.Text -eq '$plans'
},$true)
$literal=$assign.Right.Find({ param($node)
  $node -is [System.Management.Automation.Language.HashtableAst]
},$true).SafeGetValue()
Assert-True ((@($literal.Keys | Sort-Object) -join ',') -eq 'Dev,Q01,Q04') 'lane is a closed list and does not contain R51'
Assert-True ((@($literal.Values | ForEach-Object Roles | Sort-Object -Unique) -join ',') -eq 'DFDevRunner,DFQ01Authority,DFQ01Observer,DFR55Observer') 'all four role names are distinct'
Assert-True ((@($literal.Values | ForEach-Object Folder | Sort-Object -Unique) -join ',') -eq 'DistillFlow-Dev,DistillFlow-Q01,DistillFlow-R55') 'three fresh lane roots'
Assert-True ($literal.Q01.Leaves.Authority.DFQ01Authority -eq 'Modify' -and -not $literal.Q01.Leaves.Authority.ContainsKey('DFQ01Observer') -and
  $literal.Q01.Leaves.Custody.DFQ01Observer -eq 'Modify' -and -not $literal.Q01.Leaves.Custody.ContainsKey('DFQ01Authority')) 'Q01 authority and custody writers do not overlap'
Assert-True (@($literal.Values | ForEach-Object {$_.Leaves.Runtime.Values} | Where-Object {$_ -ne 'ReadAndExecute'}).Count -eq 0) 'no role can write the declared runtime'
Assert-True ($literal.Dev.Leaves.Workspace.DFDevRunner -eq 'Modify') 'Dev can write its own workspace'
$commands = @($init,$run | ForEach-Object { $_.FindAll({param($n) $n -is [System.Management.Automation.Language.CommandAst]},$true) } | ForEach-Object { $_.GetCommandName() })
Assert-True (@($commands | Where-Object { $_ -in @('Invoke-Expression','Register-ScheduledTask','New-Service','Enable-PSRemoting','Set-ExecutionPolicy','Set-LocalUser','Remove-LocalUser','Start-Process') }).Count -eq 0) 'no generic execution or privilege-management bridge'
try { & (Join-Path $root 'Initialize-DistillFlowRole.ps1') -Mode Install -Lane R51 -ErrorAction Stop; throw 'Unexpected success' }
catch [System.Management.Automation.ParameterBindingException] { 'PASS: R51 rejected at argument binding' }
try { & (Join-Path $root 'Invoke-DistillFlowDevChecks.ps1') -Check RunCommand -ErrorAction Stop; throw 'Unexpected success' }
catch [System.Management.Automation.ParameterBindingException] { 'PASS: unlisted dev command rejected at argument binding' }
$approval=$init.Find({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Test-OwnerApproval'
},$true)
Assert-True ((& $approval.Body.GetScriptBlock() 'INSTALL DEV' 'Dev') -eq $true) 'exact typed approval matches lane'
foreach ($invalid in @('', 'yes', 'install dev', 'INSTALL Q01', 'INSTALL DEV ')) {
    Assert-True ((& $approval.Body.GetScriptBlock() $invalid 'Dev') -eq $false) "nonmatching approval refused: [$invalid]"
}
$lines=$init.Extent.Text
Assert-True ($lines.IndexOf('if ($WhatIfPreference)') -lt $lines.IndexOf('$answer=Read-Host')) 'WhatIf path precedes prompt'
Assert-True ($lines.IndexOf('Test-OwnerApproval $answer $Lane') -lt $lines.IndexOf('New-LocalUser -Name')) 'approval gate precedes account creation'
Assert-True ($lines.Contains('[Console]::IsInputRedirected') -and $lines.Contains('PSSenderInfo')) 'host-side redirect and remoting guards exist'
$binding=$launcher.Find({ param($node)
  $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Test-DevReceipt'
},$true).Body.GetScriptBlock()
$row=[pscustomobject]@{status='DEV_CHECK_PASS';runId='expected';check='WorkspaceCheck';actualStandardToken=$true;formalAcceptance=$false}
Assert-True ((& $binding $row 'expected' 'WorkspaceCheck') -eq $true) 'matching bounded standard-dev receipt recognized'
Assert-True ((& $binding $row 'other' 'WorkspaceCheck') -eq $false) 'unrelated child receipt denied'
Assert-True ((& $binding $row 'expected' 'PythonUnit') -eq $false) 'cross-check result denied'
$row.actualStandardToken=$false
Assert-True ((& $binding $row 'expected' 'WorkspaceCheck') -eq $false) 'failed token gate denied'
$row.actualStandardToken='true'
Assert-True ((& $binding $row 'expected' 'WorkspaceCheck') -eq $false) 'text flag cannot replace boolean token evidence'
$row.actualStandardToken=$true
$row.formalAcceptance=$true
Assert-True ((& $binding $row 'expected' 'WorkspaceCheck') -eq $false) 'invalid formal acceptance claim denied'
$held='Invoke-DistillFlowDevChecks.ps1'
$workerHash=(Get-FileHash -LiteralPath (Join-Path $root $held) -Algorithm SHA256).Hash.ToLowerInvariant()
Assert-True ($init.Extent.Text.Contains($workerHash)) 'Dev bootstrap pins exact child worker bytes'
$a=$launcher.Extent.Text
Assert-True ($a.Contains('Read-Host') -and $a.Contains('-AsSecureString') -and $a.Contains('$password.Dispose()') -and
   -not $a.Contains('ConvertFrom-SecureString') -and -not $a.Contains('GetNetworkCredential')) 'local password remains SecureString and is disposed'
Assert-True ($a.Contains('-Credential $cred -LoadUserProfile -UseNewEnvironment') -and $a.Contains('\DFDevRunner') -and
   -not $a.Contains('-Verb RunAs') -and -not $a.Contains('-EncodedCommand')) 'launch pinned standard account only; no elevation or command channel'
try { & (Join-Path $root 'Start-DistillFlowDevChecks.ps1') -Check RunCommand -ErrorAction Stop; throw 'Unexpected success' }
catch [System.Management.Automation.ParameterBindingException] { 'PASS: arbitrary launch verb rejected' }

$pick=$wizard.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Select-DevAction'},$true).Body.GetScriptBlock()
Assert-True ((& $pick '1') -eq 'InstallDev') 'wizard lane 1 is fresh Dev only'
Assert-True ((& $pick '2') -eq 'CheckDev') 'wizard lane 2 only checks'
foreach ($answer in @('', 'Y', 'Q01', 'Q04', 'R51', '3')) {
    Assert-True ((& $pick $answer) -eq 'Cancel') "unlisted/cancel choice is inert: [$answer]"
}
foreach ($file in @('Initialize-DistillFlowRole.ps1','Start-DistillFlowDevChecks.ps1')) {
    $pin=(Get-FileHash -LiteralPath (Join-Path $root $file) -Algorithm SHA256).Hash.ToLowerInvariant()
    Assert-True ($wizard.Extent.Text.Contains($pin)) "wizard pins $file"
}
$installText=$init.Extent.Text
Assert-True ($installText.Contains('Write-Host ($plan | ConvertTo-Json -Depth 6)') -and
    $installText.IndexOf('Write-Host ($plan') -lt $installText.IndexOf('$answer=Read-Host')) 'wizard displays full changes before confirmation even when capturing result'
$w=$wizard.Extent.Text
Assert-True ($w.Contains('Start-Process -FilePath $exe -Verb RunAs') -and $w.Contains('if ($ElevatedStep)') -and
    -not $w.Contains('ExecutionPolicy Bypass') -and -not $w.Contains('-EncodedCommand')) 'uses visible native consent, no UAC/policy bypass'
Assert-True (-not $w.Contains('-Lane Q01') -and -not $w.Contains('-Lane Q04') -and -not $w.Contains('-Lane R51')) 'wizard never dispatches another lane'
$s=$launcher.Extent.Text
Assert-True ($s.Contains('$OwnerWorkspaceCheck') -and $s.Contains('$Check -ne ''WorkspaceCheck''') -and $s.Contains('$BootstrapPassword.Copy()')) 'owner launcher limited to fixed workspace check and local SecureString'
$c=Get-Content -LiteralPath (Join-Path $root 'START-DEV.cmd') -Raw
Assert-True ($c.Contains('Open-DistillFlowDevWizard.ps1') -and -not $c.Contains('ExecutionPolicy')) 'double-click entrypoint uses local bundled wizard'

if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop') {
  foreach($scriptName in @('Initialize-DistillFlowRole.ps1','Invoke-DistillFlowDevChecks.ps1','Start-DistillFlowDevChecks.ps1','Open-DistillFlowDevWizard.ps1')){
    try {
      if($scriptName -like 'Initialize*'){ & (Join-Path $root $scriptName) -Mode Install -Lane Q01 }
      elseif($scriptName -like 'Open-*'){ & (Join-Path $root $scriptName) -Intent CheckDev }
      else { & (Join-Path $root $scriptName) -Check WorkspaceCheck }
      throw 'Unexpected success'
    } catch {
      if($_.Exception.Message -notlike 'Requires 64-bit Windows PowerShell 5.1*'){throw}
      "PASS: $scriptName refused unsupported host before Windows operations"
    }
  }
}
'INFO: no accounts, ACL changes, role services, or trials executed by this test.'
