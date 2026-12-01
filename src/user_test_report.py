"""Kullanıcı testi özeti: her katılımcı için SUS puanı, anlama kontrolü ve Ponte soruları.

Kullanım:  python src/user_test_report.py
Kaynaklar: results/feedback/feedback.jsonl (anket) ve results/teachback/log.jsonl (anlama kontrolü).
Anlama kontrolü, aynı rapordaki anketten ÖNCEKİ ilk denemeyle eşleştirilir.
"""
import json
from pathlib import Path

from feedback import PONTE


def load(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    fbs = load("results/feedback/feedback.jsonl")
    tbs = load("results/teachback/log.jsonl")
    if not fbs:
        print("Henüz anket cevabı yok (results/feedback/feedback.jsonl).")
        return
    print(f"{'Katılımcı':<11}{'SUS':>6}{'Anlama (ilk deneme)':>22}" + "".join(f"{'S' + str(i + 1):>5}" for i in range(len(PONTE))))
    sus_all, tb_all, ponte_all = [], [], [[] for _ in PONTE]
    for f in fbs:
        first = [t for t in tbs if t["report"] == f["report"] and t["attempt"] == 1 and t["time"] <= f["time"]]
        tb = first[-1] if first else None
        tb_txt = f"{tb['score']}/{len(tb['correct'])}" if tb else "–"
        print(f"{f['participant']:<11}{f['sus_score']:>6.1f}{tb_txt:>22}" + "".join(f"{a:>5}" for a in f["ponte"]))
        sus_all.append(f["sus_score"])
        if tb:
            tb_all.append(tb["score"] / len(tb["correct"]))
        for i, a in enumerate(f["ponte"]):
            ponte_all[i].append(a)
    n = len(fbs)
    print(f"\n{n} katılımcı")
    print(f"Ortalama SUS: {sum(sus_all) / n:.1f}  (68 ortalama, 80 üstü iyi kabul edilir)")
    if tb_all:
        print(f"Anlama kontrolü, ilk denemede ortalama doğru oranı: %{100 * sum(tb_all) / len(tb_all):.0f}")
    for i, q in enumerate(PONTE):
        print(f"S{i + 1} ({q}) ortalama: {sum(ponte_all[i]) / n:.1f} / 5")
    comments = [f"{f['participant']}: {f['comment']}" for f in fbs if f["comment"]]
    if comments:
        print("\nYorumlar:")
        for c in comments:
            print("  - " + c)


if __name__ == "__main__":
    main()
