#!/usr/bin/env python3
"""hypotree workspace tool. Uses only the Python standard library (3.8+).

  hypotree.py init     <dir> --title "Problem" [--goal "Success in one line"] [--size S|M|L]
  hypotree.py add      <dir> --id P01 --slug short-name --title "..." [--kind task] [--parent G] [--branch true]
                       [--triage now] [--covers A1,A2]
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

KINDS = {"goal", "task", "question", "hypothesis", "design", "build", "measure", "decision", "milestone"}
STATUSES = {"todo", "ready", "doing", "done", "blocked", "pruned", "skipped"}
TRIAGE = {"now", "later", "skip"}
ACC_STATUSES = {"open", "pass", "fail", "waived"}
CLOSED = {"pruned", "skipped"}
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
    write_new(os.path.join(ws, "HUMAN.md"), fill("HUMAN.md", TITLE=a.title, DATE=today))
    if not os.path.exists(tree_path(ws)):
        tree = {"schema": "hypotree/1", "title": a.title, "goal": goal, "updated": now(),
                "size": a.size,
                "phase": 0,
                "acceptance": [],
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
              fill(brief, ID=a.id, TITLE=a.title, KIND=a.kind, FOLDER=folder, COVERS=a.covers or "TBD"))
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
    if a.triage:
        node["triage"] = a.triage
    if a.covers:
        node["covers"] = [c.strip() for c in a.covers.split(",") if c.strip()]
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
                if c.get("parent") == i and c.get("branch") != r["verdict"] and c.get("status") not in CLOSED:
                    W.append(f"{c['id']}: branch {c.get('branch')!r} not taken (verdict {r['verdict']!r}) "
                             f"but status is {c.get('status')!r}; prune it or explain in note")
        if n.get("owner") not in (None, "user", "agent", "subagent"):
            E.append(f"{i}: owner must be user|agent|subagent")
        if ws and n.get("problem"):
            if not os.path.isfile(os.path.join(ws, n["problem"], "BRIEF.md")):
                W.append(f"{i}: {n['problem']}/BRIEF.md missing")
        for ev in r.get("evidence", []) if ws else []:
            if not re.match(r"^[a-z]+://", ev) and not os.path.exists(os.path.join(ws, ev)):
                W.append(f"{i}: evidence not found: {ev}")
    if tree.get("size") not in (None, "S", "M", "L"):
        E.append("size must be S, M, or L")
    if tree.get("size") is None:
        W.append("no size yet (Phase 0: propose S/M/L)")
    ph = tree.get("phase")
    if ph is not None and (not isinstance(ph, int) or not 0 <= ph <= 6):
        E.append("phase must be an integer 0-6 (0 frame, 1 decompose, 2 triage, 3 plan, 4 execute, 5 verify, 6 close)")
    # triage / skipped / covers
    acc = tree.get("acceptance", [])
    acc_ids = set()
    for i, n in by.items():
        t = n.get("triage")
        if t is not None and t not in TRIAGE:
            E.append(f"{i}: triage '{t}' not in {sorted(TRIAGE)}")
        if (t == "skip" or n.get("status") == "skipped") and not n.get("note"):
            W.append(f"{i}: skipped without a note (write the reason and the risk accepted)")
    # acceptance checklist
    for k, c in enumerate(acc):
        cid = c.get("id") or f"#{k + 1}"
        if cid in acc_ids:
            E.append(f"acceptance {cid}: duplicate id")
        acc_ids.add(cid)
        if not str(c.get("criterion", "")).strip():
            E.append(f"acceptance {cid}: missing criterion")
        if not str(c.get("verify", "")).strip():
            E.append(f"acceptance {cid}: missing verify (how it will be checked, what evidence)")
        st = c.get("status", "open")
        if st not in ACC_STATUSES:
            E.append(f"acceptance {cid}: status '{st}' not in {sorted(ACC_STATUSES)}")
        if st == "pass" and not c.get("evidence"):
            E.append(f"acceptance {cid}: pass without evidence")
        if st == "waived" and not c.get("note"):
            E.append(f"acceptance {cid}: waived without note (user approval belongs in LOG.md)")
        for ev in c.get("evidence", []) if ws else []:
            if not re.match(r"^[a-z]+://", ev) and not os.path.exists(os.path.join(ws, ev)):
                W.append(f"acceptance {cid}: evidence not found: {ev}")
    if not acc:
        W.append("no acceptance checklist yet (Phase 0: write it before solving)")
    covered = set()
    for i, n in by.items():
        for c in n.get("covers", []):
            if c not in acc_ids:
                E.append(f"{i}: covers unknown acceptance item '{c}'")
            elif n.get("status") not in CLOSED and n.get("triage") != "skip":
                covered.add(c)
    for cid in sorted(acc_ids - covered):
        W.append(f"acceptance {cid}: not covered by any live node")
    root = by.get(roots[0]) if len(roots) == 1 else None
    if root and root.get("status") == "done":
        bad = [c.get("id") for c in acc if c.get("status", "open") in ("open", "fail")]
        if bad:
            E.append(f"root is done but acceptance items are open/fail: {', '.join(map(str, bad))}")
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
        if n.get("status") not in ("todo", "ready") or n.get("triage") == "skip":
            continue
        if any(by.get(d, {}).get("status") != "done" for d in n.get("depends_on", [])):
            continue
        p = by.get(n.get("parent"))
        if p:
            if p.get("status") in CLOSED:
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
    rank = {"now": 0, None: 1, "later": 2}
    return sorted(out, key=lambda n: rank.get(n.get("triage"), 1))


def cmd_ready(a):
    tree = load(a.dir)
    r = ready_nodes(tree)
    if not r:
        print("nothing startable: check blocked nodes or pending verdicts (hypotree.py status)")
    for n in r:
        brief = f"  brief: {n['problem']}/BRIEF.md" if n.get("problem") else ""
        print(f"{n['id']:6} {n['kind']:10} triage={n.get('triage', '-'):6} owner={n.get('owner', '-'):8} {n['title']}{brief}")


def cmd_status(a):
    tree = load(a.dir)
    from collections import Counter
    c = Counter(n["status"] for n in tree["nodes"])
    live = [n for n in tree["nodes"] if n["status"] not in CLOSED and n.get("triage") != "skip" and n["kind"] != "goal"]
    done = sum(1 for n in live if n["status"] == "done")
    print(f"{tree.get('title')} [size {tree.get('size', '?')}, phase {tree.get('phase', '?')}] - {done}/{len(live)} live nodes done  " + "  ".join(f"{k}={v}" for k, v in sorted(c.items())))
    for n in tree["nodes"]:
        if n["status"] in ("doing", "blocked"):
            print(f"  {n['status']:8} {n['id']:6} {n['title']}  {n.get('note', '')}")
    acc = tree.get("acceptance", [])
    ac = Counter(c.get("status", "open") for c in acc)
    print(f"acceptance: {len(acc)} items  " + "  ".join(f"{k}={v}" for k, v in sorted(ac.items())))
    for c in acc:
        if c.get("status", "open") in ("open", "fail"):
            print(f"  {c.get('status', 'open'):6} {c.get('id')}: {c.get('criterion')}")
    hp = os.path.join(a.dir, "HUMAN.md")
    if os.path.exists(hp):
        with open(hp, encoding="utf-8") as f:
            opened = [l.strip()[6:] for l in f if re.match(r"^\s*- \[ \] Q\d+", l)]
        print(f"open prompts for the human: {len(opened)}")
        for q in opened:
            print(f"  {q[:110]}")
    print("startable:", ", ".join(n["id"] for n in ready_nodes(tree)) or "-")


def cmd_render(a):
    ws = a.dir
    tree = load(ws)
    E, W = check(tree, ws)
    ready = [n["id"] for n in ready_nodes(tree)]
    with open(os.path.join(SKILL, "assets", "tree_template.html"), encoding="utf-8") as f:
        tpl = f.read()
    docs = {}
    for key, name in (("problem", "PROBLEM.md"), ("human", "HUMAN.md"), ("log", "LOG.md")):
        fp = os.path.join(ws, name)
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as f:
                docs[key] = f.read()
    data = json.dumps({"tree": tree, "ready": ready, "errors": E, "warnings": W, "docs": docs}, ensure_ascii=False)
    data = data.replace("</", "<\\/")
    out = tpl.replace("/*__DATA__*/null", data).replace("__TITLE__", html.escape(tree.get("title", "hypotree")))
    path = os.path.join(ws, a.out)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    cpath = os.path.join(ws, "CHECKLIST.md")
    with open(cpath, "w", encoding="utf-8") as f:
        f.write(checklist_md(tree))
    if not getattr(a, "quiet", False):
        print(f"  render {path}  ({len(tree['nodes'])} nodes, {len(E)} errors, {len(W)} warnings)")
        print(f"  render {cpath}")


def checklist_md(tree):
    acc = tree.get("acceptance", [])
    by_cov = {}
    for n in tree["nodes"]:
        for c in n.get("covers", []):
            by_cov.setdefault(c, []).append(n["id"])
    mark = {"pass": "[x]", "waived": "[~]", "fail": "[!]", "open": "[ ]"}
    lines = [f"# Acceptance checklist: {tree.get('title', '')}", "",
             "_Generated from tree.json by `hypotree.py render`. Do not edit by hand._", "",
             "Legend: [x] pass, [ ] open, [!] fail, [~] waived (user-approved, see LOG.md)", ""]
    if not acc:
        lines.append("_No checklist yet. Write it in Phase 0, before solving anything._")
    for c in acc:
        st = c.get("status", "open")
        lines.append(f"- {mark.get(st, '[ ]')} **{c.get('id')}**: {c.get('criterion', '')}")
        lines.append(f"  - Verify: {c.get('verify', '')}")
        if c.get("verifier"):
            lines.append(f"  - Verifier: {c['verifier']}")
        lines.append(f"  - Covered by: {', '.join(by_cov.get(c.get('id'), [])) or 'NOT COVERED'}")
        if c.get("evidence"):
            lines.append("  - Evidence: " + ", ".join(c["evidence"]))
        if c.get("note"):
            lines.append(f"  - Note: {c['note']}")
    done = sum(1 for c in acc if c.get("status") in ("pass", "waived"))
    lines += ["", f"**{done} / {len(acc)} passed or waived.**", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(prog="hypotree.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--title", required=True); p.add_argument("--goal")
    p.add_argument("--size", choices=["S", "M", "L"], default="M", help="problem size (default M; confirm with the user in Phase 0)")
    p.set_defaults(f=cmd_init)
    p = sp.add_parser("add"); p.add_argument("dir"); p.add_argument("--id", required=True)
    p.add_argument("--slug", required=True); p.add_argument("--title", required=True)
    p.add_argument("--kind", default="task", choices=sorted(KINDS - {"goal"}))
    p.add_argument("--triage", choices=sorted(TRIAGE)); p.add_argument("--covers", help="comma-separated acceptance ids")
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
