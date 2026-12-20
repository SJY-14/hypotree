#!/usr/bin/env python3
"""hypotree workspace tool. Uses only the Python standard library (3.9+).

Create and inspect
  hypotree.py init     <dir> --title "Problem" [--goal "..."] [--size S|M|L]
  hypotree.py add      <dir> --id P01 --slug short-name --title "..." [--kind task] [--parent G]
                       [--branch true] [--triage now] [--covers A1,A2] [--owner agent] [--options a,b] [--no-folder]
  hypotree.py validate <dir>
  hypotree.py ready    <dir>
  hypotree.py status   <dir>
  hypotree.py render   <dir> [--out TREE.html]

Update (each one saves tree.json, validates, and re-renders)
  hypotree.py set      <dir> <NODE> key=value ...   e.g. status=done verdict=false summary="..." evidence=a.csv,b.png
  hypotree.py accept   <dir> <A#>   key=value ...   e.g. criterion="..." verify="..." status=pass evidence=...
  hypotree.py meta     <dir> key=value ...          e.g. phase=4 size=S goal="..."

Delegate (one writer: only the coordinator edits tree.json; workers write results/REPORT.md)
  hypotree.py detect   <dir>                        which orchestrators / agent CLIs are available
  hypotree.py handoff  <dir> <NODE> [--backend auto|orca|herdr|native|none]
                                                    write problems/<node>/HANDOFF.md + print the launch recipe
  hypotree.py collect  <dir> <NODE> [--apply]       read the worker's REPORT.md; --apply records it after you checked it

Setting a verdict on a hypothesis or decision prunes the children on the other branches automatically.
List values are comma-separated. Use key+=value to append to a list.
"""
import argparse
import shutil
import subprocess
import datetime as dt
import html
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TEMPLATES = os.path.join(SKILL, "templates")
SCHEMA = "hypotree/1"

KINDS = {"goal", "task", "question", "hypothesis", "design", "build", "measure", "decision", "milestone"}
STATUSES = {"todo", "ready", "doing", "done", "blocked", "pruned", "skipped", "stopped"}
OPEN = {"todo", "ready", "doing", "blocked"}
TRIAGE = {"now", "later", "skip"}
OWNERS = {"user", "agent", "subagent"}
ACC_STATUSES = {"open", "pass", "fail", "waived"}
CLOSED = {"pruned", "skipped"}
HYP_BRANCHES = {"true", "false", "inconclusive"}
BRANCHING = {"hypothesis", "decision"}
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,31}$")
SLUG_RE = re.compile(r"^[^\W_][\w.-]{0,63}$", re.UNICODE)
KIND_TAG = {"task": "task", "design": "design", "build": "build", "measure": "measure", "question": "q",
            "hypothesis": "hyp", "decision": "decide", "milestone": "ms"}
STOP = {"a", "an", "the", "of", "to", "for", "and", "or", "in", "on", "at", "is", "are", "be", "with", "by",
        "from", "into", "that", "this", "it", "its", "if", "whether"}
LIST_FIELDS = {"depends_on", "covers", "options", "evidence"}
NODE_KEYS = {"title", "kind", "status", "parent", "branch", "owner", "triage", "note", "problem", "worker",
             "claim", "test", "pass", "fail", "summary", "verdict"} | LIST_FIELDS
ACC_KEYS = {"criterion", "verify", "verifier", "status", "note", "evidence"}
META_KEYS = {"title", "goal", "size", "phase", "orchestrator", "max_workers"}
# origin tags / words that mark something as not yet verified (backticked mentions are ignored)
STR_FIELDS = ("kind", "status", "parent", "branch", "problem", "owner", "triage", "worker", "note", "title",
              "claim", "test", "pass", "fail")
GENERATED = {"CHECKLIST.md", "INDEX.md", "HANDOFF.md"}
UNVERIFIED_RE = re.compile(r"(?<!`)(\[model knowledge[^\]]*\]|\[estimate[^\]]*\]|\[user-reported[^\]]*\]|\bunconfirmed\b)(?!`)")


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
        try:
            tree = json.load(f)
        except json.JSONDecodeError as e:
            sys.exit(f"tree.json is not valid JSON: {e}")
    if not isinstance(tree, dict) or not isinstance(tree.get("nodes"), list):
        sys.exit("tree.json must be an object with a 'nodes' list")
    return tree


def save(ws, tree):
    tree["updated"] = now()
    tmp = tree_path(ws) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(tree, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, tree_path(ws))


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


def slugify(title, kind):
    """Readable folder slug: <kind-tag>-<up to 5 meaningful words>, e.g. hyp-crack-starts-layer-line."""
    words = [w for w in re.findall(r"[^\W_]+", str(title).lower(), re.UNICODE) if w not in STOP]
    tag = KIND_TAG.get(kind, "task")
    if words and words[0] in (tag, kind):          # "measure" + "Measure runtime" -> measure-runtime, not measure-measure
        words = words[1:]
    slug = "-".join([KIND_TAG.get(kind, "task")] + words[:5])
    return slug[:60].rstrip("-")


def split_list(v):
    """Comma-separated list; write \\, for a comma inside an item (e.g. a URL)."""
    parts = re.split(r"(?<!\\),", str(v))
    return [x.replace("\\,", ",").strip() for x in parts if x.strip()]


def node_index(tree):
    return {n["id"]: n for n in tree["nodes"] if isinstance(n, dict) and isinstance(n.get("id"), str)}


def closed_set(tree):
    """Nodes that are pruned/skipped/triaged skip, or sit under such a node."""
    by = node_index(tree)
    memo = {}

    def closed(i, seen=()):
        if i in memo:
            return memo[i]
        n = by.get(i, {})
        r = n.get("status") in CLOSED or n.get("triage") == "skip"
        p = n.get("parent")
        if not r and p in by and p not in seen:
            r = closed(p, seen + (i,))
        memo[i] = r
        return r

    return {i for i in by if closed(i)}


def is_safe_ref(ev):
    """Evidence may be an http(s) URL or a path; never another scheme (javascript:, data:, ...).
    Tabs/newlines are removed first, as browsers do before parsing a URL scheme."""
    ev = re.sub(r"[\t\r\n]", "", str(ev)).strip()
    if re.match(r"^https?://", ev, re.I):
        return True
    return not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", ev) or re.match(r"^[A-Za-z]:[\\/]", ev)


# ---------------------------------------------------------------- validation
def check(tree, ws=None):
    """Return (errors, warnings)."""
    E, W = [], []
    if tree.get("schema") not in (None, SCHEMA):
        W.append(f"schema {tree.get('schema')!r} is not {SCHEMA!r}; this tool may misread it")
    nodes = tree.get("nodes", [])
    by = {}
    for k, n in enumerate(nodes):
        if not isinstance(n, dict):
            E.append(f"nodes[{k}] is not an object")
            continue
        i = n.get("id")
        if not isinstance(i, str) or not ID_RE.fullmatch(i):
            E.append(f"nodes[{k}]: id {i!r} must start with a letter and use only letters, digits, - _ . (max 32)")
            continue
        if i in by:
            E.append(f"{i}: duplicate id")
        bad = [f for f in STR_FIELDS if n.get(f) is not None and not isinstance(n[f], str)]
        if not isinstance(n.get("result", {}), (dict, type(None))):
            bad.append("result (must be an object)")
        for f in bad:
            E.append(f"{i}: {f} must be a string")
        by[i] = n
    if any("must be a string" in e for e in E):
        return E, W            # fix field types first; the checks below assume them
    roots = [i for i, n in by.items() if "parent" not in n]
    if len(roots) != 1:
        E.append(f"exactly one root (node without parent) expected, found {roots}")
    root = by.get(roots[0]) if len(roots) == 1 else None
    closed = closed_set(tree)

    for i, n in by.items():
        k, s = n.get("kind"), n.get("status")
        if not n.get("title"):
            E.append(f"{i}: missing title")
        if k not in KINDS:
            E.append(f"{i}: kind {k!r} not in {sorted(KINDS)}")
        if s not in STATUSES:
            E.append(f"{i}: status {s!r} not in {sorted(STATUSES)}")
        if s == "stopped" and n is not root:
            E.append(f"{i}: status 'stopped' is only for the root (use blocked, pruned or skipped)")
        for f in LIST_FIELDS:
            if f in n and not (isinstance(n[f], list) and all(isinstance(x, str) for x in n[f])):
                E.append(f"{i}: {f} must be a list of strings")
        r = n.get("result") or {}
        if not isinstance(r, dict):
            E.append(f"{i}: result must be an object")
            r = {}
        if "evidence" in r and not (isinstance(r["evidence"], list) and all(isinstance(x, str) for x in r["evidence"])):
            E.append(f"{i}: result.evidence must be a list of strings")
            r = dict(r, evidence=[])
        if "verdict" in r and not isinstance(r["verdict"], str):
            E.append(f"{i}: result.verdict must be a string (write \"false\", not false)")
            r = dict(r, verdict=None)
        p = n.get("parent")
        if p is not None and p not in by:
            E.append(f"{i}: parent {p!r} does not exist")
        deps = n.get("depends_on") if isinstance(n.get("depends_on"), list) else []
        for d in deps:
            if d not in by:
                E.append(f"{i}: depends_on {d!r} does not exist")
        pn = by.get(p, {}) if p else {}
        pk, b = pn.get("kind"), n.get("branch")
        if pk == "hypothesis":
            if b not in HYP_BRANCHES:
                E.append(f"{i}: child of hypothesis {p} needs branch true|false|inconclusive (got {b!r})")
        elif pk == "decision":
            opts = pn.get("options") if isinstance(pn.get("options"), list) else []
            if not b:
                E.append(f"{i}: child of decision {p} needs a branch (one of {p}.options)")
            elif not opts:
                E.append(f"{i}: decision {p} has no options; add them so branches can be checked")
            elif b not in opts:
                E.append(f"{i}: branch {b!r} not in {p}.options {opts}")
        elif b is not None:
            W.append(f"{i}: has branch {b!r} but parent {p} is not a hypothesis/decision")
        if k == "hypothesis":
            miss = [f for f in ("claim", "test", "pass", "fail") if not str(n.get(f, "")).strip()]
            if miss:
                (E if s in ("doing", "done") else W).append(f"{i}: hypothesis missing {', '.join(miss)}")
        if k == "decision" and not n.get("options"):
            (E if s in ("doing", "done") else W).append(f"{i}: decision has no options")
        v = r.get("verdict")
        if s == "done":
            if k in BRANCHING and not v:
                E.append(f"{i}: done {k} needs result.verdict")
            if k not in ("goal", "milestone") and not r.get("summary"):
                W.append(f"{i}: done but no result.summary")
        if v:
            if k == "hypothesis" and v not in HYP_BRANCHES:
                E.append(f"{i}: verdict must be true|false|inconclusive")
            if k == "decision" and isinstance(n.get("options"), list) and n["options"] and v not in n["options"]:
                E.append(f"{i}: verdict {v!r} is not one of options {n['options']}")
            if k in BRANCHING:
                kids = [c for c in by.values() if c.get("parent") == i]
                for c in kids:
                    if c.get("branch") != v and c.get("status") not in CLOSED:
                        W.append(f"{c['id']}: branch {c.get('branch')!r} not taken (verdict {v!r}) but status is "
                                 f"{c.get('status')!r}; prune it (hypotree.py set ... verdict= does this)")
                if s == "done" and not any(c.get("branch") == v for c in kids) and n is not root:
                    W.append(f"{i}: verdict {v!r} has no planned next step; add one or re-plan with the user")
        if i in closed and s in ("doing", "done") and s not in CLOSED and n.get("triage") != "skip":
            par = n.get("parent")
            if par in closed:
                W.append(f"{i}: is {s} but sits under a pruned/skipped branch")
        if n.get("owner") is not None and n.get("owner") not in OWNERS:
            E.append(f"{i}: owner must be one of {sorted(OWNERS)}")
        if ws and n.get("problem"):
            if not os.path.isfile(os.path.join(ws, n["problem"], "BRIEF.md")):
                W.append(f"{i}: {n['problem']}/BRIEF.md missing")
            if not os.path.basename(str(n["problem"]).rstrip("/")).startswith(i + "-"):
                W.append(f"{i}: folder {n['problem']!r} should be named '{i}-<kind>-<what>' so it can be found by id")
        for ev in r.get("evidence", []) or []:
            check_ref(f"{i}", ev, ws, E, W)
        t = n.get("triage")
        if t is not None and t not in TRIAGE:
            E.append(f"{i}: triage {t!r} not in {sorted(TRIAGE)}")
        if (t == "skip" or s == "skipped") and not n.get("note"):
            W.append(f"{i}: skipped without a note (write the reason and the risk accepted)")

    if tree.get("orchestrator") not in (None,) + BACKENDS:
        E.append(f"orchestrator must be one of {', '.join(BACKENDS)} (agent CLIs like claude are chosen per worker)")
    if tree.get("size") not in (None, "S", "M", "L"):
        E.append("size must be S, M, or L")
    if tree.get("size") is None:
        W.append("no size yet (Phase 0: propose S/M/L to the user, then: hypotree.py meta <dir> size=M)")
    mw = tree.get("max_workers")
    if mw is not None and (not isinstance(mw, int) or isinstance(mw, bool) or mw < 1):
        E.append("max_workers must be a positive integer")
    ph = tree.get("phase")
    if ph is not None and (not isinstance(ph, int) or isinstance(ph, bool) or not 0 <= ph <= 6):
        E.append("phase must be an integer 0-6 (0 frame, 1 decompose, 2 triage, 3 plan, 4 execute, 5 verify, 6 close)")

    # acceptance checklist
    acc = tree.get("acceptance", [])
    if not isinstance(acc, list):
        E.append("acceptance must be a list")
        acc = []
    acc_ids = set()
    for k, c in enumerate(acc):
        if not isinstance(c, dict):
            E.append(f"acceptance[{k}] is not an object")
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not ID_RE.fullmatch(cid):
            E.append(f"acceptance[{k}]: id {cid!r} invalid")
            continue
        if cid in acc_ids:
            E.append(f"acceptance {cid}: duplicate id")
        acc_ids.add(cid)
        if not str(c.get("criterion", "")).strip():
            E.append(f"acceptance {cid}: missing criterion")
        if not str(c.get("verify", "")).strip():
            E.append(f"acceptance {cid}: missing verify (how it will be checked, what evidence)")
        st = c.get("status", "open")
        if st not in ACC_STATUSES:
            E.append(f"acceptance {cid}: status {st!r} not in {sorted(ACC_STATUSES)}")
        evs = c.get("evidence", [])
        if not (isinstance(evs, list) and all(isinstance(x, str) for x in evs)):
            E.append(f"acceptance {cid}: evidence must be a list of strings")
            evs = []
        if st == "pass" and not evs:
            E.append(f"acceptance {cid}: pass without evidence")
        if st == "waived" and not c.get("note"):
            E.append(f"acceptance {cid}: waived without note (user approval belongs in LOG.md)")
        for ev in evs:
            check_ref(f"acceptance {cid}", ev, ws, E, W)
    if not acc:
        W.append("no acceptance checklist yet (Phase 0: write it before solving)")
    covered = set()
    for i, n in by.items():
        for c in n.get("covers", []) if isinstance(n.get("covers"), list) else []:
            if c not in acc_ids:
                E.append(f"{i}: covers unknown acceptance item {c!r}")
            elif i not in closed:
                covered.add(c)
    for cid in sorted(acc_ids - covered):
        st = next((c.get("status", "open") for c in acc if isinstance(c, dict) and c.get("id") == cid), "open")
        if st in ("open", "fail"):
            W.append(f"acceptance {cid}: not covered by any live node")

    # closing rules
    if root and root.get("status") == "done":
        if not acc:
            E.append("root is done but there is no acceptance checklist")
        bad = [c.get("id") for c in acc if isinstance(c, dict) and c.get("status", "open") in ("open", "fail")]
        if bad:
            E.append(f"root is done but acceptance items are open/fail: {', '.join(map(str, bad))}")
        if acc and not any(isinstance(c, dict) and c.get("status") == "pass" for c in acc):
            W.append("root is done but no acceptance item passed (all waived)")
        unfinished = [i for i, n in by.items() if n is not root and i not in closed and n.get("status") in OPEN]
        if unfinished:
            E.append(f"root is done but live nodes are unfinished: {', '.join(unfinished)} (finish, prune or skip them)")
    if root and root.get("status") == "stopped" and not root.get("note"):
        E.append("root is stopped: write the reason in its note (infeasible, abandoned, superseded ...)")

    # cycles over parent + depends_on
    graph = {}
    for i, n in by.items():
        deps = n.get("depends_on") if isinstance(n.get("depends_on"), list) else []
        graph[i] = ([n["parent"]] if n.get("parent") in by else []) + [d for d in deps if d in by]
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

    # unverified claims left in the workspace (reported from the verify phase on)
    if ws and isinstance(ph, int) and ph >= 5:
        for path, cnt in unverified_mentions(ws):
            W.append(f"{path}: {cnt} unverified/unconfirmed mention(s); resolve them or list them in the closing summary")
    return E, W


def check_ref(label, ev, ws, E, W):
    if not is_safe_ref(ev):
        E.append(f"{label}: evidence {ev!r} must be an http(s) URL or a file path")
    elif ws and not re.match(r"^https?://", ev, re.I) and not os.path.exists(os.path.join(ws, ev)):
        W.append(f"{label}: evidence not found: {ev}")


def unverified_mentions(ws):
    out = []
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.endswith(".md") and f not in GENERATED:
                p = os.path.join(root, f)
                with open(p, encoding="utf-8", errors="replace") as fh:
                    text = re.sub(r"```.*?```", "", fh.read(), flags=re.S)   # ignore fenced code / format examples
                cnt = len(UNVERIFIED_RE.findall(text))
                if cnt:
                    out.append((os.path.relpath(p, ws), cnt))
    return sorted(out)


def ready_nodes(tree):
    by = node_index(tree)
    closed = closed_set(tree)
    out = []
    for i, n in by.items():
        if n.get("status") not in ("todo", "ready") or i in closed:
            continue
        deps = n.get("depends_on") if isinstance(n.get("depends_on"), list) else []
        if any(by.get(d, {}).get("status") != "done" for d in deps):
            continue
        p = by.get(n.get("parent"))
        if p:
            if p.get("kind") in BRANCHING:
                v = (p.get("result") or {}).get("verdict")
                if p.get("status") != "done" or v != n.get("branch"):
                    continue
            elif p.get("kind") in ("goal", "milestone"):
                if p.get("status") not in ("doing", "done"):
                    continue
            elif p.get("status") != "done":
                continue
        out.append(n)
    rank = {"now": 0, None: 1, "later": 2}
    return sorted(out, key=lambda n: rank.get(n.get("triage"), 1))


def open_prompts(ws):
    hp = os.path.join(ws, "HUMAN.md")
    if not os.path.exists(hp):
        return []
    with open(hp, encoding="utf-8") as f:
        return [re.sub(r"^\s*- \[ \]\s*", "", l).strip() for l in f
                if re.match(r"^\s*- \[ \]\s*(\*\*)?Q\d+", l) and "_question_" not in l]


def needs_user(tree, ws):
    """Everything waiting on the human, in one place."""
    items = [("prompt", q) for q in open_prompts(ws)]
    ready = {n["id"] for n in ready_nodes(tree)}
    for i, n in node_index(tree).items():
        if i in ready and (n.get("owner") == "user" or n.get("kind") == "decision"):
            items.append(("decision" if n.get("kind") == "decision" else "your node", f"{i} {n.get('title', '')}"))
    for c in tree.get("acceptance", []) or []:
        if isinstance(c, dict) and c.get("status", "open") == "open" and c.get("verifier") == "user" and (tree.get("phase") if isinstance(tree.get("phase"), int) else 0) >= 5:
            items.append(("verify", f"{c.get('id')} {c.get('criterion', '')}"))
    return items


# ---------------------------------------------------------------- commands
def after_change(ws, tree, quiet=False):
    save(ws, tree)
    E, W = check(tree, ws)
    for e in E:
        print("ERROR  ", e)
    if not quiet:
        for w in W[:12]:
            print("warn   ", w)
        if len(W) > 12:
            print(f"warn    ... {len(W) - 12} more (hypotree.py validate)")
    render(ws, "TREE.html", quiet=True)
    print(f"  saved + rendered ({len(E)} errors, {len(W)} warnings)")


def cmd_init(a):
    ws = a.dir
    os.makedirs(os.path.join(ws, "problems"), exist_ok=True)
    today = dt.date.today().isoformat()
    goal = a.goal or "TBD: agree on what 'solved' means in Phase 0"
    write_new(os.path.join(ws, "PROBLEM.md"), fill("PROBLEM.md", TITLE=a.title, GOAL=goal, DATE=today))
    write_new(os.path.join(ws, "LOG.md"), fill("LOG.md", TITLE=a.title, DATE=today))
    write_new(os.path.join(ws, "HUMAN.md"), fill("HUMAN.md", TITLE=a.title, DATE=today))
    if not os.path.exists(tree_path(ws)):
        tree = {"schema": SCHEMA, "title": a.title, "goal": goal, "updated": now(), "phase": 0,
                "acceptance": [], "nodes": [{"id": "G", "title": goal[:60], "kind": "goal", "status": "doing"}]}
        if a.size:
            tree["size"] = a.size
        save(ws, tree)
        print(f"  create {tree_path(ws)}")
    render(ws, "TREE.html")


def cmd_add(a):
    ws = a.dir
    tree = load(ws)
    by = node_index(tree)
    if not ID_RE.fullmatch(a.id):
        sys.exit("id: start with a letter; letters, digits, - _ . only (max 32)")
    if a.id in by:
        sys.exit(f"node {a.id} already exists (use: hypotree.py set {ws} {a.id} key=value)")
    node = {"id": a.id, "title": a.title, "kind": a.kind, "status": "todo"}
    if not a.no_folder:
        slug = a.slug or slugify(a.title, a.kind)
        if not SLUG_RE.fullmatch(slug):
            sys.exit(f"slug {slug!r}: use letters, digits, - _ . (pass --slug)")
        folder = f"problems/{a.id}-{slug}"
        brief = "BRIEF_hypothesis.md" if a.kind == "hypothesis" else "BRIEF.md"
        write_new(os.path.join(ws, folder, "BRIEF.md"),
                  fill(brief, ID=a.id, TITLE=a.title, KIND=a.kind, FOLDER=folder, COVERS=a.covers or "TBD"))
        write_new(os.path.join(ws, folder, "NOTES.md"), f"# {a.id} notes\n")
        os.makedirs(os.path.join(ws, folder, "results"), exist_ok=True)
        keep = os.path.join(ws, folder, "results", ".gitkeep")
        if not os.path.exists(keep):
            open(keep, "w").close()
        node["problem"] = folder
    roots = [i for i, n in by.items() if "parent" not in n]
    node["parent"] = a.parent or (roots[0] if roots else "G")
    for key in ("branch", "owner", "triage"):
        if getattr(a, key):
            node[key] = getattr(a, key)
    if a.triage == "skip":
        node["status"] = "skipped"
    if a.covers:
        node["covers"] = split_list(a.covers)
    if a.options:
        node["options"] = split_list(a.options)
    if a.kind == "hypothesis":
        node.update({"claim": "", "test": "", "pass": "", "fail": ""})
    tree["nodes"].append(node)
    print(f"  node {a.id} added under {node['parent']}")
    after_change(ws, tree, quiet=True)


def parse_assignments(pairs, allowed):
    out = []
    for p in pairs:
        m = re.match(r"^([a-z_]+)(\+?=)(.*)$", p, re.S)
        if not m or m.group(1) not in allowed:
            sys.exit(f"bad assignment {p!r}; allowed keys: {', '.join(sorted(allowed))}")
        out.append((m.group(1), m.group(2), m.group(3)))
    return out


def cmd_set(a):
    ws = a.dir
    tree = load(ws)
    by = node_index(tree)
    n = by.get(a.node)
    if n is None:
        sys.exit(f"no node {a.node!r}")
    for key, op, val in parse_assignments(a.pairs, NODE_KEYS):
        target = n
        if key in ("summary", "verdict") or (key == "evidence"):
            if not isinstance(n.get("result"), dict):
                n["result"] = {}
            target = n["result"]
        if key in LIST_FIELDS:
            items = split_list(val)
            target[key] = (target.get(key) or []) + items if op == "+=" else items
        elif val == "":
            target.pop(key, None)
        else:
            target[key] = val
        if key == "triage" and val == "skip" and n.get("status") in OPEN:
            n["status"] = "skipped"
        valid = HYP_BRANCHES if n.get("kind") == "hypothesis" else set(n.get("options") or [])
        if key == "verdict" and val and n.get("kind") in BRANCHING and val not in valid:
            print(f"  note   verdict {val!r} is not one of {sorted(valid)}; nothing pruned")
        elif key == "verdict" and val and n.get("kind") in BRANCHING:
            for c in tree["nodes"]:
                if c.get("parent") == a.node and c.get("branch") != val and c.get("status") not in CLOSED:
                    if c.get("status") in ("doing", "done"):
                        print(f"  note   {c['id']} is {c['status']} on an untaken branch; left as is, decide what to do")
                    else:
                        c["status"] = "pruned"
                        print(f"  pruned {c['id']} (branch {c.get('branch')!r})")
    after_change(ws, tree)


def cmd_accept(a):
    ws = a.dir
    tree = load(ws)
    acc = tree.setdefault("acceptance", [])
    if not ID_RE.fullmatch(a.item):
        sys.exit("acceptance id: e.g. A1")
    c = next((x for x in acc if isinstance(x, dict) and x.get("id") == a.item), None)
    if c is None:
        c = {"id": a.item, "status": "open"}
        acc.append(c)
        print(f"  new acceptance item {a.item}")
    for key, op, val in parse_assignments(a.pairs, ACC_KEYS):
        if key == "evidence":
            items = split_list(val)
            c[key] = (c.get(key) or []) + items if op == "+=" else items
        elif val == "":
            c.pop(key, None)
        else:
            c[key] = val
    after_change(ws, tree)


def cmd_meta(a):
    ws = a.dir
    tree = load(ws)
    for key, _, val in parse_assignments(a.pairs, META_KEYS):
        if key == "orchestrator" and val not in BACKENDS:
            sys.exit(f"orchestrator must be one of {', '.join(BACKENDS)}")
        if key == "size" and val not in ("S", "M", "L"):
            sys.exit("size must be S, M or L")
        if key in ("phase", "max_workers"):
            if not val.isdigit():
                sys.exit(f"{key} must be a non-negative integer")
            tree[key] = int(val)
        else:
            tree[key] = val
    after_change(ws, tree)


def cmd_validate(a):
    tree = load(a.dir)
    E, W = check(tree, a.dir)
    for e in E:
        print("ERROR  ", e)
    for w in W:
        print("warn   ", w)
    print(f"{len(tree['nodes'])} nodes, {len(E)} errors, {len(W)} warnings")
    sys.exit(1 if E else 0)


def cmd_ready(a):
    tree = load(a.dir)
    r = ready_nodes(tree)
    if not r:
        print("nothing startable: check blocked nodes, pending verdicts or decisions (hypotree.py status)")
    for n in r:
        brief = f"  brief: {n['problem']}/BRIEF.md" if n.get("problem") else ""
        print(f"{n['id']:6} {n.get('kind', '?'):10} triage={n.get('triage') or '-':6} "
              f"owner={n.get('owner') or '-':8} {n.get('title', '')}{brief}")


def cmd_status(a):
    ws = a.dir
    tree = load(ws)
    by = node_index(tree)
    closed = closed_set(tree)
    c = Counter(n.get("status", "?") for n in by.values())
    live = [n for i, n in by.items() if i not in closed and n.get("kind") != "goal"]
    done = sum(1 for n in live if n.get("status") == "done")
    print(f"{tree.get('title')} [size {tree.get('size', '?')}, phase {tree.get('phase', '?')}] - "
          f"{done}/{len(live)} live nodes done  " + "  ".join(f"{k}={v}" for k, v in sorted(c.items())))
    for i, n in by.items():
        if n.get("status") in ("doing", "blocked") and n.get("kind") != "goal" and i not in closed:
            w = f"  [{n['worker']}]" if n.get("worker") else ""
            print(f"  {n['status']:8} {i:6} {n.get('title', '')}{w}  {n.get('note', '')}")
            rp = os.path.join(ws, n.get("problem") or "-", "results", "REPORT.md")
            if n.get("worker") and n.get("status") == "doing" and os.path.exists(rp):
                print(f"           report ready: hypotree.py collect {ws} {i}")
    acc = [x for x in tree.get("acceptance", []) or [] if isinstance(x, dict)]
    ac = Counter(x.get("status", "open") for x in acc)
    print(f"acceptance: {len(acc)} items  " + "  ".join(f"{k}={v}" for k, v in sorted(ac.items())))
    for x in acc:
        if x.get("status", "open") in ("open", "fail"):
            print(f"  {x.get('status', 'open'):6} {x.get('id')}: {x.get('criterion')}")
    nu = needs_user(tree, ws)
    print(f"needs the human: {len(nu)}")
    for kind, text in nu:
        print(f"  [{kind}] {text[:110]}")
    um = unverified_mentions(ws)
    if um:
        print("unverified/unconfirmed mentions: " + ", ".join(f"{p} ({n})" for p, n in um))
    print("startable:", ", ".join(n["id"] for n in ready_nodes(tree)) or "-")


# ---------------------------------------------------------------- delegation
BACKENDS = ("orca", "herdr", "native", "none")


def detect_backends():
    """What can run workers here. Only looks for executables; never starts anything."""
    found = {}
    if shutil.which("orca"):
        ok = False
        try:
            r = subprocess.run(["orca", "status"], capture_output=True, text=True, timeout=8)
            ok = r.returncode == 0
        except Exception:
            pass
        found["orca"] = "running" if ok else "installed (orca status failed; is the Orca app open?)"
    if shutil.which("herdr"):
        found["herdr"] = "installed"
    for cli in ("claude", "codex", "gemini", "agy", "opencode"):
        if shutil.which(cli):
            found[cli] = "agent CLI"
    return found


def pick_backend(found):
    if found.get("orca") == "running":
        return "orca"
    if "herdr" in found:
        return "herdr"
    return "native"


def cmd_detect(a):
    found = detect_backends()
    for k, v in found.items():
        print(f"  {k:9} {v}")
    if not found:
        print("  no orchestrator or agent CLI found")
    tree = load(a.dir) if a.dir else {}
    print(f"suggested backend: {tree.get('orchestrator') or pick_backend(found)}  "
          f"(store your choice: hypotree.py meta <dir> orchestrator=<{'|'.join(BACKENDS)}>)")
    print("other-model CLIs for independent falsification: "
          + (", ".join(c for c in ("agy", "gemini", "codex") if c in found) or "none found (ask the user to review)"))


REPORT_FORMAT = """status: done            # or: blocked
verdict:                # hypothesis: true | false | inconclusive ; decision analysis: leave empty
summary: One or two sentences.
evidence:
- results/...
unverified:
- none   (or: each open item, with what would confirm it)
surprises:
- anything that might change the plan
"""


def cmd_handoff(a):
    ws = os.path.abspath(a.dir)
    tree = load(ws)
    n = node_index(tree).get(a.node)
    if n is None:
        sys.exit(f"no node {a.node!r}")
    if not n.get("problem"):
        sys.exit(f"{a.node} has no folder; create one (hypotree.py add ... without --no-folder) before delegating")
    folder = os.path.join(ws, n["problem"])
    with open(os.path.join(folder, "BRIEF.md"), encoding="utf-8") as f:
        brief = f.read()
    top = None
    try:
        r = subprocess.run(["git", "-C", ws, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        top = r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        pass
    if top:
        where = (f"- Workspace: `{os.path.relpath(ws, top)}/` **relative to the repository root**. If you run in your own "
                 f"worktree or checkout, use that same relative path there; the coordinator merges your branch, then collects.\n"
                 f"- Your folder: `{os.path.relpath(folder, top)}/`")
    else:
        where = f"- Workspace: `{ws}`\n- Your folder: `{folder}`"
    text = f"""# Worker handoff: {a.node}: {n.get('title', '')}

You are a worker on one subproblem of a larger engineering problem. The coordinator will check your work.

{where}
- Write everything inside your folder, plus only the paths listed under "May also modify" in the brief.
- **Do not edit** `tree.json`, `PROBLEM.md`, `HUMAN.md`, `LOG.md`, or other problem folders. The coordinator owns them.
- When you finish or get blocked, write `results/REPORT.md` inside your folder, in exactly this format (evidence paths relative to your folder):

```
{REPORT_FORMAT}```

- Do not stop early: if done-checks are still open, work through `unconfirmed` items, then widen your checks, then try to break your own result.
- Never invent numbers, part numbers, prices, or sources. Write `unconfirmed` instead.

---

{brief}"""
    hp = os.path.join(folder, "HANDOFF.md")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(text)
    if a.node not in {r["id"] for r in ready_nodes(tree)}:
        print(f"  note   {a.node} is not startable yet (prerequisites or verdicts pending); hand it off only when `ready` lists it")
    backend = a.backend if a.backend != "auto" else (tree.get("orchestrator") or pick_backend(detect_backends()))
    name = os.path.basename(n["problem"])[:40]
    print(f"  wrote {hp}")
    print(f"  backend: {backend}   (details: <skill>/references/orchestration.md)")
    if backend == "orca":
        print("  1. read the current guide once:      orca skills get orchestration")
        print(f"  2. start the worker:                 orca orchestration worker-start --spec-file '{hp}' --agent claude \\")
        print(f"        --name {name} --task-title '{a.node} {n.get('title', '')[:40]}'   (+ --worktree new-child if it edits a git repo)")
        print("  3. record it:                        hypotree.py set <dir> " + a.node + " status=doing worker=orca:<dispatch-id>")
        print("  4. end your turn; when woken:        orca orchestration worker-show --dispatch <id>  →  hypotree.py collect")
    elif backend == "herdr":
        print("  1. read the current guide once:      herdr --skill")
        print(f"  2. open a pane, then:                herdr agent start {name} --kind claude --pane <pane-id>")
        print(f"  3. hand over:                        herdr agent prompt {name} 'Read {hp} and do exactly what it says.'")
        print("  4. record it:                        hypotree.py set <dir> " + a.node + f" status=doing worker=herdr:{name}")
        print(f"  5. wait / read:                      herdr agent wait {name} --until idle ; herdr agent read {name}")
    elif backend == "native":
        print(f"  give your own subagent tool (Task, delegate, spawn...) the full text of {hp} as its prompt;")
        print("  then: hypotree.py set <dir> " + a.node + " status=doing worker=native")
    else:
        print(f"  no workers: do it yourself, following {hp}")


def parse_report(path):
    rep, key = {}, None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("  #")[0].rstrip()
            m = re.match(r"^([a-z]+):\s*(.*)$", line)
            if m:
                key = m.group(1)
                rep[key] = m.group(2).strip()
                if not rep[key]:
                    rep[key] = []
            elif key and re.match(r"^\s*-\s+", line):
                if not isinstance(rep[key], list):
                    rep[key] = [rep[key]] if rep[key] else []
                rep[key].append(re.sub(r"^\s*-\s+", "", line))
    return rep


def cmd_collect(a):
    ws = a.dir
    tree = load(ws)
    n = node_index(tree).get(a.node)
    if n is None or not n.get("problem"):
        sys.exit(f"{a.node}: no such node with a folder")
    rp = os.path.join(ws, n["problem"], "results", "REPORT.md")
    if not os.path.exists(rp):
        sys.exit(f"no report yet: {rp}")
    r = parse_report(rp)
    for k in ("status", "verdict", "summary", "evidence", "unverified", "surprises"):
        print(f"  {k:10} {r.get(k, '')}")
    def as_list(v):
        if isinstance(v, list):
            return v
        return [v] if isinstance(v, str) and v.strip() else []

    ev = [os.path.join(n["problem"], e) if e.startswith("results/") else e for e in as_list(r.get("evidence"))]
    missing = [e for e in ev if not re.match(r"^https?://", e) and not os.path.exists(os.path.join(ws, e))]
    if missing:
        print("  MISSING evidence files: " + ", ".join(missing))
    unv = [x for x in as_list(r.get("unverified")) if x.strip() and not x.strip().lower().startswith("none")]
    if not ev:
        print("  NO evidence listed: the node cannot be recorded as done")
    if unv:
        print("  NOTE: the worker lists unverified items; the node should not be 'done' if the result depends on them")
    if not a.apply:
        print("  Check the evidence yourself (open sources, recompute load-bearing numbers), then re-run with --apply.")
        return
    st = r.get("status") if r.get("status") in ("done", "blocked") else "blocked"
    if missing or not ev:
        st = "blocked"
    n["status"] = st
    if not isinstance(n.get("result"), dict):
        n["result"] = {}
    res = n["result"]
    if isinstance(r.get("summary"), str) and r["summary"]:
        res["summary"] = r["summary"]
    if ev:
        res["evidence"] = ev
    if st == "blocked":
        n["note"] = ("missing evidence: " + ", ".join(missing) if missing else
                     "no evidence listed" if not ev else "; ".join(unv) or "worker reported blocked")
    else:
        n.pop("note", None)
    v = r.get("verdict") if isinstance(r.get("verdict"), str) else ""
    if v and st == "done":
        ns = argparse.Namespace(dir=ws, node=a.node, pairs=[f"verdict={v}"])
        save(ws, tree)
        cmd_set(ns)
        return
    after_change(ws, tree)


def render(ws, out="TREE.html", quiet=False):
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
    payload = {"tree": tree, "ready": ready, "errors": E, "warnings": W, "docs": docs,
               "closed": sorted(closed_set(tree)), "needs": needs_user(tree, ws),
               "unverified": unverified_mentions(ws)}
    # escape every "<" so no text can close the <script> element or switch the HTML parser's script state
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    subs = {"__TITLE__": html.escape(str(tree.get("title", "hypotree"))), "/*__DATA__*/null": data}
    out_html = re.sub(r"__TITLE__|/\*__DATA__\*/null", lambda m: subs[m.group(0)], tpl)   # one pass: no re-substitution
    path = out if os.path.dirname(out) else os.path.join(ws, out)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out_html)
    cpath = os.path.join(ws, "CHECKLIST.md")
    with open(cpath, "w", encoding="utf-8") as f:
        f.write(checklist_md(tree))
    if os.path.isdir(os.path.join(ws, "problems")):
        with open(os.path.join(ws, "problems", "INDEX.md"), "w", encoding="utf-8") as f:
            f.write(index_md(tree))
    if not quiet:
        print(f"  render {path}  ({len(tree['nodes'])} nodes, {len(E)} errors, {len(W)} warnings)")
        print(f"  render {cpath}")


def cmd_render(a):
    render(a.dir, a.out)


def tree_order(tree):
    by = node_index(tree)
    kids = {}
    for i, n in by.items():
        kids.setdefault(n.get("parent"), []).append(i)
    out, seen = [], set()

    def walk(i, depth):
        if i in seen:
            return
        seen.add(i)
        out.append((i, depth))
        for c in kids.get(i, []):
            walk(c, depth + 1)

    for i, n in by.items():
        if n.get("parent") not in by:
            walk(i, 0)
    for i in by:
        walk(i, 0)
    return out


def index_md(tree):
    """problems/INDEX.md: every node in tree order, with its folder, so humans and agents can find work by id."""
    by = node_index(tree)
    closed = closed_set(tree)
    lines = [f"# Problem index: {tree.get('title', '')}", "",
             "_Generated by `hypotree.py render`. Folders are named `<ID>-<kind>-<what>`._", "",
             "| ID | Folder | Kind | Status | Owner / worker | Under | Title |", "|---|---|---|---|---|---|---|"]
    for i, depth in tree_order(tree):
        n = by[i]
        if n.get("kind") == "goal":
            continue
        folder = n.get("problem")
        flink = f"[{os.path.basename(folder)}]({os.path.basename(folder)}/BRIEF.md)" if folder else "—"
        under = (n.get("parent") or "") + (f" ({n['branch']})" if n.get("branch") else "")
        st = n.get("status", "?") + (" · closed branch" if i in closed and n.get("status") not in CLOSED else "")
        who = " / ".join(x for x in (n.get("owner"), n.get("worker")) if x) or "—"
        title = ("  " * max(depth - 1, 0)) + str(n.get("title", "")).replace("|", "\\|")
        lines.append(f"| {i} | {flink} | {n.get('kind', '')} | {st} | {who} | {under} | {title} |")
    return "\n".join(lines) + "\n"


def checklist_md(tree):
    acc = [c for c in tree.get("acceptance", []) or [] if isinstance(c, dict)]
    closed = closed_set(tree)
    by_cov = {}
    for i, n in node_index(tree).items():
        if i in closed:
            continue
        for c in n.get("covers", []) if isinstance(n.get("covers"), list) else []:
            by_cov.setdefault(c, []).append(i)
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
        if isinstance(c.get("evidence"), list) and c["evidence"]:
            lines.append("  - Evidence: " + ", ".join(c["evidence"]))
        if c.get("note"):
            lines.append(f"  - Note: {c['note']}")
    done = sum(1 for c in acc if c.get("status") in ("pass", "waived"))
    lines += ["", f"**{done} / {len(acc)} passed or waived.**", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(prog="hypotree.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd")
    sp.required = True
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--title", required=True); p.add_argument("--goal")
    p.add_argument("--size", choices=["S", "M", "L"], help="problem size; propose it to the user in Phase 0")
    p.set_defaults(f=cmd_init)
    p = sp.add_parser("add"); p.add_argument("dir"); p.add_argument("--id", required=True)
    p.add_argument("--slug", help="folder name part after the id; default: <kind>-<words from title>"); p.add_argument("--title", required=True)
    p.add_argument("--kind", default="task", choices=sorted(KINDS - {"goal"}))
    p.add_argument("--triage", choices=sorted(TRIAGE)); p.add_argument("--covers", help="comma-separated acceptance ids")
    p.add_argument("--parent"); p.add_argument("--branch"); p.add_argument("--owner", choices=sorted(OWNERS))
    p.add_argument("--options", help="decision options, comma-separated")
    p.add_argument("--no-folder", action="store_true", help="no problem folder/brief (small problems, size S)")
    p.set_defaults(f=cmd_add)
    p = sp.add_parser("set"); p.add_argument("dir"); p.add_argument("node"); p.add_argument("pairs", nargs="+")
    p.set_defaults(f=cmd_set)
    p = sp.add_parser("accept"); p.add_argument("dir"); p.add_argument("item"); p.add_argument("pairs", nargs="+")
    p.set_defaults(f=cmd_accept)
    p = sp.add_parser("meta"); p.add_argument("dir"); p.add_argument("pairs", nargs="+")
    p.set_defaults(f=cmd_meta)
    for name, f in (("validate", cmd_validate), ("ready", cmd_ready), ("status", cmd_status)):
        p = sp.add_parser(name); p.add_argument("dir"); p.set_defaults(f=f)
    p = sp.add_parser("render"); p.add_argument("dir"); p.add_argument("--out", default="TREE.html")
    p.set_defaults(f=cmd_render)
    p = sp.add_parser("detect"); p.add_argument("dir", nargs="?"); p.set_defaults(f=cmd_detect)
    p = sp.add_parser("handoff"); p.add_argument("dir"); p.add_argument("node")
    p.add_argument("--backend", default="auto", choices=("auto",) + BACKENDS); p.set_defaults(f=cmd_handoff)
    p = sp.add_parser("collect"); p.add_argument("dir"); p.add_argument("node"); p.add_argument("--apply", action="store_true")
    p.set_defaults(f=cmd_collect)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
