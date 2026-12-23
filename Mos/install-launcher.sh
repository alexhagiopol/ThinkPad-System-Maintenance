#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
/usr/bin/python3 -I - "$(pwd -P)" <<'PY'
import sys
from pathlib import Path
import os

source = Path(sys.argv[1])
data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
application_id = "io.github.ThinkPadMaintenance.MosForUbuntu"
launcher = data / "applications" / f"{application_id}.desktop"
icon = data / "icons/hicolor/scalable/apps" / f"{application_id}.svg"
launcher.parent.mkdir(parents=True, exist_ok=True)
icon.parent.mkdir(parents=True, exist_ok=True)
# A path in Desktop Entry Exec needs quoting and escapes at both parse layers.
path = str(source / "app.py")
if any(char in path for char in '"\\\n\r$`%'):
    raise SystemExit("The project path contains unsupported desktop launcher characters.")
launcher.write_text(f"""[Desktop Entry]
Type=Application
Name=Mos
Comment=Adjust touchpad and mouse wheel scrolling
Exec=/usr/bin/python3 -I "{path}"
Icon={application_id}
Terminal=false
Categories=Settings;DesktopSettings;
""")
icon.write_bytes((source / "icon.svg").read_bytes())
print(launcher)
PY
