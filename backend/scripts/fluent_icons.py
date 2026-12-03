"""Make video/src/emoji.json from @iconify-json/fluent-emoji-flat (MIT).

    npm pack @iconify-json/fluent-emoji-flat@1.2.6 && tar xzf iconify-json-*.tgz
    python scripts/fluent_icons.py package/icons.json
"""
import json
import re
import sys
from pathlib import Path

from faceless_studio.emoji_icons import ICON_OF

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
icons, alias = data["icons"], data.get("aliases", {})
out, missing = {}, []
for name, icon in sorted(ICON_OF.items()):
    src = icons.get(icon) or icons.get(alias.get(icon, {}).get("parent", ""))
    if not src:
        missing.append(icon)
        continue
    body = src["body"]
    for i in set(re.findall(r'id="([^"]+)"', body)):  # ids unique across drawings
        body = body.replace(f'id="{i}"', f'id="fe-{name}-{i}"').replace(
            f"url(#{i})", f"url(#fe-{name}-{i})").replace(f'href="#{i}"', f'href="#fe-{name}-{i}"')
    assert "<script" not in body and "http" not in body.replace("http://www.w3.org", "")
    out[name] = body
print(len(out), "icons; missing:", missing)
dest = Path(__file__).resolve().parents[2] / "video" / "src" / "emoji.json"
dest.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
print(dest, dest.stat().st_size)
