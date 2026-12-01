"""Bulut modeliyle (Groq) bütün testleri tek komutla çalıştırır ve özet tablo yazar.

Kullanım:  python src/cloud_test.py                                (GPT-OSS 20B)
           python src/cloud_test.py --model groq:openai/gpt-oss-120b

Yapılanlar (deney günlüğündeki testlerin aynısı):
  1. Son test: 60 hiç görülmemiş rapor, arayüzdeki okuma yolu (kod-önce)      → results/final/...
  2. Türkçe açıklama: 20 geliştirme raporu (dil başına 5), doğrulamayla       → results/explanations/...
  3. Doktor soruları: 4 rapor (dil başına 1)                                  → results/questions/...
Yarıda kalırsa tekrar çalıştırın: biten raporlar atlanır.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ["it", "de", "en", "es"]


def run(args, show=lambda line: True):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for line in proc.stdout:
        if show(line):
            print(line.rstrip(), flush=True)
    if proc.wait() != 0:
        sys.exit(f"\nHata oluştu ({args[0]}). Yukarıdaki mesaja bakın; tekrar çalıştırınca kaldığı yerden devam eder.")


def folder(model):
    return model.replace(":", "_").replace("/", "_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="groq:openai/gpt-oss-20b")
    m = ap.parse_args().model

    print(f"\n### 1/3 Son test (60 rapor, okuma) – {m}", flush=True)
    run(["src/final_test.py", "--model", m, "--code-first"])

    print(f"\n### 2/3 Türkçe açıklama (20 rapor) – {m}", flush=True)
    run(["src/explain.py", "--model", m, "--n", "5"],
        show=lambda l: l.startswith(("=====", "  REDDED", "Model:")) or "zaten var" in l or "bağlanılamadı" in l)

    print(f"\n### 3/3 Doktor soruları (4 rapor) – {m}", flush=True)
    run(["src/doctor_questions.py", "--model", m, "--n", "1"],
        show=lambda l: l.startswith(("=====", "  RED", "Model:")) or "zaten var" in l or "bağlanılamadı" in l)

    # ---- özet
    ex_dir = ROOT / "results" / "explanations" / folder(m)
    n = acc = rej = add = 0
    secs = []
    for lang in LANGS:
        for i in range(1, 6):
            f = ex_dir / f"{lang}_{i:03d}.json"
            if f.exists():
                d = json.loads(f.read_text(encoding="utf-8"))
                n += 1
                acc += len(d["accepted"])
                rej += len(d["rejected"])
                add += len(d["added"])
                secs.append(d["seconds"])
    q_dir = ROOT / "results" / "questions" / folder(m)
    q_acc = q_rej = q_n = 0
    for f in q_dir.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        q_n += 1
        q_acc += len(d["accepted"])
        q_rej += len(d["rejected"])
    total = acc + rej
    print(f"\n========== AÇIKLAMA ÖZETİ: {n} rapor, {m} ==========")
    print(f"Modelin yazdığı cümle: {total}")
    print(f"Reddedilen: {rej} ({rej / total:.1%})" if total else "Reddedilen: -")
    print(f"Kodun eklediği güvenli cümle: {add}")
    print(f"Ortalama süre: {sum(secs) / len(secs):.1f} sn/rapor" if secs else "")
    print(f"\n========== DOKTOR SORULARI: {q_n} rapor ==========")
    print(f"Kabul edilen model sorusu: {q_acc}, reddedilen: {q_rej}")


if __name__ == "__main__":
    main()
