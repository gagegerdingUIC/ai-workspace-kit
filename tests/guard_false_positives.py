"""Should-allow corpus for guard.py (ordinary development commands).

Usage: python tests/guard_false_positives.py template/.claude/hooks/guard.py
"""
false_count = 0
import json, subprocess, sys

def run(guard, tool, cmd):
    p = subprocess.run([sys.executable, guard], input=json.dumps(
        {"tool_name": tool, "tool_input": {"command": cmd}}), capture_output=True, text=True)
    return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] if p.stdout.strip() else "allow"

B, P = "Bash", "PowerShell"
CASES = [
    (P, r"rd /s /q build"), (P, r"del /q build\*.obj"), (P, r"cmd /c rd /s /q .\build"),
    (B, r"rm -rf /tmp/foo"), (B, r"rm -f /c/Users/alice/proj/x.txt"), (B, r"rm -rf /c/Users/alice/proj/build"),
    (P, r"Remove-Item -Path:.\build -Recurse"), (P, r"Remove-Item C:\Users\alice\proj\build -Recurse"),
    (B, r'rm -rf "$HOME/.cache"'), (P, r'Remove-Item "$env:USERPROFILE\.cache" -Recurse'),
    (B, r"git push -u origin feat"), (B, r"git push --follow-tags"), (B, r"git -C ../x push origin main"),
    (B, r"git push origin main -o ci.skip"), (P, r"git -C C:\repo push -u origin claude/feat-x"),
    (B, r"git push origin feat:feat"), (P, r"Remove-Item .\a, .\b -Recurse"),
    (B, r"rm -rf ./dist ./build"), (P, r"rm -r -fo .\node_modules"), (B, r"rm -rf ~/x/y"),
    (B, r"rm -r C:/Users/alice/scratch"), (P, r"ri $HOME\scratch -r"),
    (P, r"git push origin HEAD:main"), (B, r"git push origin HEAD:master"),
    (P, r"git push --no-force-with-lease origin main"), (B, r"git push origin main && rm -f build/x.o"),
    (P, r"git push origin main; Remove-Item .\out -Recurse -Force"), (B, r"git push origin feature+x"),
]
for guard in sys.argv[1:]:
    print("==", guard[-60:])
    for tool, cmd in CASES:
        got = run(guard, tool, cmd)
        if got != "allow":
            print(f"  FALSE {got}: {tool} {cmd!r}")
            false_count += 1
    print("  done")
sys.exit(false_count)
