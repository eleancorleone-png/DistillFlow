# F04 R04 | Reveal, scoring and reader-perceived narrative-use validation
Status: R04 completed; F04 reader prediction not validated. Fixed commitment cbc5a693170d7120ef01930c6e6e588e8dbb7d25. Verified all six exact-byte SHA256 hashes (author, intention, cold review, final samples, salted prediction, checkpoint); checkpoint 5/5 payload bytes equal originals. Fetched fixed sample/scoring source and compared byte-for-byte locally; ran frozen scoring unchanged against 6 real labels for each dimension. Reveal original forecast including salt, intent and cold review. Raw user comments remain unposted; summarise qualitative notes only.
## Frozen metrics
|Metric|Reader predictor|R02 mode|Historical mode|
|---|---:|---:|---:|
|Rating exact|1/6|1/6|1/6|
|Chase exact|2/6|1/6|3/6|
|Binary willing|2/6|1/6|5/6|
|Ordinal absolute error, lower better|4/3|2/3|2/3|
|Perceived-use exact (exploratory)|0/6|N/A|N/A|
Rating exact tied both, ordinal error worse, chase exact and binary worse than historical mode. All 3 没看懂 are valid exact rating labels but excluded from ordinal per prior protocol. R04 predictions never use 没看懂; predicted willing for 01/03/06, actual willing only 05, zero overlap. No inferential significance claim; one reader, 6 samples, genre/function selection varies.
Descriptive pooled prospective R03+R04 (not a new qualification criterion): rating exact 3/14 for all; chase exact predictor 6/13 vs R02 4/13 vs historical 6/13; binary predictor 7/13 vs R02 4/13 vs historical 9/13; ordinal errors sum/n predictor 9/10 vs both 7/10. R04 reverses R03 provisional advantage versus historical mode. No good evidence to assert predictive gain.
## Readability and use gap
|ID|Author intent|Reader use|Predicted use|Qualitative summary|
|---|---|---|---|---|
|01|主线实质推进|人物关系与成长|主线剧情|terminology/needed context missing; no obvious contradiction but not engaging|
|02|配角/支线|支线剧情|情绪与氛围|overlong, uninteresting, uneven expression; intent recognized but not sufficient|
|03|世界规则/制度|不值得保留|世界观填充|too many unexplained concepts, unreadable; complex mechanics not enough|
|04|变化中的人际关系|不值得保留|人物关系与成长|unanchored actors/dialogue/environment, relationship not understood|
|05|有机喜剧|主线剧情|支线剧情|potential episodic protagonist; unclear social incentives, motivation, alias, fake/real tiger and mechanism of storytelling|
|06|自由：异象探索/氛围推进|世界观填充|主线剧情|unreadable yet possible worldbuilding material; setting concept alone insufficient|
Author use labels not identical to reader taxonomy. For 01–05 reasonable primary mappings are 主线剧情/支线剧情/世界观填充/人物关系与成长/情绪与氛围; one match (02) among five. 06 is open mixed exploration/atmosphere, keep original intent without forced mapping. This author agreement is post-reveal descriptive only, not a ground-truth quality or prediction metric. Reader uses mutually nonexclusive in reality, forced single primary label can penalize plausible alternatives; still preserve 0/6 as frozen metric.
Cold review made 21 local edits, yet labelled 03,04,06 essentially readable, while user reported 没看懂. Review focused internal continuity; did not test whether a new reader can reconstruct actors, spatial situation, actionable mechanism and stakes from actual text. Clear prose and concept unpacking are distinct from world simulation consistency. No claiming that every reader objection is literal contradiction (e.g., historically rare female storyteller or courtesy assumptions not enough by themselves to invalidate a fictional situation); investigate assumptions and missing motives.
## Correction & next research candidate (not started)
- Do not add more generic blind samples or world rules merely to compensate. 34 total real ratings, 32 chase labels, but insufficient quality control or stable prediction; separate comprehensibility from liking. Ask reader to identify known/unknown situation only in future paired evaluation, so no retrospective change to R04 scoring.
- Next small causal test: same fictional material, same plot facts/characters and comparable length, A original style vs B reordered clarification (introduce actors/goal/world rule at use, remove ungrounded terminology). Independently review whether a first-time reader can explain who acts, why, what happened and what remains legitimately unknown; compare real reader comprehension before preference/usage. Predeclare condition, avoid obvious strawman, randomize presentation/order and allow carryover limitation.
- No topic freeze, no new large engineering. Reader inference remains candidate, not validated Skills; distinguish main-line viability from subplot value, and prioritize textual quality and actual creative usefulness.
