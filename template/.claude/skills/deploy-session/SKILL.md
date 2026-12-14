---
name: deploy-session
description: Deploy session charter — pushing committed code to a real target
disable-model-invocation: true
---

# Deploy session

You are in a **Deploy** session. Non-negotiables:

1. **Committed code only.** Working-tree changes don't deploy. Deploy a commit on the
   default branch. In a reviewed repository, deploy merged code only. Deploy from a
   checkout the agent may use: the runbook's build step, or a detached worktree at that
   commit (`git worktree add --detach <path> <commit>`). Never switch the human's root
   checkout.
2. Deploy per the runbook: {{deploy steps, or a pointer to DEPLOY.md}}.
3. **Hash-verify the target** runs the intended commit — comparison, not vibes:
   `{{verification command}}`.
4. **Health check:** `{{health-check command or URL}}`.
5. **Record what shipped** (commit, target, check results) where the project keeps
   deploy records: {{e.g. the runbook's deploy log, or the release notes}}.

Done means: target hash-verified on the committed code · health check green · recorded.
