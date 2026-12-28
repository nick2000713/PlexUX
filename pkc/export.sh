#!/bin/bash
# export.sh <clone with the patched branch> <add-on> <original commit>: writes patches/<add-on> again, without private addresses
set -e
OUT=$(dirname "$(readlink -f "$0")")/patches/$2; rm -f "$OUT"/*.patch
git -C "$1" format-patch -q --zero-commit --no-signature -N -o "$OUT" "$3"..HEAD
sed -i -E 's/^From: PlexUX <.*>/From: PlexUX <plexux@example.invalid>/; /noreply|example.invalid/! s/^From: ([A-Za-z0-9-]+) <.*>/From: \1 <\1@users.noreply.github.com>/' "$OUT"/*.patch
! grep -l "\.pyc" "$OUT"/*.patch
