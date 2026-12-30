#!/usr/bin/env python3
"""Create issue diagrams and build the page that browses them."""

import argparse
import base64
import json
import re
import subprocess
import sys
from datetime import datetime
from html import escape, unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT_MARK = "/*FONT*/"
EXCLUDE = "/issues/"
GROUPS = {
    "done": "Done",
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


def new(root: Path, key: str) -> Path:
    if not re.fullmatch(r"[1-9]\d*|draft-[a-z0-9-]+", key):
        sys.exit("Use an issue number or draft-<topic>")
    path = root / "issues" / "diagrams" / f"{key}.html"
    if path.exists():
        sys.exit(f"Already exists: {path}")
    sync_ignore(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((HERE / "diagram.html").read_text().replace("{{SLUG}}", f"issue-{key}"))
    return path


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


def describe(key: str, page: str, issue: dict | None) -> dict:
    match = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
    title = unescape(match[1]).strip() if match else key
    entry = {"key": key, "title": title, "url": "", "pr": meta(page, "issue-pr"), "body": None, "warning": ""}
    if issue is None:
        return entry | {"group": "draft" if key.startswith("draft-") else "general"}

    closed = issue["state"] == "CLOSED"
    state = meta(page, "issue-state")
    if state not in ("proposal", "done"):
        state = "done" if closed else "proposal"
    warning = ""
    if closed != (state == "done"):
        warning = f"GitHub: {'closed' if closed else 'open'}; diagram: {GROUPS[state]}"
    # GitHub only draws Mermaid on its own site, and the diagram tab already shows it
    body = re.sub(r'<section class="[^"]*js-render-needs-enrichment.*?</section>', "", issue["bodyHTML"], flags=re.DOTALL)
    return entry | {"title": issue["title"], "url": issue["url"], "body": body, "group": state, "warning": warning}


def render_link(entry: dict) -> str:
    number = f'<span class="num">#{entry["key"]}</span>' if entry["url"] else ""
    return f'<li><a href="#{entry["key"]}">{number}<span>{escape(entry["title"])}</span></a></li>'


def render_view(entry: dict) -> str:
    key, title = entry["key"], escape(entry["title"])
    details = [GROUPS[entry["group"]]]
    if entry["url"]:
        details.append(f'<a href="{escape(entry["url"])}" target="_blank" rel="noopener">Issue #{key}</a>')
    if entry["pr"].startswith("https://"):
        details.append(f'<a href="{escape(entry["pr"])}" target="_blank" rel="noopener">PR</a>')
    if entry["warning"]:
        details.append(f'<strong class="warning">Out of sync. {escape(entry["warning"])}</strong>')
    text_tab = text = ""
    if entry["body"] is not None:
        text_tab = f'<a href="#{key}/text">Text</a>'
        text = f'<div class="text" tabindex="0">{entry["body"] or "<p>This issue has no description.</p>"}</div>'
    return (
        f'<section id="v-{key}" hidden><header><div><h1 tabindex="-1">{title}</h1>'
        f'<p>{" · ".join(details)}</p></div><nav class="tabs" aria-label="Views"><a href="#{key}">Diagram</a>{text_tab}'
        f'<a class="full" href="diagrams/{key}.html" target="_blank">Open in new tab</a></nav></header>'
        f'<iframe title="Diagram: {title}" data-src="diagrams/{key}.html"></iframe>{text}</section>'
    )


def build(root: Path) -> Path:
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

    issues = fetch_issues(root, [key for key in pages if key.isdigit()])
    entries = [describe(key, page, issues.get(key)) for key, page in pages.items()]
    entries.sort(key=lambda e: (list(GROUPS).index(e["group"]), -int(e["key"]) if e["url"] else 0, e["title"]))

    nav = ""
    for group, label in GROUPS.items():
        if members := [render_link(e) for e in entries if e["group"] == group]:
            nav += f'<div class="group"><h2>{label}</h2><ul>{"".join(members)}</ul></div>'
    values = {
        "FONT": face,
        "REPO": escape(root.name),
        "UPDATED": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "NAV": nav,
        "VIEWS": "\n".join(render_view(e) for e in entries),
    }
    template = (HERE / "index.html").read_text()
    output = root / "issues" / "index.html"
    output.write_text(re.sub(r"\{\{([A-Z]+)\}\}", lambda m: values[m[1]], template))
    for entry in entries:
        if entry["warning"]:
            print(f"#{entry['key']} {entry['warning']}", file=sys.stderr)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("new", help="create a diagram from the template").add_argument("key")
    commands.add_parser("build", help="build issues/index.html")
    args = parser.parse_args()
    root = main_worktree()
    print(new(root, args.key) if args.command == "new" else build(root))


if __name__ == "__main__":
    main()
