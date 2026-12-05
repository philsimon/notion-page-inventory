#!/usr/bin/env python3
"""Write a CSV inventory of the Notion pages one person created.

Each Notion connection (API key) belongs to exactly one workspace and sees only
the pages shared with it. Use one key file per workspace.

Usage:
    python3 notion-page-inventory.py --key ~/secrets/notion_key.txt
    python3 notion-page-inventory.py --key KEYFILE --creator USER_ID --out report.csv
    python3 notion-page-inventory.py    # prompts for the key file in a terminal

Database rows are excluded unless you pass --include-database-rows.
The script only reads from Notion. It never prints the key.
"""

import argparse
import collections
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"
DEFAULT_OUT_DIR = Path.cwd()


def call(key, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{API}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {key}",
            "Notion-Version": VERSION,
            "Content-Type": "application/json",
        },
    )
    for _ in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code == 429:
                time.sleep(int(err.headers.get("Retry-After", "2")))
                continue
            raise SystemExit(f"Notion returned HTTP {err.code} for {path}")
    raise SystemExit(f"Gave up on {path} after repeated rate limits")


def fetch_pages(key):
    pages, cursor = [], None
    while True:
        body = {"page_size": 100, "filter": {"property": "object", "value": "page"}}
        if cursor:
            body["start_cursor"] = cursor
        result = call(key, "POST", "/search", body)
        pages.extend(result["results"])
        print(f"  fetched {len(pages)} pages", file=sys.stderr)
        if not result.get("has_more"):
            return pages
        cursor = result["next_cursor"]
        time.sleep(0.35)


def page_title(page):
    for prop in page["properties"].values():
        if prop["type"] == "title":
            return "".join(t["plain_text"] for t in prop["title"]).strip()
    return ""


def safe_cell(text):
    """Stop spreadsheet apps from running a title that starts like a formula."""
    if text and text[0] in "=+-@\t\r":
        return "'" + text
    return text


def pick_creator(key, candidates):
    """Return (user_id, how). Try the connection owner, then the top creator."""
    me = call(key, "GET", "/users/me")
    owner = (me.get("bot") or {}).get("owner", {})
    owner_id = (owner.get("user") or {}).get("id")
    if owner.get("type") == "user" and owner_id:
        return owner_id, "connection owner"
    counts = collections.Counter(p["created_by"]["id"] for p in candidates)
    if not counts:
        return None, "none found"
    return counts.most_common(1)[0][0], "most frequent creator (check this)"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key", help="Path to a file holding the Notion API key")
    ap.add_argument("--out", help="CSV output path")
    ap.add_argument("--creator", help="Notion user ID whose pages to keep")
    ap.add_argument(
        "--include-database-rows",
        action="store_true",
        help="Keep pages whose parent is a database",
    )
    args = ap.parse_args()

    key_path = args.key
    if not key_path:
        if not sys.stdin.isatty():
            raise SystemExit("Pass --key, or run in a terminal to be prompted.")
        key_path = input("Path to the Notion key file: ").strip()
    key_path = Path(key_path).expanduser()
    if not key_path.is_file():
        raise SystemExit(f"Key file not found: {key_path}")
    key = key_path.read_text().strip()

    me = call(key, "GET", "/users/me")
    workspace = (me.get("bot") or {}).get("workspace_name") or "unknown"
    print(f"Workspace: {workspace}", file=sys.stderr)

    all_pages = fetch_pages(key)
    if not all_pages:
        raise SystemExit(
            "The connection sees zero pages. Grant it access under Content access."
        )

    candidates = [
        p
        for p in all_pages
        if args.include_database_rows or p["parent"]["type"] != "database_id"
    ]
    if args.creator:
        creator, how = args.creator, "--creator flag"
    else:
        creator, how = pick_creator(key, candidates)
    print(f"Creator: {creator} ({how})", file=sys.stderr)

    titles = {p["id"]: page_title(p) for p in all_pages}
    rows = []
    for p in candidates:
        if p["created_by"]["id"] != creator:
            continue
        parent = p["parent"]
        parent_id = None if parent["type"] == "workspace" else parent.get(parent["type"])
        rows.append(
            {
                "title": safe_cell(page_title(p)) or "(untitled)",
                "url": p["url"],
                "created": p["created_time"][:10],
                "last_edited": p["last_edited_time"][:10],
                "parent_type": parent["type"],
                "parent_title": (
                    "(workspace root)"
                    if parent_id is None
                    else safe_cell(titles.get(parent_id, ""))
                ),
                "page_id": p["id"],
            }
        )
    rows.sort(key=lambda r: r["created"], reverse=True)
    if not rows:
        raise SystemExit("No pages matched that creator. Try --creator.")

    if args.out:
        out = Path(args.out).expanduser()
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", workspace.lower()).strip("-") or "workspace"
        out = DEFAULT_OUT_DIR / f"notion-page-inventory-{slug}-{date.today()}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"Saw {len(all_pages)} pages, kept {len(rows)}. Wrote {out}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
