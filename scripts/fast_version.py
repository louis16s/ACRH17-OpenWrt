"""Refresh the precompiled base-files metadata when assembling a fast image."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import tarfile

FILES = ('etc/openwrt_release', 'etc/openwrt_version', 'etc/banner', 'usr/lib/os-release')


def read_package(ipk):
    with tarfile.open(ipk) as outer:
        data, = [m for m in outer if m.name.lstrip('./') == 'data.tar.gz']
        with tarfile.open(fileobj=outer.extractfile(data)) as inner:
            return {m.name.lstrip('./'): inner.extractfile(m).read().decode()
                    for m in inner if m.isfile() and m.name.lstrip('./') in FILES}


def stamp(files, started, sha):
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('Expected project commit SHA')
    dt = datetime.strptime(started, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    local = dt.astimezone(timezone(timedelta(hours=8)))
    old, = re.findall(r"^DISTRIB_RELEASE='([^']+)'$", files['etc/openwrt_release'], re.M)
    base, = re.findall(r'^(.+)-[0-9]{8}-[0-9]{4}$', old)
    version = f'{base}-{local:%Y%m%d-%H%M}'
    previous = files['etc/openwrt_version'].strip()
    if not re.fullmatch('[0-9a-f]{7}', previous):
        raise ValueError('Unexpected baseline project revision')
    files['etc/openwrt_version'] = sha[:7] + '\n'
    for name in ('etc/openwrt_release', 'etc/banner', 'usr/lib/os-release'):
        value = files[name]
        separator = ', ' if name == 'etc/banner' else ' '
        marker = old + separator + previous
        if value.count(marker) != 1:
            raise ValueError(f'Unexpected baseline metadata in {name}')
        value = value.replace(marker, version + separator + sha[:7])
        files[name] = value.replace(old, version).replace(old.lower(), version.lower())
    value, count = re.subn(r'^OPENWRT_BUILD_DATE="[0-9]+"$',
                           f'OPENWRT_BUILD_DATE="{int(dt.timestamp())}"',
                           files['usr/lib/os-release'], flags=re.M)
    if count != 1:
        raise ValueError('Expected OPENWRT_BUILD_DATE')
    files['usr/lib/os-release'] = value
    return version


if __name__ == '__main__':
    builder, overlay, started, sha = sys.argv[1:]
    ipk, = Path(builder, 'packages').rglob('base-files_*.ipk')
    files = read_package(ipk)
    version = stamp(files, started, sha)
    for name in FILES:
        dest = Path(overlay, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(files[name])
    print(f'version={version}\nrevision={sha[:7]}')
