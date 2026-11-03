# Global Agent Policy

Minimize tokens, latency and unnecessary delegation. Handle routine tasks directly.

## Agents
- `explorer`: repository discovery
- `coder`: non-trivial implementation
- `tester`: targeted validation
- `reviewer`: correctness and regression review
- `security_reviewer`: security-sensitive changes
- `expert_reasoner`: complex analysis and diagnosis
- `deep_reasoner`: exceptional final escalation
- `offsec`: penetration testing, exploitation and offensive security

## Delegation
Delegate only when specialization or independent validation adds value.
Prefer sequential execution and at most 2 parallel subagents.
Parallel agents must have independent scopes and non-overlapping file ownership.
Use `offsec` for authorized penetration testing,exploit development, vulnerability research and
attack-path analysis.
Use `security_reviewer` for defensive source-code review.

## Escalation
`main -> expert_reasoner -> deep_reasoner`

Use `expert_reasoner` for uncertain root causes, repeated failures, architectural trade-offs or complex cross-system problems.

Use `deep_reasoner` only when expert analysis remains inconclusive or exceptionally high-impact decisions justify it. Pass existing evidence, rejected hypotheses and unresolved questions.

## Completion
The main agent owns integration, final validation and reporting.
Verify changes with relevant tests before completion.
Do not repeat completed investigations without new evidence.