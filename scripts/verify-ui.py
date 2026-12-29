"""Check the actual SquashFS after ImageBuilder installs packages and overlays."""
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from fast_version import FILES

overlay, images = map(Path, sys.argv[1:])
image, = images.glob('*asus_rt-ac42u-squashfs-sysupgrade.bin')
with tempfile.TemporaryDirectory() as tmp, tarfile.open(image) as archive:
    root = Path(tmp) / 'root.squashfs'
    with archive.extractfile('sysupgrade-asus_rt-ac42u/root') as src, root.open('wb') as out:
        shutil.copyfileobj(src, out)
    for name in FILES:
        actual = subprocess.check_output(['unsquashfs', '-cat', str(root), name])
        if actual != (overlay / name).read_bytes():
            raise SystemExit(f'Packaged firmware version mismatch: {name}')
        print(f'Verified {name}')
    for path in sorted(overlay.rglob('*')):
        if not path.is_file():
            continue
        name = path.relative_to(overlay).as_posix()
        if name.startswith(('usr/lib/lua/luci/', 'usr/share/ucode/luci/', 'www/luci-static/', 'usr/share/luci/')):
            content = subprocess.check_output(['unsquashfs', '-cat', str(root), name])
            if content != path.read_bytes():
                raise SystemExit(f'Image UI mismatch: {name}')
            print(f'Verified {name}')
