#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p inputs
cd inputs
version=1.3.0~us1-0ubuntu1.2
archive=https://us.archive.ubuntu.com/ubuntu/pool/universe/g/ghostty
source_file="ghostty_${version}.dsc"
checksum=03ec2015866a1819a025ef5ab5086121f6898b918f46f552fe5b5e0e52baa8f5
if [[ ! -f $source_file ]] || ! printf '%s  %s\n' "$checksum" "$source_file" | sha256sum --status --check -; then
    temporary=$(mktemp .ghostty-descriptor.XXXXXX)
    trap 'rm -f -- "$temporary"' EXIT
    curl --fail --location --output "$temporary" "$archive/$source_file"
    printf '%s  %s\n' "$checksum" "$temporary" | sha256sum --check -
    mv -fT -- "$temporary" "$source_file"
fi
python3 - "$source_file" "$archive" <<'PY'
from hashlib import file_digest
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

def verified(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest() == digest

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
    target = Path(name)
    if not verified(target, int(size), expected):
        with NamedTemporaryFile(dir=".", prefix=".ghostty-source-", delete=False) as staged:
            temp = Path(staged.name)
        try:
            subprocess.run(["curl", "--fail", "--location", "--output", str(temp), f"{archive}/{name}"], check=True)
            if not verified(temp, int(size), expected):
                raise SystemExit(f"Source archive verification failed for {name}")
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    print(f"{name}: checksum matches the source descriptor")
PY
if [[ ! -e fork/.git ]]; then
    git submodule update --init -- fork
fi
git -C fork rev-parse HEAD
