"""Tests for scripts/hypotree.py (standard library only).

Run:  python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "scripts", "hypotree.py")


def run(*args, check=True):
    p = subprocess.run([sys.executable, CLI] + list(args), capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError(f"command failed: {args}\nstdout:\n{p.stdout}\nstderr:\n{p.stderr}")
    return p


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="hypotree-test-")
        self.ws = os.path.join(self.tmp, "ws")
        run("init", self.ws, "--title", "Test problem", "--goal", "Make it work", "--size", "M")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers
    def tree(self):
        with open(os.path.join(self.ws, "tree.json"), encoding="utf-8") as f:
            return json.load(f)

    def write_tree(self, t):
        with open(os.path.join(self.ws, "tree.json"), "w", encoding="utf-8") as f:
            json.dump(t, f)

    def node(self, i):
        return next(n for n in self.tree()["nodes"] if n["id"] == i)

    def validate(self):
        p = run("validate", self.ws, check=False)
        return p.returncode, p.stdout

    def ready(self):
        out = run("ready", self.ws).stdout
        return [l.split()[0] for l in out.splitlines() if l and not l.startswith("nothing")]


class TestBasics(Workspace):
    def test_init_creates_files(self):
        for f in ("PROBLEM.md", "HUMAN.md", "LOG.md", "tree.json", "TREE.html", "CHECKLIST.md"):
            self.assertTrue(os.path.exists(os.path.join(self.ws, f)), f)
        t = self.tree()
        self.assertEqual(t["size"], "M")
        self.assertEqual(t["phase"], 0)

    def test_template_prompt_is_not_counted(self):
        out = run("status", self.ws).stdout
        self.assertIn("needs the human: 0", out)

    def test_real_prompt_is_counted(self):
        p = os.path.join(self.ws, "HUMAN.md")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n- [ ] **Q1** — Is the real problem cost or weight? · decides P02 · draft: cost\n")
        out = run("status", self.ws).stdout
        self.assertIn("needs the human: 1", out)

    def test_add_creates_folder_and_no_folder(self):
        run("add", self.ws, "--id", "P01", "--slug", "a", "--title", "Do A", "--covers", "")
        self.assertTrue(os.path.isfile(os.path.join(self.ws, "problems", "P01-a", "BRIEF.md")))
        run("add", self.ws, "--id", "P02", "--title", "Do B", "--no-folder")
        self.assertNotIn("problem", self.node("P02"))

    def test_bad_ids_rejected(self):
        for bad in ("../../escape", "<img src=x onerror=alert(1)>", "1abc"):
            p = run("add", self.ws, "--id", bad, "--slug", "x", "--title", "t", check=False)
            self.assertNotEqual(p.returncode, 0, bad)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escape-x")))

    def test_hand_edited_bad_id_is_error(self):
        t = self.tree()
        t["nodes"].append({"id": "<b>x</b>", "parent": "G", "title": "x", "kind": "task", "status": "todo"})
        t["nodes"].append({"title": "no id", "kind": "task", "status": "todo"})
        self.write_tree(t)
        rc, out = self.validate()
        self.assertEqual(rc, 1)
        self.assertIn("must start with a letter", out)


class TestBranches(Workspace):
    def setUp(self):
        super().setUp()
        run("add", self.ws, "--id", "P01", "--title", "Cause is X", "--kind", "hypothesis", "--no-folder")
        run("set", self.ws, "P01", "claim=X causes it", "test=try", "pass=a", "fail=b")
        run("add", self.ws, "--id", "P02", "--title", "Fix X", "--parent", "P01", "--branch", "true", "--no-folder")
        run("add", self.ws, "--id", "P03", "--title", "Look at Y", "--parent", "P01", "--branch", "false", "--no-folder")
        run("add", self.ws, "--id", "P04", "--title", "Under fix X", "--parent", "P02", "--no-folder")

    def test_only_hypothesis_ready_first(self):
        self.assertEqual(self.ready(), ["P01"])

    def test_verdict_prunes_other_branch(self):
        run("set", self.ws, "P01", "status=done", "verdict=false", "summary=not X")
        self.assertEqual(self.node("P02")["status"], "pruned")
        self.assertEqual(self.node("P03")["status"], "todo")
        self.assertEqual(self.ready(), ["P03"])

    def test_descendant_of_pruned_is_closed(self):
        run("accept", self.ws, "A1", "criterion=c", "verify=v")
        run("set", self.ws, "P04", "covers=A1")
        run("set", self.ws, "P01", "status=done", "verdict=false", "summary=not X")
        rc, out = self.validate()
        self.assertIn("acceptance A1: not covered by any live node", out)
        self.assertNotIn("P04", self.ready())

    def test_boolean_verdict_is_error(self):
        t = self.tree()
        for n in t["nodes"]:
            if n["id"] == "P01":
                n["status"] = "done"
                n["result"] = {"verdict": False, "summary": "x"}
        self.write_tree(t)
        rc, out = self.validate()
        self.assertEqual(rc, 1)
        self.assertIn("must be a string", out)


class TestDecisions(Workspace):
    def test_decision_needs_options_and_valid_verdict(self):
        run("add", self.ws, "--id", "D1", "--title", "Pick", "--kind", "decision", "--no-folder")
        p = run("add", self.ws, "--id", "P01", "--title", "A path", "--parent", "D1", "--branch", "a", "--no-folder")
        self.assertIn("has no options", p.stdout)
        run("set", self.ws, "D1", "options=a,b")
        p = run("set", self.ws, "D1", "status=done", "verdict=c", "summary=x")
        self.assertIn("not one of options", p.stdout)
        self.assertEqual(self.node("P01")["status"], "todo")   # invalid verdict prunes nothing
        run("set", self.ws, "D1", "verdict=a")
        self.assertEqual(self.ready(), ["P01"])


class TestMilestone(Workspace):
    def test_child_of_todo_milestone_not_ready(self):
        run("add", self.ws, "--id", "M1", "--title", "Phase two", "--kind", "milestone", "--no-folder")
        run("add", self.ws, "--id", "P01", "--title", "Work", "--parent", "M1", "--no-folder")
        self.assertNotIn("P01", self.ready())
        run("set", self.ws, "M1", "status=doing")
        self.assertIn("P01", self.ready())


class TestEvidenceAndClosing(Workspace):
    def test_javascript_evidence_rejected(self):
        p = run("accept", self.ws, "A1", "criterion=c", "verify=v", "status=pass", "evidence=javascript:alert(1)")
        self.assertIn("must be an http(s) URL or a file path", p.stdout)

    def test_string_evidence_is_error(self):
        t = self.tree()
        t["acceptance"] = [{"id": "A1", "criterion": "c", "verify": "v", "status": "pass", "evidence": "x.csv"}]
        self.write_tree(t)
        rc, out = self.validate()
        self.assertEqual(rc, 1)
        self.assertIn("evidence must be a list", out)

    def test_cannot_close_with_empty_checklist_or_open_work(self):
        run("add", self.ws, "--id", "P01", "--title", "Work", "--no-folder")
        p = run("set", self.ws, "G", "status=done")
        self.assertIn("no acceptance checklist", p.stdout)
        os.makedirs(os.path.join(self.ws, "r"), exist_ok=True)
        open(os.path.join(self.ws, "r", "e.txt"), "w").close()
        run("accept", self.ws, "A1", "criterion=c", "verify=v", "status=pass", "evidence=r/e.txt")
        p = run("set", self.ws, "G", "status=done")
        self.assertIn("live nodes are unfinished: P01", p.stdout)
        run("set", self.ws, "P01", "status=done", "summary=ok")
        rc, out = self.validate()
        self.assertEqual(rc, 0, out)

    def test_stopped_root_needs_note(self):
        p = run("set", self.ws, "G", "status=stopped")
        self.assertIn("root is stopped", p.stdout)
        run("set", self.ws, "G", "note=infeasible under budget")
        rc, out = self.validate()
        self.assertNotIn("root is stopped", out)

    def test_skip_triage_sets_skipped(self):
        run("add", self.ws, "--id", "P01", "--title", "Polish", "--triage", "skip", "--no-folder")
        self.assertEqual(self.node("P01")["status"], "skipped")
        self.assertNotIn("P01", self.ready())


class TestFoldersAndDelegation(Workspace):
    def test_readable_folder_name_and_index(self):
        run("add", self.ws, "--id", "P01", "--title", "Cracks start at a layer line", "--kind", "hypothesis")
        self.assertEqual(self.node("P01")["problem"], "problems/P01-hyp-cracks-start-layer-line")
        with open(os.path.join(self.ws, "problems", "INDEX.md"), encoding="utf-8") as f:
            idx = f.read()
        self.assertIn("P01-hyp-cracks-start-layer-line", idx)
        run("add", self.ws, "--id", "P02", "--title", "Measure runtime", "--kind", "measure")
        self.assertEqual(self.node("P02")["problem"], "problems/P02-measure-runtime")

    def test_handoff_and_collect(self):
        run("add", self.ws, "--id", "P01", "--title", "Measure cycle life", "--kind", "measure", "--owner", "subagent")
        p = run("handoff", self.ws, "P01", "--backend", "native")
        folder = os.path.join(self.ws, self.node("P01")["problem"])
        self.assertTrue(os.path.isfile(os.path.join(folder, "HANDOFF.md")))
        self.assertIn("full text", p.stdout)
        run("set", self.ws, "P01", "status=doing", "worker=native")
        with open(os.path.join(folder, "results", "log.csv"), "w") as f:
            f.write("n,ok\n")
        with open(os.path.join(folder, "results", "REPORT.md"), "w") as f:
            f.write("status: done\nverdict:\nsummary: 10k cycles, no crack\nevidence:\n- results/log.csv\nunverified:\n- none\n")
        self.assertIn("report ready", run("status", self.ws).stdout)
        out = run("collect", self.ws, "P01").stdout
        self.assertIn("--apply", out)
        self.assertEqual(self.node("P01")["status"], "doing")       # nothing recorded without --apply
        run("collect", self.ws, "P01", "--apply")
        n = self.node("P01")
        self.assertEqual(n["status"], "done")
        self.assertEqual(n["result"]["evidence"], [n["problem"] + "/results/log.csv"])

    def test_collect_missing_evidence_blocks(self):
        run("add", self.ws, "--id", "P01", "--title", "Do it")
        folder = os.path.join(self.ws, self.node("P01")["problem"])
        with open(os.path.join(folder, "results", "REPORT.md"), "w") as f:
            f.write("status: done\nsummary: x\nevidence:\n- results/nope.csv\n")
        run("collect", self.ws, "P01", "--apply")
        self.assertEqual(self.node("P01")["status"], "blocked")

    def test_detect_runs(self):
        out = run("detect", self.ws).stdout
        self.assertIn("suggested backend", out)


class TestReviewFixes(Workspace):
    def test_tree_html_script_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        with open(os.path.join(self.ws, "TREE.html"), encoding="utf-8") as f:
            js = f.read().split("<script>\n", 1)[1].rsplit("</script>", 1)[0]
        p = os.path.join(self.tmp, "s.js")
        with open(p, "w", encoding="utf-8") as f:
            f.write(js)
        r = subprocess.run([node, "--check", p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_tab_in_scheme_rejected(self):
        p = run("accept", self.ws, "A1", "criterion=c", "verify=v", "status=pass", "evidence=java\tscript:alert(1)")
        self.assertIn("must be an http(s) URL or a file path", p.stdout)

    def test_bad_types_do_not_crash(self):
        t = self.tree()
        t["nodes"].append({"id": "P09", "parent": "G", "title": "x", "kind": [], "status": "todo", "problem": 123})
        self.write_tree(t)
        rc, out = self.validate()
        self.assertEqual(rc, 1)
        self.assertIn("kind must be a string", out)

    def test_null_result_and_string_phase(self):
        run("add", self.ws, "--id", "P01", "--title", "x", "--no-folder")
        t = self.tree()
        t["nodes"][-1]["result"] = None
        t["phase"] = "5"
        self.write_tree(t)
        run("set", self.ws, "P01", "summary=ok")
        self.assertEqual(self.node("P01")["result"]["summary"], "ok")

    def test_orchestrator_validated(self):
        p = run("meta", self.ws, "orchestrator=claude", check=False)
        self.assertNotEqual(p.returncode, 0)

    def test_title_with_data_marker(self):
        run("meta", self.ws, "title=T /*__DATA__*/null")
        with open(os.path.join(self.ws, "TREE.html"), encoding="utf-8") as f:
            h = f.read()
        self.assertNotIn("const DATA = /*__DATA__*/null", h)

    def test_escaped_comma_in_list(self):
        run("accept", self.ws, "A1", "criterion=c", "verify=v", "evidence=https://x.org/a?p=1\\,2,r/b.txt")
        self.assertEqual(self.tree()["acceptance"][0]["evidence"], ["https://x.org/a?p=1,2", "r/b.txt"])

    def test_handoff_adds_no_unverified_count(self):
        run("add", self.ws, "--id", "P01", "--title", "Measure rail")
        run("handoff", self.ws, "P01", "--backend", "none")
        self.assertNotIn("HANDOFF.md", run("status", self.ws).stdout)

    def test_collect_inline_or_empty_evidence_is_blocked(self):
        run("add", self.ws, "--id", "P01", "--title", "Test")
        folder = os.path.join(self.ws, self.node("P01")["problem"])
        rp = os.path.join(folder, "results", "REPORT.md")
        with open(rp, "w") as f:
            f.write("status: done\nsummary: ok\nevidence: results/nope.csv\n")
        run("collect", self.ws, "P01", "--apply")
        self.assertEqual(self.node("P01")["status"], "blocked")
        with open(rp, "w") as f:
            f.write("status: done\nsummary: ok\nevidence:\n")
        run("collect", self.ws, "P01", "--apply")
        self.assertEqual(self.node("P01")["status"], "blocked")
        open(os.path.join(folder, "results", "ok.csv"), "w").close()
        with open(rp, "w") as f:
            f.write("status: done\nsummary: ok\nevidence: results/ok.csv\n")
        run("collect", self.ws, "P01", "--apply")
        n = self.node("P01")
        self.assertEqual(n["status"], "done")
        self.assertNotIn("note", n)

    def test_status_hides_work_under_pruned_branch(self):
        run("add", self.ws, "--id", "H1", "--title", "h", "--kind", "hypothesis", "--no-folder")
        run("add", self.ws, "--id", "P02", "--title", "t", "--parent", "H1", "--branch", "true", "--no-folder")
        run("add", self.ws, "--id", "P04", "--title", "Grandchild stuck", "--parent", "P02", "--no-folder")
        run("set", self.ws, "P04", "status=blocked", "note=stuck")
        run("set", self.ws, "H1", "status=done", "verdict=false", "summary=x")
        self.assertNotIn("Grandchild stuck", run("status", self.ws).stdout)


class TestRenderAndScan(Workspace):
    def test_render_out_path_and_title_marker(self):
        run("meta", self.ws, "title=Use __TITLE__ literally")
        out = os.path.join(self.tmp, "custom.html")
        run("render", self.ws, "--out", out)
        with open(out, encoding="utf-8") as f:
            h = f.read()
        self.assertIn("Use __TITLE__ literally", h)
        self.assertNotIn("/*__DATA__*/", h)

    def test_script_tag_in_text_cannot_break_out(self):
        run("meta", self.ws, "goal=</script><script>alert(1)</script>")
        with open(os.path.join(self.ws, "TREE.html"), encoding="utf-8") as f:
            h = f.read()
        self.assertEqual(h.count("<script>"), 1)

    def test_unverified_mentions_counted_but_not_backticked(self):
        p = os.path.join(self.ws, "PROBLEM.md")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n- Rail is 12 V [model knowledge — unverified]\n- Price unconfirmed\n")
        out = run("status", self.ws).stdout
        self.assertIn("PROBLEM.md (2)", out)


if __name__ == "__main__":
    unittest.main()
