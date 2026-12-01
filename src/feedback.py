"""Kullanıcı testi anketi: SUS (Sistem Kullanılabilirlik Ölçeği) + Ponte'ye özel 3 soru.

SUS (Brooke, 1996): 10 madde, 1 (Kesinlikle katılmıyorum) – 5 (Kesinlikle katılıyorum).
Puan: tek numaralı maddeler (x − 1), çift numaralı maddeler (5 − x); toplam × 2,5 → 0–100.
Yaygın yorum: ~68 ortalama kabul edilir; 80 üstü iyi, 85 üstü mükemmel.
Cevaplar kişisel bilgi olmadan results/feedback/feedback.jsonl dosyasına yazılır
(katılımcı kodu, ör. "K1", isim yerine kullanılır).
"""
import json
import time
from pathlib import Path

LOG = Path("results/feedback/feedback.jsonl")
SCALE = ["1", "2", "3", "4", "5"]

SUS = [
    "Bu uygulamayı sık sık kullanmak isteyeceğimi düşünüyorum.",
    "Uygulamayı gereksiz derecede karmaşık buldum.",
    "Uygulamanın kullanımının kolay olduğunu düşündüm.",
    "Bu uygulamayı kullanabilmek için teknik bilgisi olan birinin yardımına ihtiyaç duyacağımı düşünüyorum.",
    "Uygulamadaki farklı bölümlerin birbiriyle iyi bütünleştiğini düşündüm.",
    "Uygulamada çok fazla tutarsızlık olduğunu düşündüm.",
    "Çoğu insanın bu uygulamayı kullanmayı çok çabuk öğreneceğini düşünüyorum.",
    "Uygulamayı kullanmayı çok zahmetli buldum.",
    "Uygulamayı kullanırken kendimden emin hissettim.",
    "Bu uygulamayı kullanmaya başlamadan önce birçok şey öğrenmem gerekti.",
]

PONTE = [
    "Açıklama, tahlil sonuçlarımı anlamama yardımcı oldu.",
    "Açıklamadaki bilgilere güvendim.",
    "Yurt dışında bir hastanede bu uygulamayı kullanırdım.",
]


def sus_score(answers):
    """10 cevaptan (1–5) SUS puanı (0–100)."""
    total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
    return total * 2.5


def save(participant, rid, sus_answers, ponte_answers, comment, path=LOG):
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "participant": participant.strip(), "report": rid,
           "sus": sus_answers, "sus_score": sus_score(sus_answers), "ponte": ponte_answers,
           "comment": comment.strip()}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
