import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import issues


def closed(number, body="<p>Text</p>"):
    return {"number": number, "title": f"Issue {number}", "url": f"https://github.com/o/r/issues/{number}", "state": "CLOSED", "bodyHTML": body}


class IssuesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True).stdout

    def add(self, key, state="proposal", title="Title", number=None):
        """A page linked to an issue, a draft (number "") or a general page (None)."""
        path = self.root / "issues" / "diagrams" / f"{key}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        link = "" if number is None else f'<meta name="issue-number" content="{number}">'
        path.write_text(f'{link}<meta name="issue-state" content="{state}"><title>{title}</title><style>/*FONT*/</style>')
        if number == "":
            path.with_suffix(".md").write_text(f"# {title}\n\n## Problem\n\nText\n")
        return path

    def build(self, *found):
        with mock.patch.object(issues, "fetch_issues", return_value={str(i["number"]): i for i in found}):
            return issues.build(self.root).read_text()

    def test_new_diagram_is_ignored_without_touching_the_repository(self):
        issues.new(self.root)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_tracked_repository_shows_its_diagrams_in_git(self):
        issues.new(self.root)
        self.git("config", "issues.track", "true")
        issues.new(self.root)
        self.assertIn("issues/", self.git("status", "--porcelain"))

    def test_each_page_gets_its_own_name(self):
        self.assertEqual(len({issues.new(self.root) for _ in range(20)}), 20)

    def test_existing_page_is_never_overwritten(self):
        with mock.patch.object(issues.secrets, "token_hex", return_value="aaaa"):
            path = issues.new(self.root)
            path.write_text("Mine")
            with self.assertRaises(FileExistsError):
                issues.new(self.root)
        self.assertEqual(path.read_text(), "Mine")

    def test_page_for_an_existing_issue_is_linked_from_the_start(self):
        path = issues.new(self.root, "7")
        self.assertEqual(issues.meta(path.read_text(), "issue-number"), "7")

    def test_unfinished_diagram_is_not_published(self):
        issues.new(self.root)
        with self.assertRaisesRegex(SystemExit, "placeholders"):
            self.build()

    def test_page_groups_issues_drafts_and_overviews(self):
        self.add("page-7", "done", number="7")
        self.add("draft-plan", number="")
        self.add("flujo")
        page = self.build(closed(7))
        for text in ("Done", "Drafts", "General", "Issue 7", "https://github.com/o/r/issues/7"):
            self.assertIn(text, page)

    def test_general_goes_first_and_drafts_last(self):
        self.add("page-7", "done", number="7")
        self.add("page-8", number="8")
        self.add("draft-plan", number="")
        self.add("flujo")
        page = self.build(closed(7), closed(8) | {"state": "OPEN"})
        self.assertEqual(re.findall('<summary[^>]*><h2>(.*?)</h2>', page), ["General", "Done", "Proposal", "Drafts"])

    def test_closed_issue_with_unfinished_diagram_is_flagged(self):
        self.add("page-7", "proposal", number="7")
        self.assertIn("Out of sync", self.build(closed(7)))

    def test_open_issue_is_never_done(self):
        path = self.add("page-7", "done", number="7")
        for state, group in (("OPEN", "Proposal"), ("CLOSED", "Done")):
            page = self.build(closed(7) | {"state": state})
            self.assertEqual(re.findall("<summary[^>]*><h2>(.*?)</h2>", page), [group])
        path.write_text(issues.set_meta(path.read_text(), "issue-state", "proposal"))
        path.write_text(issues.set_meta(path.read_text(), "issue-pr", "https://github.com/o/r/pull/9"))
        self.assertIn("<h2>Proposal</h2>", self.build(closed(7) | {"state": "OPEN"}))

    def test_matching_states_are_not_flagged(self):
        self.add("page-7", "done", number="7")
        self.assertNotIn("Out of sync", self.build(closed(7)))

    def test_titles_cannot_inject_markup(self):
        self.add("flujo", title="&lt;script&gt;alert(1)&lt;/script&gt;")
        self.add("draft-x", title="<script>alert(1)</script>", number="")
        self.assertNotIn("<script>alert(1)", self.build())

    def test_draft_shows_the_exact_issue_text(self):
        self.add("draft-x", number="").with_suffix(".md").write_text(
            "# fix(ui): a title\n\n## Problem\n\n**Bold** and `a < b`.\n\n- [ ] One\n- [ ] Two\n\n```\n<b>raw</b>\n```\n"
        )
        page = self.build()
        for text in ("fix(ui): a title</h1>", "<h2>Problem</h2>", "<strong>Bold</strong>", "<code>a &lt; b</code>",
                     "&lt;b&gt;raw&lt;/b&gt;", '<a href="#draft-x/text">Text</a>'):
            self.assertIn(text, page)
        self.assertEqual(page.count('<input type="checkbox" disabled>'), 2)

    def test_draft_without_its_text_is_not_published(self):
        self.add("draft-x", number="").with_suffix(".md").unlink()
        with self.assertRaisesRegex(SystemExit, "without their issue text"):
            self.build()

    def test_published_draft_keeps_its_page_and_shows_its_issue(self):
        path = self.add("2026-12-30-plan", number="")
        with mock.patch.object(issues, "fetch_issues", return_value={"8": closed(8) | {"state": "OPEN"}}):
            page = issues.link(self.root, "2026-12-30-plan", "8").read_text()
        for text in ('data-src="diagrams/2026-12-30-plan.html"', 'data-issue="8"', '<span class="num">#8</span>', "Issue 8"):
            self.assertIn(text, page)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_an_issue_has_only_one_page(self):
        self.add("one", number="8")
        self.add("two", number="")
        for second in (lambda: issues.link(self.root, "two", "8"), lambda: issues.new(self.root, "8")):
            with self.assertRaisesRegex(SystemExit, "already has its page"):
                second()

    def test_a_linked_page_does_not_change_of_issue(self):
        self.add("one", number="8")
        with self.assertRaisesRegex(SystemExit, "not a draft"):
            issues.link(self.root, "one", "9")

    def commit_branches(self, *names):
        self.git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "--allow-empty", "-m", "x")
        for name in names:
            self.git("branch", name)

    def set_branch(self, reference, name):
        found = {n: closed(int(n)) | {"state": "OPEN"} for n in ("7", "8")}
        with mock.patch.object(issues, "fetch_issues", return_value=found):
            return issues.set_branch(self.root, reference, name).read_text()

    def test_similar_branches_and_titles_stay_apart(self):
        self.commit_branches("fix/save", "fix/save-bar")
        self.add("p-1", number="7")
        self.add("p-2", number="8")
        self.set_branch("7", "fix/save")
        self.set_branch("p-2", "fix/save-bar")
        rows = [row.split("\t")[:3] for row in issues.list_pages(self.root).splitlines()[1:]]
        self.assertEqual(rows, [["p-1", "#7", "fix/save"], ["p-2", "#8", "fix/save-bar"]])

    def test_renamed_branch_is_flagged_until_it_is_updated(self):
        self.commit_branches("fix/old")
        self.add("p-1", number="7")
        self.assertNotIn("Branch not found", self.set_branch("7", "fix/old"))
        self.git("branch", "-m", "fix/old", "fix/new")
        self.assertIn("Branch not found: fix/old", self.build(closed(7) | {"state": "OPEN"}))
        page = self.set_branch("#7", "fix/new")
        self.assertNotIn("Branch not found", page)
        self.assertNotIn("fix/old", page)
        self.assertIn('data-src="diagrams/p-1.html"', page)

    def test_finished_issue_can_lose_its_branch(self):
        self.commit_branches("fix/old")
        self.add("p-1", "done", number="7")
        self.set_branch("7", "fix/old")
        self.git("branch", "-D", "fix/old")
        page = self.build(closed(7))
        self.assertIn("fix/old", page)
        self.assertNotIn("Out of sync", page)

    def test_unknown_branch_is_rejected(self):
        self.add("p-1", number="7")
        with self.assertRaisesRegex(SystemExit, "Branch not found"):
            self.set_branch("7", "fix/typo")

    def test_open_page_learns_about_changes_in_a_diagram(self):
        version = self.root / "issues/version.js"
        path = self.add("flujo")
        self.build()
        first = version.read_text()
        self.build()
        self.assertEqual(version.read_text(), first)
        path.write_text(path.read_text() + "<p>New</p>")
        self.assertIn(re.search('"(.+)"', first)[1], (self.root / "issues/index.html").read_text())
        self.build()
        self.assertNotEqual(version.read_text(), first)

    def test_diagrams_carry_their_own_font(self):
        path = self.add("flujo")
        self.build()
        self.assertIn("data:font/woff2;base64,", path.read_text())


if __name__ == "__main__":
    unittest.main()
