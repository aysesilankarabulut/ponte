"""Ponte'nin uçtan uca akışı: rapor metni → okuma → açıklama → doktor soruları.

Komut satırındaki deney betiklerinin (read_hybrid.py, explain.py, doctor_questions.py)
yaptığı işi tek bir rapor için, fonksiyon olarak yapar. Web arayüzü (app.py) bunu kullanır.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import doctor_questions as dq
import explain as ex
import read_hybrid as rh
from parse_rules import canonical_units
from read_llm import candidate_lines
from verify import check_question, check_sentence, verify

TESTS = pd.read_csv("data/tests.csv")
NAMES = pd.read_csv("data/names_tr.csv").set_index("loinc").to_dict("index")
UNITS = canonical_units()
LANG_NAMES_TR = dq.LANG_NAMES_TR


def detect_lang(text):
    """Raporun dilini, içinde geçen tahlil adlarına bakarak tahmin eder."""
    low = text.lower()
    score = {lang: sum(1 for n in TESTS[f"name_{lang}"] if str(n).lower() in low)
             for lang in ["it", "de", "en", "es"]}
    return max(score, key=score.get)


UNIT_TESTS = {}
for _code, _unit in UNITS.items():
    UNIT_TESTS.setdefault(_unit, []).append(_code)


def direct_code(line):
    """Satırdaki birim yalnızca TEK bir tahlile aitse (ör. fL → MCV), o tahlilin kodu; değilse None."""
    found = [u for u in UNIT_TESTS if rh.find_unit(line, u) >= 0]
    if len(found) == 1 and len(UNIT_TESTS[found[0]]) == 1:
        return UNIT_TESTS[found[0]][0]
    return None


def looks_like_test(line):
    """Satırın adı bilinen bir tahlile benziyor ve içinde bir sayı var mı? (birimi bozuk olsa bile)
    Böyle bir satır okunamazsa sessizce kaybolmasın, kullanıcıya gösterilsin."""
    label = rh.line_label(line)
    if len(label) < 3 or not re.search(r"\d", line):
        return False
    if re.search(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", line):     # tarih satırı (rapor/doğum tarihi)
        return False
    if max(rh.name_similarity(label, c) for c in UNITS) >= 0.6:
        return True
    # OCR, adın arkasına çöp harfler ekleyebilir ('Eisen ve. essen 41,4'): ilk 1-2 kelimeye de bak
    words = rh._key(line).split()
    for k in (1, 2):
        head = " ".join(words[:k])
        if len(head) >= 3 and max(rh.name_similarity(head, c) for c in UNITS) >= 0.8:
            return True
    return False


CODE_THRESHOLD = 0.7    # ad benzerliği eşiği: geliştirme raporlarında 3000 satırda 0 yanlış atama


def code_assign(line):
    """Satırı modele sormadan kodla atar: birimi tek tahlile aitse ya da adı (ad benzerliği ≥ 0,7)
    aynı birimdeki tahliller arasında açıkça birine uyuyorsa. Emin değilse None."""
    candidates = [c for c, u in UNITS.items() if rh.find_unit(line, u) >= 0]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        return None
    label = rh.line_label(line)
    best = max(candidates, key=lambda c: rh.name_similarity(label, c))
    return best if rh.name_similarity(label, best) >= CODE_THRESHOLD else None


def read_report(text, model, direct=False, code_first=False):
    """Rapordaki tahlil satırlarını okur. Okunan satırları ve okunamayan satırları döndürür.
    direct=True: birimi tek bir tahlile ait olan satırları modele sormadan kod atar (daha hızlı).
    code_first=True: kodun emin olduğu bütün satırları kod atar; dil modeline sadece birimi olan
    ama kodun emin olmadığı satırlar sorulur (rapor başına ortalama ~2 satır; en hızlı yol)."""
    lines = candidate_lines(text)
    pairs = []                                        # (satır no, kod)
    ask = list(range(1, len(lines) + 1))
    if code_first:
        for i in list(ask):
            code = code_assign(lines[i - 1])
            has_unit = any(rh.find_unit(lines[i - 1], u) >= 0 for u in UNIT_TESTS)
            if code:
                pairs.append({"n": i, "code": code})
            if code or not has_unit:                  # birimi olmayan satır zaten okunamaz
                ask.remove(i)
    elif direct:
        for i in list(ask):
            code = direct_code(lines[i - 1])
            if code:
                pairs.append({"n": i, "code": code})
                ask.remove(i)
    start = time.time()
    raw = ""
    if ask:
        prompt = rh.numbered([lines[i - 1] for i in ask])
        raw = rh.ask_model(model, rh.build_instructions(TESTS), prompt, rh.answer_schema(UNITS.keys()))
        try:
            for x in json.loads(raw)["lines"]:
                k = int(x["n"])
                if 1 <= k <= len(ask):
                    pairs.append({"n": ask[k - 1], "code": str(x.get("code"))})   # asıl satır numarası
        except (ValueError, KeyError, TypeError):
            pass
    seconds = time.time() - start
    merged = json.dumps({"lines": pairs})
    rows = rh.rows_from_answer(merged, text, UNITS)
    # Referans aralığı okunamayan satırlar açıklamaya girmez: aralık yoksa "normal" mi
    # "yüksek" mi bilinemez; sessizce "normal" saymak tehlikeli olur. Kullanıcıya gösterilir.
    no_range = [r for r in rows if r["low"] is None and r["high"] is None]
    rows = [r for r in rows if r not in no_range]
    used = {r["line"] for r in rows}
    # okunamayan satırlar: bilinen bir birim içeren ama hiçbir tahlile bağlanamayan satırlar
    unread = [lines[r["line"] - 1].strip() for r in no_range if r.get("line")]
    unread += [line.strip() for i, line in enumerate(lines, 1)
               if i not in used and (any(rh.find_unit(line, u) >= 0 for u in UNIT_TESTS)
                                     or looks_like_test(line))]
    return {"rows": rows, "unread": unread, "raw": raw, "seconds": seconds,
            "asked": len(ask), "direct": len(lines) - len(ask)}


def explain_rows(rows, model, chunks=1):
    """Okunan satırları sade Türkçeyle açıklar; her cümle doğrulamadan geçer.
    chunks>1: normal dışı sonuçlar parçalara bölünüp modele aynı anda gönderilir
    (Ollama birden fazla isteği paralel işleyebiliyorsa daha hızlı)."""
    facts = ex.build_facts(rows, NAMES)
    abnormal = [c for c, f in facts.items() if f["flag"] != "N"]
    start = time.time()
    groups = [abnormal[i::chunks] for i in range(chunks)] if abnormal else []
    groups = [g for g in groups if g]

    def ask(group):
        return ex.parse_sentences(ex.ask_model(model, {c: facts[c] for c in group}))

    sentences = []
    if groups:
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            for part in pool.map(ask, groups):
                sentences += part
    accepted, rejected, added = verify(sentences, facts)
    # cümleleri rapordaki tahlil sırasına koy
    order = {c: i for i, c in enumerate(facts)}
    accepted.sort(key=lambda s: order.get(s["fact"], 999))
    return {"facts": facts, "accepted": accepted, "rejected": rejected, "added": added,
            "markdown": ex.render(facts, accepted, added), "seconds": time.time() - start}


OBJECT_RE = re.compile(r"\{[^{}]*\}")


def explain_stream(rows, model):
    """Açıklamayı model yazdıkça verir. Her tamamlanan cümle hemen doğrulanır.
    Üretir: ("cümle", {fact, text, problem}) ... ve en sonda ("bitti", sonuç)."""
    facts = ex.build_facts(rows, NAMES)
    start = time.time()
    text, seen, sentences = "", 0, []
    if any(f["flag"] != "N" for f in facts.values()):
        for piece in ex.stream_model(model, facts):
            text += piece
            body = text[text.find("["):] if "[" in text else ""
            found = OBJECT_RE.findall(body)
            for obj in found[seen:]:
                try:
                    s = json.loads(obj)
                except ValueError:
                    continue
                if "fact" in s and "text" in s:
                    sentences.append(s)
                    yield "cümle", {**s, "problem": check_sentence(s, facts)}
            seen = len(found)
    accepted, rejected, added = verify(sentences, facts)
    order = {c: i for i, c in enumerate(facts)}
    accepted.sort(key=lambda s: order.get(s["fact"], 999))
    yield "bitti", {"facts": facts, "accepted": accepted, "rejected": rejected, "added": added,
                    "markdown": ex.render(facts, accepted, added), "seconds": time.time() - start}


def doctor_questions(facts, lang, model):
    """Hastanın doktoruna sorabileceği soruları Türkçe ve rapor dilinde hazırlar."""
    doc_names = dict(zip(TESTS.loinc, TESTS[f"name_{lang}"]))
    codes = dq.top_abnormal(facts)
    start = time.time()
    proposed, rejected = [], []
    if codes:
        raw = dq.ask_model(model, facts, codes, lang, doc_names)
        try:
            proposed = json.loads(raw)["questions"][:2 * len(codes)]
        except (ValueError, KeyError, TypeError):
            proposed = []
    accepted = []
    for q in proposed:
        problem = check_question(q, facts, lang)
        if problem:
            rejected.append({**q, "problem": problem})
        elif q["fact"] in codes:
            accepted.append(q)
    final = dq.compose(accepted, facts, codes, lang, doc_names)
    return {"final": final, "rejected": rejected, "seconds": time.time() - start}


def results_table(facts):
    """Arayüzde gösterilecek sonuç tablosu."""
    rows = []
    for code, f in facts.items():
        rows.append({"Tahlil": f["name"],
                     "Değer": ex.fmt(f["value"]),
                     "Birim": f["unit"],
                     "Referans aralığı": f["range"],
                     "Durum": f["level"] or "normal"})
    order = {"yüksek": 0, "düşük": 0, "sınırda yüksek": 1, "sınırda düşük": 1, "normal": 2}
    return pd.DataFrame(rows).sort_values("Durum", key=lambda s: s.map(order), kind="stable")


def warm_up(model):
    """Modeli belleğe önceden yükler (ilk istekteki bekleme süresini azaltır)."""
    import urllib.request
    import llm
    if llm.is_cloud(model):                      # bulutta model hep hazır
        return
    body = json.dumps({"model": model, "messages": [], "keep_alive": "30m"}).encode("utf-8")
    req = urllib.request.Request(rh.OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=300).read()
    except Exception:
        pass


def quick_explanation(rows):
    """Modelsiz, anında açıklama: her normal dışı sonuç için kodun güvenli cümlesi."""
    facts = ex.build_facts(rows, NAMES)
    accepted, rejected, added = verify([], facts)
    return {"facts": facts, "accepted": accepted, "rejected": rejected, "added": added,
            "markdown": ex.render(facts, accepted, added), "seconds": 0.0}


def template_questions(facts, lang):
    """Modelsiz, anında doktor soruları (5 dilde hazır şablonlar)."""
    doc_names = dict(zip(TESTS.loinc, TESTS[f"name_{lang}"]))
    final = dq.compose([], facts, dq.top_abnormal(facts), lang, doc_names)
    return {"final": final, "rejected": [], "seconds": 0.0}


def ai_job(rows, lang, model, job):
    """Arka planda çalışır: dil modeli açıklamayı ve doktor sorularını yazar. Sonuçları 'job'
    sözlüğüne yazar; arayüz bu sözlüğe bakarak ekranı yeniler. Streamlit'e dokunmaz."""
    try:
        for kind, item in explain_stream(rows, model):
            if kind == "cümle":
                job["live"].append(item)
            else:
                job["expl"] = item
        job["ques"] = doctor_questions(job["expl"]["facts"], lang, model)
    except Exception as err:                          # Ollama kapalı vb.: kodun açıklaması kalır
        job["error"] = f"{type(err).__name__}: {err}"
    job["done"] = True
