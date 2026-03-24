# Learning Plan: Everything Claude Code

**Repository**: [affaan-m/everything-claude-code](https://github.com/affaan-m/everything-claude-code)
**Goal**: Master Claude Code performance optimization — agents, skills, commands, hooks, memory, and security.

---

## Overview

Everything Claude Code is a production-grade optimization system for AI agent harnesses. It includes 28 specialized subagents, 125+ skill definitions, 60+ slash commands, multi-language rules, and automated hooks — all evolved through 10+ months of real product development.

---

## Phase 1 — Foundations (Week 1–2)

**Goal**: Understand what the system is and how it fits together.

### Topics
1. **What is a Claude Code harness?**
   - Understand the agent harness model: Claude Code + tools + hooks + rules
   - Read the Shorthand Guide (in repo docs)

2. **Core concepts**
   - Agents vs. Skills vs. Commands — what each one is and when to use it
   - Rules: language-specific coding standards always applied
   - Hooks: automated session lifecycle events (start, stop, checkpoint)

3. **Installation**
   - Plugin marketplace method: `/plugin marketplace add affaan-m/everything-claude-code`
   - Manual method with rules: `./install.sh typescript` (or your language)
   - Understand *why* rules installation is separate (plugins can't distribute rule files)

### Deliverables
- [ ] Install the plugin in your own Claude Code environment
- [ ] Run a simple `/plan` command and observe how the Planner agent is delegated to
- [ ] Read one rules file (e.g., `Rules/typescript.md`) end-to-end

---

## Phase 2 — Agents & Delegation (Week 3–4)

**Goal**: Use and understand the 28 built-in subagents.

### Topics
1. **Agent categories**
   - Development agents: Planner, Architect, Code Reviewer, Security Reviewer
   - Language-specific agents: TypeScript, Python, Go, Java, Kotlin, Rust, C++, PHP reviewers
   - QA agents: TDD Guide, E2E Runner, Refactor Cleaner
   - Ops agents: Database Reviewer, Loop Operator, Harness Optimizer

2. **How delegation works**
   - How Claude selects and invokes a subagent
   - Agent prompt structure (system prompt + task framing)
   - Passing context between agents

3. **Building a custom agent**
   - Copy an existing agent definition as a template
   - Define a focused system prompt with a clear specialization
   - Register it in the manifest

### Deliverables
- [ ] Use `/code-review` on a real file and read the output critically
- [ ] Use `/tdd` to generate a test suite for a small function
- [ ] Create a simple custom agent (e.g., a SQL reviewer) based on the existing template pattern

---

## Phase 3 — Skills & Commands (Week 5–6)

**Goal**: Leverage the skill library and master slash commands.

### Topics
1. **Skills library (125+)**
   - Backend skills: API patterns, database optimization, caching strategies
   - Frontend skills: React/Next.js patterns, HTML presentation builder
   - Language ecosystem skills: Django, Spring Boot, Laravel, Rust APIs
   - Operational skills: Docker, CI/CD, deployment patterns

2. **Slash commands (60+)**
   - Core dev loop: `/plan`, `/tdd`, `/e2e`, `/code-review`
   - Learning/memory: `/learn`, `/instinct-import`, `/instinct-export`
   - Orchestration: `/orchestrate`, `/multi-plan`, `/pm2`
   - Session management: `/sessions`, `/checkpoint`, `/verify`

3. **Continuous learning system**
   - How `/learn` extracts patterns from sessions
   - Confidence scoring for pattern promotion
   - Exporting and importing instincts across projects

### Deliverables
- [ ] Use 5 different slash commands on a real project
- [ ] Run `/learn` after a productive session and inspect the extracted skill
- [ ] Export and re-import instincts with `/instinct-export` and `/instinct-import`

---

## Phase 4 — Hooks & Memory (Week 7–8)

**Goal**: Understand automated hooks and cross-session memory persistence.

### Topics
1. **Hook types**
   - `SessionStart`: load saved context, set environment
   - `SessionStop`: persist memory, run cleanup
   - `PreToolUse` / `PostToolUse`: validate or log tool calls
   - Strategic compaction hooks

2. **Memory persistence**
   - How context is saved between sessions
   - Memory file formats and storage locations
   - Merging and pruning stale memories

3. **Runtime controls**
   - `ECC_HOOK_PROFILE`: `minimal`, `standard`, `strict`
   - `ECC_DISABLED_HOOKS`: disable specific hooks by ID
   - `CLAUDE_PACKAGE_MANAGER`: lock to npm/pnpm/yarn/bun

4. **Scripts & cross-platform support**
   - Node.js utility scripts for package manager detection
   - Windows/macOS/Linux compatibility patterns

### Deliverables
- [ ] Inspect the `Hooks/` directory and trace a SessionStart hook end-to-end
- [ ] Set `ECC_HOOK_PROFILE=minimal` and compare behavior to `strict`
- [ ] Modify a hook to log a custom event at session start

---

## Phase 5 — Token Optimization & Performance (Week 9–10)

**Goal**: Learn to run agents efficiently at scale.

### Topics
1. **Token optimization strategies**
   - Model selection guidance (when to use Haiku vs. Sonnet vs. Opus)
   - System prompt slimming techniques
   - Background process management to avoid blocking the main context

2. **Parallelization**
   - Running multiple agents concurrently
   - `/orchestrate` and `/multi-plan` patterns
   - Context isolation between parallel agents

3. **Evals**
   - How the system tests its own agents (997+ internal tests)
   - Writing eval prompts for custom agents
   - Regression detection

### Deliverables
- [ ] Read the Longform Guide section on token optimization
- [ ] Run `/multi-plan` on a non-trivial task and measure context usage
- [ ] Write one eval prompt for a custom agent you built in Phase 2

---

## Phase 6 — Security (Week 11–12)

**Goal**: Understand attack vectors and harden your agent setup.

### Topics
1. **Threat model for AI agents**
   - Prompt injection (direct and indirect)
   - Tool call abuse and privilege escalation
   - Supply chain risks in agent plugins

2. **AgentShield integration**
   - What AgentShield scans for
   - Configuring scan thresholds
   - Interpreting and acting on scan results

3. **Sandboxing strategies**
   - Filesystem isolation
   - Network call restrictions
   - Secrets management in agent environments

4. **Security Review agent**
   - Using `/code-review` with a security focus
   - Reading the Security Reviewer agent's system prompt
   - Customizing security rules for your stack

### Deliverables
- [ ] Read the Security Guide in the repo
- [ ] Run the Security Reviewer agent on a real codebase and triage findings
- [ ] Configure AgentShield and trigger one intentional detection to verify it works

---

## Phase 7 — Customization & Contribution (Week 13–14)

**Goal**: Extend the system and give back to the community.

### Topics
1. **Selective installation architecture**
   - Manifest-driven pipeline: choose only what you need
   - Creating language-specific install profiles
   - Versioning and updating installed components

2. **Cross-harness parity**
   - Using Everything Claude Code in Cursor IDE, OpenCode, Codex, Antigravity
   - Differences in hook support per harness
   - Writing harness-agnostic skills

3. **Contributing**
   - Repo contribution workflow (fork → branch → PR)
   - How to submit a new skill or agent
   - Community review standards and test requirements

### Deliverables
- [ ] Create a selective install profile for your team's stack
- [ ] Port one skill to work in Cursor IDE
- [ ] Open a PR contributing a new skill or agent to the repo

---

## Reference Resources

| Resource | Purpose |
|---|---|
| Shorthand Guide (repo docs) | Setup and foundational concepts |
| Longform Guide (repo docs) | Token optimization, memory, evals, parallelization |
| Security Guide (repo docs) | Attack vectors, sandboxing, AgentShield |
| `Agents/` directory | Study real agent definitions |
| `Skills/` directory | Browse 125+ workflow patterns |
| `Hooks/` directory | Understand lifecycle automation |
| `Rules/` directory | Language-specific coding standards |

---

## Suggested Learning Pace

| Phase | Focus | Duration |
|---|---|---|
| 1 | Foundations | 2 weeks |
| 2 | Agents & Delegation | 2 weeks |
| 3 | Skills & Commands | 2 weeks |
| 4 | Hooks & Memory | 2 weeks |
| 5 | Token Optimization | 2 weeks |
| 6 | Security | 2 weeks |
| 7 | Customization | 2 weeks |

**Total: ~14 weeks** for a thorough mastery. Move faster if you're already familiar with AI agent systems.

---

## Key Principles to Internalize

1. **Research-first development** — always read existing patterns before building new ones
2. **Delegate aggressively** — use specialized agents instead of doing everything in one context
3. **Persist knowledge** — export learned patterns so they survive across sessions
4. **Measure token cost** — optimization is a discipline, not a one-time setting
5. **Security is not optional** — integrate AgentShield from day one, not after deployment
