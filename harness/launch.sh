#!/bin/sh
set -eu

entry=${0##*/}
script=$0
while [ -L "$script" ]; do
    target=$(readlink "$script")
    case "$target" in
        /*) script=$target ;;
        *) script=$(dirname "$script")/$target ;;
    esac
done
root=$(CDPATH='' cd -- "$(dirname "$script")" && pwd -P)
python="$root/runtime/bootstrap/python3"
[ -x "$python" ] || python=python3
AI_HARNESS_ENTRY=$entry exec "$python" "$root/harness.py" "$@"
