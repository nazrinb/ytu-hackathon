"""Extract the app's script from index.html and check it parses with Node.

    python tests/check_syntax.py
"""
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
html = (ROOT / "index.html").read_text(encoding="utf-8")
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
if not scripts:
    sys.exit("No inline <script> found in index.html")

with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(scripts[-1])
    path = f.name

result = subprocess.run(["node", "--check", path], capture_output=True, text=True)
if result.returncode:
    print(result.stderr)
    sys.exit(1)
print("OK - script parses")
