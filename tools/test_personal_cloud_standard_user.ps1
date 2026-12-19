#requires -Version 7.2
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{64}$')][string]$ExpectedBundleSha256,
    [Parameter(Mandatory)][string]$PythonExe,
    [switch]$InstallKit,
    [switch]$WorkspacePreview,
    [switch]$IntentBindingBaseline,
    [switch]$ExpectFirstPlan,
    [string]$ExpectedKitSha256 = '',
    [string]$ExpectedInstallerSha256 = '',
    [string]$KitCandidateCommit = '',
    [string]$PrebuiltKit = '',
    [string]$FormerProductionCheckout = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$prebuilt = $PrebuiltKit -cne ''
if ($prebuilt -and (!$InstallKit -or $WorkspacePreview -or $ExpectFirstPlan -or $IntentBindingBaseline -or
    $env:GITHUB_REF -cne 'refs/heads/work/w14-checkout-free-candidate-first-result-036' -or
    $KitCandidateCommit -cne 'b898165a4e5dff57dbfadcb7b02375e7522072b8')) {
    throw 'Prebuilt kit witness requires exact 036 profile and product.'
}
# The installed recovery command verifies an actual OS user profile through
# the shared private-directory guard. Use the same disposable profile as the
# browser proof, without switching this invocation to WorkspacePreview.
$recoveryProfile = !$WorkspacePreview -and !$prebuilt -and (($env:GITHUB_REF -ceq 'refs/heads/work/w02-w09-installed-restricted-suspension-recovery-048' -or $env:GITHUB_REF -ceq 'refs/heads/work/w05-installed-handoff-route-recheck-049' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w02-w09-installed-paused-work-restage-050' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-machine-reference-prepare-051' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))))))))))
$integerPanel062 = $WorkspacePreview -and ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))
$occurrence065 = !$WorkspacePreview -and !$prebuilt -and ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))
$retainPinned064 = $WorkspacePreview -and ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))
$boundPanel081 = $WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-w11-w12-installed-task-bound-integer-verdict-view-081'
$focused082 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-w11-w13-installed-task-bound-verdict-readback-082'
$focused083 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and $env:GITHUB_REF -ceq 'refs/heads/work/w08-w09-synthetic-bound-receive-083'
$focused084 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-explicit-task-pipe-084'
$focused085 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-pipe-draft-revision-review-085'
$focused088 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and !$ExpectFirstPlan -and $env:GITHUB_REF -ceq 'refs/heads/work/w08-ci-protected-synthetic-one-time-consumption-088'
$focused087 = !$WorkspacePreview -and !$prebuilt -and !$InstallKit -and !$IntentBindingBaseline -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-pipe-use-reviewed-draft-087'
$profileNeeded = $WorkspacePreview -or $prebuilt -or $recoveryProfile
$resultPanel = $prebuilt -or ($WorkspacePreview -and $env:GITHUB_REF -cin @('refs/heads/work/v1-installed-task-result-handoff-035', 'refs/heads/work/w06-installed-selected-file-first-preview-037', 'refs/heads/work/w06-installed-offline-proposal-scope-review-038', 'refs/heads/work/w06-isolated-selected-proposal-review-copy-039', 'refs/heads/work/w13-installed-verified-outcome-shadow-comparison-040', 'refs/heads/work/v1-installed-pinned-data-verification-043', 'refs/heads/work/w12-installed-retained-result-review-044', 'refs/heads/work/w06-installed-proposal-review-copy-verify-045', 'refs/heads/work/w06-pinned-workspace-interruption-resume-046', 'refs/heads/work/w14-installed-first-task-private-directory-047', 'refs/heads/work/w02-w09-installed-restricted-suspension-recovery-048', 'refs/heads/work/w05-installed-handoff-route-recheck-049', 'refs/heads/work/w02-w09-installed-paused-work-restage-050', 'refs/heads/work/w10-installed-machine-reference-prepare-051', 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052', 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054', 'refs/heads/work/w09-installed-paused-context-continuation-055', 'refs/heads/work/w06-installed-selected-task-text-056', 'refs/heads/work/w06-installed-task-intent-change-review-057', 'refs/heads/work/w09-installed-local-draft-handoff-058', 'refs/heads/work/w11-installed-selected-integer-data-review-059', 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060', 'refs/heads/work/w11-w14-installed-integer-proposal-review-061', 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062', 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063', 'refs/heads/work/w13-w14-installed-pinned-result-keep-064', 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065', 'refs/heads/work/w08-installed-published-context-delivery-binding-066', 'refs/heads/work/w09-installed-attempt-outcome-boundary-067', 'refs/heads/work/w10-installed-reference-delivery-expiry-068', 'refs/heads/work/w12-installed-pinned-result-view-069', 'refs/heads/work/w06-installed-review-goal-change-070', 'refs/heads/work/w10-w12-installed-research-unsent-preview-071', 'refs/heads/work/w11-installed-pinned-integer-pilot-074', 'refs/heads/work/w12-first-task-explicit-result-keep-072', 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))
$shadowPanel = $WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/w13-installed-verified-outcome-shadow-comparison-040'
$reviewPanel = $WorkspacePreview -and $env:GITHUB_REF -cin @('refs/heads/work/w12-installed-retained-result-review-044', 'refs/heads/work/w06-installed-proposal-review-copy-verify-045', 'refs/heads/work/w06-pinned-workspace-interruption-resume-046', 'refs/heads/work/w14-installed-first-task-private-directory-047', 'refs/heads/work/w02-w09-installed-restricted-suspension-recovery-048', 'refs/heads/work/w05-installed-handoff-route-recheck-049', 'refs/heads/work/w02-w09-installed-paused-work-restage-050', 'refs/heads/work/w10-installed-machine-reference-prepare-051', 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052', 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054', 'refs/heads/work/w09-installed-paused-context-continuation-055', 'refs/heads/work/w06-installed-selected-task-text-056', 'refs/heads/work/w06-installed-task-intent-change-review-057', 'refs/heads/work/w09-installed-local-draft-handoff-058', 'refs/heads/work/w11-installed-selected-integer-data-review-059', 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060', 'refs/heads/work/w11-w14-installed-integer-proposal-review-061', 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062', 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063', 'refs/heads/work/w13-w14-installed-pinned-result-keep-064', 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065', 'refs/heads/work/w08-installed-published-context-delivery-binding-066', 'refs/heads/work/w09-installed-attempt-outcome-boundary-067', 'refs/heads/work/w10-installed-reference-delivery-expiry-068', 'refs/heads/work/w12-installed-pinned-result-view-069', 'refs/heads/work/w06-installed-review-goal-change-070', 'refs/heads/work/w10-w12-installed-research-unsent-preview-071', 'refs/heads/work/w11-installed-pinned-integer-pilot-074', 'refs/heads/work/w12-first-task-explicit-result-keep-072', 'refs/heads/work/w06-w12-installed-selected-task-preview-075')
$suspension048 = ($env:GITHUB_REF -ceq 'refs/heads/work/w02-w09-installed-restricted-suspension-recovery-048' -or $env:GITHUB_REF -ceq 'refs/heads/work/w05-installed-handoff-route-recheck-049' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w02-w09-installed-paused-work-restage-050' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-machine-reference-prepare-051' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))))))))))))))
$continue055 = ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))))
$taskText056 = ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))))))))
$draftHandoff058 = ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))))))
$integerReview059 = ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))
$localReference060 = ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))))
$reviewedDraft063 = !$WorkspacePreview -and ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))
$integerProposal061 = ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))
$taskReview057 = ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))
$restage050 = (($env:GITHUB_REF -ceq 'refs/heads/work/w02-w09-installed-paused-work-restage-050' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-machine-reference-prepare-051' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')))))))))))))))))))
$firstPanel = $WorkspacePreview -and ($env:GITHUB_REF -ceq 'refs/heads/work/w14-installed-first-task-private-directory-047' -or $suspension048)
$resumePanel = $firstPanel -or ($WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-pinned-workspace-interruption-resume-046')
$dataPanel = $reviewPanel -or ($WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/v1-installed-pinned-data-verification-043')
$relay = $null
$researchPanel = $WorkspacePreview -and ($resultPanel -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-local-research-032' -or $env:GITHUB_REF -ceq 'refs/heads/work/w09-retained-fallback-outcome-033' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-retained-snapshot-followup-034')
$halfPanel = $researchPanel -or ($WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/w12-isolated-fixture-workspace-029')
if ($WorkspacePreview -and ($InstallKit -or $IntentBindingBaseline -or
    (!$boundPanel081 -and !$halfPanel -and $env:GITHUB_REF -cne 'refs/heads/work/w12-offline-workspace-preview-024'))) {
    throw 'Offline workspace witness requires a separate fixed work-branch job.'
}
if ($IntentBindingBaseline -and $InstallKit) { throw 'Baseline proof and kit lanes are separate.' }
if ($ExpectFirstPlan -and !$InstallKit) { throw 'First plan requires the ordinary install-kit lane.' }

# Do not run on pull requests or self-hosted runners, or change UAC/logon policy.
if (!$IsWindows -or $env:DISTILLFLOW_WINDOWS_STANDARD_USER_TEST -cne '1' -or
    $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_REPOSITORY -ine 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REF -cnotmatch '^refs/heads/work/') {
    throw 'HOLD: needs an explicitly enabled DistillFlow trusted-branch GitHub-hosted Windows job.'
}

$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'HOLD: cannot provision a temporary local account; no installer test ran.'
}

function Protect-FixtureDirectory(
    [string]$Path, [Security.Principal.SecurityIdentifier]$StandardSid,
    [Security.AccessControl.FileSystemRights]$StandardRights,
    [Security.AccessControl.InheritanceFlags]$Inherit
) {
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($runner.User)
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($ownerSid in @($system, $admin, $runner.User)) {
        $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $ownerSid, 'FullControl', $Inherit, 'None', 'Allow'))
    }
    $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $StandardSid, $StandardRights, $Inherit, 'None', 'Allow'))
    Set-Acl -LiteralPath $Path -AclObject $acl
}

$secret = [Security.SecureString]::new()
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = [byte[]]::new(40)
$nonce = [guid]::NewGuid().ToString('N')
$userName = 'dfci-' + $nonce.Substring(0, 14)
$root = Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce)
$fixtureCreated = $false
function Get-Admission086Identity([string]$Path) {
    return ,([Admission086Identity]::Read($Path))
}

function Get-Admission086Snapshot([string[]]$Paths) {
    return @(foreach ($path in $Paths) {
        $leaf = Get-Item -LiteralPath $path -Force
        $identity = Get-Admission086Identity $path
        $entry = [ordered]@{ leaf = $leaf.Name; id = $identity; acl = (Get-Acl -LiteralPath $path).Sddl }
        if ($leaf.PSIsContainer) {
            $entry['children'] = @(Get-ChildItem -LiteralPath $path -Force -Name | Sort-Object -CaseSensitive)
        } else {
            $entry['bytes'] = $leaf.Length
            $entry['sha256'] = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        }
        $entry
    })
}

$admissionParent = $null
$consumptionParent = $null
$consumptionRoot = $null
$consumptionRootId = $null
$consumptionCleanup = $null

function Get-Consumption088Tree([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Unexpected reparse point in 088 snapshot.'
    }
    $item.FullName
    if ($item.PSIsContainer) {
        Get-ChildItem -LiteralPath $Path -Force | Sort-Object -Property Name -CaseSensitive |
            ForEach-Object { Get-Consumption088Tree $_.FullName }
    }
}

$account = $null
$started = $false
$process = $null
$ephemeralProfilePath = $null
$profileCleanup = 'not_requested'
$childExitCode = $null
$phase = 'temporary-account'
$result = $null
$problem = $null
$cleanup = [Collections.Generic.List[string]]::new()

try {
    # The password stays in SecureString; never argv, env, logs, or a file.
    $phase = 'resolve-python-executable'
    if (![IO.Path]::IsPathFullyQualified($PythonExe) -or $PythonExe -notmatch '^[A-Za-z]:\\' -or
        [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') {
        throw 'The workflow did not supply an absolute local python.exe path.'
    }
    $entry = Get-Item -LiteralPath $PythonExe
    if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'The supplied interpreter must be a regular file.'
    }
    $python = $entry.FullName

    $phase = 'temporary-account'
    $rng.GetBytes($bytes)
    $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    foreach ($char in 'Aa7!'.ToCharArray()) { $secret.AppendChar($char) }
    foreach ($value in $bytes) { $secret.AppendChar($alphabet[$value % $alphabet.Length]) }
    [Array]::Clear($bytes, 0, $bytes.Length)
    $secret.MakeReadOnly()
    $account = New-LocalUser -Name $userName -Password $secret -Description 'Temporary DistillFlow CI principal' -AccountExpires ((Get-Date).AddHours(1))
    $alreadyStandard = Get-LocalGroupMember -SID $users |
        Where-Object { $_.SID.Value -eq $account.SID.Value }
    if (!$alreadyStandard) { Add-LocalGroupMember -SID $users -Member $account }

    $phase = 'private-fixture'
    if (Test-Path -LiteralPath $root) { throw 'Unexpected fixture directory collision.' }
    $null = New-Item -Path $root -ItemType Directory
    $fixtureCreated = $true
    $inherit = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor
               [Security.AccessControl.InheritanceFlags]::ObjectInherit
    Protect-FixtureDirectory $root $account.SID 'ReadAndExecute' 'None'
    $inputs = Join-Path $root 'input'
    $scratch = Join-Path $root 'scratch'
    $null = New-Item -Path $inputs -ItemType Directory
    $null = New-Item -Path $scratch -ItemType Directory
    Protect-FixtureDirectory $inputs $account.SID 'ReadAndExecute' $inherit
    Protect-FixtureDirectory $scratch $account.SID 'Modify' $inherit
    $inputTools = Join-Path $inputs 'tools'
    $null = New-Item -Path $inputTools -ItemType Directory
    $testProfile = Join-Path $scratch 'profile'
    $null = New-Item -Path $testProfile -ItemType Directory
    $tester = 'test_personal_cloud_standard_user.py'
    if ($InstallKit) {
        if ($ExpectedKitSha256 -cnotmatch '^[a-f0-9]{64}$' -or
            $ExpectedInstallerSha256 -cnotmatch '^[a-f0-9]{64}$' -or
            $KitCandidateCommit -cnotmatch '^[a-f0-9]{40}$') {
            throw 'Invalid pinned kit setup.'
        }
        $pwsh = [Environment]::ProcessPath
        if (![IO.Path]::IsPathFullyQualified($pwsh) -or [IO.Path]::GetFileName($pwsh) -ine 'pwsh.exe') {
            throw 'The hosted fixture PowerShell executable is unavailable.'
        }
        $kitInputs = @('check_personal_cloud_install_kit.ps1', $tester)
        if ($ExpectFirstPlan) { $kitInputs += 'check_personal_cloud_kit_first_plan.py' }
        if ($prebuilt) { $kitInputs += @('check_personal_cloud_workspace_preview.py','check_personal_cloud_workspace_half.py','check_personal_cloud_half_transaction.py','check_personal_cloud_result_handoff.py') }
        foreach ($source in $kitInputs) {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        $kit = Join-Path $inputs 'consumer-kit.zip'
        if ($prebuilt) {
            $phase = 'stage-native-pinned-existing-kit'
            if (![IO.Path]::IsPathFullyQualified($PrebuiltKit) -or $PrebuiltKit -cnotmatch '^[A-Za-z]:\\' -or
                ![IO.Path]::IsPathFullyQualified($FormerProductionCheckout) -or
                [IO.Path]::GetFullPath($FormerProductionCheckout) -ine (Join-Path $env:RUNNER_TEMP 'df036-source') -or
                (Test-Path -LiteralPath $FormerProductionCheckout) -or
                (Test-Path -LiteralPath (Join-Path $env:GITHUB_WORKSPACE '.git')) -or
                (Test-Path -LiteralPath $kit)) {
                throw 'Expected the staged kit outside the unavailable checkout.'
            }
            $stagedKit = Get-Item -LiteralPath $PrebuiltKit
            if ($stagedKit.PSIsContainer -or ($stagedKit.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $stagedKit.Length -le 0 -or $stagedKit.Length -ge 1572864 -or
                (Get-FileHash -LiteralPath $stagedKit.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedKitSha256) {
                throw 'Existing kit failed native pin or size check.'
            }
            [IO.File]::Copy($stagedKit.FullName, $kit, $false)
            if ((Get-FileHash -LiteralPath $kit -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedKitSha256) {
                throw 'Credentialed input differs from the prebuilt kit.'
            }
        } else {
            $phase = 'build-pin-matched-install-kit'
            $builder = Join-Path $PSScriptRoot 'build_personal_cloud_install_kit.py'
            $built = & $python -B -S $builder --output $kit --candidate-commit $KitCandidateCommit --kit-source-commit $env:GITHUB_SHA
            if ($LASTEXITCODE -ne 0) { throw 'Building the exact kit on Windows failed.' }
            $kitReport = $built | ConvertFrom-Json -AsHashtable
            if ($kitReport['candidate_commit'] -cne $KitCandidateCommit -or
                $kitReport['kit_source_commit'] -cne $env:GITHUB_SHA -or
                $kitReport['inner_sha256'] -cne $ExpectedBundleSha256 -or
                $kitReport['installer_sha256'] -cne $ExpectedInstallerSha256 -or
                $kitReport['outer_sha256'] -cne $ExpectedKitSha256 -or
                (Get-FileHash -LiteralPath $kit -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedKitSha256) {
                throw 'Windows kit does not match approved pins.'
            }
        }
    } elseif ($focused088) {
        $phase = 'protected-admission-provision-086'
        if ($env:GITHUB_RUN_ID -cnotmatch '\A[0-9]+\z' -or
            $env:GITHUB_RUN_ATTEMPT -cnotmatch '\A[0-9]+\z' -or
            $env:GITHUB_SHA -cnotmatch '\A[a-f0-9]{40}\z') {
            throw 'HOLD: run coordinates missing.'
        }
        Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class Admission086Identity {
    [StructLayout(LayoutKind.Sequential)]
    private struct Info {
        public uint Attributes, CreationLow, CreationHigh, AccessLow, AccessHigh,
                    WriteLow, WriteHigh, Volume, SizeHigh, SizeLow, Links, IndexHigh, IndexLow;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true, ExactSpelling = true)]
    private static extern SafeFileHandle CreateFileW(string path, uint access, uint share, IntPtr sec,
        uint disposition, uint flags, IntPtr template);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetFileInformationByHandle(SafeFileHandle handle, out Info info);

    public static ulong[] Read(string path) {
        using (var handle = CreateFileW(path, 0x80, 7, IntPtr.Zero, 3, 0x02200000, IntPtr.Zero)) {
            Info info;
            if (handle.IsInvalid || !GetFileInformationByHandle(handle, out info))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            if ((info.Attributes & 0x400) != 0 || info.Volume == 0 ||
                (info.IndexHigh == 0 && info.IndexLow == 0))
                throw new InvalidOperationException("Unexpected reparse point or unusable native identity.");
            return new ulong[] { info.Volume, ((ulong)info.IndexHigh << 32) | info.IndexLow };
        }
    }
}
'@
        $probe = 'check_personal_cloud_ci_admission_086.py'
        foreach ($source in @('bundle_installer.py', $probe, $tester)) {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        $consumer = 'check_personal_cloud_ci_consumption_088.py'
        $consumerScript = Join-Path $inputTools $consumer
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $consumer) -Destination $consumerScript
        $newRecordRoot = Join-Path $inputs 'consumption-088'
        $null = New-Item -Path $newRecordRoot -ItemType Directory
        Protect-FixtureDirectory $newRecordRoot $account.SID 'ReadAndExecute' $inherit
        $consumptionRootId = Get-Admission086Identity $newRecordRoot
        $consumptionRoot = $newRecordRoot
        $recordAcl = (Get-Acl -LiteralPath $consumptionRoot).Sddl
        $setsParent = Join-Path $inputs 'admission-086'
        $null = New-Item -Path $setsParent -ItemType Directory
        $utf8 = [Text.UTF8Encoding]::new($false)
        $tracked = @($root, $inputs, $inputTools, $setsParent, (Join-Path $inputTools $probe),
            (Join-Path $inputTools $tester), (Join-Path $inputTools 'bundle_installer.py'))
        $sets = @(foreach ($name in @('a', 'b')) {
            $setDir = Join-Path $setsParent $name
            $target = Join-Path $scratch ('admit-086-' + $name)
            $null = New-Item -Path $setDir, $target -ItemType Directory
            $tracked += @($setDir, $target)
            # Fresh CI-authored data only: independent occurrence IDs and distinct task bodies/layouts.
            $marker = [guid]::NewGuid().ToString('N')
            if ($name -ceq 'a') {
                $fn = 'orchard_' + $marker.Substring(0, 12)
                $task = "def ${fn}(n):`n    return n + 2"
                $proposal = [ordered]@{ before = 'n + 2'; after = 'n + 3' }
                $cases = [ordered]@{ schema = 'DF-INTEGER-REVIEW/1'; target = $fn; signature = @('n')
                    cases = @([ordered]@{inputs = @(5); expected = 8},[ordered]@{inputs = @(-1);expected = 2}) }
            } else {
                $fn = 'tickets_' + $marker.Substring(0, 12)
                $task = "def ${fn}(x, y):`n    return x - y"
                $proposal = [ordered]@{ before = 'x - y'; after = 'y - x' }
                $cases = [ordered]@{ schema = 'DF-INTEGER-REVIEW/1'; target = $fn; signature = @('x','y')
                    cases = @([ordered]@{inputs = @(7,3);expected = -4},[ordered]@{inputs = @(3,7);expected = 4}) }
            }
            $data = @($task, ($proposal | ConvertTo-Json -Compress), ($cases | ConvertTo-Json -Depth 8 -Compress))
            $i = 0
            $orderedPins = @(foreach ($leaf in @('original.py', 'proposal.json', 'cases.json')) {
                $path = Join-Path $setDir $leaf
                [IO.File]::WriteAllText($path, $data[$i++] + [char]10, $utf8)
                $tracked += $path
                [ordered]@{ name = $leaf; id = (Get-Admission086Identity $path)
                    sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
            })
            [ordered]@{ name = $name; root_id = (Get-Admission086Identity $target); root_path = $target; inputs = $orderedPins }
        })
        $plan = [ordered]@{
            schema = 'DF.CI.ADMISSION.086/1'; sid = $account.SID.Value
            run_id = $env:GITHUB_RUN_ID; run_attempt = $env:GITHUB_RUN_ATTEMPT
            commit = $env:GITHUB_SHA; nonce = $nonce; bundle_sha256 = $ExpectedBundleSha256
            anchor_id = (Get-Admission086Identity $inputs); sets = $sets
        }
        $control = Join-Path $inputs 'admission-086.json'
        [IO.File]::WriteAllText($control, ($plan | ConvertTo-Json -Depth 8 -Compress), $utf8)
        $launchControl = Join-Path $inputs 'launch-086.json'
        [IO.File]::WriteAllText($launchControl, ([ordered]@{
            sid = $account.SID.Value; run_id = $env:GITHUB_RUN_ID; run_attempt = $env:GITHUB_RUN_ATTEMPT
            commit = $env:GITHUB_SHA; nonce = $nonce; bundle_sha256 = $ExpectedBundleSha256
        } | ConvertTo-Json -Compress), $utf8)
        $unreadable = Join-Path $setsParent 'unreadable.txt'
        [IO.File]::WriteAllText($unreadable, 'Protected synthetic refusal sentinel only.', $utf8)
        $unreadableAcl = [Security.AccessControl.FileSecurity]::new()
        $unreadableAcl.SetOwner($runner.User)
        $unreadableAcl.SetAccessRuleProtection($true, $false)
        foreach ($ownerSid in @($system, $admin, $runner.User)) {
            $unreadableAcl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
                $ownerSid, 'FullControl', 'Allow'))
        }
        Set-Acl -LiteralPath $unreadable -AclObject $unreadableAcl
        $tracked += @($control, $launchControl, $unreadable)
        $bundle = Join-Path $inputs 'preview.zip'
        $builder = Join-Path $PSScriptRoot 'build_personal_cloud_bundle.py'
        & $python -B -S $builder --output $bundle | Out-Null
        if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256) {
            throw 'Building the same pinned archive on Windows failed.'
        }
        $tracked += @($bundle, $consumerScript)
        $admissionParent = [ordered]@{ expected_sid = $account.SID.Value
            launcher_sid = $runner.User.Value; run_id = $env:GITHUB_RUN_ID; run_attempt = $env:GITHUB_RUN_ATTEMPT
            nonce = $nonce; snapshot_before = @(Get-Admission086Snapshot $tracked)
            snapshot_after = $null; unchanged = $false }
    } elseif ($IntentBindingBaseline) {
        foreach ($source in @('bundle_installer.py', 'check_personal_cloud_intent_binding_baseline.py', $tester)) {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        $phase = 'build-pin-matched-intent-binding-baseline'
        $bundle = Join-Path $inputs 'preview.zip'
        $builder = Join-Path $PSScriptRoot 'build_personal_cloud_bundle.py'
        & $python -B -S $builder --output $bundle --candidate-commit 'ae8fa1f5bcb623718e623f31e23ec93d4f8494ed' | Out-Null
        if ($LASTEXITCODE -ne 0 -or $ExpectedBundleSha256 -cne '17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999' -or
            (Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256) {
            throw 'Unable to rebuild the exact 0.18.0 intent baseline.'
        }
    } else {
        if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-selected-reference-draft-handoff-079' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-review-selected-reference-draft-080') {
            $source079 = 'check_personal_cloud_selected_reference_draft_handoff_079.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source079) -Destination $inputTools
        }
        if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-review-selected-reference-draft-080') {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'check_personal_cloud_review_selected_reference_draft_080.py') -Destination $inputTools
        }
        if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w11-installed-task-bound-integer-verdict-078') {
            $bound078 = Join-Path $inputTools 'task-bound-078'
            $null = New-Item -ItemType Directory -Path $bound078
            foreach ($source078 in @('check_personal_cloud_task_bound_integer_verdict_078.py', 'check_personal_cloud_integer_proposal_review_061.py', 'check_personal_cloud_task_intent_review_057.py', 'check_personal_cloud_selected_task_text_056.py')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source078) -Destination $bound078
            }
        }
        if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-confirmed-handoff-result-readback-077') {
            $source = 'check_personal_cloud_handoff_result_readback_077.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination $inputTools
        }
        foreach ($source in @('bundle_installer.py', 'smoke_personal_cloud_windows.py', 'check_personal_cloud_half_transaction.py', 'check_personal_cloud_public_half_dependency.py', 'check_personal_cloud_rt_review.py', 'check_personal_cloud_w08.py', 'check_personal_cloud_published_context.py', 'check_personal_cloud_restart_context.py', 'check_personal_cloud_shared_memory_restart.py', 'check_personal_cloud_w09.py', 'check_personal_cloud_w11.py', 'check_personal_cloud_w10.py', 'check_personal_cloud_task_reuse.py', 'check_personal_cloud_w12.py', 'check_personal_cloud_doctor.py', 'check_personal_cloud_w09_precise_history.py', 'check_personal_cloud_preview_dependency.py', 'check_personal_cloud_handoff_review.py', 'check_personal_cloud_edit_intent.py', 'check_personal_cloud_intent_binding.py', 'check_personal_cloud_proposal_scope_review.py', 'check_personal_cloud_proposal_review_copy.py', $tester)) {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
    
        if (($env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-machine-reference-prepare-051' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))))))) -and !$WorkspacePreview) {
            $source = 'check_personal_cloud_machine_reference_051.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if (($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))))) -and !$WorkspacePreview) {
            $source = 'check_personal_cloud_two_turn_reference_054.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($occurrence065) {
            $source = 'check_personal_cloud_fixture_occurrence_065.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            [IO.File]::WriteAllText((Join-Path $inputs 'fixture-occurrence-065.mode'), 'fixed-065')
        }
        if ($suspension048 -and !$WorkspacePreview) {
            $source = 'check_personal_cloud_suspension_recovery_048.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            if ($restage050) {
                [IO.File]::WriteAllText((Join-Path $inputs 'restage-050.mode'), 'fixed-050')
            }
        }
        if ($taskText056 -and !$WorkspacePreview) {
            $historicalTask = Get-Item -LiteralPath $env:DISTILLFLOW_TASK_TEXT_BASELINE
            if ($historicalTask.PSIsContainer -or ($historicalTask.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical task text baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalTask.FullName -Destination (Join-Path $inputs 'historical-task-text.zip')
            $source = 'check_personal_cloud_selected_task_text_056.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($taskReview057 -and !$WorkspacePreview) {
            $historicalReview = Get-Item -LiteralPath $env:DISTILLFLOW_TASK_REVIEW_BASELINE
            if ($historicalReview.PSIsContainer -or ($historicalReview.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical task review baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalReview.FullName -Destination (Join-Path $inputs 'historical-task-review.zip')
            $source = 'check_personal_cloud_task_intent_review_057.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($draftHandoff058 -and !$WorkspacePreview) {
            $historicalDraft = Get-Item -LiteralPath $env:DISTILLFLOW_DRAFT_HANDOFF_BASELINE
            if ($historicalDraft.PSIsContainer -or ($historicalDraft.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical draft handoff baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalDraft.FullName -Destination (Join-Path $inputs 'historical-draft-handoff.zip')
            $source = 'check_personal_cloud_local_draft_handoff_058.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($integerReview059 -and !$WorkspacePreview) {
            $historicalDraft = Get-Item -LiteralPath $env:DISTILLFLOW_INTEGER_REVIEW_BASELINE
            if ($historicalDraft.PSIsContainer -or ($historicalDraft.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical integer review baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalDraft.FullName -Destination (Join-Path $inputs 'historical-integer-review.zip')
            $source = 'check_personal_cloud_selected_integer_review_059.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($reviewedDraft063 -and !$WorkspacePreview) {
            $historicalDraft = Get-Item -LiteralPath $env:DISTILLFLOW_REVIEWED_DRAFT_BASELINE
            if ($historicalDraft.PSIsContainer -or ($historicalDraft.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical reviewed draft baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalDraft.FullName -Destination (Join-Path $inputs 'historical-reviewed-draft.zip')
            if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070') {
                $goalArchive = Get-Item -LiteralPath $env:DISTILLFLOW_GOAL_REVIEW_BASELINE
                if ($goalArchive.PSIsContainer -or ($goalArchive.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'Historical goal review baseline must be a regular file.'
                }
                Copy-Item -LiteralPath $goalArchive.FullName -Destination (Join-Path $inputs 'historical-goal-review.zip')
            }
            $source = 'check_personal_cloud_use_reviewed_draft_063.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($integerProposal061 -and !$WorkspacePreview) {
            $historicalDraft = Get-Item -LiteralPath $env:DISTILLFLOW_INTEGER_PROPOSAL_BASELINE
            if ($historicalDraft.PSIsContainer -or ($historicalDraft.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical integer proposal review baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalDraft.FullName -Destination (Join-Path $inputs 'historical-integer-proposal.zip')
            $source = 'check_personal_cloud_integer_proposal_review_061.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($localReference060 -and !$WorkspacePreview) {
            $historicalDraft = Get-Item -LiteralPath $env:DISTILLFLOW_LOCAL_REFERENCE_BASELINE
            if ($historicalDraft.PSIsContainer -or ($historicalDraft.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical explicit local reference baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $historicalDraft.FullName -Destination (Join-Path $inputs 'historical-local-reference.zip')
            $source = 'check_personal_cloud_explicit_local_reference_060.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        }
        if ($continue055 -and !$WorkspacePreview) {
            [IO.File]::WriteAllText((Join-Path $inputs 'continue-055.mode'), 'fixed-055')
        }
        if ($focused083) {
            foreach ($source083 in @('check_personal_cloud_w08_w09_bound_receive_083.py')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source083) -Destination $inputTools
            }
        }
        if ($focused084) {
            foreach ($source084 in @('check_personal_cloud_task_pipe_084.py')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source084) -Destination $inputTools
            }
        }
        if ($focused087) {
            Copy-Item -LiteralPath (Join-Path $env:RUNNER_TEMP 'df-historical-pipe-review-085.zip') -Destination $inputs
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'check_personal_cloud_pipe_use_reviewed_draft_087.py') -Destination $inputTools
        }
        if ($focused085 -or $focused087) {
            foreach ($source085 in @('check_personal_cloud_pipe_revision_review_085.py')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source085) -Destination $inputTools
            }
        }
        if ($focused082) {
            foreach ($source082 in @('check_personal_cloud_task_bound_verdict_readback_082.py', 'check_personal_cloud_task_bound_integer_verdict_078.py', 'check_personal_cloud_integer_proposal_review_061.py', 'check_personal_cloud_task_intent_review_057.py', 'check_personal_cloud_selected_task_text_056.py')) {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source082) -Destination $inputTools
            }
        }
        if ($WorkspacePreview) {
            if ($boundPanel081) {
                foreach ($source081 in @('check_personal_cloud_task_bound_integer_view_081.py', 'check_personal_cloud_workspace_preview.py', 'check_personal_cloud_integer_workbench_062.py', 'check_personal_cloud_task_bound_integer_verdict_078.py', 'check_personal_cloud_integer_proposal_review_061.py', 'check_personal_cloud_task_intent_review_057.py', 'check_personal_cloud_selected_task_text_056.py')) {
                    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source081) -Destination $inputTools
                }
            }
            if ($integerPanel062) {
                $old062 = Get-Item -LiteralPath $env:DISTILLFLOW_INTEGER_WORKBENCH_BASELINE
                if ($old062.PSIsContainer -or ($old062.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                    (Get-FileHash -LiteralPath $old062.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'f7b2d79a481fea8073499af1725c14533500e3e2bab2648c4fcb129c581a9a0c') {
                    throw 'Historical workbench archive is not the fixed baseline.'
                }
                Copy-Item -LiteralPath $old062.FullName -Destination (Join-Path $inputs 'historical-integer-workbench.zip')
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'check_personal_cloud_integer_workbench_062.py') -Destination $inputTools
            }
            if ($dataPanel) {
                $source = 'check_personal_cloud_pinned_data.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($firstPanel) {
                $source = 'check_personal_cloud_first_task.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($resumePanel) {
                $source = 'check_personal_cloud_workspace_resume.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($reviewPanel) {
                $source = 'check_personal_cloud_result_view.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($halfPanel) {
                $source = 'check_personal_cloud_result_handoff.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
                $source = 'check_personal_cloud_workspace_half.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($researchPanel) {
                $source = 'check_personal_cloud_workspace_research.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
            }
            if ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075') {
                $source = 'check_personal_cloud_selected_task_preview_075.py'
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination $inputTools
            }
            $source = 'check_personal_cloud_workspace_preview.py'
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $source) -Destination (Join-Path $inputTools $source)
        } elseif (!$focused082 -and !$focused083 -and !$focused084 -and !$focused085 -and !$focused087) {
            $baseline = Get-Item -LiteralPath $env:DISTILLFLOW_W09_REPAIR_BASELINE
            if ($baseline.PSIsContainer -or ($baseline.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical W09 baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $baseline.FullName -Destination (Join-Path $inputTools 'w09_baseline_fixture_handoff.py')
            $commitBaseline = Get-Item -LiteralPath $env:DISTILLFLOW_W09_COMMIT_BASELINE
            if ($commitBaseline.PSIsContainer -or ($commitBaseline.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Historical W09 command comparison baseline must be a regular file.'
            }
            Copy-Item -LiteralPath $commitBaseline.FullName -Destination (Join-Path $inputTools 'w09_baseline_state_017.py')
        }
        if (!$boundPanel081 -and !$focused082 -and !$focused083 -and !$focused084 -and !$focused085 -and !$focused087) {
            $editingBaseline = Get-Item -LiteralPath $env:DISTILLFLOW_EDIT_INTENT_BASELINE
            if ($editingBaseline.PSIsContainer -or ($editingBaseline.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                (Get-FileHash -LiteralPath $editingBaseline.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne '9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d') {
                throw 'Historical 020 edit archive is not the fixed ordinary-user comparison input.'
            }
            Copy-Item -LiteralPath $editingBaseline.FullName -Destination (Join-Path $inputs 'historical-preview.zip')
            $bindingBaseline = Get-Item -LiteralPath $env:DISTILLFLOW_INTENT_BINDING_V018
            if ($bindingBaseline.PSIsContainer -or ($bindingBaseline.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                (Get-FileHash -LiteralPath $bindingBaseline.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne '17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999') {
                throw 'Historical 021 archive is not the fixed native intent binding comparison input.'
            }
            Copy-Item -LiteralPath $bindingBaseline.FullName -Destination (Join-Path $inputs 'historical-intent-binding.zip')
        }
        $phase = 'build-pin-matched-bundle'
        $bundle = Join-Path $inputs 'preview.zip'
        $builder = Join-Path $PSScriptRoot 'build_personal_cloud_bundle.py'
        & $python -B -S $builder --output $bundle | Out-Null
        if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256) {
            throw 'Building the same pinned archive on Windows failed.'
        }
    }

    $phase = 'credentialed-start'
    $launch = [Diagnostics.ProcessStartInfo]::new()
    $launch.FileName = $python
    $launch.UseShellExecute = $false
    $launch.LoadUserProfile = [bool]$profileNeeded
    $launch.UserName = $userName
    $launch.Domain = $env:COMPUTERNAME
    $launch.Password = $secret
    $launch.WorkingDirectory = $scratch
    $launch.RedirectStandardOutput = $true
    $launch.RedirectStandardError = $true
    $launch.RedirectStandardInput = $true
    $launch.Environment.Clear()
    $launch.Environment['SystemRoot'] = $env:SystemRoot
    $launch.Environment['WINDIR'] = $env:SystemRoot
    $launch.Environment['SystemDrive'] = $env:SystemDrive
    $launch.Environment['TEMP'] = $scratch
    $launch.Environment['TMP'] = $scratch
    $launch.Environment['USERPROFILE'] = $testProfile
    $launch.Environment['LOCALAPPDATA'] = $testProfile
    $arguments = @('-I', '-B', '-S', (Join-Path $inputTools $tester),
                   $account.SID.Value, $ExpectedBundleSha256, $inputs, $scratch, $env:GITHUB_SHA)
    if ($InstallKit) {
        $arguments += @($ExpectedKitSha256, $ExpectedInstallerSha256, $KitCandidateCommit, $pwsh)
        if ($ExpectFirstPlan) { $arguments += 'first-plan-019' }
        if ($prebuilt) { $arguments += 'first-result-036' }
    } elseif ($IntentBindingBaseline) {
        $arguments += 'intent-binding-baseline-022'
    }
    if ($profileNeeded) {
        # Load HKCU for the freshly created SID only; no existing user profile.
        $phase = 'disposable-profile-preflight'
        $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
        if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $userName -cnotmatch '^dfci-[0-9a-f]{14}$' -or $account.SID.Value -cnotmatch '^S-1-5-21(?:-\d+){4}$') {
            throw 'HOLD: disposable profile home cannot be pinned.'
        }
        $expectedProfile = Join-Path $usersRoot.FullName $userName
        $filter = "SID = '$($account.SID.Value)'"
        if ((Test-Path -LiteralPath $expectedProfile) -or
            @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
            throw 'HOLD: profile already existed; no reuse permitted.'
        }
        $ephemeralProfilePath = $expectedProfile
        $profileCleanup = 'pending'
        $phase = 'credentialed-start'
        if ($WorkspacePreview -and !$prebuilt) {
            if ($boundPanel081) { $arguments += 'workspace-bound-integer-081' }
            elseif ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075') { $arguments += 'workspace-selected-task-075' } elseif ($retainPinned064 -and $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074') { $arguments += 'workspace-integer-pilot-074' } elseif ($retainPinned064 -and $env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072') { $arguments += 'workspace-first-task-keep-072' }
            elseif ($retainPinned064) { $arguments += 'workspace-pinned-result-064' }
            elseif ($firstPanel) { $arguments += 'workspace-first-task-047' }
            elseif ($resumePanel) { $arguments += 'workspace-resume-recovery-046' }
            elseif ($reviewPanel) { $arguments += 'workspace-result-view-044' }
            elseif ($dataPanel) { $arguments += 'workspace-pinned-data-043' }
            elseif ($shadowPanel) { $arguments += 'workspace-shadow-040' }
            elseif ($researchPanel) { $arguments += 'workspace-research-032' }
            elseif ($halfPanel) { $arguments += 'workspace-half-029' }
            else { $arguments += 'workspace-preview-024' }
        }
        # Never forward the runner PATH, browser profile or Actions environment.
        $launch.Environment['APPDATA'] = $testProfile
        $launch.Environment['PATH'] = Join-Path $env:SystemRoot 'System32'
        if ($env:GECKOWEBDRIVER) { $launch.Environment['GECKOWEBDRIVER'] = $env:GECKOWEBDRIVER }
    }
    foreach ($arg in $arguments) {
        $launch.ArgumentList.Add($arg)
    }

    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $launch
    $started = $process.Start()
    if (!$started) { throw 'Credentialed logon did not start the process.' }
    $process.StandardInput.Close()
    $out = $process.StandardOutput.ReadToEndAsync()
    $err = $process.StandardError.ReadToEndAsync()
    $phase = 'credentialed-execution'
    # The 038 ordinary CI job retains the real 037 sixty-second refusal and
    # adds installed review cases. This is only a harness-wait bound.
    $waitMs = if ($focused087) { 420000 } elseif ($focused085 -or $focused084 -or $focused083 -or $focused082) { 240000 } elseif ($boundPanel081) { 480000 } elseif ($integerPanel062) { 930000 } elseif (!$WorkspacePreview -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-review-selected-reference-draft-080') { 540000 } elseif (($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-confirmed-handoff-result-readback-077' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w11-installed-task-bound-integer-verdict-078' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-selected-reference-draft-handoff-079')) { 420000 } elseif (($env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-machine-reference-prepare-051' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-reference-request-dryrun-052' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or $env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055', 'refs/heads/work/w06-installed-selected-task-text-056', 'refs/heads/work/w06-installed-task-intent-change-review-057', 'refs/heads/work/w09-installed-local-draft-handoff-058', 'refs/heads/work/w11-installed-selected-integer-data-review-059', 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060'))) -and !$WorkspacePreview) { 810000 } elseif (!$WorkspacePreview -and ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072', 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))) { 810000 } elseif ($restage050 -and !$WorkspacePreview) { 570000 } elseif ($firstPanel) { 780000 } elseif ($resumePanel) { 690000 } elseif ($dataPanel) { 540000 } elseif (!$WorkspacePreview -and $env:GITHUB_REF -cin @('refs/heads/work/w06-installed-offline-proposal-scope-review-038', 'refs/heads/work/w06-isolated-selected-proposal-review-copy-039', 'refs/heads/work/w13-installed-verified-outcome-shadow-comparison-040', 'refs/heads/work/v1-installed-pinned-data-verification-043', 'refs/heads/work/w12-installed-retained-result-review-044', 'refs/heads/work/w06-installed-proposal-review-copy-verify-045', 'refs/heads/work/w06-pinned-workspace-interruption-resume-046', 'refs/heads/work/w14-installed-first-task-private-directory-047', 'refs/heads/work/w02-w09-installed-restricted-suspension-recovery-048', 'refs/heads/work/w05-installed-handoff-route-recheck-049', 'refs/heads/work/w02-w09-installed-paused-work-restage-050')) { 420000 } else { 300000 }
    if (!$process.WaitForExit($waitMs)) {
        $phase = 'credentialed-execution-timeout'
        throw 'Credentialed test process timed out.'
    }
    $phase = 'credentialed-result'
    $childExitCode = $process.ExitCode
    if (!$out.Wait(10000) -or !$err.Wait(10000)) { throw 'Credentialed process output did not close.' }
    $report = $out.GetAwaiter().GetResult()
    $null = $err.GetAwaiter().GetResult()
    if ($focused088) {
        $admissionParent['snapshot_after'] = @(Get-Admission086Snapshot $tracked)
        $admissionParent['unchanged'] =
            ($admissionParent['snapshot_before'] | ConvertTo-Json -Depth 8 -Compress) -ceq
            ($admissionParent['snapshot_after'] | ConvertTo-Json -Depth 8 -Compress)
    }
    $result = $report | ConvertFrom-Json -AsHashtable
    if ($resultPanel -and $result -and $result.Contains('workspace') -and
        $result['workspace'].Contains('_relay_b64')) {
        $relay = $result['workspace']['_relay_b64']
        [void]$result['workspace'].Remove('_relay_b64')
    }
    if (!$result -or $result['sha256'] -cne $ExpectedBundleSha256) {
        throw 'Credentialed test returned no valid pinned result.'
    }
    if ($focused088) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['admission_086']['status'] -cne 'PASS' -or
            $result['admission_086']['marker'] -cne 'DF_CI_ADMISSION_WITNESS_086' -or
            $result['admission_086']['sid'] -cne $account.SID.Value -or
            $result['admission_086']['run_id'] -cne $env:GITHUB_RUN_ID -or
            $result['admission_086']['run_attempt'] -cne $env:GITHUB_RUN_ATTEMPT -or
            $result['admission_086']['commit'] -cne $env:GITHUB_SHA -or
            $result['admission_086']['nonce'] -cne $nonce -or
            !$admissionParent['unchanged']) {
            throw 'Credentialed nonmutating admission proof HOLD.'
        }
        $phase = 'protected-consumption-bind-088'
        $proof = $result['admission_086']
        $aclProof = $result['ordinary_acl_088']
        if ($proof['formal_acceptance'] -ne $false -or $proof['effectful_writer_invoked'] -ne $false -or
            !$proof['actual_caller_manifest_argument_rejected'] -or
            !$proof['unreadable_leaf_access_denied'] -or $proof['protected_paths_access_denied'] -ne 15 -or
            $proof['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $proof['plan_sha256'] -cne (Get-FileHash -LiteralPath $control -Algorithm SHA256).Hash.ToLowerInvariant() -or
            $proof['launch_sha256'] -cne (Get-FileHash -LiteralPath $launchControl -Algorithm SHA256).Hash.ToLowerInvariant() -or
            ($proof['observed']['anchor_id'] | ConvertTo-Json -Compress -AsArray) -cne
                ($plan['anchor_id'] | ConvertTo-Json -Compress -AsArray) -or
            $proof['observed']['token']['sid'] -cne $account.SID.Value -or
            $aclProof['marker'] -cne 'DF_CI_CONSUMPTION_WITNESS_088' -or
            $aclProof['status'] -cne 'ACL_DENIED' -or !$aclProof['denials'] -or
            $aclProof['token']['sid'] -cne $account.SID.Value -or
            $aclProof['token']['elevation_type'] -ne 1 -or $aclProof['token']['elevated'] -ne 0 -or
            @(Get-ChildItem -LiteralPath $consumptionRoot -Force).Count) {
            throw 'Credentialed consumption prerequisites HOLD.'
        }
        $observedSets = @($proof['observed']['sets'])
        if ($observedSets.Count -ne $sets.Count) { throw 'Unexpected admission set count.' }
        for ($s = 0; $s -lt $sets.Count; $s++) {
            $expected = $sets[$s]
            $observed = $observedSets[$s]
            if ($observed['name'] -cne $expected['name'] -or $observed['root_path'] -cne $expected['root_path'] -or
                ($observed['root_id'] | ConvertTo-Json -Compress -AsArray) -cne
                    ($expected['root_id'] | ConvertTo-Json -Compress -AsArray) -or
                $observed['inputs'].Count -ne $expected['inputs'].Count) { throw 'Unexpected 086 target binding.' }
            for ($j = 0; $j -lt $expected['inputs'].Count; $j++) {
                $a = $observed['inputs'][$j]
                $b = $expected['inputs'][$j]
                if ($a['name'] -cne $b['name'] -or $a['sha256'] -cne $b['sha256'] -or
                    ($a['id'] | ConvertTo-Json -Compress -AsArray) -cne
                        ($b['id'] | ConvertTo-Json -Compress -AsArray)) { throw 'Unexpected 086 input binding or order.' }
            }
        }
        $phase = 'trusted-consumption-088'
        $runtimePaths = @($tracked) + @($scratch) + @(Get-Consumption088Tree (Join-Path $scratch 'workspace'))
        $consumptionParent = [ordered]@{
            launcher_sid = $runner.User.Value
            ordinary_acl_scope = 'preseed_empty_directory'
            snapshot_before = @(Get-Admission086Snapshot $runtimePaths)
            snapshot_after = $null
            unchanged = $false
            result = $null
            record_directory_removed = $false
        }
        $trustedLaunch = [Diagnostics.ProcessStartInfo]::new($python)
        $trustedLaunch.UseShellExecute = $false
        $trustedLaunch.RedirectStandardOutput = $true
        $trustedLaunch.RedirectStandardError = $true
        $trustedLaunch.WorkingDirectory = $inputs
        foreach ($arg in @('-I', '-B', '-S', $consumerScript, '--orchestrate')) {
            $trustedLaunch.ArgumentList.Add($arg)
        }
        $trustedProcess = [Diagnostics.Process]::new()
        $trustedProcess.StartInfo = $trustedLaunch
        try {
            if (!$trustedProcess.Start()) { throw 'Trusted consumer did not start.' }
            $trustedOut = $trustedProcess.StandardOutput.ReadToEndAsync()
            $trustedErr = $trustedProcess.StandardError.ReadToEndAsync()
            if (!$trustedProcess.WaitForExit(180000)) {
                $trustedProcess.Kill($true)
                if (!$trustedProcess.WaitForExit(10000)) { throw 'Trusted consumer did not terminate.' }
                throw 'Trusted consumer timed out.'
            }
            if (!$trustedOut.Wait(10000) -or !$trustedErr.Wait(10000)) {
                throw 'Trusted consumer output did not close.'
            }
            $consumeText = $trustedOut.GetAwaiter().GetResult()
            $consumeErr = $trustedErr.GetAwaiter().GetResult()
            $consumeCode = $trustedProcess.ExitCode
        } finally { $trustedProcess.Dispose() }
        $consumptionParent['snapshot_after'] = @(Get-Admission086Snapshot $runtimePaths)
        $consumptionParent['unchanged'] =
            ($consumptionParent['snapshot_before'] | ConvertTo-Json -Depth 8 -Compress) -ceq
            ($consumptionParent['snapshot_after'] | ConvertTo-Json -Depth 8 -Compress)
        $consumerResult = $consumeText | ConvertFrom-Json -AsHashtable
        $consumptionParent['result'] = $consumerResult
        $consumed = $consumerResult['admission']
        $consumedLaunch = $consumed['launch']
        if ($consumeCode -ne 0 -or $consumeErr -or $consumerResult['marker'] -cne 'DF_CI_CONSUMPTION_WITNESS_088' -or
            $consumerResult['status'] -cne 'CONSUMPTION_PASS' -or
            $consumerResult['race']['success_count'] -ne 1 -or
            $consumerResult['race']['exact_spent_denial_count'] -ne 1 -or
            $consumerResult['interruption']['success_published'] -ne $false -or
            $consumerResult['wrong_binding']['status'] -cne 'DENY_BINDING' -or
            $consumerResult['real_writer_invoked'] -ne $false -or $consumerResult['formal_acceptance'] -ne $false -or
            $consumed['plan_sha256'] -cne $proof['plan_sha256'] -or $consumed['launch_sha256'] -cne $proof['launch_sha256'] -or
            ($consumed['anchor_id'] | ConvertTo-Json -Compress -AsArray) -cne
                ($plan['anchor_id'] | ConvertTo-Json -Compress -AsArray) -or
            ($consumed['state_id'] | ConvertTo-Json -Compress -AsArray) -cne
                ($consumptionRootId | ConvertTo-Json -Compress -AsArray) -or
            !$consumptionParent['unchanged'] -or (Get-Acl -LiteralPath $consumptionRoot).Sddl -cne $recordAcl) {
            throw 'Trusted synthetic consumption proof HOLD.'
        }
        foreach ($field in @('sid', 'run_id', 'run_attempt', 'commit', 'nonce', 'bundle_sha256')) {
            if ($consumedLaunch[$field] -cne $plan[$field]) { throw 'Trusted launch binding drift.' }
        }
        if ($consumed['sets'].Count -ne $sets.Count) { throw 'Unexpected trusted set count.' }
        for ($s = 0; $s -lt $sets.Count; $s++) {
            $expected = $sets[$s]
            $actual = $consumed['sets'][$s]
            if ($actual['name'] -cne $expected['name'] -or
                ($actual['root_id'] | ConvertTo-Json -Compress -AsArray) -cne
                    ($expected['root_id'] | ConvertTo-Json -Compress -AsArray) -or
                $actual['inputs'].Count -ne $expected['inputs'].Count) { throw 'Trusted target binding drift.' }
            for ($j = 0; $j -lt $expected['inputs'].Count; $j++) {
                $a = $actual['inputs'][$j]
                $b = $expected['inputs'][$j]
                if ($a['name'] -cne $b['name'] -or $a['sha256'] -cne $b['sha256'] -or
                    ($a['id'] | ConvertTo-Json -Compress -AsArray) -cne
                        ($b['id'] | ConvertTo-Json -Compress -AsArray)) { throw 'Trusted input binding or order drift.' }
            }
        }
        $phase = 'trusted-consumption-terminal-files-088'
        $race = $consumerResult['race']
        $interrupt = $consumerResult['interruption']
        $outcomes = @($race['outcomes'])
        $winners = @($outcomes | Where-Object {
            $_['status'] -ceq 'CONSUMED' -and $null -ne $_['native_error'] -and $_['native_error'] -eq 0
        })
        $losers = @($outcomes | Where-Object {
            $_['status'] -ceq 'DENY_SPENT' -and $_['native_error'] -in @(80, 183) -and
            $_.Contains('state') -and $null -eq $_['state']
        })
        if ($outcomes.Count -ne 2 -or $winners.Count -ne 1 -or $losers.Count -ne 1 -or
            $race['restart']['status'] -cne 'DENY_SPENT' -or
            $interrupt['restart']['status'] -cne 'DENY_SPENT' -or $interrupt['success_published'] -ne $false) {
            throw 'Trusted CREATE_NEW outcome mismatch.'
        }
        $terminalReports = [ordered]@{
            'race.READY' = $race['ready']
            'race.SPENT' = $race['state']
            'interruption.READY' = $interrupt['ready']
            'interruption.SPENT' = $interrupt['state_after_kill']
        }
        $recordMembers = @(Get-ChildItem -LiteralPath $consumptionRoot -Force)
        if ($recordMembers.Count -ne $terminalReports.Count) {
            throw 'Unexpected terminal record count.'
        }
        $terminalChecked = [ordered]@{}
        foreach ($leaf in $recordMembers) {
            if ($leaf.PSIsContainer -or ($leaf.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $leaf.Name -cnotin @($terminalReports.Keys)) {
                throw 'Unexpected terminal record member.'
            }
            $description = $terminalReports[$leaf.Name]
            $claimedId = @($description['identity'])
            $nativeId = Get-Admission086Identity $leaf.FullName
            $sha256 = (Get-FileHash -LiteralPath $leaf.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($claimedId.Count -ne 2 -or $nativeId.Count -ne 2 -or
                [string]$claimedId[0] -cnotmatch '\A[1-9][0-9]*\z' -or
                [string]$claimedId[1] -cnotmatch '\A[1-9][0-9]*\z' -or
                [uint64]$claimedId[0] -ne $nativeId[0] -or [uint64]$claimedId[1] -ne $nativeId[1] -or
                $description['sha256'] -cne $sha256 -or $description['security_sha256'] -cnotmatch '\A[a-f0-9]{64}\z') {
                throw 'Terminal record identity or content mismatch.'
            }
            $terminalChecked[$leaf.Name] = [ordered]@{ identity = $nativeId; sha256 = $sha256 }
        }
        foreach ($scenario in @('race', 'interruption')) {
            $readyId = $terminalChecked["$scenario.READY"]['identity']
            $spentId = $terminalChecked["$scenario.SPENT"]['identity']
            if ($readyId[0] -ne $spentId[0] -or $readyId[1] -eq $spentId[1]) {
                throw 'READY and SPENT are not distinct native files on the same volume.'
            }
        }
        $consumptionParent['terminal_records_parent_verified'] = $terminalChecked
    } elseif ($InstallKit) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_KIT_PASS' -or
            !$result['token']['sid_matches_ephemeral_account'] -or
            !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or
            $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['install_kit']['status'] -cne 'INSTALLED_W14_OFFLINE_INSTALL_KIT_PASS') {
            throw 'Credentialed kit test HOLD; see result phase.'
        }
        if ($prebuilt -and (!$result['ephemeral_windows_profile_hive_loaded'] -or
            $result['install_kit']['outer_sha256'] -cne $ExpectedKitSha256 -or
            $result['workspace']['status'] -cne 'INSTALLED_W12_BROWSER_PREVIEW_PASS' -or
            $result['workspace']['candidate_commit'] -cne $KitCandidateCommit -or
            $result['workspace']['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $result['workspace']['handoff']['status'] -cne 'INSTALLED_WINDOWS_TASK_RESULT_PASS' -or
            !$result['workspace']['handoff']['after_stop_exit'] -or
            !$result['workspace']['half']['no_result_by_default'] -or
            !$result['workspace']['half']['no_result_after_cancel'])) {
            throw 'Current same-install first result is not bound to this kit.'
        }
        if ($ExpectFirstPlan) {
            $plan = $result['install_kit']['first_plan']
            if (!$plan -or $plan['status'] -cne 'INSTALLED_W14_OFFLINE_KIT_FIRST_PLAN_PASS' -or
                $plan['candidate_commit'] -cne $KitCandidateCommit -or
                $plan['bundle_sha256'] -cne $ExpectedBundleSha256 -or
                $plan['approved_file_snapshots'] -ne 2 -or $plan['release'] -ne $false -or
                $plan['first_plan_scope'] -cne 'same_ordinary_kit_install_before_cleanup') {
                throw 'Credentialed first-plan witness missing or not bound to the install kit.'
            }
        }
    } elseif ($IntentBindingBaseline) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_BASELINE_PASS' -or
            !$result['installer_published'] -or !$result['token']['sid_matches_ephemeral_account'] -or
            !$result['token']['builtin_users_sid_present'] -or $result['token']['builtin_administrators_sid_present'] -or
            $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['intent_binding_baseline']['status'] -cne 'INSTALLED_W06_EDIT_INTENT_BASELINE_CONFIRMED') {
            throw 'Credentialed baseline probe HOLD; see result phase.'
        }
    } elseif ($focused082) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['retained_verdict_readback_082']['status'] -cne 'INSTALLED_TASK_BOUND_VERDICT_READBACK_PASS_082' -or $result['retained_verdict_readback_082']['formal_acceptance'] -ne $false) {
            throw 'Credentialed 082 verdict readback test HOLD; see result phase.'
        }
    } elseif ($focused083) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['bound_receive_083']['status'] -cne 'INSTALLED_W08_W09_BOUND_RECEIVE_PASS_083' -or $result['bound_receive_083']['formal_acceptance'] -ne $false) {
            throw 'Credentialed 083 bound receive test HOLD; see result phase.'
        }
    } elseif ($focused084) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['task_pipe_084']['status'] -cne 'INSTALLED_EXPLICIT_TASK_PIPE_PASS_084' -or $result['task_pipe_084']['formal_acceptance'] -ne $false) {
            throw 'Credentialed 084 explicit task pipe test HOLD; see result phase.'
        }
    } elseif ($focused085 -or $focused087) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['pipe_review_085']['status'] -cne 'INSTALLED_PIPE_DRAFT_REVISION_REVIEW_PASS_085' -or $result['pipe_review_085']['formal_acceptance'] -ne $false) {
            throw 'Credentialed 085 pipe revision review test HOLD; see result phase.'
        }
        if ($focused087 -and ($result['pipe_use_reviewed_087']['status'] -cne 'INSTALLED_PIPE_USE_REVIEWED_DRAFT_PASS_087' -or
            $result['pipe_use_reviewed_087']['formal_acceptance'] -ne $false)) {
            throw 'Credentialed 087 pipe reviewed draft adoption test HOLD; see result phase.'
        }
    } elseif ($boundPanel081) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_WORKSPACE_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or !$result['ephemeral_windows_profile_hive_loaded'] -or
            !$result['token']['builtin_users_sid_present'] -or $result['token']['builtin_administrators_sid_present'] -or
            $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['workspace']['status'] -cne 'INSTALLED_TASK_BOUND_INTEGER_VIEW_PASS_081' -or
            $result['workspace']['candidate_commit'] -cne $env:GITHUB_SHA -or
            $result['workspace']['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $result['workspace']['formal_acceptance'] -ne $false) {
            throw 'Credentialed 081 paired workbench test HOLD; see result phase.'
        }
    } elseif ($WorkspacePreview) {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_WORKSPACE_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or
            !$result['tamper_rejected_without_publish'] -or !$result['token']['sid_matches_ephemeral_account'] -or
            !$result['ephemeral_windows_profile_hive_loaded'] -or !$result['token']['builtin_users_sid_present'] -or $result['token']['builtin_administrators_sid_present'] -or
            $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['native_synthetic_preview']['preview_status'] -cne 'PREVIEW' -or
            $result['edit_intent_clarification']['status'] -cne 'INSTALLED_W06_EDIT_INTENT_CLARIFICATION_PASS' -or
            $result['edit_intent_binding']['status'] -cne 'INSTALLED_W06_EDIT_INTENT_BINDING_PASS' -or
            $result['workspace']['status'] -cne 'INSTALLED_W12_BROWSER_PREVIEW_PASS' -or
            ($resultPanel -and $result['workspace']['handoff']['status'] -cne 'INSTALLED_WINDOWS_TASK_RESULT_PASS') -or
            ($researchPanel -and $result['workspace']['research']['status'] -cne 'INSTALLED_W12_RESEARCH_BROWSER_PASS') -or
            ($integerPanel062 -and $result['workspace']['integer_workbench_062']['status'] -cne 'INSTALLED_INTEGER_PROPOSAL_WORKBENCH_PASS_062') -or
            ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075' -and $result['workspace']['selected_task_preview_075']['status'] -cne 'INSTALLED_SELECTED_TASK_PREVIEW_PASS_075') -or
            ($firstPanel -and $env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -and $result['workspace']['first_keep_072']['status'] -cne 'INSTALLED_FIRST_TASK_KEEP_072_PASS') -or
            ($firstPanel -and $result['workspace']['first_047']['status'] -cne 'INSTALLED_FIRST_TASK_PASS_047') -or
            ($retainPinned064 -and ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075')) -and $result['workspace']['integer_pilot_074']['status'] -cne 'INSTALLED_INTEGER_PILOT_074_PASS') -or
            ($retainPinned064 -and $result['workspace']['pinned_keep_064']['status'] -cne 'INSTALLED_PINNED_RESULT_KEEP_PASS_064') -or
            ($resumePanel -and $result['workspace']['resume_046']['status'] -cne 'INSTALLED_WORKSPACE_RESUME_PASS_046') -or
            ($reviewPanel -and $result['workspace']['result_view']['status'] -cne 'INSTALLED_RESULT_VIEW_PASS') -or
            ($dataPanel -and $result['workspace']['pinned_data']['status'] -cne 'INSTALLED_PINNED_DATA_PASS') -or
            ($shadowPanel -and $result['workspace']['shadow']['status'] -cne 'INSTALLED_W13_SHADOW_PASS') -or
            ($halfPanel -and $result['workspace']['half']['status'] -cne 'INSTALLED_W12_HALF_BROWSER_PASS') -or
            $result['workspace']['candidate_commit'] -cne $env:GITHUB_SHA -or
            $result['workspace']['bundle_sha256'] -cne $ExpectedBundleSha256) {
            throw 'Credentialed workspace witness HOLD.'
        }
    } else {
        if ($process.ExitCode -ne 0 -or $result['status'] -cne 'WINDOWS_STANDARD_USER_INSTALL_PASS' -or
            !$result['installer_init'] -or !$result['installer_published'] -or
            !$result['tamper_rejected_without_publish'] -or
            !$result['token']['sid_matches_ephemeral_account'] -or
            !$result['token']['builtin_users_sid_present'] -or
            $result['token']['builtin_administrators_sid_present'] -or
            $result['token']['is_user_an_admin'] -or $result['token']['token_elevation'] -ne 0 -or
            $result['native_synthetic_preview']['preview_status'] -cne 'PREVIEW' -or
            $result['edit_intent_binding']['selected']['status'] -cne 'INSTALLED_SELECTED_PREVIEW_037' -or
            $result['proposal_scope_review']['status'] -cne 'INSTALLED_PROPOSAL_SCOPE_REVIEW_038' -or
            $result['proposal_review_copy']['status'] -cne 'INSTALLED_PROPOSAL_REVIEW_COPY_039' -or
            $result['proposal_review_copy']['receiver_045']['status'] -cne 'INSTALLED_PROPOSAL_REVIEW_COPY_VERIFY_PASS_045' -or
            $result['native_synthetic_transaction']['status'] -cne 'NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS' -or
            $result['installed_rt_review']['status'] -cne 'INSTALLED_RT_REVIEW_PASS' -or
            $result['installed_w08_synthetic']['status'] -cne 'W08_INSTALLED_SYNTHETIC_PUBLICATION_PASS' -or
            $result['installed_w08_restart']['status'] -cne 'INSTALLED_SYNTHETIC_RESTART_PASS' -or
            $result['installed_context']['status'] -cne 'INSTALLED_W08_PUBLISHED_CONTEXT_PASS' -or
            $result['installed_context']['candidate_commit'] -cne $env:GITHUB_SHA -or
            $result['installed_context']['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $result['installed_restart_context']['status'] -cne 'INSTALLED_W08_RESTART_CONTEXT_PASS' -or
            $result['installed_restart_context']['candidate_commit'] -cne $env:GITHUB_SHA -or
            $result['installed_restart_context']['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $result['installed_w09_handoff']['status'] -cne 'INSTALLED_W09_SYNTHETIC_HANDOFF_PASS' -or
            (($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-selected-reference-draft-handoff-079' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-review-selected-reference-draft-080') -and $result['selected_reference_draft_handoff_079']['status'] -cne 'INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_PASS_079') -or
            ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-review-selected-reference-draft-080' -and $result['installed_review_selected_reference_draft_080']['status'] -cne 'INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_PASS_080') -or
            ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w11-installed-task-bound-integer-verdict-078' -and $result['task_bound_integer_verdict_078']['status'] -cne 'INSTALLED_TASK_BOUND_INTEGER_VERDICT_PASS_078') -or
            ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-confirmed-handoff-result-readback-077' -and $result['handoff_result_readback_077']['status'] -cne 'INSTALLED_W09_CONFIRMED_HANDOFF_RESULT_READBACK_PASS_077') -or
            ($suspension048 -and $result['suspension_recovery_048']['status'] -cne 'INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_PASS_048') -or
            ($restage050 -and $result['restage_050']['status'] -cne 'INSTALLED_PAUSED_WORK_RESTAGE_PASS_050') -or
            ($taskText056 -and $result['task_text_056']['status'] -cne 'INSTALLED_SELECTED_TASK_TEXT_PASS_056') -or
            ($occurrence065 -and $result['occurrence_065']['status'] -cne 'INSTALLED_FIXTURE_OCCURRENCE_PASS_065') -or
            ($reviewedDraft063 -and $result['reviewed_draft_063']['status'] -cne 'INSTALLED_USE_REVIEWED_DRAFT_PASS_063') -or
            ($reviewedDraft063 -and $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -and $result['reviewed_draft_063']['goal_change_070']['native_unsent_bytes_equal'] -ne $true) -or
            ($integerProposal061 -and $result['integer_proposal_061']['status'] -cne 'INSTALLED_INTEGER_PROPOSAL_REVIEW_PASS_061') -or
            ($localReference060 -and $result['local_reference_060']['status'] -cne 'INSTALLED_EXPLICIT_LOCAL_REFERENCE_INPUT_PASS_060') -or
            ($integerReview059 -and $result['integer_review_059']['status'] -cne 'INSTALLED_SELECTED_INTEGER_DATA_REVIEW_PASS_059') -or
            ($draftHandoff058 -and $result['draft_handoff_058']['status'] -cne 'INSTALLED_LOCAL_DRAFT_HANDOFF_PASS_058') -or
            ($taskReview057 -and $result['task_review_057']['status'] -cne 'INSTALLED_TASK_INTENT_CHANGE_REVIEW_PASS_057') -or
            ($continue055 -and $result['continuation_055']['status'] -cne 'INSTALLED_PAUSED_CONTEXT_CONTINUATION_PASS_055') -or
            (($env:GITHUB_REF -ceq 'refs/heads/work/w06-w10-installed-two-turn-reference-continuity-054' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-paused-context-continuation-055' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-selected-task-text-056' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-task-intent-change-review-057' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-local-draft-handoff-058' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-selected-integer-data-review-059' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w14-installed-explicit-local-reference-input-060' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-integer-proposal-review-061' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-w14-installed-integer-proposal-workbench-062' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w06-w09-installed-use-reviewed-draft-063' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w13-w14-installed-pinned-result-keep-064' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w08-installed-published-context-delivery-binding-066' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w09-installed-attempt-outcome-boundary-067' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-installed-reference-delivery-expiry-068' -or $env:GITHUB_REF -ceq 'refs/heads/work/w12-installed-pinned-result-view-069' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-installed-review-goal-change-070' -or $env:GITHUB_REF -ceq 'refs/heads/work/w10-w12-installed-research-unsent-preview-071' -or $env:GITHUB_REF -ceq 'refs/heads/work/w11-installed-pinned-integer-pilot-074' -or ($env:GITHUB_REF -ceq 'refs/heads/work/w12-first-task-explicit-result-keep-072' -or $env:GITHUB_REF -ceq 'refs/heads/work/w06-w12-installed-selected-task-preview-075'))))))))))))))) -and
                ($result['reference_051']['dryrun_052']['status'] -cne 'INSTALLED_REFERENCE_REQUEST_DRYRUN_PASS_052' -or
                $result['reference_054']['status'] -cne 'INSTALLED_TWO_TURN_REFERENCE_PASS_054')) -or
            $result['installed_w11_review']['status'] -cne 'INSTALLED_W11_SYNTHETIC_REVIEW_PASS' -or
            $result['installed_w10_local_asset']['status'] -cne 'INSTALLED_W10_LOCAL_ASSET_REUSE_PASS' -or
            $result['installed_task_reuse']['status'] -cne 'INSTALLED_W10_TASK_REUSE_PASS' -or
            $result['installed_task_reuse']['candidate_commit'] -cne $env:GITHUB_SHA -or
            $result['installed_task_reuse']['bundle_sha256'] -cne $ExpectedBundleSha256 -or
            $result['installed_w12_metadata']['status'] -cne 'INSTALLED_W12_METADATA_PROJECTION_PASS' -or
            $result['installed_doctor']['status'] -cne 'INSTALLED_W14_DOCTOR_PASS' -or
            $result['installed_w09_precise_history']['status'] -cne 'INSTALLED_W09_PRECISE_HISTORY_PASS') {
            throw 'Credentialed test HOLD; see result phase.'
        }
    }
}
catch {
    $inner = $_.Exception.GetBaseException()
    # Never log credentials, invocation lines, or everything in stderr.
    $problem = @{ phase = $phase; exception = $inner.GetType().Name }
    if ($inner -is [ComponentModel.Win32Exception]) {
        $problem.native_error = $inner.NativeErrorCode
    }
}
finally {
    if ($started) {
        try {
            if (!$process.HasExited) {
                $process.Kill($true)
                if (!$process.WaitForExit(10000)) { throw 'Test still running.' }
            }
        } catch { $cleanup.Add('credentialed-process') }
    }
    if ($null -ne $process) { $process.Dispose() }
    if ($null -ne $ephemeralProfilePath -and $null -ne $account) {
        try {
            # Remove only the Windows profile we proved did not exist before
            # launching this exact temporary SID. Never recurse through a
            # discovered profile path or touch profiles that are still loaded.
            for ($i = 1; $i -le 5; $i++) {
                $sameSid = @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4)
                if ($sameSid.Count -ne 1 -or !$sameSid[0].Loaded) { break }
                Start-Sleep -Milliseconds 400
            }
            if (!$sameSid.Count) {
                if (Test-Path -LiteralPath $ephemeralProfilePath) { throw 'Unowned profile location.' }
                $profileCleanup = 'not_present'
            } else {
                if ($sameSid.Count -ne 1 -or $sameSid[0].SID -cne $account.SID.Value -or
                    $sameSid[0].Special -ne $false -or $sameSid[0].Loaded -ne $false -or
                    $sameSid[0].LocalPath -ine $ephemeralProfilePath) {
                    throw 'Refuse to remove an ambiguous or active profile.'
                }
                foreach ($path in @($ephemeralProfilePath, (Split-Path -Parent $ephemeralProfilePath))) {
                    $object = Get-Item -LiteralPath $path -Force
                    if (!$object.PSIsContainer -or ($object.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        throw 'Refuse to remove an unsafe profile location.'
                    }
                }
                Remove-CimInstance -InputObject $sameSid[0] -OperationTimeoutSec 4 -ErrorAction Stop
                if ((Test-Path -LiteralPath $ephemeralProfilePath) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'Profile deletion could not be verified.'
                }
                $profileCleanup = 'exact_sid_and_path_removed'
            }
        } catch {
            $profileCleanup = 'hold_not_removed_or_unverified'
            $cleanup.Add('temporary-windows-profile')
        }
    }
    if ($null -ne $account) {
        try { Remove-LocalUser -SID $account.SID -ErrorAction Stop }
        catch { $cleanup.Add('temporary-account') }
    }
    if ($null -ne $consumptionRoot) {
        $recordCleanupPhase = 'check-native-directory-identity'
        $consumptionCleanup = [ordered]@{ status = 'NOT_REMOVED'; phase = $recordCleanupPhase }
        try {
            # Compare the two native identity components, not ConvertTo-Json
            # pipeline shapes (function-emitted arrays may remain nested).
            $currentRecordId = Get-Admission086Identity $consumptionRoot
            if ($currentRecordId.Count -ne 2 -or $consumptionRootId.Count -ne 2 -or
                $currentRecordId[0] -ne $consumptionRootId[0] -or
                $currentRecordId[1] -ne $consumptionRootId[1]) {
                throw 'Record directory identity drift.'
            }
            $recordCleanupPhase = 'check-fixed-record-leaves'
            foreach ($leaf in Get-ChildItem -LiteralPath $consumptionRoot -Force) {
                if ($leaf.PSIsContainer -or ($leaf.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                    $leaf.Name -cnotmatch '\A(?:race|interruption)\.(?:READY|SPENT)\z') {
                    throw 'Unexpected consumption cleanup member.'
                }
            }
            $recordCleanupPhase = 'delete-exact-record-directory'
            [IO.Directory]::Delete($consumptionRoot, $true)
            $recordCleanupPhase = 'verify-record-directory-absent'
            if (Test-Path -LiteralPath $consumptionRoot) { throw 'Record directory remained.' }
            $consumptionCleanup['status'] = 'EXACT_RECORD_DIRECTORY_REMOVED'
            $consumptionCleanup['phase'] = 'complete'
            if ($null -ne $consumptionParent) { $consumptionParent['record_directory_removed'] = $true }
        } catch {
            $cleanup.Add('temporary-consumption-088-directory')
            $cause = $_.Exception.GetBaseException()
            $consumptionCleanup['phase'] = $recordCleanupPhase
            $consumptionCleanup['exception'] = $cause.GetType().Name
            $consumptionCleanup['hresult'] = $cause.HResult
            if ($cause -is [ComponentModel.Win32Exception]) {
                $consumptionCleanup['native_error'] = $cause.NativeErrorCode
            } elseif (($cause.HResult -band 0xFFFF0000) -eq 0x80070000) {
                $consumptionCleanup['native_error'] = $cause.HResult -band 0x0000FFFF
            }
        }
    }
    if ($fixtureCreated) {
        try {
            # Let a terminated fixture-only browser tree release its handles.
            # Keep the native no-reparse-traversal delete and never accept a
            # cleanup failure as a standard-user witness pass.
            $attempts = if ($profileNeeded) { 6 } else { 1 }
            for ($i = 1; $i -le $attempts; $i++) {
                try {
                    [IO.Directory]::Delete($root, $true)
                    break
                } catch [IO.IOException] {
                    if ($i -eq $attempts) { throw }
                    Start-Sleep -Milliseconds 400
                }
            }
        } catch { $cleanup.Add('temporary-fixture-directory') }
    }
    [Array]::Clear($bytes, 0, $bytes.Length)
    $rng.Dispose()
    $secret.Dispose()
    $runner.Dispose()
}

$holding = ($null -ne $problem -or $cleanup.Count -ne 0)
if ($resultPanel -and !$holding) {
    try {
        # No delegated runner file handle or runner environment. Compare the
        # captured bytes to a separate fixed oracle in the trusted checkout.
        $pin = $result['workspace']['handoff']['result_sha256']
        if ($relay -isnot [string] -or $relay.Length -gt 10924 -or
            $relay -cnotmatch '\A[A-Za-z0-9+/]+={0,2}\z' -or $pin -cnotmatch '\A[a-f0-9]{64}\z') {
            throw 'Missing or malformed public relay'
        }
        $raw = [Convert]::FromBase64String($relay)
        $expectedPin = & $python -I -B -S (Join-Path $PSScriptRoot 'check_personal_cloud_result_handoff.py') expected-sha
        if ($LASTEXITCODE -ne 0 -or $expectedPin -isnot [string] -or $expectedPin -cne $pin -or
            $raw.Length -gt 8192 -or $raw.Length -ne $result['workspace']['handoff']['bytes_received'] -or
            [Convert]::ToBase64String($raw) -cne $relay -or
            [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw)).ToLowerInvariant() -cne $pin) {
            throw 'Public shape mismatch'
        }
        [IO.File]::AppendAllText($env:GITHUB_OUTPUT, "result_b64=$relay`nresult_sha=$pin`n", [Text.UTF8Encoding]::new($false))
    } catch {
        $holding = $true
        $problem = @{ phase = 'result-relay'; exception = 'PublicOutputHold' }
    }
}
$status = if ($holding) { 'WINDOWS_STANDARD_USER_INSTALL_HOLD' }
          elseif ($prebuilt) { 'WINDOWS_STANDARD_USER_PREBUILT_KIT_RESULT_PASS' }
          elseif ($WorkspacePreview) { 'WINDOWS_STANDARD_USER_WORKSPACE_PASS' }
          elseif ($InstallKit) { 'WINDOWS_STANDARD_USER_INSTALL_KIT_PASS' }
          elseif ($IntentBindingBaseline) { 'WINDOWS_STANDARD_USER_BASELINE_PASS' }
          else { 'WINDOWS_STANDARD_USER_INSTALL_PASS' }
[ordered]@{
    status = $status
    commit = $env:GITHUB_SHA
    run_id = $env:GITHUB_RUN_ID
    run_attempt = $env:GITHUB_RUN_ATTEMPT
    sha256 = $ExpectedBundleSha256
    kit_sha256 = $(if ($InstallKit) { $ExpectedKitSha256 } else { $null })
    child_exit_code = $childExitCode
    admission_parent_086 = $admissionParent
    consumption_parent_088 = $consumptionParent
    consumption_cleanup_088 = $consumptionCleanup
    child_receipt = $result
    setup_problem = $problem
    cleanup_failures = $cleanup.ToArray()
    workspace_windows_profile_cleanup = $profileCleanup
    owner_machine_acceptance = 'not_run'
    formal_w07_acceptance = $false
} | ConvertTo-Json -Depth 10 -Compress
if ($holding) { exit 1 }
