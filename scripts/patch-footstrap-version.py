#!/usr/bin/env python3
"""Set the pinned Footstrap release version after copying it out of its Git checkout."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
version = sys.argv[2]
if not re.fullmatch(r'\d+\.\d+\.\d+', version):
    raise SystemExit(f'Invalid Footstrap version: {version}')
makefile = root / 'Makefile'
text = makefile.read_text()
name = 'PKG_NAME:=luci-theme-footstrap'
assignment = f'PKG_VERSION:={version}'
if text.count(name) != 1:
    raise SystemExit(f'Footstrap package name changed unexpectedly: {makefile}')
existing = re.findall(r'^PKG_VERSION\s*:?=\s*([^\s#]+)', text, re.M)
if existing:
    if existing == [version]:
        raise SystemExit(0)
    raise SystemExit(f'Footstrap version assignment changed unexpectedly: {existing!r}')
makefile.write_text(text.replace(name, f'{name}\n{assignment}', 1))
