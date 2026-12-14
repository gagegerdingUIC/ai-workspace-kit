#!/usr/bin/env python3
"""PreToolUse guard: deterministic deny/ask on dangerous operations.

This is a speed bump, not a sandbox — it gates what the agent *asks* to do,
pre-execution. Real containment for unattended runs is OS-level isolation
(see headless/PROFILES.md in the ai-workspace kit repository,
https://github.com/gagegerdingUIC/ai-workspace-kit). Philosophy: hard-DENY
only unambiguous catastrophes; ASK on fuzzy-but-side-effectful patterns so a
human stays in the loop.

Shell rules apply to both the Bash and the PowerShell tool (settings.json's matcher
must list both). Deny rules ignore letter case: PowerShell and cmd are case-insensitive,
and Git Bash on Windows runs `RM` as rm.

Known limits, by design of a text matcher: rules search the raw command text, so a
commit message or echo string that *mentions* a denied command is denied too (reword it
or let the user run it); commands built from variables, eval or encoded strings, and
`find -delete`, are not recognised. The force-push rule does not see git aliases or push
settings from git config or git -c, such as remote.<name>.mirror or a + refspec in
remote.<name>.push. It also misses a git option whose value follows a space, as in
`git --work-tree . push --force`.

Fails open (allow) on any internal error — a guard must never wedge a session.
"""
import fnmatch
import json
import re
import sys

# --- Config: adjust per project ---------------------------------------------
# Files no agent may write/edit (fnmatch patterns, tested on basename and full path):
PROTECTED_WRITE = [".env", ".env.*", "*.db", "*.sqlite", "*.sqlite3", "*.pem"]

_ROOT_OR_HOME_WIN = (
    r"(?:[A-Za-z]:(?:[\\/]{1,2}Users[\\/][^\\/\s'\"]+)?|[\\/]|~"
    r"|\$\{?(?:env:)?(?:HOME|USERPROFILE|SystemDrive|HOMEDRIVE)\}?"
    r"|%(?:USERPROFILE|SystemDrive|HOMEDRIVE)%)"
)
_WIN_DELETE = r"(?:Remove-Item|ri|rm|rmdir|rd|del|erase)"

# Shell commands (Bash or PowerShell) to hard-DENY (regex, case-insensitive):
DENY_SHELL = [
    # Force-push in every form: --force, --force-with-lease, --force-if-includes, -f (also
    # bundled, e.g. -fu or -4f, and quoted), a +refspec (also quoted) and --mirror (also
    # abbreviated, e.g. --mir). A mirror push force-updates and deletes remote refs. The
    # rule also matches after git -C <dir> or git -c key=value, from git.exe or a quoted
    # path to it, and across a \ or ` line continuation. --no-force-with-lease and
    # --no-mirror stay allowed. Kit Git rules: never force-push. If one is ever
    # needed, the user runs it.
    r"\bgit(?:\.exe)?['\"]?(?:\s+-[Cc]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--?[\w.-]+(?:=\S+)?)*"
    r"\s+push\b(?:[^&|;\n]|\\\r?\n|`\r?\n)*?"
    r"(?:--force|(?<=[\s'\"])--m(?:irror|irro|irr|ir|i)?\b"
    r"|(?<=[\s'\"])-[a-z0-9]*f[a-z0-9]*\b|\s['\"]?\+[^\s+'\"])",
    # staging secrets/data (.env.example/.sample/.template are committable)
    r"git\s+add\s+[^&|;\n]*(?:\.env\b(?!\.(?:example|sample|template))(?!rc)"
    r"|\.db(?=[\s'\"]|$)|\.sqlite3?(?=[\s'\"]|$))",
    # POSIX rm of /, an MSYS drive mount (/c, /c/), a /c/Users/<name> home, or ~ / $HOME
    r"(?:^|[\s;&|({'\"])rm\b[^|;&\n]*?\s['\"]?"
    r"(?:/(?:[A-Za-z](?:/Users/[^/\s'\"]+)?)?|~|\$\{?HOME(?::\?)?\}?|\$\{?USERPROFILE\}?)"
    r"['\"]?/?\*?['\"]?(?=[\s;&|)}'\"]|$)",
    # Windows: Remove-Item and all its aliases, cmd rd/del, on a drive root, the
    # current-drive root (\ or /), or the home folder (any spelling)
    r"(?:^|[\s;&|({'\"])" + _WIN_DELETE + r"\b(?:[^|;&\n]|`\r?\n)*?[\s:]['\"]?"
    + _ROOT_OR_HOME_WIN + r"[\\/]{0,2}\*?(?:\.\*)?['\"]?(?=[\s;&|,)}'\"]|$)",
    # Windows: a listing of a root or home folder piped into a delete
    r"(?:^|[\s;&({'\"])(?:Get-ChildItem|gci|ls|dir)\b[^|;&\n]*?\s['\"]?" + _ROOT_OR_HOME_WIN
    + r"[\\/]{0,2}\*?['\"]?(?=[\s|])[^|;&\n]*\|\s*" + _WIN_DELETE + r"\b",
    # {{ project-specific forbidden scripts, e.g. r"superseded_import\.py" }}
]

# Shell commands to ASK about (regex, case-sensitive) — human confirms side effects:
ASK_SHELL = [
    r"\s--apply\b",                                      # mutating scripts past dry-run
    r"\s--commit\b",
    # {{ deploy commands, publish commands (twine upload, npm publish, uv publish),
    #    external-API scripts, email senders … }}
]
SHELL_TOOLS = ("Bash", "PowerShell")
# -----------------------------------------------------------------------------


def decide(decision, reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def main():
    try:
        # utf-8-sig: a PowerShell pipe with UTF-8 output encoding prepends a BOM
        raw = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        payload = json.loads(raw or "{}")
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}

    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = str(tool_input.get("file_path") or tool_input.get("notebook_path")
                   or "").replace("\\", "/")
        base = path.rsplit("/", 1)[-1]
        if base.endswith((".example", ".sample", ".template")):
            sys.exit(0)   # committed template files (.env.example) are fair game
        for pat in PROTECTED_WRITE:
            if fnmatch.fnmatch(base, pat) or fnmatch.fnmatch(path, pat):
                decide("deny",
                       f"'{path}' matches protected pattern '{pat}' — protected files "
                       "are edited by the human, not the agent. Surface this to the user.")

    elif tool in SHELL_TOOLS:
        cmd = str(tool_input.get("command", ""))
        for pat in DENY_SHELL:
            if re.search(pat, cmd, re.IGNORECASE):
                decide("deny",
                       f"Command matches deny rule '{pat}'. If genuinely needed, "
                       "the user runs it themselves.")
        for pat in ASK_SHELL:
            if re.search(pat, cmd):
                decide("ask",
                       f"Side-effectful command (matches '{pat}') — confirm with the "
                       "user before running.")

    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
