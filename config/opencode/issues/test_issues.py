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

    def add(self, key, state="proposal", title="Title"):
        path = self.root / "issues" / "diagrams" / f"{key}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'<meta name="issue-state" content="{state}"><title>{title}</title><style>/*FONT*/</style>')
        return path

    def build(self, *found):
        with mock.patch.object(issues, "fetch_issues", return_value={str(i["number"]): i for i in found}):
            return issues.build(self.root).read_text()

    def test_new_diagram_is_ignored_without_touching_the_repository(self):
        issues.new(self.root, "227")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_tracked_repository_shows_its_diagrams_in_git(self):
        issues.new(self.root, "1")
        self.git("config", "issues.track", "true")
        issues.new(self.root, "2")
        self.assertIn("issues/", self.git("status", "--porcelain"))

    def test_existing_diagram_is_never_overwritten(self):
        path = self.add("227")
        before = path.read_text()
        with self.assertRaises(SystemExit):
            issues.new(self.root, "227")
        self.assertEqual(path.read_text(), before)

    def test_names_that_escape_the_folder_are_rejected(self):
        with self.assertRaises(SystemExit):
            issues.new(self.root, "../227")

    def test_unfinished_diagram_is_not_published(self):
        issues.new(self.root, "draft-plan")
        with self.assertRaisesRegex(SystemExit, "placeholders"):
            self.build()

    def test_page_groups_issues_drafts_and_overviews(self):
        self.add("7", "done")
        self.add("draft-plan")
        self.add("flujo")
        page = self.build(closed(7))
        for text in ("Done", "Drafts", "General", "Issue 7", "https://github.com/o/r/issues/7"):
            self.assertIn(text, page)

    def test_groups_go_from_done_to_drafts(self):
        self.add("7", "done")
        self.add("8")
        self.add("draft-plan")
        self.add("flujo")
        page = self.build(closed(7), closed(8) | {"state": "OPEN"})
        self.assertEqual(re.findall("<h2>(.*?)</h2>", page), ["Done", "Proposal", "General", "Drafts"])

    def test_closed_issue_with_unfinished_diagram_is_flagged(self):
        self.add("7", "proposal")
        self.assertIn("Out of sync", self.build(closed(7)))

    def test_matching_states_are_not_flagged(self):
        self.add("7", "done")
        self.assertNotIn("Out of sync", self.build(closed(7)))

    def test_titles_cannot_inject_markup(self):
        self.add("draft-x", title="&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotIn("<script>alert(1)", self.build())

    def test_diagrams_carry_their_own_font(self):
        path = self.add("flujo")
        self.build()
        self.assertIn("data:font/woff2;base64,", path.read_text())


if __name__ == "__main__":
    unittest.main()
