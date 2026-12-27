"""Regenerate the profile assets and the network block in README.md.

    python tools/build_readme.py

Rebuilds assets/results.svg and replaces everything between the network markers
with a fresh Mermaid block. Refresh tools/descriptions.json first when repo
descriptions change:  gh repo list Marc-Dvci --limit 200 --visibility public --json name,description
"""
import re, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_carousel, build_network

ROOT = HERE.parent
readme = ROOT / "README.md"
(ROOT / "assets").mkdir(exist_ok=True)
(ROOT / "assets" / "results.svg").write_text(build_carousel.svg(), encoding="utf-8")

LIMIT = 50_000                     # Mermaid's maxTextSize, which GitHub leaves at its default
diagram = build_network.mermaid()
used = len(build_network.diagram_code(diagram))
assert used <= LIMIT, f"the diagram code is {used:,} characters; Mermaid's limit is {LIMIT:,}"
block = "```mermaid\n" + diagram + "```"
text = readme.read_text(encoding="utf-8")
new, n = re.subn(r"<!-- network:start -->.*?<!-- network:end -->",
                 lambda _: f"<!-- network:start -->\n{block}\n<!-- network:end -->", text, flags=re.S)
assert n == 1, "network markers not found"
readme.write_text(new, encoding="utf-8")
print(f"README.md updated: {len(build_network.PROJECTS)} projects, {used:,} of {LIMIT:,} characters of diagram code")
