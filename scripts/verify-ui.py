"""Check the files that actually made it into a full or fast sysupgrade image."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from fast_version import FILES


def verify_build_time(root, expected, os_release):
    value = expected.get('source_date_epoch', '')
    if not value.isdecimal() or not 0 < int(value) <= 0xffffffff:
        raise SystemExit('Missing or invalid source_date_epoch in version.txt')
    epoch = int(value)
    local = datetime.fromtimestamp(epoch, timezone(timedelta(hours=8)))
    if not expected['version'].endswith(f'-{local:%Y%m%d-%H%M}'):
        raise SystemExit('Firmware version timestamp disagrees with source_date_epoch')
    if f'OPENWRT_BUILD_DATE="{epoch}"' not in os_release.splitlines():
        raise SystemExit(f'Expected OPENWRT_BUILD_DATE={epoch} in usr/lib/os-release')
    created = int(subprocess.check_output(['unsquashfs', '-mkfs-time', str(root)]))
    if created != epoch:
        raise SystemExit(f'SquashFS creation time {created} differs from build time {epoch}')

    # On devices without an RTC, sysfixtime uses file mtimes under /etc.
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'root'
        subprocess.run(['unsquashfs', '-processors', '1', '-no-progress', '-no-xattrs',
                        '-d', dest, root, 'etc/openwrt_release'], check=True, stdout=subprocess.DEVNULL)
        mtime = int((dest / 'etc/openwrt_release').stat().st_mtime)
    if mtime != epoch:
        raise SystemExit(f'etc/openwrt_release mtime {mtime} differs from build time {epoch}')
    print(f'Verified firmware build time {local.isoformat()} ({epoch})')


def verify(root, overlay, full_version):
    def read(name):
        return subprocess.check_output(['unsquashfs', '-processors', '1', '-cat', str(root), name])

    if full_version:
        expected = dict(line.split('=', 1) for line in full_version.read_text().splitlines())
        release = read('etc/openwrt_release').decode().splitlines()
        if (f"DISTRIB_RELEASE='{expected['version']}'" not in release or
                read('etc/openwrt_version').decode().strip() != expected['revision']):
            raise SystemExit('Packaged firmware does not match version.txt')
        verify_build_time(root, expected, read('usr/lib/os-release').decode())
    else:
        # A missing version override must not silently inherit the base IPK.
        for name in FILES:
            if not (overlay / name).is_file():
                raise SystemExit(f'Missing firmware version override: {name}')

    # A manifest alone cannot detect an outdated init script, missing backup
    # hook, or an otherwise successful build that dropped the defaults.
    paths = {}
    for directory in (Path('package/uuplugin/files'), overlay):
        if not directory.is_dir():
            raise SystemExit(f'Missing source directory: {directory}')
        for path in directory.rglob('*'):
            if path.is_file():
                paths[path.relative_to(directory).as_posix()] = path
    for name, source in sorted(paths.items()):
        if read(name) != source.read_bytes():
            raise SystemExit(f'Packaged file mismatch: {name}')
        print(f'Verified {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('overlay', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--full-version', type=Path, help='version.txt from the full build')
    args = parser.parse_args()
    image, = args.images.glob('*asus_rt-ac42u-squashfs-sysupgrade.bin')
    with tempfile.TemporaryDirectory() as tmp, tarfile.open(image) as archive:
        root = Path(tmp) / 'root.squashfs'
        with archive.extractfile('sysupgrade-asus_rt-ac42u/root') as src, root.open('wb') as out:
            shutil.copyfileobj(src, out)
        verify(root, args.overlay, args.full_version)


if __name__ == '__main__':
    main()
