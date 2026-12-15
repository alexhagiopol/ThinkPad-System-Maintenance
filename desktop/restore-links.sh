#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
mode=${1:---check}
case "$mode" in
    --check|--apply) ;;
    *) printf 'Use --check or --apply.\n' >&2; exit 2 ;;
esac

backup=''
result=0
while IFS=$'\t' read -r installed source; do
    installed="$HOME/$installed"
    source="$project/$source"
    if [[ -L "$installed" && "$installed" -ef "$source" ]]; then continue; fi
    if [[ "$mode" == --check ]]; then
        printf 'Expected %s to link to %s\n' "$installed" "$source" >&2
        result=1
        continue
    fi
    if [[ ! -f "$source" || -d "$installed" ]]; then
        printf 'Cannot link %s to %s\n' "$installed" "$source" >&2
        exit 1
    fi
    if [[ -e "$installed" || -L "$installed" ]]; then
        if [[ -z "$backup" ]]; then
            backup=$(mktemp -d "$HOME/.thinkpad-settings-backup.XXXXXX")
            printf 'Saving replaced entries under %s\n' "$backup"
        fi
        saved="$backup/${installed#"$HOME"/}"
        mkdir -p -- "$(dirname -- "$saved")"
        cp -a -- "$installed" "$saved"
    fi
    mkdir -p -- "$(dirname -- "$installed")"
    ln -sfnT -- "$source" "$installed"
    test "$installed" -ef "$source"
done < "$project/desktop/links.tsv"
exit "$result"
