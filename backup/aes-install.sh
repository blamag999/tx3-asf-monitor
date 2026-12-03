#!/bin/bash
# Provision one immutable, versioned backup Python environment.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
directory=/opt/tx3-backup-aes
runtime="$directory/pyzipper-0.4.0-pycryptodomex-3.24.2"
requirements=$(dirname -- "$0")/aes-requirements.txt
if [[ ${1:-} == --path ]]; then
    printf '%s\n' "$runtime/bin/python"
    exit 0
fi
[[ $# == 0 ]]
install -d -o root -g root -m 700 "$directory"
[[ -d $directory && ! -L $directory && -O $directory ]]
exec 8>"$directory/.install.lock"
flock -w 60 8
verify_dependencies() {
    "$1" -I -c 'from importlib.metadata import version; assert version("pyzipper") == "0.4.0"; assert version("pycryptodomex") == "3.24.2"; import pyzipper'
}
if [[ -d $runtime && ! -L $runtime && -O $runtime ]]; then
    verify_dependencies "$runtime/bin/python"
    exit 0
fi
[[ ! -e $runtime && ! -L $runtime ]]
pending=$(mktemp -d "$directory/.pending.XXXXXX")
trap 'rm -rf -- "$pending"' EXIT
python3 -m venv --copies "$pending"
"$pending/bin/python" -I -m pip --isolated install --disable-pip-version-check \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r "$requirements"
verify_dependencies "$pending/bin/python"
mv -T -- "$pending" "$runtime"
verify_dependencies "$runtime/bin/python"
