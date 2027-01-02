# What's new in 27.101

Keep a picture in view while you work, combine screenshots and find an unfinished recording after put.gd closes.

<picture class="shot">
  <source media="(prefers-color-scheme: light)" type="image/avif" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/pin-light.avif 1488w, /_site/shots/pin-light@2x.avif 2976w">
  <source type="image/avif" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/pin-dark.avif 1488w, /_site/shots/pin-dark@2x.avif 2976w">
  <source media="(prefers-color-scheme: light)" type="image/webp" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/pin-light.webp 1488w, /_site/shots/pin-light@2x.webp 2976w">
  <img src="/_site/shots/pin-dark.webp" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/pin-dark.webp 1488w, /_site/shots/pin-dark@2x.webp 2976w" width="1488" height="928" loading="lazy" alt="A pinned close-up of Earth floats above the History list.">
</picture>

## Before you update

!!! warning "Finish every recording first"
    Save, upload or discard each recording you have open for review. Version 26.1221.9027 deletes unsaved recordings when it quits.

??? note "Can't save a recording of a scaled display?"
    Keep the review open. On GNOME, try WebM, GIF or MP4 with H.265. For a whole screen on KDE Plasma at 125% on a 1920 × 1080 display, try GIF or WebP. At 150% or higher on that display, no format works in the old version.

    If you still can't save, copy `working.mkv` from the newest folder in `~/.local/share/putgd/recording/` before closing the review. **This is the original. Anything you covered or cut out is still there.**

After a [package update](updating.md), choose **Restart put.gd** in the notification. If you don't see it, quit put.gd and open it again. Captures and recordings can fail until you restart.

On GNOME Wayland, log out and back in once to load the updated extension for pins, the color picker and the pixel ruler.

## Keep a reference on screen

Open the arrow beside **Copy text**.

- [Pin to screen](capture.md#pin-a-picture) keeps part of your screen above other windows. Move pins out of the way before taking another screenshot.
- [Pick screen color](capture.md#pick-a-color-or-measure-an-area) copies a color as hex, RGB or HSL.
- **Pixel ruler** measures an area. Press ++enter++ to copy its dimensions.

## Show what you mean

In the [editor](edit.md#combine-pictures), paste a second picture, point to a detail with **Speech bubble** or enlarge it with **Magnifier**.

If you turned on the automatic check for private text, it skips uploads from the editor. Use **Quick redact** and check the whole picture yourself. It can miss text.

## Find an unfinished recording

If put.gd quits or you log out before you finish, open **History → Manage → Open recovered recordings**. [Recovered recordings](record.md#recover-a-recording) have no cuts, blurs or covers.

You can now save recordings of scaled displays. On Wayland you can also drag the recording bar out of the way.

## Also new

- Screenshots and edited pictures save faster. So do MP4 and WebM recordings if you haven't resized, covered or drawn on them.
- put.gd starts faster when you have a large History.
- In [History](history.md#delete-a-capture-from-this-computer), use **Delete…** to move a capture saved only on this computer to the trash.
- On Hyprland, choose **Capture window** in the tray and click the window you want.
- put.gd asks your desktop to keep the screen on while you record.
- On scaled displays, pictures look smaller and sharper at 100% in the editor. Your files stay the same.
- [Removing a destination](destinations.md#remove-a-destination) deletes its saved login unless another destination uses it.
- Recovered recordings take up disk space until you delete them.
- On slow connections, several files upload faster together with SFTP, WebDAV, Nextcloud and Google Drive.

## Check before sharing

- If you scroll too far during a [scrolling capture](scrolling.md), scroll back to where you want to stop and choose **Done**. Check long lists for missing or repeated rows.
- [Copy text](copy-text.md) can leave out a space between words in capitals or read a lowercase L as a 1 in a command.
- If an upload notification doesn't bring up your browser, [open the link from History](history.md#open-a-notification).

See **Known issues** near the end of the [27.101 release notes](https://github.com/putgd/put.gd-desktop/releases/tag/v27.101.13331#:~:text=Known%20issues).

## Earlier: 26.1221

[Shorten public upload links](settings.md#shorteners) by destination or shorten a link on your clipboard. The service sees the full address. You can also [install put.gd on NixOS](index.md#nixos).

## Earlier: 26.1216

Choose your [main capture button](settings.md#capture), browse [History as a filmstrip](history.md#browse-a-filmstrip) and share an [album](albums.md) with one link. [Copy text](copy-text.md) reads offline with PaddleOCR. New [destinations](destinations.md) include Dropbox, Google Drive, Google Cloud Storage, Imgur, Catbox, Litterbox and Uguu.

## Earlier: 26.1201

This stable release follows 26.1124. It adds encrypted links, splits **Settings → Capture** into clearer pages, lets you report a false alarm from the private-details check, and brings shorter wording and many fixes. To get it, see [Keeping it updated](updating.md).

<picture class="shot">
  <source media="(prefers-color-scheme: light)" type="image/avif" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/encrypted-light.avif 928w, /_site/shots/encrypted-light@2x.avif 1856w">
  <source type="image/avif" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/encrypted-dark.avif 928w, /_site/shots/encrypted-dark@2x.avif 1856w">
  <source media="(prefers-color-scheme: light)" type="image/webp" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/encrypted-light.webp 928w, /_site/shots/encrypted-light@2x.webp 1856w">
  <img src="/_site/shots/encrypted-dark.webp" sizes="(max-width: 760px) calc(100vw - 32px), 720px" srcset="/_site/shots/encrypted-dark.webp 928w, /_site/shots/encrypted-dark@2x.webp 1856w" width="928" height="228" loading="lazy" alt="Encrypted links set to On after the destination passed the link test.">
</picture>

### Encrypted links

An [encrypted link](encrypted-links.md) opens only for people who have the link. put.gd encrypts the file on your computer and uploads it inside a small page that unlocks itself in the browser, so your bucket, its CDN and their logs see only scrambled data.

- Turn it on per destination in its **Encrypted links** card once **Test upload and link** has passed. The test checks that the destination's links open the page safely, over https.
- **On with a passphrase** asks for a passphrase as well, so a forwarded link alone opens nothing.
- Encrypt a single upload with **Encrypt** in the editor and the recording review, or **Capture region (encrypted)** in the tray.
- Your file manager gains **Upload encrypted with put.gd**, shown where your destination can encrypt. See [Upload from your file manager](file-manager.md#encrypted-uploads).

It works on S3, Cloudflare R2, Backblaze B2, WebDAV, SFTP with a link address and custom uploaders. Proton Drive already encrypts end to end, and Nextcloud can't serve the page.

### Settings in clearer pages

**Settings → Capture** is now three pages:

- **Capture**: region selection, capture delay, scrolling capture, screen recording and capture style.
- **Save & share**: where captures go and whether they get a link, local copies, and file names.
- **Text & redaction**: the languages put.gd reads, your redaction list, and the sensitive-text check.

No setting changes. See [Settings](settings.md).

### Report a false alarm

When the [private-details check](sensitive-text.md#report-a-false-alarm) flags something harmless, select **Not sensitive**. put.gd saves a false-alarm report on your computer for diagnostics. What to upload stays your choice.

### Shorter, plainer words

- Tray, status, notification and error messages say what happened in fewer words.
- Settings descriptions, titles, tooltips and dialogs are shorter. The recording review reads more plainly.
- Sizes show as KB and MB everywhere, counted in 1024s.
- **Add destination** and **Storage service** group the services into Object storage, Cloud drives and File servers.
- The Proton Drive page shows what it is waiting for, such as **Loading your Proton account and folders…**.
- Rounded outlines are crisp, and the recording bar counts the time smoothly in milliseconds.

### Fixes

- The tray menu no longer shows up in a capture you start from it.
- Several files uploaded together copy their links once, as one list.
- Scrolling capture on X11 follows at 60 frames per second, or 30 when the computer can't keep up, and auto-scroll recovers when its first step misses.
- Deleting from History no longer leaves files behind on S3, and an XBackBone deletion counts as done once the link is gone.
- The editor no longer crashes on some pen strokes, and an upload from an editor that is slow to close goes through.
- The scroll wheel over a closed dropdown or number field scrolls the page instead of changing the value.
- The tray menu opens faster on Cinnamon.
- The private-details check flags fewer harmless words, numbers and codes.
- If you used the AppImage before the DEB or RPM, the package moves the AppImage's old right-click entries aside so both entries show.

### Under the hood

Qt 6.12.1, FFmpeg 9.1, Tesseract 5.5.5 and a newer AWS SDK.

## Earlier: 26.1124

This stable release follows 26.1105.3906. It adds new places to upload to, a check that catches passwords, keys and card numbers before a capture leaves your computer, styled screenshots, text reading in more languages, and many reliability fixes. To get it, see [Keeping it updated](updating.md).

### New places to upload

- **[SFTP](destinations-sftp.md)** uploads to your own server over SSH, signing in with a password or a key file.
- **[Nextcloud and WebDAV](destinations-nextcloud.md)** uploads to a Nextcloud server or any WebDAV share, and copies a share link for you.
- **[Cloudflare R2](destinations-r2.md)** is its own destination, with tokens for a single bucket.
- **[Custom uploader](destinations-custom.md)** sends captures to your own upload address, and imports a ShareX `.sxcu` file.
- S3 can hand out [links that expire](destinations-s3.md#links), and you can [renew an S3 or B2 link](history.md#when-a-link-expires) from History.
- Large B2 uploads send four parts at a time. Proton Drive, still experimental, uploads with a share link in under two seconds.

### Catch private details before they upload

Turn on **Check captures for sensitive text before uploading** in **Settings → Text & redaction → Sensitive text**. put.gd then reads each capture before it uploads and looks for card numbers, keys and tokens, email addresses, phone numbers, IP addresses, your username and name, and your own words and patterns. For each kind you choose **Off**, **Warn** or **Redact automatically**.

When it warns, a small panel shows a preview with the covers in place, never the text itself, and four buttons: **Redact and upload**, **Open in editor**, **Upload anyway** and **Cancel**. Kinds set to **Redact automatically** are covered and uploaded without asking. If the check can't finish, put.gd asks before uploading. See [Check for private details](sensitive-text.md).

### Quick redact covers much more

The editor's [Quick redact](edit.md#quick-redact) now finds passwords in connection strings, commands, forms and diffs, secret settings, webhook addresses, 2FA secrets and QR codes that hold one, keys from many more providers, your username and name, and your own list. It leaves hashes, dates, version numbers and other look-alikes alone far more often.

### Capture style

[Capture style](style.md) puts screenshots on a backdrop with padding, rounded corners and a soft shadow: a dark grey gradient, **Amber**, **Paper**, **Clear** or your own. The original is kept beside the styled copy, and the editor's **Style** tool changes the look later.

### Text in more languages

[Copy text](copy-text.md) and the private-details check read Chinese, Russian and other non-Latin pages in their own language while you leave the languages on **Automatic** (see [text in another script](copy-text.md#text-in-another-script)). Emoji copy as emoji, faint lines get a second read, and dense 4K screens finish faster.

### Unhinged mode

**Unhinged mode**, under [Settings → Advanced](settings.md#advanced), lets text reading, recording and History previews use more of the processor. They finish sooner, and your other apps may slow down. It is off by default.

### More ways to capture

- [Scrolling capture](scrolling.md) for pages taller than the screen, scrolled by you or by put.gd.
- [Capture monitor, Capture after a delay and Repeat last region](capture.md).
- [Copy text from region](copy-text.md) and QR codes.
- The editor's line, ellipse, pen, step number and pixelate tools, and **Copy image**.
- Recordings with your [microphone](record.md#record-your-voice) and [click highlights](record.md#show-your-clicks), and a new [review window](record.md#the-review-window) with cuts and a filmstrip.
- The [error log](settings.md#error-log) in Settings, and a [QR code](history.md#show-a-link-as-a-qr-code) for any link in History.

### More desktops and packages

- [Budgie on Wayland and Hyprland](desktops.md).
- A Fedora 45 package, and Arch packages from a signed repository.
- On GNOME 50, setup takes [a single logout](index.md#on-gnome-log-out-once).

### Reliability

- A recording whose screen share disappears stops with a clear error instead of getting stuck.
- A region you accepted is kept when capture is slow to finish.
- An unclear reply from the server no longer sends an upload twice, and slow S3 and B2 uploads are allowed to finish.
- An upload whose link didn't finish is no longer shown as failed, and one **Retry** finishes it.
- Settings save one change at a time, and a destination keeps its passed test.
- The AppImage bundles a newer FFmpeg with known security fixes.

### Known limits

- The private-details check only covers text put.gd can read. Very small, faint or low-contrast text, and a number split across two lines, can be missed.
- On a page in a script you haven't chosen, the check can mistake text for a key. Choose **Upload anyway** when nothing is secret.
- On Fedora with GNOME, about one time in a hundred the editor closes as it opens. Open it again.
