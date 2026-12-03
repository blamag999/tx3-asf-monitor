#!/bin/bash
set -Eeuo pipefail
umask 022
commit=$(git rev-parse --verify "${1:?Missing release commit}^{commit}")
tag=${2:?Missing release tag}
destination=$(realpath -- "${3:?Missing output directory}")
[[ -d "$destination" ]]
[[ "$tag" =~ ^(panel|recovery)-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})$ ]]
version_path=control-panel/VERSION
[[ "$tag" != recovery-v* ]] || version_path=recovery/VERSION
[[ "$(git show "$commit:$version_path")" == "$tag" ]]

case "$tag" in
    recovery-v*)
        git -c tar.umask=0022 archive --format=tar.gz --output="$destination/tx3-$tag.tar.gz" \
            "$commit" backup/ recovery/ docs/07-RECOVERY.md
        ;;
    panel-v1.2.1)
        git -c tar.umask=0022 archive --format=tar.gz --output="$destination/tx3-suite-$tag.tar.gz" \
            "$commit" control-panel/ backup/ recovery/ monitor/ docs/07-RECOVERY.md
        ;;
    panel-v1.2.2)
        bash recovery/package-panel-suite.sh "$commit" "$destination/tx3-control-$tag.tar.gz"
        ;;
    *)
        if [[ $(printf '%s\n' panel-v1.4.8 "$tag" | sort -V | tail -n1) == "$tag" ]]; then
            bash recovery/package-panel-suite.sh "$commit" "$destination/tx3-control-$tag.tar.gz" --unified
            exit
        fi
        stage=$(mktemp -d)
        trap 'rm -rf -- "$stage"' EXIT
        git -c tar.umask=0022 archive "$commit" control-panel/ monitor/ | tar -x -C "$stage"
        mkdir -p "$stage/control-panel/modules"
        mv "$stage/monitor" "$stage/control-panel/modules/monitor"
        tar -czf "$destination/tx3-control-$tag.tar.gz" -C "$stage" control-panel
        suite_paths=(tx3-install.sh control-panel/ backup/ recovery/ monitor/ extensions/home-server/ docs/07-RECOVERY.md)
        if git cat-file -e "$commit:asf/systemd" 2>/dev/null; then
            suite_paths+=(asf/systemd/)
        fi
        git -c tar.umask=0022 archive --format=tar.gz --output="$destination/tx3-suite-$tag.tar.gz" "$commit" "${suite_paths[@]}"
        ;;
esac
