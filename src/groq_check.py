"""Groq bağlantısını ve hızını dener (anahtarı ekrana yazmaz).
Kullanım:  python src/groq_check.py                  (önce açık modelleri listeler)
           python src/groq_check.py MODEL_ADI        (listeden bir modeli dener)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm                                        # noqa: E402
import pipeline as p                              # noqa: E402

print("Anahtar bulundu:", bool(llm.groq_key()))
try:
    available = llm.groq_models()
except Exception as err:
    print("Model listesi alınamadı:", err)
    sys.exit(1)
print("Bu hesapta açık modeller:")
for m in available:
    print("   ", m)
wanted = [a for a in sys.argv[1:] if not a.startswith("-")]
model = "groq:" + (wanted[0] if wanted else "openai/gpt-oss-20b")
if model[5:] not in available:
    print(f"\n{model[5:]} bu listede yok. Listeden bir model adıyla tekrar deneyin, örneğin:")
    print(f"    python src/groq_check.py {available[0] if available else 'MODEL_ADI'}")
    sys.exit(1)
print("\nDenenen model:", model)
for name in ["it_010", "de_011"]:
    text = (Path(__file__).resolve().parent.parent / "data" / "reports_messy" / f"{name}.txt").read_text(encoding="utf-8")
    t = time.time()
    try:
        r = p.read_report(text, model, code_first=True)
    except Exception as err:
        print("\nHATA:", err)
        sys.exit(1)
    t_read = time.time() - t
    job = {"live": [], "expl": None, "ques": None, "done": False, "error": None}
    t = time.time()
    p.ai_job(r["rows"], name[:2], model, job)
    t_ai = time.time() - t
    if job["error"]:
        print(name, "HATA:", job["error"][:300])
        continue
    e, q = job["expl"], job["ques"]
    print(f"\n{name}: okuma {t_read:.1f} sn ({len(r['rows'])} tahlil, modele sorulan satır {r['asked']}) | "
          f"açıklama + sorular {t_ai:.1f} sn")
    print(f"  cümle: kabul {len(e['accepted'])}, red {len(e['rejected'])}, kodun eklediği {len(e['added'])} | "
          f"soru: {len(q['final'])}, reddedilen {len(q['rejected'])}")
    for x in e["accepted"][:2]:
        print("  örnek:", x["text"])
    for x in e["rejected"]:
        print("  RED:", x["problem"], "|", x["text"])
