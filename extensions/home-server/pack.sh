#!/bin/bash
set -Eeuo pipefail
cd -- "$(dirname -- "$0")/../.."
head=$(git rev-parse HEAD)
[[ -z $(git status --porcelain) ]] || { echo 'Dirty tree; commit first' >&2; exit 1; }
[[ $(git branch --show-current) == feature/tx3-home-server ]] || { echo 'Use extension branch' >&2; exit 1; }
out=${1:?Specify absolute output tar.gz outside repository}
[[ $out == /* && ! -e $out ]]
git -c core.autocrlf=false archive --format=tar.gz --prefix=tx3-home-server/ --output="$out" "$head:extensions/home-server"
sha256sum "$out"
printf 'Source commit: %s\n' "$head"
