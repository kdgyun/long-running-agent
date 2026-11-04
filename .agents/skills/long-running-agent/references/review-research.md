# Review protocol sources and adaptation

Reviewed 2026-10-31. These are design references, not imported instructions or runtime dependencies. The local “multi-ring” protocol combines bounded passes and optional specialists; it does not claim to reproduce one published algorithm or its measured results.

## Ring: specialist review

[LerianStudio/ring, reviewing-code source](https://github.com/LerianStudio/ring/blob/main/default/skills/reviewing-code/SKILL.md) defines parallel specialists, conditional reviewers, severity aggregation and a report-only boundary. The inspected source prescribes nine default reviewers and includes Lerian-specific library checks.

Adopted: explicit reviewer focus, common source context and consolidated findings. Adapted: project-relevant lenses and host capacity replace the fixed team and library conventions. Local evidence files and bounded follow-up rounds are our separate design choices. This does not install or invoke Ring's skill.

## CodeAgent: objective alignment

Tang et al., [CodeAgent: Autonomous Communicative Agents for Code Review](https://arxiv.org/html/2402.02172v5), 2024, uses role-separated agents and a QA-Checker to keep contributions aligned with the initial review question.

Adopted: repeat the actual objective, version and questions in each packet; check relevance before promoting a suggestion. We do not reproduce its evaluation system or request private reasoning logs.

## Adversarial Review: challenge the review

Qiu and Gill, [Adversarial Review: Structured Disagreement for Grounded Agentic Code Review](https://arxiv.org/html/2608.18167v1), 2026, studies reviewer/critic interaction and reports false consensus when agreement lacks adequate evidence. Its review-text exchange is separated from artifact edits.

Adopted: a challenge pass, concrete counterevidence and no correctness vote. Adapted: our procedure remains report-only; source edits require the task's implementation authorization. Empirical benchmark results do not guarantee gains in an arbitrary project.

## MCR-Bench: preserve revision context

Zheng et al., [From Static to Dynamic: Benchmarking Real-World Code Review with MCR-Bench](https://arxiv.org/abs/2608.27442), 2026, evaluates defect states across rounds and reports failures in temporal alignment and long-range memory.

Adopted: persist source identity and candidate dispositions; invalidate stale results while retaining old rounds. A round budget is an engineering limit, not evidence that repetition always helps.

## Implementation experience: validate before delivery

The owner approved the eight-area taxonomy on 2026-10-31 after reviewing Samsung's CRW lanes alongside public engineering guidance. These sources use different classifications; they do not prescribe this toolkit's exact taxonomy or a fixed number of agents:

- [Google: What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html) covers design, functionality, complexity, tests and source/documentation clarity, with expert review for specialized risks.
- [Microsoft ISE: Reviewer Guidance](https://microsoft.github.io/code-with-engineering-playbook/code-reviews/process-guidance/reviewer-guidance/) separates design and code-quality passes, including errors, concurrency, query efficiency, security/privacy and useful tests.
- [GitLab: Acceptance checklist](https://docs.gitlab.com/development/code_review/#acceptance-checklist) explicitly includes quality, performance/reliability, observability, documentation, security and deployment.

Adaptation: eight core subjects, a separate free-scope search, explicit relevance/exclusion reasons and grouped assignments. Shared naming, formatting, comments and documentation checks apply across passes. Area count, pass count and worker count remain separate. The new preparation/coverage records enforce bookkeeping and preserve older runs; they do not prove the quality of the review judgments.

Kim Wanhee's Samsung Tech Blog article, [LLM 하나만 믿지 마세요 — 모든 LLM을 관점별로 싸우게 한 코드리뷰, Code Review War](https://techblog.samsung.com/blog/article/98), 2026-09-23, treats review viewpoints as lanes and models as assignable workers. It describes validating file/quote evidence, deterministic deduplication, provenance, free-scope coverage and fixture-based comparisons. Its experiments also found regressions from combined persona prompts and optional knowledge-card injection.

Adopted: free-scope solo default, separate configurable lens requests, replacement workers without silently losing coverage, actual location/quote checks, conservative deterministic grouping and preserved reviewer/lens provenance. Added an optional evaluation procedure with isolated answer keys. The article's sample counts and empirical improvements are not general guarantees; extra project context is not categorically harmful, and required project instructions are still followed.

Anthropic's [Bringing Code Review to Claude Code](https://claude.com/resources/articles/code-review), 2026-03-09, describes parallel discovery, verification and severity ranking, with effort varying by PR complexity.

Adopted: separate discovery from verification and scale work to the change. Product metrics, integrations, billing and its internal implementation are not claims about this toolkit.

Gaurav Yadav's [Multi-Agent Adversarial Code Review](https://gaurav-yadav.github.io/adversarial-ai-review/) describes specialist findings, developer-side invalidation and ambiguous outcomes, separating approach from implementation review.

Adopted: retain dismissal evidence and keep design questions visible. Its production figures are the author's experience report, not measurements established for this code.

## Local verification boundary

The helper checks snapshots, prerequisites, evidence fields, candidate coverage, duplicate targets, report hashes, stale writes and a linked round budget. It does not invoke models or services. Correct interpretation, actual independence, genuine execution and useful findings still require the coordinator's source-backed judgment. Unit tests establish mechanical invariants, not review accuracy.
