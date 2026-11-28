"""Copy existing local V2 credentials and data into a new V2.2 folder. Never print secrets."""

import argparse, shutil, sqlite3, json
from pathlib import Path

p = argparse.ArgumentParser(
    description="Stop the old dashboard first. Existing destination data is never overwritten."
)
p.add_argument("--from", dest="source", required=True, type=Path)
a = p.parse_args()
src = a.source.resolve()
dest = Path(__file__).resolve().parents[1]
if src == dest or not (src / "app.py").exists():
    raise SystemExit("Select the OLD project folder containing app.py.")
if (dest / "data").exists() or (dest / "artifacts").exists():
    raise SystemExit(
        "Destination already has data/models. Use a fresh V2.2 folder; nothing was changed."
    )
if (src / ".env").exists():
    if (dest / ".env").exists():
        raise SystemExit(
            "Destination already has private settings. Nothing was changed."
        )
    shutil.copy2(src / ".env", dest / ".env")
for folder in ("data", "artifacts"):
    if (src / folder).exists():
        shutil.copytree(
            src / folder,
            dest / folder,
            ignore=shutil.ignore_patterns("*.sqlite", "*.sqlite-wal", "*.sqlite-shm"),
        )
old = src / "data/atlas_v2.sqlite"
if old.exists():
    (dest / "data").mkdir(exist_ok=True)
    with sqlite3.connect(str(old)) as a, sqlite3.connect(
        str(dest / "data/atlas_v2.sqlite")
    ) as b:
        a.backup(b)
old_config, new_config = src / "v2_config.json", dest / "v2_config.json"
if old_config.exists() and new_config.exists():
    old_values = json.loads(old_config.read_text(encoding="utf-8"))
    new_values = json.loads(new_config.read_text(encoding="utf-8"))
    for key in new_values:
        if key != "version" and key in old_values:
            new_values[key] = old_values[key]
    new_config.write_text(json.dumps(new_values, indent=2) + "\n", encoding="utf-8")
print(
    "Copied local settings, data and model history. No keys were displayed. The old folder is unchanged."
)
print(
    "Now run scripts/setup_windows.ps1 -SkipKeys to install V2.2 and train its models."
)
