#!/usr/bin/env python3
"""Bind a standalone ImageBuilder to the exact source, package and build recipe."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

def signature():
    files = [Path('sources.env'), Path('configs/acrh17.config')]
    files += sorted(Path('scripts').glob('patch-*.py'))
    files += sorted(Path('scripts').glob('*.patch'))
    files += [Path('scripts/prepare.sh')]
    files += sorted(p for p in Path('package').rglob('*') if p.is_file())
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

# Only replace files installed by the same UU package recipe. New or removed
# package paths require a fresh IPK. Theme and other LuCI overrides live in files/.
UU_ROOT = Path('package/uuplugin/files')
UI = {
    'usr/lib/lua/luci/controller/uuplugin.lua',
    'usr/lib/lua/luci/model/cbi/uuplugin.lua',
    'usr/lib/lua/luci/view/uuplugin/dashboard.htm',
    'usr/lib/lua/luci/view/uuplugin/logs.htm',
    'www/luci-static/resources/uuplugin/dashboard.css',
}


def check(directory, overlay=None):
    base = json.loads((directory / 'compatibility.json').read_text())
    current = signature()
    changed = {p for p in base.keys() | current.keys() if base.get(p) != current.get(p)}
    allowed = {str(UU_ROOT / name) for name in UI} & base.keys() & current.keys()
    if changed - allowed:
        raise SystemExit('Full build required: ' + ', '.join(sorted(changed - allowed)))
    removed = [p for p in json.loads((directory / 'overlay-paths.json').read_text())
               if not Path(p).is_file()]
    if removed:
        raise SystemExit('Overlay files removed: run full build first: ' + ', '.join(removed))
    if any(p.is_symlink() for root in (Path('files'), UU_ROOT) for p in root.rglob('*')):
        raise SystemExit('Symlinks are not supported in fast overlays')
    if overlay is not None:
        shutil.copytree('files', overlay)
        for name in sorted(changed):
            dest = overlay / Path(name).relative_to(UU_ROOT)
            if dest.exists():
                raise SystemExit(f'Duplicate UI overlay: {dest}')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(name, dest)
            dest.chmod(0o644)
            print(f'UI overlay: {dest}')


if __name__ == '__main__':
    mode, directory = sys.argv[1:3]
    if mode not in ('stamp', 'check'):
        raise SystemExit('Expected stamp or check')
    path = Path(directory) / 'compatibility.json'
    if mode == 'stamp':
        path.write_text(json.dumps(signature(), indent=2))
        overlays = [str(p) for p in Path('files').rglob('*') if p.is_file()]
        (Path(directory) / 'overlay-paths.json').write_text(json.dumps(overlays))
        (Path(directory) / 'project-commit.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'], text=True))
    else:
        check(Path(directory), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
        print('ImageBuilder source and package compatibility verified')
