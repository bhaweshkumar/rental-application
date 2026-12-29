# AI-DLC agent team

Say "run the agent team for <request>". The `aidlc-coordinator` skill plans units, you approve the backlog, `aidlc-coder` agents build in worktrees, `aidlc-reviewer` reviews each, the coordinator merges to local main and reports. Pushing always needs your yes. Spec: `docs/specs/aidlc-agent-kit-spec.md`. To reuse elsewhere, copy `.claude/agents/aidlc-*.md`, `.agents/skills/aidlc-coordinator/`, and `.aidlc/`.
