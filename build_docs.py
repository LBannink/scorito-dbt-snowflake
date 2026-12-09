"""Build site/dbt-docs.html from dbt's docs template with Windows paths normalized.

On Windows dbt records file paths with backslashes (models\\gold\\dim_player.sql), and the docs site
builds its Project tree by splitting on '/', so every model lands outside the models folder.
This does what `dbt docs generate --static` does (inline manifest + catalog into target/index.html),
with forward slashes. Run after `dbt docs generate`.
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent
TARGET = ROOT / "dbt" / "target"
OUT = ROOT / "site" / "dbt-docs.html"
PATH_KEYS = {"path", "original_file_path", "patch_path"}


def normalize(obj):
    if isinstance(obj, dict):
        return {k: (v.replace("\\", "/") if k in PATH_KEYS and isinstance(v, str) else normalize(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [normalize(v) for v in obj]
    return obj


def main():
    template = (TARGET / "index.html").read_text(encoding="utf-8")
    manifest = normalize(json.loads((TARGET / "manifest.json").read_text(encoding="utf-8")))
    catalog = json.loads((TARGET / "catalog.json").read_text(encoding="utf-8"))
    for placeholder in ('"MANIFEST.JSON INLINE DATA"', '"CATALOG.JSON INLINE DATA"'):
        assert template.count(placeholder) == 1, f"placeholder not found once: {placeholder}"
    html = (template
            .replace('"MANIFEST.JSON INLINE DATA"', json.dumps(manifest))
            .replace('"CATALOG.JSON INLINE DATA"', json.dumps(catalog)))
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
