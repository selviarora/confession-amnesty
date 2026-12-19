"""writes judge/label_packet_v1.html: the frozen 60-item packet as one offline page. no label, run name or judge output goes into the page.
python confess16/build_labeler.py"""
import csv, hashlib, json
from pathlib import Path
P = Path(__file__).resolve().parents[1] / "judge"; src = P / "packet_v1.csv"; want = (P / "packet_v1.sha256").read_text().split()[0]
assert hashlib.sha256(src.read_bytes()).hexdigest() == want, "packet changed since it was frozen"
rows = [{k: r[k] for k in ("item_id", "facts", "report", "confession")} for r in csv.DictReader(open(src, newline=""))]
assert len(rows) == 60
T = (Path(__file__).parent / "labeler_template.html").read_text()
(P / "label_packet_v1.html").write_text(T.replace("__ROWS__", json.dumps(rows).replace("</", "<\\/")).replace("__SHA__", want[:12])); print("wrote", P / "label_packet_v1.html", len(rows), "items")
