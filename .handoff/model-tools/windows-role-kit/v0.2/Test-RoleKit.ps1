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
Assert-True ($null -ne $init -and $null -ne $run) 'both source files parse'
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
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop') {
  foreach($scriptName in @('Initialize-DistillFlowRole.ps1','Invoke-DistillFlowDevChecks.ps1')){
    try {
      if($scriptName -like 'Initialize*'){ & (Join-Path $root $scriptName) -Mode Install -Lane Q01 }
      else { & (Join-Path $root $scriptName) -Check WorkspaceCheck }
      throw 'Unexpected success'
    } catch {
      if($_.Exception.Message -notlike 'Requires 64-bit Windows PowerShell 5.1*'){throw}
      "PASS: $scriptName refused unsupported host before Windows operations"
    }
  }
}
'INFO: no accounts, ACL changes, role services, or trials executed by this test.'
