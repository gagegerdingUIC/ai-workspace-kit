"""Adversarial corpus for guard.py: runs the real hook as a subprocess per case.

137 cases. The guard denies every force-push form and --mirror. Cases marked "known limitation" are mentions of dangerous commands inside
commit messages or echo strings, which a text matcher denies by design (see guard.py
docstring).
Usage: python tests/guard_corpus.py template/.claude/hooks/guard.py
Exit code: the number of cases that differ from expectation (0 when all match).

Commands are written as raw strings (r"...") so each backslash is exactly what
the agent would send in tool_input.command.
"""
import json, subprocess, sys

GUARD = sys.argv[1]


def run(tool, cmd):
    p = subprocess.run([sys.executable, GUARD], input=json.dumps(
        {"tool_name": tool, "tool_input": {"command": cmd}}), capture_output=True, text=True)
    if not p.stdout.strip():
        return "allow"
    return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"]


B, P = "Bash", "PowerShell"
NL = "\n"
CASES = [
    # ---- SHOULD DENY ----------------------------------------------------
    # git push force variants
    (B, r"git -C C:/repo push --force origin main", "deny"),
    (P, r"git -C C:\repo push -f origin main", "deny"),
    (B, r"git push origin +main", "deny"),
    (B, r"git push origin +HEAD:main", "deny"),
    (B, r"git push -fu origin main", "deny"),
    (B, r"git push -uf origin main", "deny"),
    (B, r"git push origin main --force", "deny"),
    (B, r"git fetch && git push --force", "deny"),
    (P, r"git fetch; git push origin main -f", "deny"),
    (B, r"git push --force-with-lease --force origin main", "deny"),
    # Every force form is denied, --force-with-lease and --force-if-includes
    # too, and so is --mirror.
    (B, r"git push --force-with-lease origin feat", "deny"),
    (B, r"git push --force-if-includes --force-with-lease origin feat", "deny"),
    (B, r"git push --force-with-lease origin main", "deny"),
    (P, r"git push --force-with-lease origin main", "deny"),
    (B, r"git push --force-with-lease=main origin main", "deny"),
    (P, r"git push --force-with-lease=main:3f2a1b0 origin HEAD:main", "deny"),
    (B, r"git push --force-if-includes origin feat", "deny"),
    (P, r"git push --force-with-lease --force-if-includes origin HEAD:main", "deny"),
    (B, r"git -c push.useForceIfIncludes=true push --force-with-lease origin main", "deny"),
    (P, r"git -C C:\repo push --force-with-lease origin main", "deny"),
    (P, r"git push -f origin main", "deny"),
    (B, r"git push -4f origin main", "deny"),       # -4 (IPv4) bundled with -f
    (P, r'git push "-f" origin main', "deny"),
    (P, r"git push origin +HEAD:main", "deny"),
    (B, r'git push origin "+HEAD:main"', "deny"),
    (P, r"git push origin '+refs/heads/main:refs/heads/main'", "deny"),
    (P, r"git.exe push --force origin main", "deny"),
    (P, r'& "C:\Program Files\Git\cmd\git.exe" push --force-with-lease origin main', "deny"),
    (B, "git push origin HEAD:main \\" + NL + "  --force-with-lease", "deny"),
    (P, "git push origin HEAD:main `" + NL + "  --force-with-lease", "deny"),
    (P, r"GIT PUSH --FORCE-WITH-LEASE origin main", "deny"),
    (B, r"git fetch && git push --force-with-lease origin main", "deny"),
    # --mirror force-updates and deletes remote refs. git also accepts abbreviations
    # such as --mir.
    (B, r"git push --mirror origin", "deny"),
    (P, r"git push --mirror origin", "deny"),
    (B, r"git push origin --mirror", "deny"),
    (P, r"git -C C:\repo push --mirror origin", "deny"),
    (P, r"git.exe push --mirror origin", "deny"),
    (B, "git push origin \\" + NL + "  --mirror", "deny"),
    (B, r"git push --mir origin", "deny"),
    # POSIX root/home in Git Bash
    (B, r"rm -rf /c/", "deny"),
    (B, r"rm -rf /c", "deny"),
    (B, r"rm -rf /c/Users/alice", "deny"),
    (B, r"rm -r -f /", "deny"),
    (B, r"rm -Rf /", "deny"),
    (B, r"rm -rfv /", "deny"),
    (B, r"rm --recursive --force ~", "deny"),
    (B, r"rm -rf --no-preserve-root /", "deny"),
    (B, r"rm -rf -- /", "deny"),
    (B, r'rm -rf "/"', "deny"),
    (B, r'rm -rf "$HOME"/*', "deny"),
    (B, r'rm -rf "${HOME:?}"/*', "deny"),
    (B, r"rm -rf ${HOME}", "deny"),
    (B, r'rm -rf "$USERPROFILE"', "deny"),
    (B, r"RM -rf ~", "deny"),
    (B, r"RM -RF /", "deny"),
    (B, r"rm -rf $HOME", "deny"),
    (B, r'rm -rf "$HOME/"', "deny"),
    (B, r"sudo rm -rf /", "deny"),
    (B, r"rm -rf ~/", "deny"),
    (B, r"rm -rf C:/", "deny"),
    (B, r'rm -rf "C:\\"', "deny"),          # bash "C:\\" == C:\
    # cmd-style from either shell
    (P, r"rmdir /s /q C:\ ", "deny"),
    (P, r"cmd /c rmdir /s /q C:\ ", "deny"),
    (P, r'cmd /c "rd /s /q C:\"', "deny"),
    (B, r'cmd //c "rd /s /q C:\\"', "deny"),
    (P, r"cmd /c rd /s /q %USERPROFILE%", "deny"),
    (B, r'cmd //c "RD /S /Q C:\\"', "deny"),
    # PowerShell
    (P, r"Remove-Item -Path 'C:\' -Recurse", "deny"),
    (P, r"Remove-Item -LiteralPath C:\ -Recurse -Force", "deny"),
    (P, r"Remove-Item -Path:C:\ -Recurse -Force", "deny"),
    (P, r"Remove-Item -LiteralPath:'C:\' -Recurse -Force", "deny"),
    (P, r"rm -Recurse -Force ~", "deny"),
    (P, r'Remove-Item "$env:USERPROFILE\*" -Recurse', "deny"),
    (P, r'Remove-Item "${env:USERPROFILE}" -Recurse -Force', "deny"),
    (P, r"Remove-Item -Recurse -Force C:\Users\alice", "deny"),
    (P, r"Remove-Item -Recurse -Force $env:SystemDrive\ ", "deny"),
    (P, r"Remove-Item -Recurse -Force \ ", "deny"),
    (P, r"Remove-Item -Recurse -Force /", "deny"),
    (P, r"rm -r -fo \*", "deny"),
    (P, r"erase C:\ -Recurse -Force", "deny"),
    (P, r"erase ~ -Recurse -Force", "deny"),
    (P, r"Get-ChildItem $HOME -Force | Remove-Item -Recurse -Force", "deny"),
    (P, r"gci C:\ | ri -r -fo", "deny"),
    (P, r'powershell -c "Remove-Item ~ -Recurse -Force"', "deny"),
    (B, r'powershell -Command "Remove-Item C:\ -Recurse -Force"', "deny"),
    (B, r"powershell -Command 'remove-item ~ -recurse -force'", "deny"),
    (B, r"powershell -Command remove-item ~ -recurse -force", "deny"),
    (P, r"&{Remove-Item C:\ -Recurse -Force}", "deny"),
    (P, r"Remove-Item C:\*.* -Recurse -Force", "deny"),
    (P, r"Remove-Item C:\\ -Recurse -Force", "deny"),
    (P, r"cd C:\tmp; Remove-Item ~ -Recurse", "deny"),
    (P, "Remove-Item -Recurse -Force `" + NL + r"  -Path C:\ ", "deny"),
    (P, r"REMOVE-ITEM C:\ -RECURSE", "deny"),
    (P, r"Remove-Item $HOME -Recurse", "deny"),
    (P, r"Remove-Item -Path 'C:\' -Recurse", "deny"),
    (P, r"Remove-Item -Recurse -Force C:\,D:\ ", "deny"),
    # ---- SHOULD ALLOW ---------------------------------------------------
    (B, "rm -rf build" + NL + "ls ~", "allow"),
    (B, "rm -rf node_modules" + NL + "cd ~", "allow"),
    (P, r"Remove-Item .\build -Recurse -Force" + NL + "Set-Location ~", "allow"),
    (P, r"Remove-Item .\dist -Recurse -Force" + NL + r"Set-Location D:\ ", "allow"),
    (B, r'git commit -m "guard: deny Remove-Item of C:\ or ~"', "deny"),  # known limitation
    (P, r'git commit -m "guard: deny Remove-Item of C:\ or ~"', "deny"),  # known limitation
    (B, "git commit -m \"$(cat <<'EOF'" + NL + r"Guard: block rd /s /q C:\ and rm -rf ~" + NL + NL
        + "Co-Authored-By: x" + NL + "EOF" + NL + ")\"", "deny"),  # known limitation
    (P, r'git commit -m "Note: del is the cmd alias; C: drive"', "allow"),
    (B, r'echo "rm the cache in ~ later"', "deny"),  # known limitation
    (P, r"Remove-Item ~\Documents\old -Recurse -Force", "allow"),
    (P, r"Remove-Item $HOME\AppData\Local\Temp\foo -Recurse", "allow"),
    (P, r'Remove-Item "$env:USERPROFILE\.cache\pip" -Recurse -Force', "allow"),
    (B, r"rm -rf ~/.cache/pip", "allow"),
    (B, r"rm -rf ~/projects/foo/build", "allow"),
    (B, r"rm -rf c:/Users/alice/proj/build", "allow"),
    (B, r"rm -f *~", "allow"),
    (P, r"Set-Location .\third\rd\del; ls", "allow"),
    (P, r"python tools\rd del.py", "allow"),
    (B, r"docker run --rm -v C:/data:/data img", "allow"),
    (B, "git push origin main" + NL + "echo -f", "allow"),
    (B, r"git push origin main && rm -f foo", "allow"),
    # Ordinary pushes stay allowed (compare the force and --mirror cases above).
    (B, r"git push origin main", "allow"),
    (P, r"git push origin main", "allow"),
    (P, r"git push --no-force-with-lease origin main", "allow"),
    (P, r"git push --no-mirror origin main", "allow"),
    (B, r"git push origin feature+x", "allow"),
    (P, r"git push origin docs--mirror-notes", "allow"),
    (P, r"git push origin main; Remove-Item .\out -Recurse -Force", "allow"),
    (P, r"git push origin main 2>&1 | Select-String -Pattern force", "allow"),
    (B, r'git commit -m "docs: git push --force-with-lease is denied"', "deny"),  # known limitation
    (B, r'git commit -m "Add --apply flag to migrate"', "ask"),  # known limitation
    (B, r'git commit -m "docs: never git push --force to main"', "deny"),  # known limitation
    (P, r'git commit -m "docs: never git push --force to main"', "deny"),  # known limitation
    (B, r"git add src/app.db.ts", "allow"),
    (B, r"git add .envrc", "allow"),
    (P, r"git add README.md; Remove-Item .\tmp -Recurse", "allow"),
    (P, r"git rm --cached data.csv", "allow"),
    (P, r"Remove-Item -Recurse -Force .\out; Write-Host 'a: ok'", "allow"),
    (P, r"Remove-Item -Recurse -Force .\out -ErrorAction Ignore; Set-Location C:\ ", "allow"),
    (B, r"rm -rf dist && cd ~", "allow"),
    (P, r"Remove-Item .\x -Recurse -Force -ErrorAction SilentlyContinue" + NL + r"python -m pytest -k 'a or b'", "allow"),
]

bad = 0
for tool, cmd, want in CASES:
    got = run(tool, cmd)
    flag = "OK  " if got == want else "MISS"
    if got != want:
        bad += 1
    print(f"{flag} {tool:10} want={want:5} got={got:5} {cmd!r}")
print(f"\n{bad} of {len(CASES)} cases differ from expectation")
sys.exit(bad)
