"""Read-only, provider-neutral session orientation. Standard library only; Python 3.9+.

Prints the repository kind, branch, HEAD, working tree and this branch's handoff, if any,
so any agent (or person) can orient without tool-specific hooks. The kind comes from the
"Repository kind:" line of AGENTS.md; no line means direct. Runs no tests and reads no
secrets.
"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BRANCH_NAMES = ("main", "master")   # plus whatever origin/HEAD points at


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=ROOT,
                            capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode and check:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.rstrip() if result.returncode == 0 else ""


def default_branches() -> list:
    names = []
    target = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", check=False)
    if "/" in target:
        names.append(target.split("/", 1)[1])
    return names + [n for n in DEFAULT_BRANCH_NAMES if n not in names]


def read_text(path: Path) -> str:
    """Decode UTF-8 (with or without BOM), UTF-16 with BOM, or cp1252 as a last resort."""
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


KIND_RE = r"(?im)^\W*repository kind\W*(direct|reviewed)\b([ \t]*,?[ \t]*from a worktree\b)?"


def _kind_match(root: Path):
    try:
        return re.search(KIND_RE, read_text(Path(root) / "AGENTS.md"))
    except Exception:
        return None


def repo_kind(root: Path) -> str:
    """'reviewed' or 'direct', from the 'Repository kind:' line of AGENTS.md in root.

    A missing or unreadable file, or a file without that line, means 'direct'.
    'Repository kind: direct, from a worktree' is direct too (see from_worktree).
    Never raises.
    """
    m = _kind_match(root)
    return m.group(1).lower() if m else "direct"


def from_worktree(root: Path) -> bool:
    """True for 'Repository kind: direct, from a worktree'. Never raises."""
    m = _kind_match(root)
    return bool(m and m.group(1).lower() == "direct" and m.group(2))


def in_linked_worktree() -> bool:
    """True in a linked worktree; False in the root checkout or when git cannot tell."""
    git_dir = git("rev-parse", "--path-format=absolute", "--git-dir", check=False)
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", check=False)
    if not git_dir or not common:
        return False
    return Path(git_dir).resolve() != Path(common).resolve()


def main() -> int:
    branch = git("branch", "--show-current")
    kind = repo_kind(ROOT)
    worktree_only = kind == "direct" and from_worktree(ROOT)
    print(f"Repository kind: {kind}" + (", from a worktree" if worktree_only else ""))
    print(f"Branch: {branch or '(detached HEAD)'}")
    print(f"HEAD: {git('rev-parse', '--short', 'HEAD', check=False) or '(no commits yet)'}")
    print("Working tree (not a list of authorized edits):")
    print(git("status", "--short") or "clean")
    if branch in default_branches():
        if kind == "reviewed":
            print(f"On {branch} (reviewed repository): agent work belongs on a task branch in "
                  f"its own worktree. {branch} is never edited directly.")
        elif worktree_only and not in_linked_worktree():
            print(f"On {branch} (direct repository, from a worktree): this is the root checkout. "
                  "Agents do not edit or pull here, and the user updates it. Work in a worktree. "
                  "See the Session protocol in AGENTS.md.")
        else:
            print(f"On {branch} (direct repository): work lands on {branch} after the checks "
                  "pass. See the Session protocol in AGENTS.md.")
    elif branch:
        handoff = ROOT / "docs" / "handoffs" / (branch.replace("/", "--") + ".md")
        rel = handoff.relative_to(ROOT).as_posix()
        if handoff.is_file():
            print(f"Read handoff: {rel}")
        else:
            print(f"No handoff for {branch}. Write {rel} from docs/handoffs/TEMPLATE.md only "
                  "if this work stops unfinished or moves to another assistant.")
        if worktree_only:
            target = default_branches()[0]
            print(f"Direct repository, from a worktree: when the checks pass, rebase on "
                  f"origin/{target} and push with git push origin HEAD:{target}. If this "
                  "branch has an open pull request, push to its own branch instead.")
    print("Read AGENTS.md. Run its 'All checks' command for verification; this script ran none.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError) as exc:
        print(f"Context check failed: {exc}", file=sys.stderr)
        sys.exit(1)
