"""Build site/data/lineage.json from dbt's manifest, so the lineage on the site is generated, not drawn.
Run after `dbt docs generate` (or any dbt command that writes target/manifest.json)."""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
MANIFEST = ROOT / "dbt" / "target" / "manifest.json"
OUT = ROOT / "site" / "data" / "lineage.json"


def system(name: str) -> str:
    if name.startswith("bronze_fbref"):
        return "FBref"
    if name.startswith("bronze_scorito"):
        return "Scorito API"
    if name.startswith("bronze_match_results"):
        return "football-data.org"
    return ""


def main():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    nodes, edges = {}, []

    def add(uid, name, kind, layer, schema, description, sys=""):
        nodes[uid] = {"id": uid, "name": name, "kind": kind, "layer": layer, "schema": schema,
                      "description": (description or "").strip(), "system": sys, "tests": 0, "columns": 0}

    for uid, s in m["sources"].items():
        add(uid, s["name"], "source", "bronze", s["schema"].upper(), s["description"], system(s["name"]))
        nodes[uid]["columns"] = len(s.get("columns", {}))

    for uid, n in m["nodes"].items():
        if n["package_name"] != "football_analytics":
            continue
        if n["resource_type"] == "seed":
            add(uid, n["name"], "seed", "bronze", n["schema"].upper(), n["description"], "seed")
        elif n["resource_type"] == "model":
            layer = "gold" if "/gold/" in n["original_file_path"].replace("\\", "/") else "silver"
            add(uid, n["name"], "model", layer, n["schema"].upper(), n["description"])
            nodes[uid]["materialized"] = n["config"]["materialized"]
        else:
            continue
        nodes[uid]["columns"] = len(n.get("columns", {}))

    for uid, e in m["exposures"].items():
        add(uid, e.get("label") or e["name"], "exposure", "use", "", e["description"])
        nodes[uid]["url"] = e.get("url")

    # edges from models, seeds and exposures to what they read
    for uid, n in list(m["nodes"].items()) + list(m["exposures"].items()):
        if uid not in nodes:
            continue
        for parent in n.get("depends_on", {}).get("nodes", []):
            if parent in nodes:
                edges.append([parent, uid])

    # data tests per node: generic tests attach to one node, singular tests may read several
    tests = defaultdict(int)
    for uid, n in m["nodes"].items():
        if n["resource_type"] != "test":
            continue
        attached = n.get("attached_node")
        for parent in ([attached] if attached else n.get("depends_on", {}).get("nodes", [])):
            if parent in nodes:
                tests[parent] += 1
    for uid, count in tests.items():
        nodes[uid]["tests"] = count

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"nodes": list(nodes.values()), "edges": edges}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(nodes)} nodes, {len(edges)} edges, {sum(tests.values())} test links -> {OUT}")


if __name__ == "__main__":
    main()
