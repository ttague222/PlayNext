"""
One-off catalog fix, 2026-12-18: remove Haunted Chocolatier.

The record says year 2025 and links Steam app 2262350, but that app is
"Rikua Demo" (which is why the gamer quiz showed another game's cover), and
Haunted Chocolatier has no store page anywhere yet: it is unreleased. The
catalog only recommends games people can play tonight, so the record goes.
Add it back as a normal new record once it ships.

The deleted id is tombstoned in deleted_game_ids.json. No seed file in
games_data/ carries it, so nothing re-adds it.

Pre-write document: catalog_fix_2026_12_18_haunted_chocolatier_backup.json
(same folder). Refuses to write if the record changed since the 2026-12-18
review (Steam link no longer app 2262350).

    python scripts/fix_haunted_chocolatier_2026_12.py           # dry run, read only
    python scripts/fix_haunted_chocolatier_2026_12.py --apply   # backup, delete, tombstone

Undo: re-create the document from the backup's "document" fields
(PATCH to the same id with every field).
"""

import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://firestore.googleapis.com/v1/projects/playnxt-1a2c6/databases/(default)/documents/games"
DROP = "haunted-chocolatier"
WRONG_STEAM = "store.steampowered.com/app/2262350/"
SCRIPT_DIR = Path(__file__).parent
BACKUP = SCRIPT_DIR / "catalog_fix_2026_12_18_haunted_chocolatier_backup.json"
TOMBSTONES = SCRIPT_DIR / "deleted_game_ids.json"


def main():
    apply = "--apply" in sys.argv[1:]
    gcloud = shutil.which("gcloud") or "gcloud"
    token = subprocess.run(
        [gcloud, "auth", "print-access-token"], capture_output=True, text=True, check=True
    ).stdout.strip()
    headers = {"Authorization": f"Bearer {token}"}

    try:
        doc = json.load(urllib.request.urlopen(urllib.request.Request(f"{BASE}/{DROP}", headers=headers)))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise SystemExit(f"{DROP} is already gone; nothing to do.")
        raise

    fields = doc["fields"]
    steam = fields.get("store_links", {}).get("mapValue", {}).get("fields", {}).get("steam", {}).get("stringValue", "")
    title = fields.get("title", {}).get("stringValue")
    if title != "Haunted Chocolatier" or WRONG_STEAM not in steam:
        raise SystemExit(f"Record changed since the review (title={title!r}, steam={steam!r}); not writing.")

    print(f"{DROP}: title={title!r}, steam={steam}")
    if not apply:
        print("Dry run. Re-run with --apply to back up, delete and tombstone.")
        return

    BACKUP.write_text(json.dumps({"taken_at": datetime.now(timezone.utc).isoformat(),
                                  "document": doc}, indent=1), encoding="utf-8")
    # Delete only the exact version we just checked.
    url = f"{BASE}/{DROP}?currentDocument.updateTime={doc['updateTime']}"
    urllib.request.urlopen(urllib.request.Request(url, method="DELETE", headers=headers))
    print(f"Deleted {DROP} (backup: {BACKUP.name})")

    tombs = json.loads(TOMBSTONES.read_text(encoding="utf-8"))
    if DROP not in tombs:
        TOMBSTONES.write_text(json.dumps(sorted(tombs + [DROP]), indent=1) + "\n", encoding="utf-8")
        print(f"Tombstoned {DROP} in {TOMBSTONES.name}")


if __name__ == "__main__":
    main()
