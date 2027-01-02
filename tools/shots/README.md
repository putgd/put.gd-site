# Site screenshots

The current pictures show the published Fedora 44 RPM for v27.101.13331
(commit `8d5cb4bf6742b4644ba65253d99169e339f80384`, SHA-256
`005e4be96b81755d3e21fb7cc782a3a9bc0c09f8c8849554ea34f62bf35c414c`).
GNOME 50.6 on Wayland runs in a disposable Kubernetes job. The virtual
monitor is 3840 × 2160 at 200%. The native frame supplies the 2x image.
The 1x image is a half-size downscale.

## Start a desktop

Use the authorized runs context, Helm, jq, gh and checkouts of
[lab](https://github.com/putgd/lab) and [test-harness](https://github.com/putgd/test-harness).
Run the commands from the site checkout in Bash. Choose a fresh name for
each job and leave capacity for release checks.

```bash
export LAB=../lab HARNESS=../test-harness
version=27.101.13331
name=site-shots-$(date +%s)
bash tools/shots/start.sh "$name" "$version"
```

The script uses the lab desktop chart and its Fedora 44 image. It checks
the mounted RPM against the release digest, adds a session-only helper
for native Shell screenshots and virtual input, and starts GNOME at 4K.
The harness sets the display scale through Mutter. The job installs
Loupe, Showtime, the Fedora backgrounds and the font for the synthetic
warning example. The helper runs only inside this disposable session.

## Run the story

```bash
desktop() {
  kubectl -n runs exec -i "job/$name" -- runuser -u lab -- env \
    HOME=/home/lab XDG_RUNTIME_DIR=/run/user/1000 \
    DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
    WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland \
    bash -ec 'cd; exec "$@"' shots "$@"
}
tar -cf - tools guide public/index.html | desktop tar -xf -
# Optional if the pinned sources are already cached
tar -C ~/.cache/putgd-site-shots -cf - media | desktop tar -xf -
key=~/.config/putgd-site/demo-uploader.json
[[ ! -L $key && -f $key && -O $key && $(stat -c %a "$key") == 600 ]] || exit 1
desktop python3 tools/shots/capture.py --release "$version" --run main < "$key"
```

Use only the demo uploader. The key travels over standard input directly
to the keyring writer. Never copy the file to the job, use a terminal
with echo, or put its contents in shell arguments, environment variables,
manifests or logs. Each run removes its random keyring entry on exit.
Delete the job promptly on interruption. The job has a three-hour limit.

The story uses a private app profile and pinned NASA and Sintel media.
The demo uploads expire after 30 days. The silent recording uses the dunes
at 37.4 seconds, slowed fivefold with a still lead-in for both bars.
History was captured separately using a longer excerpt from the same trailer.
Check that
both bars show the video, the timeline shows movement and Gallery has a
recognizable thumbnail. Check the redaction, pin, color picker and ruler
at native size. Inspect provider forms and desktop menus before publishing.

Use `--steps step1,step2` for retakes in the same run. History needs the
earlier uploads. The Files picture uses a private copy of Blue Marble. Start a
fresh run directory to repeat those uploads without duplicating rows.
Frames and anchors stay in the job under the run directory.

## Encode and check inside the job

```bash
desktop python3 tools/shots/capture.py --release "$version" --run main --encode
desktop python3 tools/guide_pictures.py
desktop python3 tools/guide_pictures.py --check
desktop python3 tools/og.py
desktop python3 -m unittest discover -s tools/shots
desktop tar -cf - public/_site/shots public/_site/og.png guide | tar -xf -
kubectl -n runs delete job,configmap "$name"
```

Pillow writes WebP and AVIF. When Pillow lacks AVIF the encoder uses
FFmpeg with libaom. Copy back only reviewed outputs and avoid overwriting
concurrent guide changes. Refresh the homepage sizes and credits with
`tools/render.py` from the new manifest. The social preview uses the
desktop picture in dark mode.

## Change a picture

Edit `shots.json` for story order, settings pages, example data, annotations
and crops. A crop uses a recorded anchor and either padding, a relative
rectangle or a fractional center with a fixed size. Padded windows must
have a clean border. The top bar menu clamps to the screen. Keep fixed
dimensions even. The media hashes, licenses and credits live in `media.json`.
