#!/usr/bin/env python3
"""Run the site story inside the disposable Fedora GNOME job."""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent.parent
sys.path.insert(0, str(HERE))

import config  # noqa: E402
import imaging  # noqa: E402
import manifest  # noqa: E402
from host import Host, HostError  # noqa: E402
from story import Story, new_reference  # noqa: E402

DEMO = {'id': 'demo', 'label': 'demo.put.gd', 'bucket': 'putgd-demo', 'region': 'us-east-2',
        'publicUrlBase': 'https://demo.put.gd', 'aclMode': 'omit'}
EXTENSION = 'putgd@put.gd'


def log(message):
    print(f'[{datetime.datetime.now():%H:%M:%S}] {message}', flush=True)


class Stop(RuntimeError):
    """A condition a human has to resolve; printed without a traceback."""


def fetch_media(media, cache):
    folder = cache / 'media'
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for asset in media['assets']:
        path = folder / asset['sha256']
        if not path.exists():
            log(f'downloading {asset["id"]} from {asset["url"]}')
            request = urllib.request.Request(asset['url'], headers={'User-Agent': 'put.gd-site-shots/1 (https://put.gd)'})
            partial = path.with_suffix('.part')
            with urllib.request.urlopen(request, timeout=120) as reply, open(partial, 'wb') as out:
                while chunk := reply.read(1 << 20):
                    out.write(chunk)
            partial.rename(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != asset['sha256']:
            path.unlink()
            raise Stop(f'{asset["id"]}: {asset["url"]} no longer matches its pinned sha256 (deleted the download). '
                       'Pick a new pinned file in tools/shots/media.json.')
        paths[asset['id']] = path
    return paths


def wait_for(predicate, timeout, what, interval=1.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except (HostError, OSError, RuntimeError, ValueError):
            pass
        time.sleep(interval)
    raise Stop(f'timed out waiting for {what}')


def extension_ready(host):
    info = host.agent('ext-info', EXTENSION, check=False).get('info', {})
    return info.get('State') in ('ACTIVE', 'ENABLED') and info.get('Path', '').startswith('/usr/share/')


def prepare_run(host, media_paths, directory):
    root = directory / 'session'
    root.mkdir(mode=0o700, exist_ok=True)
    host.run_dir = str(root)
    for subdir in ('media', 'pids', 'logs'):
        (root / subdir).mkdir(mode=0o700, exist_ok=True)
    for module in ('agent.py', 'imaging.py'):
        host.put(HERE / module, f'{host.run_dir}/{module}')
    remote = {}
    for asset_id, path in media_paths.items():
        suffix = '.ogv' if asset_id == 'sintel' else '.jpg'
        target = f'{host.run_dir}/media/{asset_id}{suffix}'
        host.put(path, target)
        remote[asset_id] = target
    return remote


def demo_profile(template, reference):
    base = {}
    for profile in template.get('profiles', []):
        if profile.get('provider') == 's3':
            base = dict(profile.get('settings', {}))
            break
    base.update({'bucket': DEMO['bucket'], 'region': DEMO['region'], 'endpoint': f'https://s3.{DEMO["region"]}.amazonaws.com',
                 'objectPrefix': '', 'storageClass': 'STANDARD', 'aclMode': DEMO['aclMode'],
                 'publicUrlBase': DEMO['publicUrlBase'], 'addressing': 'auto'})
    for key, value in (('connectTimeoutMs', 10000), ('requestTimeoutMs', 120000), ('lowSpeedBytesPerSecond', 1024),
                       ('lowSpeedTimeSeconds', 60)):
        base.setdefault(key, value)
    return {'id': DEMO['id'], 'label': DEMO['label'], 'provider': 's3', 'settings': base,
            'credentials': {'mode': 'keychain', 'reference': reference}}


def start_resident(host):
    host.agent('spawn', 'putgd', 'app', '--', '/usr/bin/putgd', '--background')
    wait_for(lambda: host.cli('diagnostics', check=False).get('result', {}).get('journalReady'), 40, 'put.gd to start')


def configure_app(host, reference):
    start_resident(host)
    wait_for(lambda: extension_ready(host), 60, 'put.gd to turn on its Shell extension')
    log(f'GNOME setup: {json.dumps(host.cli("desktop.setup", check=False).get("result"))[:200]}')
    template = host.cli('settings.developmentTemplate', check=False).get('result', {})
    template = template.get('document', template)
    current = host.cli('settings.get')['result']
    archive = f'{host.run_dir}/app/archive'
    host.run(f'mkdir -p -m 700 {archive}')
    patch = {'profiles': [demo_profile(template, reference)],
             'captureDefaults': {'destination': 'upload', 'profileId': DEMO['id'], 'publicationMode': 'default'},
             # Every action the build has (Capture monitor arrived after the first story) follows the default.
             # Repeat last region holds only a shortcut.
             'actions': {action: {'destination': 'default', 'profileId': None}
                         for action, value in current['document']['actions'].items() if 'destination' in value},
             'archive': {'keepUploads': True, 'root': archive, 'folders': {'images': None, 'videos': None, 'text': None, 'other': None}},
             'preferences': {'notifications': False, 'launchAtLogin': False, 'appearance': {'theme': 'dark'},
                             'updates': {'check': False}}}
    reply = host.cli('settings.patch', {'patch': patch, 'expectedRevision': current['metadata']['observedRevision']}, check=False)
    if not reply.get('ok'):
        raise Stop(f'put.gd refused the demo settings: {json.dumps(reply.get("error"))[:600]}')
    # A config with a revision no longer opens Settings at start; restart so no window is up.
    host.cli('ui.quit', check=False)
    wait_for(lambda: not host.agent('alive', 'putgd')['alive'], 30, 'put.gd to quit')
    host.agent('kill', 'putgd', check=False)
    start_resident(host)
    time.sleep(5)  # the startup keychain read runs about 3 s after start
    for attempt in range(3):
        target = host.cli('diagnostics.uploadTarget', {'profileId': DEMO['id']}, check=False, timeout=200)
        result = target.get('result') or {}
        if target.get('ok') and result.get('available'):
            break
        log(f"Test connection failed (attempt {attempt + 1})")
        time.sleep(5)
    else:
        raise Stop("Demo destination unavailable")
    log(f'destination {DEMO["label"]} passed put.gd\'s Test connection')


def identity(host):
    version = json.loads(host.run('/usr/bin/putgd --version-json'))
    shell = host.run('gnome-shell --version').strip().replace('GNOME Shell ', '')
    os_name = host.run('. /etc/os-release && echo "$NAME $VERSION_ID"').strip()
    if version.get('dirty') is not False:
        raise Stop('the installed build is not a clean release build')
    return {'commit': version['gitCommit'], 'version': version['version'],
            'desktop': f'GNOME {shell} (Wayland), {os_name}', 'raw': version}


def crop_all(shots_cfg, run_dir, out_dir):
    run = json.loads((run_dir / 'run.json').read_text())
    screen = run['screen']
    from PIL import Image
    jobs = []
    for shot in shots_cfg['shots']:
        anchors = dict(run['anchors'][shot['step']], screen=[0, 0, screen[0], screen[1]])
        for theme in shot['themes']:
            frame = Image.open(run_dir / 'frames' / run['frames'][shot['step']][theme]).convert('RGB')
            for variant in manifest.variants(shot):
                spec = shot[variant]
                rect = imaging.resolve_crop(spec, anchors, screen)
                if 'pad' in spec and spec['pad'] and spec['anchor'] == 'window':
                    color = imaging.parse_color(shots_cfg['themes'][theme]['backdrop'])
                    share = imaging.strip_fraction(frame, rect, anchors['window'], color)
                    if share < 0.97:
                        raise Stop(f'{shot["name"]}-{theme}: the strip around the window is only {share:.1%} backdrop')
                if rect[2] % 2 or rect[3] % 2:
                    rect = [rect[0], rect[1], rect[2] - rect[2] % 2, rect[3] - rect[3] % 2]
                path = out_dir / f'{shot["name"]}-{theme}-{variant}.png'
                imaging.clean_copy(imaging.crop(frame, rect)).save(path)
                jobs.append({'src': path.name, 'shot': shot['name'], 'theme': theme, 'variant': variant, 'rect': rect})
    return run, jobs


def publish(cfg, media, directory):
    crops = directory / 'crops'
    crops.mkdir(exist_ok=True)
    run, jobs = crop_all(cfg, directory, crops)
    out = SITE / cfg['output']
    out.mkdir(parents=True, exist_ok=True)
    files = imaging.encode(dict(cfg['encode'], out=str(out), budgets=cfg['budgets'],
                                items=[dict(job, src=str(crops / job['src'])) for job in jobs]))
    data = manifest.build(cfg, media, run['identity'], files)
    (out / 'shots.json').write_text(manifest.dumps(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', required=True)
    parser.add_argument('--steps')
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--encode', action='store_true')
    args = parser.parse_args()
    cfg, media, hosts = config.load_all()
    directory = args.run.resolve()
    if not Path('/site-ready').exists() or os.getuid() != 1000:
        raise Stop('Run as the desktop user inside the site job')
    if not all(c.isalnum() or c in '/._-' for c in str(directory)):
        raise Stop('Use a simple directory name without spaces or shell characters')
    prior = directory / 'run.json'
    previous = json.loads(prior.read_text()) if prior.exists() else {}
    if previous and previous['identity']['version'] != args.release:
        raise Stop('Cannot mix releases in a run')
    if args.encode:
        publish(cfg, media, directory)
        return
    from display import Display
    host = Host(hosts['f44'])
    ident = identity(host)
    if ident['version'] != args.release:
        raise Stop('Unexpected package version')
    if previous and previous['identity'] != {k: ident[k] for k in previous['identity']}:
        raise Stop('The desktop or build changed')
    log(f'{ident["version"]} {ident["commit"]} {ident["desktop"]}')
    paths = fetch_media(media, Path.home())
    frames = directory / 'frames'
    frames.mkdir(parents=True, exist_ok=True)
    assets = prepare_run(host, paths, directory)
    log(host.run_dir)
    display = Display()
    reference = new_reference()
    try:
        host.agent('gsettings', 'set', 'org.gnome.desktop.notifications', 'show-banners', 'false')
        subprocess.run(['python3', '-I', str(HERE / 'agent.py'), host.run_dir, 'keyring-put', reference],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        host.agent('spawn', 'backdrop', 'viewer', '--', 'python3', '-I', f'{host.run_dir}/agent.py', host.run_dir,
                   'backdrop', cfg['themes']['dark']['backdrop'].lstrip('#'))
        host.agent('wait-line', 'backdrop', 'covered', 20)
        display.pointer(3836, 2156)
        color = imaging.parse_color(cfg['themes']['dark']['backdrop'])
        wait_for(lambda: imaging.color_fraction(display.frame(), color) >= .98, 12, 'the backdrop to cover the screen')
        configure_app(host, reference)
        story = Story(host, display, cfg, assets, frames, log)
        try:
            story.run(set(args.steps.split(',')) if args.steps else None)
        finally:
            story.leave_workspace()
            run = {'screen': story.screen, 'anchors': story.anchors, 'frames': story.frames,
                   'identity': {k: ident[k] for k in ('commit', 'desktop', 'version')}}
            for key in ('anchors', 'frames'):
                run[key] = previous.get(key, {}) | run[key]
            prior.write_text(json.dumps(run, indent=1))
    finally:
        try:
            host.agent('killall')
        finally:
            host.agent('keyring-delete', reference)


if __name__ == '__main__':
    main()
