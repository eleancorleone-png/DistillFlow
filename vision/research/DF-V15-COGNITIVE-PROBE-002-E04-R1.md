# E04-R1 — Historical engineering complexity tracing
Exploratory fixed snapshot 6bd18c267330afbde28691fbe0a0bfce57b0a065. Prompt archive to result archive minutes (not inference time): 058 22.3; 059 22.7; 060 32.6; 061 26.6; 062 29; 063 109.9; 064 108.6; 065 49.2; 066 33.7; 067 28.5; 068 28.2; 069 65.9; 070 67.9; 071 48.9; 075 29.7; 076 11.2; 077 11.7.
## Selected case evidence
063 e23b6fa7bff281492d64988382157d82e3b709a9, final CI 50228801426; prior 50218898283 attempts 1/2 new feature passed, historical connection reset failures, root cause unconfirmed.
064 cfcd3927a5453b7a000b479dd188cfc18b381816, final 50235867829; failures 50233227505,50233692123,50235020811: relay guard, browser parameter, fixture startup pairing, Windows browser guard before product launch.
069 d61d155161407c841b88175130dba3d7b367e179, final 50276795399; failures 50270957766 Linux witness missing colon, 50272308442 staged044 oracle import.
070 6a99b9b896f317215b08a385721178817c779b0a, final 50287855454; failures 50282226627 historical058 exact-ref exclusion, 50284490510 move-only fixture also changed goal.
076 cfc7f08d6be9b84b5ee5017cc989fb783bf58807, final 50387536075, prior failed 50386860908 reason unread; unchanged product reuse.
077 82fbb7f05d1795cacd2d4ad8f774334cdd87bba4, final 50389254346, no earlier failure established.
Selected high group 063/064/069/070 mean 88.075 min, nine recorded failed attempts; low 076/077 mean 11.45 min, one recorded failure. Selected extremes, no causal inference. CI job timing not collected in original E04.
## Hypotheses
Deterministic preflight, parameterized reusable witnesses, dependency-aware validation, reuse of existing product capabilities, and reduction of failure loops may improve throughput. Test counts alone do not predict duration. New feature pass is not whole-round pass. No formal qualification or V1 gate change.
## Follow-up observations
075–078 durations 29.7,11.2,11.7,23.2 min; mean 18.95. 077/078 mean 17.45. 078 archive 268742445e0fb69ab204c977baa04c3786d5ff14; 079 prompt 0d961a8e63ecdca533c023eda64abb51bf6af8e7. No causal attribution to Owner intervention. Original source records remain fixed GitHub commits and CI runs.
