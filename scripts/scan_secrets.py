"""Scan distributable source for obvious credentials and accidental private files."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".venv", "dist", "build", "__pycache__", ".pytest_cache", ".ruff_cache"}
PATTERNS = [
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    r"gh[pousr]_[A-Za-z0-9]{30,}",
    r"AKIA[A-Z0-9]{16}",
    r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}",
    r"192\.168\.\d{1,3}\.\d{1,3}",
]
errors = []
for path in ROOT.rglob("*"):
    if not path.is_file() or any(part in SKIP or part.startswith(".venv") for part in path.relative_to(ROOT).parts):
        continue
    relative = path.relative_to(ROOT)
    if path.name.startswith(".env") or path.name.startswith("credentials") or path.suffix in (".pem", ".key", ".log"):
        errors.append(str(relative))
    content = path.read_bytes().decode("utf-8", errors="replace")
    if any(re.search(pattern, content) for pattern in PATTERNS):
        errors.append(str(relative))
if errors:
    raise SystemExit("Potential secrets/private artifacts (values suppressed): " + ", ".join(sorted(set(errors))))
print("Source secret/private-artifact scan passed (heuristic; not proof of absence).")
