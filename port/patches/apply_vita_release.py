#!/usr/bin/env python3
"""Last step of a release build: the program no longer looks for the switch files (ux0:data/feedingfrenzy/<name>.txt) used for
measuring and comparing while the port was made, nor for screenshot and test requests (unlockall.txt among them). A switch's
name becomes "", a file that is never there, so the program does what it does when no switch file exists.
Usage: apply_vita_release.py <tree>"""
import pathlib, re, sys
KEEP = {'readlist.txt', 'clocks.txt'}  # readlist: written by the program itself (files to read ahead); clocks: the player's own clock rates
root = pathlib.Path(sys.argv[1]).expanduser()
name = re.compile(r'"ux0:/?data/feedingfrenzy/([A-Za-z_0-9%]+\.(?:txt|req|raw|tmp|out|wav))"')
files = blanked = 0


def put(m):
    global blanked
    if m[1] in KEEP:
        return m[0]
    blanked += 1
    return '""'


for top in ('app/src', 'app/thirdparty/plume', 'app/generated', 'sdk/src'):
    for p in sorted((root / top).rglob('*')):
        if p.suffix not in ('.cpp', '.h', '.c', '.inc') or not p.is_file():
            continue
        s = p.read_bytes().decode('utf-8', 'surrogateescape')
        if 'data/feedingfrenzy/' not in s:
            continue
        t = name.sub(put, s)
        if t != s:
            p.write_bytes(t.encode('utf-8', 'surrogateescape'))
            files += 1

# The particle switches go by a name the helper puts together itself: the helper says "no file" on the Vita.
hp = root / 'app/src/cpu/hot/h_particles.h'
s = hp.read_text()
old = '  std::snprintf(path, sizeof path, "ux0:data/feedingfrenzy/%s", vita_name);\n  std::FILE* f = std::fopen(path, "rb");\n'
new = '  (void)path; (void)vita_name;  // release: no switch files\n  std::FILE* f = nullptr;\n'
if old in s:
    hp.write_text(s.replace(old, new))
    files += 1
else:
    assert new in s, 'h_particles.h: the switch helper has changed'

left = {m[1] for top in ('app/src', 'app/generated/hot', 'sdk/src', 'app/thirdparty/plume') for p in (root / top).rglob('*')
        if p.is_file() and p.suffix in ('.cpp', '.h', '.c', '.inc') for m in name.finditer(p.read_text(errors='replace'))}
assert left <= KEEP, left
print(f'release: {blanked} switch files gone from {files} sources, kept: {sorted(left)}')
