# CAR P2 — ordinary Chat, one-start, three-client preflight

Status: capability review only; Android app, Windows desktop app and ordinary web Chat all `not_run`. No CAR production changes or phase promotion. Frozen Bridge and DistillFlow V1 are out of scope.

## Entry decision

- A private, account-owned Site-hosted MCP plugin is the first candidate. The documentation supports hosting on personal plans and calling the resulting plugin on supported surfaces, but does not independently qualify ordinary Chat on all three clients. Verify actual account access and private deployment before creating/connecting an endpoint.
- Custom remote MCP workspace connection is documented for Business/Enterprise/Edu on web and is not assumed to provide this personal three-client path. Desktop-local MCP does not itself extend to mobile or web. Work, Dot relay and subscription-backed inference adapters are separate controls, not ordinary Chat acceptance.
- References: https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites ; https://help.openai.com/en/articles/20001256-plugins-in-chatgpt ; https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt .

## Minimum test

One isolated synthetic attempt per client, Android first, then ordinary browser Chat, then Windows desktop ordinary Chat. One-time plugin setup is recorded separately. For each attempt, in ordinary Chat the owner submits one start message. No additional approvals, copying, desktop confirmation or restart in an attempt; if the host requires one, stop that attempt and record the requirement, do not bypass it. The Windows host may already be online, with ChatGPT open and networking ready.

1. The plugin returns a fixed synthetic work order tied to a fresh run ID, expected tool name, and a random receipt challenge unavailable in the prompt.
2. The same conversation calls one inert deterministic tool on synthetic input. Record the actual adapter event and return the server challenge and result.
3. The same conversation reports the result through a scoped synthetic receipt tool. Independently check the exact run ID, challenge and result against the tool log. A conversational claim of success does not count.
4. Record surface and version, the number of owner actions, account eligibility, visible execution mode, outcome, duplicate handling, and observed charge information (unknown if not available). No private data, no project writes, no external inference charges, no public endpoint exposure or broad local-machine access. Duplicate submission must not create another effect; if completion is uncertain do not retry implicitly.

A client passes only if all steps succeed without another owner action or another worker mode. A three-client pass unlocks a separate CAR implementation decision, not unattended wake-up or formal acceptance. Android missing a usable ordinary-Chat plugin is a gate, not a reason to count a mobile web page, Work or Dot as equivalence.
