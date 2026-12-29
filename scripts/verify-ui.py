"""Check the files that actually made it into a full or fast sysupgrade image."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from fast_version import FILES


def verify(root, overlay, full_version):
    def read(name):
        return subprocess.check_output(['unsquashfs', '-processors', '1', '-cat', str(root), name])

    if full_version:
        expected = dict(line.split('=', 1) for line in full_version.read_text().splitlines())
        release = read('etc/openwrt_release').decode().splitlines()
        if (f"DISTRIB_RELEASE='{expected['version']}'" not in release or
                read('etc/openwrt_version').decode().strip() != expected['revision']):
            raise SystemExit('Packaged firmware does not match version.txt')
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
