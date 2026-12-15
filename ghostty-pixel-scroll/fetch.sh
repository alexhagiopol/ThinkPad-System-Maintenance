#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p inputs
cd inputs
version=1.3.0~us1-0ubuntu1.2
archive=https://us.archive.ubuntu.com/ubuntu/pool/universe/g/ghostty
source_file="ghostty_${version}.dsc"
curl --fail --location --output "$source_file" "$archive/$source_file"
printf '%s  %s\n' \
    03ec2015866a1819a025ef5ab5086121f6898b918f46f552fe5b5e0e52baa8f5 "$source_file" |
    sha256sum --check -
python3 - "$source_file" "$archive" <<'PY'
from hashlib import file_digest
from pathlib import Path
import re
import subprocess
import sys

descriptor, archive = sys.argv[1:]
text = Path(descriptor).read_text()
assert re.search(r"(?m)^Source: ghostty$", text)
assert re.search(r"(?m)^Version: 1\.3\.0~us1-0ubuntu1\.2$", text)
checksums = re.search(r"(?m)^Checksums-Sha256:\n((?:[ \t].+\n)+)", text)
if checksums is None:
    raise SystemExit("The Ubuntu source descriptor lacks SHA-256 checksums.")
for entry in checksums[1].splitlines():
    expected, size, name = entry.split()
    if not re.fullmatch(r"ghostty_[A-Za-z0-9.+~_-]+\.tar\.(?:gz|xz|zst|bz2)", name):
        raise SystemExit(f"Unexpected source artifact {name}")
    temp = Path(name + ".partial")
    subprocess.run(["curl", "--fail", "--location", "--output", str(temp), f"{archive}/{name}"], check=True)
    with temp.open("rb") as handle:
        actual = file_digest(handle, "sha256").hexdigest()
    if actual != expected or temp.stat().st_size != int(size):
        raise SystemExit(f"Source archive verification failed for {name}")
    temp.replace(name)
    print(f"{name}: checksum matches the source descriptor")
PY
if [[ ! -d fork/.git ]]; then
    git clone --depth 1 https://github.com/parkers0405/ghostty-pixel-scroll.git fork
fi
git -C fork rev-parse HEAD
