#!/bin/sh
# Installs Nexus's systemd units with your user and your Nexus folder filled in (the files in deploy/ use the
# placeholders User=nexus and /opt/nexus). A .timer or .path next to a service is installed with it.
#
# Usage, in the Nexus folder:
#   sudo deploy/install-services.sh nexus                      # the web app
#   sudo deploy/install-services.sh nexus-worker nexus-self-update nexus-vrfkit-update
# Then: sudo systemctl enable --now nexus   (or the .timer, see the top of each file)
#
# NEXUS_USER  the user it runs as   (default: who ran sudo)
# NEXUS_DIR   the Nexus folder       (default: the folder this script is in, one level up)
set -eu

here=$(cd "$(dirname "$0")/.." && pwd)
dir=${NEXUS_DIR:-$here}
user=${NEXUS_USER:-${SUDO_USER:-$(id -un)}}
[ "$(id -u)" -eq 0 ] || { echo "run it with sudo" >&2; exit 1; }
id "$user" >/dev/null 2>&1 || { echo "no such user: $user" >&2; exit 1; }
[ -x "$dir/.venv/bin/nexus" ] || { echo "no $dir/.venv/bin/nexus: install Nexus there first (docs/install.md)" >&2; exit 1; }
group=$(id -gn "$user")
[ $# -gt 0 ] || set -- nexus

for name in "$@"; do
  name=${name%.service}
  src="$here/deploy/$name.service"
  [ -f "$src" ] || { echo "no such service: deploy/$name.service" >&2; exit 1; }
  sed -e "/are placeholders: installing by hand/d" -e "s|/opt/nexus|$dir|g" -e "s|^User=nexus\$|User=$user|" -e "s|^Group=nexus\$|Group=$group|" \
      "$src" > "/etc/systemd/system/$name.service"
  echo "installed $name.service  (user $user, folder $dir)"
  for extra in timer path; do                         # a .timer / .path next to a service goes with it
    if [ -f "$here/deploy/$name.$extra" ]; then
      sed -e "s|/opt/nexus|$dir|g" "$here/deploy/$name.$extra" > "/etc/systemd/system/$name.$extra"
      echo "installed $name.$extra"
    fi
  done
done
systemctl daemon-reload
