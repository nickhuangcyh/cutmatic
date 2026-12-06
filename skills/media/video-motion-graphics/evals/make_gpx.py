# /// script
# requires-python = ">=3.11"
# ///
"""Write the 七星山 test GPX: waypoints 小油坑 / 七星山東峰 / 七星山主峰 and a track recorded
08:30–09:40 local time — not when the test footage was filmed (11:10–12:30 UTC), so only
the waypoints can give numbers.   uv run make_gpx.py <out.gpx>"""

import sys

A, B, C = (25.1777, 121.5477, 805.0), (25.1688, 121.5520, 1107.0), (25.1675, 121.5486, 1120.0)
pts = []
for (la0, lo0, e0), (la1, lo1, e1), n in ((A, B, 70), (B, C, 20)):
    for i in range(n):
        f = i / n
        pts.append((la0 + f * (la1 - la0), lo0 + f * (lo1 - lo0), e0 + f * (e1 - e0)))
pts.append(C)
rows = []
for i, (la, lo, e) in enumerate(pts):
    m = 30 + i * 70 // len(pts)
    rows.append(f'<trkpt lat="{la:.6f}" lon="{lo:.6f}"><ele>{e:.1f}</ele>'
                f'<time>2026-04-02T{m // 60:02d}:{m % 60:02d}:00Z</time></trkpt>')
wpts = "".join(f'<wpt lat="{la}" lon="{lo}"><ele>{e:g}</ele><name>{n}</name></wpt>'
               for n, (la, lo, e) in (("小油坑", A), ("七星山東峰", B), ("七星山主峰", C)))
open(sys.argv[1], "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="test" '
    'xmlns="http://www.topografix.com/GPX/1/1"><metadata><name>七星山</name></metadata>'
    f'{wpts}<trk><name>七星山</name><trkseg>{"".join(rows)}</trkseg></trk></gpx>\n')
