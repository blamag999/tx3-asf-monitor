#!/bin/sh
set -eu
p=/etc/tmpfiles.d/journal-nocow.conf
state=/var/lib/tx3-system-optimization/journal-nocow-owned
case "${1:-}" in
 status)
   if [ -f "$state" ] && [ -L "$p" ]; then
     echo "state=applied"
   elif [ -e "$p" ] || [ -L "$p" ]; then
     echo "state=unmanaged"
   else
     echo "state=not_applied"
   fi
   exit 0 ;;
 apply|rollback) ;;
 *) echo "Usage: sh tx3-journal-nocow.sh status|apply|rollback" >&2; exit 2 ;;
esac
[ "$(id -u)" = 0 ] || exit 1
case "$1" in
 apply)
   [ -L /var/log/journal ] &&
   [ "$(readlink -f /var/log/journal)" = /var/log.hdd/journal ] &&
   [ "$(findmnt -n -o FSTYPE -T /var/log.hdd/journal)" = ext4 ] || { echo "Unsupported journal layout" >&2; exit 1; }
   if [ -e "$p" ] || [ -L "$p" ]; then
     [ -L "$p" ] && [ "$(readlink "$p")" = /dev/null ] || { echo "Conflicting override" >&2; exit 1; }
     echo "Already configured; preserving existing ownership"; exit 0
   fi
   [ ! -e "$state" ] && [ ! -L "$state" ] || { echo "Stale ownership marker; inspect manually" >&2; exit 1; }
   install -d -m 700 /var/lib/tx3-system-optimization
   install -d -m 755 /etc/tmpfiles.d
   ln -s /dev/null "$p"
   if ! (umask 077; set -C; printf '%s\n' "$(stat -c '%d:%i' "$p")" > "$state"); then
     rm -- "$p"; exit 1
   fi ;;
 rollback)
   [ -f "$state" ] && [ ! -L "$state" ] || { echo "No installer ownership; unchanged"; exit 0; }
   [ -L "$p" ] && [ "$(readlink "$p")" = /dev/null ] &&
   [ "$(cat "$state")" = "$(stat -c '%d:%i' "$p")" ] || { echo "Override changed; refusing rollback" >&2; exit 1; }
   rm -- "$p"
   rm -- "$state" ;;
esac
