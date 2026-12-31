"""Check the Winamp inventory and optionally export a portable copy on stdout."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BASE = "https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/"
STATES = ("Available", "Linux", "Partial", "Missing", "Unverified")
PLANS = ("Keep", "First", "Next", "Later", "Study", "Archive")
FIELDS = (
    "ID",
    "Area",
    "Section",
    "Winamp behavior",
    "LinuxWinamp 0.2.0",
    "Status",
    "Plan",
    "Acceptance check",
    "Guide",
)


def anchor(text):
    return re.sub(r"[^\w -]", "", text.lower()).replace(" ", "-")


def plain(text):
    return re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text).replace("`", "")


def check_links(path, source):
    for url in re.findall(r"\]\(([^)]+)\)", source):
        if url.startswith("https://"):
            continue
        rel, _, target = url.partition("#")
        dest = (path.parent / rel).resolve() if rel else path
        if not dest.is_relative_to(PROJECT) or not dest.is_file():
            raise ValueError(f"{path.name} references a missing file {url}")
        if target:
            headings = re.findall(r"^#+ (.+)$", dest.read_text(encoding="utf-8"), re.MULTILINE)
            if target not in {anchor(heading) for heading in headings}:
                raise ValueError(f"{path.name} references a missing section {url}")


def check_counts(summary, label, rows):
    counts = [len(rows), *(sum(item["Status"] == state for item in rows) for state in STATES)]
    expected = "| " + label + " | " + " | ".join(map(str, counts)) + " |"
    if expected not in summary.splitlines():
        raise ValueError(f"Check summary counts for {label}. Expected {expected}")


def inventory():
    files = {path.name: path.read_text(encoding="utf-8") for path in HERE.glob("*.md")}
    for name, source in files.items():
        check_links(HERE / name, source)
    index = files.pop("README.md")
    files.pop("shortcuts.md")
    files.pop("window-preview.md")
    files.pop("modern-silver.md")
    files.pop("roadmap.md")
    topics = re.findall(r"^\| (\[.+?\]\(([\w-]+\.md)\)) \| \d+ \|", index, re.MULTILINE)
    if {name for _, name in topics} != files.keys():
        raise ValueError("The index and feature documents disagree")
    catalog = []
    seen = set()
    for label, name in topics:
        title = files[name].splitlines()[0].removeprefix("# ")
        if label != f"[{title}]({name})":
            raise ValueError(f"Check title for {name}")
        rows = []
        section = ""
        in_inventory = False
        for number, line in enumerate(files[name].splitlines(), 1):
            if line.startswith("## "):
                section = line[3:]
            # Guides also contain ordinary tables, e.g. the live visualization styles.
            if not line.startswith("| "):
                in_inventory = False
                continue
            if line.startswith("| ID |"):
                in_inventory = True
                continue
            if not in_inventory or line.startswith("| --- |"):
                continue
            fields = line.removeprefix("| ").removesuffix(" |").split(" | ")
            if not section or len(fields) != 6 or not all(fields) or not line.endswith(" |"):
                raise ValueError(f"Malformed row in {name}, line {number}")
            key, behavior, current, status, plan, test = fields
            if key in seen or not re.fullmatch(r"[A-Z]+-\d{2,}", key):
                raise ValueError(f"Invalid or duplicate ID {key} in {name}")
            if status not in STATES or plan not in PLANS:
                raise ValueError(f"Unexpected status or plan for {key}")
            seen.add(key)
            link = BASE + name + "#" + anchor(section)
            values = key, title, section, behavior, current, status, plan, test, link
            rows.append(dict(zip(FIELDS, map(plain, values), strict=True)))
        check_counts(index, label, rows)
        catalog.extend(rows)
    check_counts(index, "**Total**", catalog)
    plans = Counter(item["Plan"] for item in catalog)
    for plan in PLANS:
        if f"| {plan} | {plans[plan]} | " not in index:
            raise ValueError(f"Check the {plan} count in README.md")
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument("--csv", action="store_true", help="write the inventory as CSV")
    fmt.add_argument("--html", action="store_true", help="write a self-contained searchable page")
    args = parser.parse_args()
    try:
        rows = inventory()
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.csv:
        writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    elif args.html:
        template = (HERE / "catalog.html").read_text(encoding="utf-8")
        data = json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
        print(template.replace("/*INVENTORY*/[]", data), end="")
    else:
        print(f"Checked {len(rows)} unique entries, local links, topic counts and plan totals.")


if __name__ == "__main__":
    main()
