# Notion Page Inventory

A single Python script that lists the Notion pages one person created in one workspace and writes the list to a CSV file.

### What It Does

- Reads from Notion through the official API. It never writes, edits, moves, or deletes anything.
- Searches every page that your Notion connection can see.
- Keeps only the pages that one person created.
- Skips database rows by default. Pass `--include-database-rows` to keep them.
- Writes one CSV row per page with these columns: `title`, `url`, `created`, `last_edited`, `parent_type`, `parent_title`, and `page_id`.
- Sorts rows by creation date, newest first.
- Adds a leading apostrophe to any title that starts with `=`, `+`, `-`, or `@`. This stops Excel and Google Sheets from running the title as a formula.
- Prints the workspace name so you can confirm you ran it against the right workspace.
- Retries automatically when Notion rate-limits the requests.
- Runs on the Python standard library. It needs no installs.

### What It Does Not Do

- It does not read page content. It reads titles, dates, parents, and URLs only.
- It does not see pages that you have not shared with the connection. A new connection sees zero pages until you grant access.
- It does not cover more than one workspace per run. Each key belongs to one workspace.
- It does not guarantee a complete list. The Notion search API can omit recent or unindexed pages, so treat the result as close to complete.
- It does not know which user you are in every case. The script first tries the connection owner. In testing, Notion did not return an owner for the connection used, so the script fell back to the most frequent creator among the pages it found. In a shared workspace, someone else may create more pages than you. Pass `--creator USER_ID` to override the guess. The script prints which method it used.
- It does not sync, schedule, or update anything. Each run produces a fresh snapshot.
- It does not export to Google Sheets, Notion databases, or any other service. The CSV is the only output.
- It does not store or print your API key.
- It does not send your data anywhere except to Notion's own API. It makes no other network calls.
- It does not test the Trash or archived pages. Behavior for those pages is unknown.
- It does not fill in the parent title when the parent page is invisible to the connection. That column stays blank.

### Setup

1. In the workspace you want to inventory, create a connection at https://app.notion.com/developers/connections.
2. Open the connection's Content access tab and grant it access to your pages. Selecting a top-level page covers its children.
3. Copy the connection's API key.
4. Save the key to a file that only you can read, outside any git repo. For example:

```
(umask 077; pbpaste > ~/secrets/notion_myworkspace_key.txt)
```

5. Never paste the key into the script, and never commit the key file.

### Usage

```
python3 notion-page-inventory.py --key ~/secrets/notion_myworkspace_key.txt
```

The script writes `notion-page-inventory-<workspace>-<date>.csv` to the current folder.

| Flag | Purpose |
|---|---|
| `--key PATH` | Path to the file that holds the API key. In a terminal, the script prompts for it when you omit the flag. |
| `--out PATH` | CSV output path. |
| `--creator USER_ID` | Notion user ID whose pages to keep. Overrides the automatic guess. |
| `--include-database-rows` | Keep pages whose parent is a database. |

Run it against another workspace by creating a separate connection there and passing that connection's key file.

### Privacy

The CSV contains your page titles and URLs. Treat it as private. Do not commit it to a public repo.

### Requirements

Python 3. Tested on Python 3.15 against Notion API version 2022-06-28.

### License

MIT. See `LICENSE`.
