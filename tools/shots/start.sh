#!/bin/bash
# Render the lab's disposable desktop job with a 4K virtual monitor before GNOME starts.
set -euo pipefail
lab=${LAB:?Set LAB to the lab checkout}
name=${1:?Supply a unique job name}
version=${2:?Supply the published version without v}
digest=$(gh release view "v$version" -R putgd/put.gd-desktop --json assets \
  -q ".assets[] | select(.name==\"putgd-$version-fedora44-x86_64.rpm\") | .digest")
[[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
helm template "$name" "$lab/charts/desktop" \
  --set-string image="$(jq -r .desktops.gnome44.image "$lab/lab.json")" \
  --set-string putgd="putgd:$version-fedora44" --set minutes=180 \
  --set-string "test=$(printf '#!/bin/sh\nsleep 10800')" |
sed '/^        - name: desktop$/a\
          command: ["/bin/sh", "-ec"]\
          args:\
            - |\
              sed -i s/1920x1080/3840x2160/ /etc/systemd/user/org.gnome.Shell@.service.d/monitor.conf\
              until test -f /site-ready; do sleep 1; done\
              exec /usr/local/sbin/lab-init' |
kubectl -n runs create -f -
kubectl -n runs wait --for=jsonpath='{.status.phase}'=Running pod -l app="$name" --timeout=120s
printf '%s  %s\n' "${digest#sha256:}" "/putgd/putgd-$version-fedora44-x86_64.rpm" | kubectl -n runs exec -i job/"$name" -- sha256sum -c -
kubectl -n runs exec -i job/"$name" -- sh -ec '
  dir=/usr/share/gnome-shell/extensions/site-shots@put.gd
  mkdir "$dir"
  cat > "$dir/extension.js"
  echo "{\"uuid\":\"site-shots@put.gd\",\"name\":\"Site shots\",\"description\":\"Site pictures\",\"shell-version\":[\"50\"]}" > "$dir/metadata.json"
  touch /site-ready
' < "$(dirname "$0")/extension.js"
job=("kubectl" -n runs exec -i "job/$name" --)
user=("${job[@]}" runuser -u lab -- env HOME=/home/lab XDG_RUNTIME_DIR=/run/user/1000
      DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0
      XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland)
"${job[@]}" timeout 120 sh -ec 'until test -s /run/user/1000/lab-ready; do sleep 1; done'
"${user[@]}" putgd-cli ui.quit
"${user[@]}" python3 - set 2 < "${HARNESS:?Set HARNESS to the test-harness checkout}/tools/lab/surface_driver/fixtures/display_scale.py"
"${user[@]}" gnome-extensions enable site-shots@put.gd
"${user[@]}" systemctl --user stop lab-vnc-share lab-vnc
"${job[@]}" dnf -y --setopt=install_weak_deps=False install loupe showtime f44-backgrounds-base dejavu-sans-mono-fonts
