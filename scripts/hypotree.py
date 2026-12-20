#!/usr/bin/env python3
"""hypotree workspace tool. Uses only the Python standard library (3.8+).

  hypotree.py init     <dir> --title "Problem" [--goal "Success in one line"]
  hypotree.py add      <dir> --id P01 --slug short-name --title "..." [--kind hypothesis] [--parent G] [--branch true]
  hypotree.py validate <dir>
  hypotree.py ready    <dir>
  hypotree.py render   <dir> [--out TREE.html]
  hypotree.py status   <dir>
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TEMPLATES = os.path.join(SKILL, "templates")

KINDS = {"goal", "question", "hypothesis", "design", "build", "measure", "decision", "milestone"}
STATUSES = {"todo", "ready", "doing", "done", "blocked", "pruned"}
HYP_BRANCHES = {"true", "false", "inconclusive"}
BRANCHING = {"hypothesis", "decision"}


# ---------------------------------------------------------------- io helpers
def now():
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def tree_path(ws):
    return os.path.join(ws, "tree.json")


def load(ws):
    p = tree_path(ws)
    if not os.path.exists(p):
        sys.exit(f"no tree.json in {ws} (run: hypotree.py init {ws} --title ...)")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(ws, tree):
    tree["updated"] = now()
    with open(tree_path(ws), "w", encoding="utf-8") as f:
        json.dump(tree, f, ensure_ascii=False, indent=2)
        f.write("\n")


def fill(template_name, **kw):
    with open(os.path.join(TEMPLATES, template_name), encoding="utf-8") as f:
        text = f.read()
    for k, v in kw.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def write_new(path, text):
    if os.path.exists(path):
        print(f"  keep   {path} (exists)")
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  create {path}")


# ---------------------------------------------------------------- commands
def cmd_init(a):
    ws = a.dir
    os.makedirs(os.path.join(ws, "problems"), exist_ok=True)
    today = dt.date.today().isoformat()
    goal = a.goal or "TBD: agree on success criteria in Phase 0"
    write_new(os.path.join(ws, "PROBLEM.md"), fill("PROBLEM.md", TITLE=a.title, GOAL=goal, DATE=today))
    write_new(os.path.join(ws, "LOG.md"), fill("LOG.md", TITLE=a.title, DATE=today))
    if not os.path.exists(tree_path(ws)):
        tree = {"schema": "hypotree/1", "title": a.title, "goal": goal, "updated": now(),
                "nodes": [{"id": "G", "title": goal[:60], "kind": "goal", "status": "doing"}]}
        save(ws, tree)
        print(f"  create {tree_path(ws)}")
    cmd_render(argparse.Namespace(dir=ws, out="TREE.html", quiet=False))


def cmd_add(a):
    ws = a.dir
    tree = load(ws)
    ids = {n["id"] for n in tree["nodes"]}
    if not re.match(r"^[A-Za-z0-9_.-]+$", a.slug):
        sys.exit("slug: letters, digits, - _ . only")
    folder = f"problems/{a.id}-{a.slug}"
    brief = "BRIEF_hypothesis.md" if a.kind == "hypothesis" else "BRIEF.md"
    write_new(os.path.join(ws, folder, "BRIEF.md"),
              fill(brief, ID=a.id, TITLE=a.title, KIND=a.kind, FOLDER=folder))
    write_new(os.path.join(ws, folder, "NOTES.md"), f"# {a.id} notes\n")
    os.makedirs(os.path.join(ws, folder, "results"), exist_ok=True)
    keep = os.path.join(ws, folder, "results", ".gitkeep")
    if not os.path.exists(keep):
        open(keep, "w").close()
    if a.id in ids:
        print(f"  node {a.id} already in tree.json, not changed")
        return
    node = {"id": a.id, "title": a.title, "kind": a.kind, "status": "todo", "problem": folder}
    if a.parent:
        node["parent"] = a.parent
    else:
        node["parent"] = next((n["id"] for n in tree["nodes"] if "parent" not in n), "G")
    if a.branch:
        node["branch"] = a.branch
    if a.owner:
        node["owner"] = a.owner
    if a.kind == "hypothesis":
        node.update(claim="", test="", pass_="", fail="")
        node["pass"] = node.pop("pass_")
    tree["nodes"].append(node)
    save(ws, tree)
    print(f"  node {a.id} added under {node['parent']}")


def check(tree, ws=None):
    """Return (errors, warnings)."""
    E, W = [], []
    nodes = tree.get("nodes", [])
    by = {}
    for n in nodes:
        i = n.get("id")
        if not i:
            E.append("node without id")
            continue
        if i in by:
            E.append(f"{i}: duplicate id")
        by[i] = n
    roots = [n["id"] for n in nodes if "parent" not in n]
    if len(roots) != 1:
        E.append(f"exactly one root (node without parent) expected, found {roots}")
    for i, n in by.items():
        k, s = n.get("kind"), n.get("status")
        if not n.get("title"):
            E.append(f"{i}: missing title")
        if k not in KINDS:
            E.append(f"{i}: kind '{k}' not in {sorted(KINDS)}")
        if s not in STATUSES:
            E.append(f"{i}: status '{s}' not in {sorted(STATUSES)}")
        p = n.get("parent")
        if p is not None and p not in by:
            E.append(f"{i}: parent '{p}' does not exist")
        for d in n.get("depends_on", []):
            if d not in by:
                E.append(f"{i}: depends_on '{d}' does not exist")
        pk = by.get(p, {}).get("kind") if p else None
        b = n.get("branch")
        if pk == "hypothesis":
            if b not in HYP_BRANCHES:
                E.append(f"{i}: child of hypothesis {p} needs branch true|false|inconclusive (got {b!r})")
        elif pk == "decision":
            opts = by[p].get("options")
            if not b:
                E.append(f"{i}: child of decision {p} needs a branch (option name)")
            elif opts and b not in opts:
                E.append(f"{i}: branch {b!r} not in {p}.options {opts}")
        elif b is not None:
            W.append(f"{i}: has branch {b!r} but parent {p} is not a hypothesis/decision")
        if k == "hypothesis":
            miss = [f for f in ("claim", "test", "pass", "fail") if not str(n.get(f, "")).strip()]
            if miss:
                (E if s in ("doing", "done") else W).append(f"{i}: hypothesis missing {', '.join(miss)}")
        r = n.get("result") or {}
        if s == "done":
            if k in BRANCHING and not r.get("verdict"):
                E.append(f"{i}: done {k} needs result.verdict")
            if k == "hypothesis" and r.get("verdict") and r["verdict"] not in HYP_BRANCHES:
                E.append(f"{i}: verdict must be true|false|inconclusive")
            if k != "goal" and not r.get("summary"):
                W.append(f"{i}: done but no result.summary")
        if k in BRANCHING and r.get("verdict"):
            for c in nodes:
                if c.get("parent") == i and c.get("branch") != r["verdict"] and c.get("status") != "pruned":
                    W.append(f"{c['id']}: branch {c.get('branch')!r} not taken (verdict {r['verdict']!r}) "
                             f"but status is {c.get('status')!r}; prune it or explain in note")
        if ws and n.get("problem"):
            if not os.path.isfile(os.path.join(ws, n["problem"], "BRIEF.md")):
                W.append(f"{i}: {n['problem']}/BRIEF.md missing")
        for ev in r.get("evidence", []) if ws else []:
            if not re.match(r"^[a-z]+://", ev) and not os.path.exists(os.path.join(ws, ev)):
                W.append(f"{i}: evidence not found: {ev}")
    # cycles over parent + depends_on
    graph = {i: ([n["parent"]] if n.get("parent") in by else []) + [d for d in n.get("depends_on", []) if d in by]
             for i, n in by.items()}
    state = {}

    def visit(u, stack):
        state[u] = 1
        for v in graph[u]:
            if state.get(v) == 1:
                E.append("cycle: " + " -> ".join(stack + [u, v]))
            elif not state.get(v):
                visit(v, stack + [u])
        state[u] = 2

    for i in by:
        if not state.get(i):
            visit(i, [])
    return E, W


def cmd_validate(a):
    tree = load(a.dir)
    E, W = check(tree, a.dir)
    for e in E:
        print("ERROR  ", e)
    for w in W:
        print("warn   ", w)
    print(f"{len(tree['nodes'])} nodes, {len(E)} errors, {len(W)} warnings")
    sys.exit(1 if E else 0)


def ready_nodes(tree):
    by = {n["id"]: n for n in tree["nodes"]}
    out = []
    for n in tree["nodes"]:
        if n.get("status") not in ("todo", "ready"):
            continue
        if any(by.get(d, {}).get("status") != "done" for d in n.get("depends_on", [])):
            continue
        p = by.get(n.get("parent"))
        if p:
            if p.get("status") == "pruned":
                continue
            if p.get("kind") in BRANCHING:
                v = (p.get("result") or {}).get("verdict")
                if p.get("status") != "done" or v != n.get("branch"):
                    continue
            elif p.get("kind") in ("goal", "milestone"):
                pass
            elif p.get("status") != "done":
                continue
        out.append(n)
    return out


def cmd_ready(a):
    tree = load(a.dir)
    r = ready_nodes(tree)
    if not r:
        print("nothing startable: check blocked nodes or pending verdicts (hypotree.py status)")
    for n in r:
        brief = f"  brief: {n['problem']}/BRIEF.md" if n.get("problem") else ""
        print(f"{n['id']:6} {n['kind']:10} owner={n.get('owner', '-'):8} {n['title']}{brief}")


def cmd_status(a):
    tree = load(a.dir)
    from collections import Counter
    c = Counter(n["status"] for n in tree["nodes"])
    live = [n for n in tree["nodes"] if n["status"] != "pruned" and n["kind"] != "goal"]
    done = sum(1 for n in live if n["status"] == "done")
    print(f"{tree.get('title')} - {done}/{len(live)} live nodes done  " + "  ".join(f"{k}={v}" for k, v in sorted(c.items())))
    for n in tree["nodes"]:
        if n["status"] in ("doing", "blocked"):
            print(f"  {n['status']:8} {n['id']:6} {n['title']}  {n.get('note', '')}")
    print("startable:", ", ".join(n["id"] for n in ready_nodes(tree)) or "-")


def cmd_render(a):
    ws = a.dir
    tree = load(ws)
    E, W = check(tree, ws)
    ready = [n["id"] for n in ready_nodes(tree)]
    with open(os.path.join(SKILL, "assets", "tree_template.html"), encoding="utf-8") as f:
        tpl = f.read()
    data = json.dumps({"tree": tree, "ready": ready, "errors": E, "warnings": W}, ensure_ascii=False)
    data = data.replace("</", "<\\/")
    out = tpl.replace("/*__DATA__*/null", data).replace("__TITLE__", html.escape(tree.get("title", "hypotree")))
    path = os.path.join(ws, a.out)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    if not getattr(a, "quiet", False):
        print(f"  render {path}  ({len(tree['nodes'])} nodes, {len(E)} errors, {len(W)} warnings)")


def main():
    ap = argparse.ArgumentParser(prog="hypotree.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--title", required=True); p.add_argument("--goal")
    p.set_defaults(f=cmd_init)
    p = sp.add_parser("add"); p.add_argument("dir"); p.add_argument("--id", required=True)
    p.add_argument("--slug", required=True); p.add_argument("--title", required=True)
    p.add_argument("--kind", default="question", choices=sorted(KINDS - {"goal"}))
    p.add_argument("--parent"); p.add_argument("--branch"); p.add_argument("--owner", choices=["user", "agent", "subagent"])
    p.set_defaults(f=cmd_add)
    for name, f in (("validate", cmd_validate), ("ready", cmd_ready), ("status", cmd_status)):
        p = sp.add_parser(name); p.add_argument("dir"); p.set_defaults(f=f)
    p = sp.add_parser("render"); p.add_argument("dir"); p.add_argument("--out", default="TREE.html")
    p.set_defaults(f=cmd_render)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
