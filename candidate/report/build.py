"""Builds report.html from measured result files. Run: python candidate/report/build.py"""
import html, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
load = lambda p: json.loads((root / p).read_text())
base = load("experiments/baseline_metrics.json")["perScenario"]
stress = load("experiments/stress_report.json")
claims = load("black-box/handover.json")["claims"]
vision = load("vision/out/benchmark.json")
results = json.loads((root.parent / "assessment/results.json").read_text())["levels"]["2"]["checks"]
now = {c["name"].split(": ")[1]: c["metrics"] for c in results if c["name"].startswith("Benchmark:")}

before_avg = sum(base[k]["avgSimTime"] for k in now) / len(now)
after_avg = sum(m["simTime"] for m in now.values()) / len(now)
top = max(base[k]["avgSimTime"] for k in now)
bars = "".join(
    f'<div class="row"><span>{k.replace("_", " ")}</span><div>'
    f'<i class="old" style="width:{base[k]["avgSimTime"] / top * 100:.1f}%"></i>'
    f'<i class="new" style="width:{m["simTime"] / top * 100:.1f}%"></i></div>'
    f'<b>{base[k]["avgSimTime"]:.1f}s &rarr; {m["simTime"]:.1f}s</b></div>' for k, m in now.items())
rows = "".join(
    f'<tr><td><em class="{c["status"].split()[0]}">{c["status"]}</em></td><td>{html.escape(c["claim"])}'
    f'<small>{html.escape(c.get("truth", ""))}</small></td></tr>' for c in claims)
runs = list(stress["scenarios"].values()) + [stress["random"]]
passed, total = sum(r["passed"] for r in runs), sum(r["total"] for r in runs)
flow = lambda steps: '<div class="flow">' + "".join(f"<div><b>{a}</b>{b}</div>" for a, b in steps) + "</div>"
stat = lambda value, label: f"<div><b>{value}</b>{label}</div>"

page = f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Project ATLAS report</title><style>
body{{margin:0;background:#0d1117;color:#e6edf3;font:16px/1.5 system-ui,sans-serif}}main{{max-width:900px;margin:auto;padding:32px 16px}}
h1{{font-size:2.2rem;margin:0}}h2{{margin-top:44px;border-bottom:1px solid #30363d;padding-bottom:6px}}p,small{{color:#9da7b3}}small{{display:block}}
.stats,.flow{{display:flex;gap:10px;flex-wrap:wrap}}.stats div,.flow div{{flex:1;min-width:140px;background:#161b22;border:1px solid #30363d;border-radius:10px;padding:14px;color:#9da7b3}}
.stats b{{display:block;font-size:1.9rem;color:#3fb950}}.flow b{{display:block;color:#58a6ff}}
.row{{display:grid;grid-template-columns:190px 1fr 110px;gap:10px;align-items:center;margin:10px 0;font-size:.9rem}}
i{{display:block;height:9px;border-radius:4px;margin:2px 0}}.old{{background:#484f58}}.new{{background:#3fb950}}
table{{width:100%;border-collapse:collapse}}td{{border-top:1px solid #30363d;padding:8px;vertical-align:top}}
em{{font-style:normal;font-size:.75rem;font-weight:700;white-space:nowrap}}.VERIFIED{{color:#3fb950}}.FALSE{{color:#f85149}}.OUTDATED,.PARTLY{{color:#d29922}}
@media(max-width:600px){{.row{{grid-template-columns:1fr}}}}</style><main>
<h1>Project ATLAS</h1><p>An autonomous robot cell and a live vision system built on one rule: <b>trust nothing, verify everything</b>.</p>
<div class="stats">{stat(f"{(1 - after_avg / before_avg) * 100:.1f}%", "faster average cycle")}{stat(f"{passed}/{total}", "stress runs passed")}{stat(sum(r["collisions"] for r in runs), "collisions in stress runs")}{stat(len(claims), "handover claims, each testable")}</div>
<h2>Robot: how a mission runs</h2>{flow([("Sense", "Read obstacles and poses live"), ("Pick", "Confirm the grip; retry a slip"), ("Calibrate", "Measure how the box sits"), ("Place", "Aim the box, not the gripper"), ("Verify", "Check status, log why")])}
<h2>Cycle time: before and after</h2><p>Grey is the Level 1 controller, green the optimised one.</p>{bars}
<h2>Black box: what is true</h2><table>{rows}</table>
<h2>Vision: slow brain, fast eyes</h2>{flow([("Slow brain", "A VLM finds the object, in the background"), ("Fast eyes", "A local tracker segments every frame"), ("Clean mask", "Centroid, angle and area from pixels"), ("Honest state", "TRACKING, REACQUIRING or LOST")])}
<p>Synthetic test clip: {vision["sequence"]["avg_ms"]:.1f} ms average, {vision["sequence"]["p95_ms"]:.1f} ms p95 per frame on CPU. Real footage and the live API still need testing.</p>
</main>"""
(root / "report/report.html").write_text(page, encoding="utf-8")
print("wrote candidate/report/report.html")
