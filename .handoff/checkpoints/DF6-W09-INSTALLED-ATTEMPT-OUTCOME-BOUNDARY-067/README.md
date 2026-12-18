# 067 · Distinguish no attempt from an unconfirmed outcome

The existing installed `handoff-review` flow now reports **UNKNOWN** when its one bounded synthetic continuation has been entered but the subsequent read cannot verify the outcome. This does not mean the action failed or did not happen. The flow does not retry. Before any call, an unavailable route still reports unavailable; existing exact successes and retained claims that block replay are unchanged.

There is no new command, effect, approval, or result format. The change is limited to the default fixed synthetic local path, not real model/provider actions, fallback, or formal acceptance. 041/053 remain local HOLDs. See [hosted checks](test-logs.md) and [independent evaluation](independent-review.md).
