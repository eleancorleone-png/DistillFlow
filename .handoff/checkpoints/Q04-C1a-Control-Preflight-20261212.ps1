# Fixed read-only prerequisite. Run under inbox Windows PowerShell.
# A successful preflight is not a service registration or launch grant.
$ErrorActionPreference='Stop'
if($PSVersionTable.PSEdition -ne 'Desktop'){throw 'Wrong PowerShell edition'}
Add-Type -AssemblyName System.ServiceProcess
$t=[System.ServiceProcess.ServiceController]
$m=@($t.GetMethods()|Where-Object {$_.Name -eq 'WaitForStatus' -and $_.GetParameters().Count -eq 2 -and $_.GetParameters()[1].ParameterType -eq [TimeSpan]})
$null=& "$env:SystemRoot\System32\sc.exe" query DFW07WitnessC1a
$sc=$LASTEXITCODE
if($sc -ne 1060 -or $m.Count -ne 1 -or -not $t.Assembly.GlobalAssemblyCache){throw 'Read-only controller prerequisite not met'}
[ordered]@{controller_ready=$true;bounded_wait_available=$true;scm_absence=$sc;start_authorized=$false}|ConvertTo-Json -Compress
