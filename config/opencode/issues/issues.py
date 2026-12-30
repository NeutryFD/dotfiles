#!/usr/bin/env python3
"""Create issue diagrams and build the page that browses them."""

import argparse
import base64
import fcntl
import hashlib
import json
import re
import secrets
import subprocess
import sys
from datetime import datetime
from html import escape, unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT_MARK = "/*FONT*/"
EXCLUDE = "/issues/"
NO_NUMBER = '<meta name="issue-number" content="">'
GROUPS = {
    "done": "Done",
    "review": "In review",
    "proposal": "Proposal",
    "general": "General",
    "draft": "Drafts",
}


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def main_worktree() -> Path:
    # Diagrams live in the main worktree so removing a linked one does not delete them
    listing = git("worktree", "list", "--porcelain")
    if not listing:
        sys.exit("Not inside a git repository")
    return Path(listing.splitlines()[0].removeprefix("worktree "))


def sync_ignore(root: Path) -> None:
    path = Path(git("rev-parse", "--path-format=absolute", "--git-path", "info/exclude", cwd=root))
    lines = path.read_text().splitlines() if path.exists() else []
    if git("config", "--type=bool", "issues.track", cwd=root) == "true":
        wanted = [line for line in lines if line != EXCLUDE]
    elif git("check-ignore", "issues/index.html", cwd=root):
        return
    else:
        wanted = [*lines, EXCLUDE]
    if wanted != lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(wanted) + "\n")


def font_face() -> str:
    data = base64.b64encode((HERE / "atkinson-hyperlegible-next.woff2").read_bytes()).decode()
    return (
        "@font-face{font-family:'Atkinson Hyperlegible Next';"
        f"src:url(data:font/woff2;base64,{data}) format('woff2');font-weight:200 800}}"
    )


def new(root: Path, number: str = "") -> Path:
    if not re.fullmatch(r"([1-9]\d*)?", number):
        sys.exit("Use an issue number")
    folder = root / "issues" / "diagrams"
    reject_second_page(folder, number)
    sync_ignore(root)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"p-{secrets.token_hex(4)}.html"
    page = (HERE / "diagram.html").read_text().replace("{{SLUG}}", path.stem)
    with path.open("x") as file:
        file.write(set_meta(page, "issue-number", number))
    return path


def find(root: Path, reference: str) -> Path:
    """The page with this id or linked to this issue number."""
    paths = sorted((root / "issues" / "diagrams").glob("*.html"))
    number = reference.removeprefix("#")
    for path in paths:
        if number.isdigit() and meta(path.read_text(), "issue-number") == number:
            return path
    for path in paths:
        if path.stem == Path(reference).stem:
            return path
    sys.exit(f"No page for {reference}. See: issues.py list")


def reject_second_page(folder: Path, number: str) -> None:
    for other in folder.glob("*.html"):
        if number and meta(other.read_text(), "issue-number") == number:
            sys.exit(f"Issue #{number} already has its page: {other}")


def link(root: Path, reference: str, number: str) -> Path:
    """Write the number of the published issue in its page. The file keeps its name forever."""
    if not re.fullmatch(r"[1-9]\d*", number):
        sys.exit("Use an issue number")
    path = find(root, reference)
    reject_second_page(path.parent, number)
    page = path.read_text()
    if NO_NUMBER not in page:
        sys.exit(f"{path.name} is not a draft")
    path.write_text(set_meta(page, "issue-number", number))
    path.with_suffix(".md").unlink(missing_ok=True)
    return build(root)


def set_branch(root: Path, reference: str, branch: str) -> Path:
    """Write the branch that solves the issue in its page, replacing the previous one."""
    path = find(root, reference)
    if not branch_exists(root, branch):
        sys.exit(f"Branch not found: {branch}")
    path.write_text(set_meta(path.read_text(), "issue-branch", branch))
    return build(root)


def branch_exists(root: Path, branch: str) -> bool:
    refs = git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", cwd=root).splitlines()
    return any(re.sub(r"^refs/(heads|remotes/[^/]+)/", "", ref) == branch for ref in refs)


def list_pages(root: Path) -> str:
    rows = ["PAGE\tISSUE\tBRANCH\tTITLE"]
    for path in sorted((root / "issues" / "diagrams").glob("*.html")):
        page = path.read_text()
        title = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
        number = meta(page, "issue-number")
        rows.append("\t".join([
            path.stem,
            f"#{number}" if number else "draft" if NO_NUMBER in page else "-",
            meta(page, "issue-branch") or "-",
            unescape(title[1]).strip() if title else "-",
        ]))
    return "\n".join(rows)


def fetch_issues(root: Path, numbers: list[str]) -> dict[str, dict]:
    if not numbers:
        return {}
    fields = " ".join(f"i{n}: issue(number: {n}) {{ number title url state bodyHTML }}" for n in numbers)
    query = f"query($owner: String!, $name: String!) {{ repository(owner: $owner, name: $name) {{ {fields} }} }}"
    command = ["gh", "api", "graphql", "-F", "owner={owner}", "-F", "name={repo}", "-f", f"query={query}"]
    result = subprocess.run(command, cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"Could not read the issues from GitHub: {result.stderr.strip()}")
    issues = json.loads(result.stdout)["data"]["repository"].values()
    return {str(issue["number"]): issue for issue in issues}


def meta(page: str, name: str) -> str:
    match = re.search(rf'<meta name="{name}" content="([^"]*)"', page)
    return unescape(match[1]) if match else ""


def set_meta(page: str, name: str, value: str) -> str:
    tag = f'<meta name="{name}" content="{escape(value)}">'
    page, found = re.subn(rf'<meta name="{name}" content="[^"]*">', lambda _: tag, page, count=1)
    return page if found else page.replace('<meta name="issue-state"', f'{tag}<meta name="issue-state"', 1)


def inline(text: str) -> str:
    parts = re.split(r"`([^`]+)`", escape(text))
    return "".join(
        f"<code>{part}</code>" if i % 2 else re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        for i, part in enumerate(parts)
    )


def draft_text(path: Path) -> tuple[str, str]:
    """Title and body of a draft: headings, lists, checkboxes, code and paragraphs."""
    title, _, markdown = path.read_text().partition("\n")
    if not title.startswith("# "):
        sys.exit(f"{path.name} must start with '# <issue title>'")
    html = ""
    for i, block in enumerate(re.split(r"^```.*\n([\s\S]*?)^```$", markdown, flags=re.MULTILINE)):
        if i % 2:
            html += f"<pre><code>{escape(block)}</code></pre>"
            continue
        for part in re.split(r"\n\s*\n", block.strip()):
            if heading := re.fullmatch(r"(#{2,3}) (.+)", part):
                level = len(heading[1])
                html += f"<h{level}>{inline(heading[2])}</h{level}>"
            elif part.startswith("- "):
                items = [inline(item) for item in re.split(r"\n- ", part[2:])]
                tasks = ' class="contains-task-list"' if items[0].startswith("[ ] ") else ""
                items = [re.sub(r"^\[ \] ", '<input type="checkbox" disabled> ', item) for item in items]
                html += f"<ul{tasks}><li>{'</li><li>'.join(items)}</li></ul>"
            elif part:
                html += f"<p>{inline(part)}</p>"
    return title[2:].strip(), html


def describe(key: str, page: str, issue: dict | None, draft: Path | None = None) -> dict:
    match = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
    title = unescape(match[1]).strip() if match else key
    entry = {"key": key, "title": title, "url": "", "pr": meta(page, "issue-pr"), "number": meta(page, "issue-number"), "branch": meta(page, "issue-branch"), "body": None, "warning": ""}
    if draft:
        title, body = draft_text(draft)
        return entry | {"title": title, "body": body, "group": "draft"}
    if issue is None:
        return entry | {"group": "general"}

    closed = issue["state"] == "CLOSED"
    state = meta(page, "issue-state")
    if state not in ("proposal", "done"):
        state = "done" if closed else "proposal"
    warning = ""
    if closed and state != "done":
        warning = f"GitHub: closed; diagram: {GROUPS[state]}"
    # Nothing is done until GitHub closes the issue, whatever its page says
    if not closed and (state == "done" or entry["pr"]):
        state = "review"
    # GitHub only draws Mermaid on its own site, and the diagram tab already shows it
    body = re.sub(r'<section class="[^"]*js-render-needs-enrichment.*?</section>', "", issue["bodyHTML"], flags=re.DOTALL)
    return entry | {"title": issue["title"], "url": issue["url"], "body": body, "group": state, "warning": warning}


def render_link(entry: dict) -> str:
    number = f'<span class="num">#{entry["number"]}</span>' if entry["url"] else ""
    return f'<li><a class="i-{entry["group"]}" href="#{entry["key"]}">{number}<span>{escape(entry["title"])}</span></a></li>'


def render_view(entry: dict) -> str:
    key, title = entry["key"], escape(entry["title"])
    details = [f'<span class="state s-{entry["group"]}">{GROUPS[entry["group"]]}</span>']
    if entry["url"]:
        details.append(f'<a href="{escape(entry["url"])}" target="_blank" rel="noopener">Issue #{entry["number"]}</a>')
    if entry["pr"].startswith("https://"):
        details.append(f'<a href="{escape(entry["pr"])}" target="_blank" rel="noopener">PR</a>')
    if entry["branch"]:
        details.append(f'Branch <code>{escape(entry["branch"])}</code>')
    if entry["warning"]:
        details.append(f'<strong class="warning">Out of sync. {escape(entry["warning"])}</strong>')
    text_tab = text = ""
    if entry["body"] is not None:
        text_tab = f'<a href="#{key}/text">Text</a>'
        text = f'<div class="text" tabindex="0">{entry["body"] or "<p>This issue has no description.</p>"}</div>'
    return (
        f'<section id="v-{key}" data-issue="{escape(entry["number"])}" hidden><header><div><h1 tabindex="-1">{title}</h1>'
        f'<p>{" · ".join(details)}</p></div><nav class="tabs" aria-label="Views"><a href="#{key}">Diagram</a>{text_tab}'
        f'<a class="full" href="diagrams/{key}.html" target="_blank">Open in new tab</a></nav></header>'
        f'<iframe title="Diagram: {title}" data-src="diagrams/{key}.html"></iframe>{text}</section>'
    )


def build(root: Path) -> Path:
    folder = root / "issues"
    folder.mkdir(exist_ok=True)
    # Several agents can build at the same time
    with (folder / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return build_pages(root)


def build_pages(root: Path) -> Path:
    paths = {path.stem: path for path in (root / "issues" / "diagrams").glob("*.html")}
    if not paths:
        sys.exit("There are no diagrams in issues/diagrams")
    face = font_face()
    pages = {}
    for key, path in paths.items():
        page = path.read_text()
        if pending := sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", page))):
            sys.exit(f"{path.name} still has placeholders: {', '.join(pending)}")
        if FONT_MARK in page:
            page = page.replace(FONT_MARK, face)
            path.write_text(page)
        pages[key] = page

    numbers = {key: meta(page, "issue-number") for key, page in pages.items()}
    issues = fetch_issues(root, [number for number in numbers.values() if number])
    drafts = {key: path.with_suffix(".md") for key, path in paths.items() if NO_NUMBER in pages[key]}
    if missing := sorted(path.name for path in drafts.values() if not path.exists()):
        sys.exit(f"Drafts without their issue text: {', '.join(missing)}")
    entries = [describe(key, page, issues.get(numbers[key]), drafts.get(key)) for key, page in pages.items()]
    for entry in entries:
        if entry["branch"] and entry["group"] != "done" and not entry["warning"] and not branch_exists(root, entry["branch"]):
            entry["warning"] = f"Branch not found: {entry['branch']}"
    entries.sort(key=lambda e: (list(GROUPS).index(e["group"]), -int(e["number"]) if e["url"] else 0, e["title"]))

    nav = ""
    for group, label in GROUPS.items():
        if members := [render_link(e) for e in entries if e["group"] == group]:
            nav += (
                f'<details class="group" data-group="{group}" open><summary class="s-{group}"><h2>{label}</h2>'
                f'<span>{len(members)}</span></summary><ul>{"".join(members)}</ul></details>'
            )
    values = {
        "FONT": face,
        "REPO": escape(root.name),
        "UPDATED": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "NAV": nav,
        "VIEWS": "\n".join(render_view(e) for e in entries),
    }
    content = [values["NAV"], values["VIEWS"], *(pages[key] for key in sorted(pages))]
    values["VERSION"] = hashlib.sha256("".join(content).encode()).hexdigest()[:16]
    template = (HERE / "index.html").read_text()
    output = root / "issues" / "index.html"
    fresh = output.with_suffix(".tmp")
    fresh.write_text(re.sub(r"\{\{([A-Z]+)\}\}", lambda m: values[m[1]], template))
    fresh.replace(output)
    # An open page loads this file to know when to reload
    (root / "issues" / "version.js").write_text(f'latestVersion("{values["VERSION"]}");\n')
    for entry in entries:
        if entry["warning"]:
            print(f"#{entry['number']} {entry['warning']}", file=sys.stderr)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    created = commands.add_parser("new", help="create a page that keeps its name forever")
    created.add_argument("--issue", default="", help="number, if the issue already exists")
    commands.add_parser("build", help="build issues/index.html")
    linked = commands.add_parser("link", help="link the page of a draft to its published issue, and build")
    linked.add_argument("page")
    linked.add_argument("number")
    branched = commands.add_parser("branch", help="write or change the branch of a page, and build")
    branched.add_argument("page", help="page id or issue number")
    branched.add_argument("branch")
    commands.add_parser("list", help="show the issue, branch and title of each page")
    args = parser.parse_args()
    root = main_worktree()
    if args.command == "new":
        print(new(root, args.issue))
    elif args.command == "link":
        print(link(root, args.page, args.number))
    elif args.command == "branch":
        print(set_branch(root, args.page, args.branch))
    elif args.command == "list":
        print(list_pages(root))
    else:
        print(build(root))


if __name__ == "__main__":
    main()
