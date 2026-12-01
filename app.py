"""Ponte web arayüzü.

Çalıştırmak için (ponte klasöründe, sanal ortam açıkken):
    streamlit run app.py
Tarayıcıda http://localhost:8501 açılır. Ollama'nın açık olması gerekir.
"""
import os
import sys
import threading
import urllib.error
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)                                   # data/ ve results/ yolları buna göre
sys.path.insert(0, str(ROOT / "src"))

# Projenin kendi modülleri (src/) bir dosya DEĞİŞİNCE yeniden yüklenir: Streamlit'i kapatıp açmak
# gerekmez (Streamlit sadece app.py'yi kendisi yeniler). Aynı anda birden çok kullanıcı varken
# (internet sürümü) yükleme yarışmasın diye kilitle ve sırayla yapılır.
if not hasattr(sys, "_ponte_reload"):
    sys._ponte_reload = {"lock": threading.Lock(), "mtimes": {}}
with sys._ponte_reload["lock"]:
    _now = {f.stem: f.stat().st_mtime for f in (ROOT / "src").glob("*.py")}
    if _now != sys._ponte_reload["mtimes"]:
        for _name in _now:
            sys.modules.pop(_name, None)
        sys._ponte_reload["mtimes"] = _now
    import pipeline as p                          # noqa: E402
    import feedback as fb                         # noqa: E402
    import teachback as tb                        # noqa: E402
    import ocr                                    # noqa: E402
    import ui_style as ui                         # noqa: E402
    import llm                                    # noqa: E402
    from doctor_questions import deviation        # noqa: E402
    from explain import DISCLAIMER, EMERGENCY_NOTE, SEX_NOTE  # noqa: E402

# İnternet sürümü (Streamlit Community Cloud): Groq anahtarı sitenin "Secrets" ayarından gelir
try:
    if "GROQ_API_KEY" in st.secrets:
        os.environ.setdefault("GROQ_API_KEY", st.secrets["GROQ_API_KEY"])
except Exception:                                 # secrets dosyası yoksa sorun değil
    pass

st.set_page_config(page_title="Ponte", page_icon="🌉", layout="centered",
                   initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)


@st.cache_resource
def warm(model_name):
    """Sayfa açılınca modeli arka planda belleğe yükler; ilk istekte beklemeyi azaltır."""
    threading.Thread(target=p.warm_up, args=(model_name,), daemon=True).start()
    return True

MODEL_LABELS = {
    "groq:openai/gpt-oss-20b": "Bulutta, çok hızlı – GPT-OSS 20B (Groq)",
    "groq:openai/gpt-oss-120b": "Bulutta, daha güçlü – GPT-OSS 120B (Groq)",
    "llama3.1:8b": "Bu bilgisayarda, gizli – Llama 3.1 8B (Ollama)",
    "llama3.2:3b": "Bu bilgisayarda – Llama 3.2 3B (Ollama, hızlı ama hatalı)",
}


@st.cache_data(ttl=600, show_spinner=False)
def available_models():
    """Kullanılabilen modeller: Groq anahtarı varsa bulut, Ollama açıksa bu bilgisayar."""
    found = []
    if llm.groq_key():
        try:                                       # Groq'un model listesi değişebiliyor: hesapta olanlar
            cloud = {"groq:" + m for m in llm.groq_models()}
        except Exception:
            cloud = set(MODEL_LABELS)
        found = [m for m in MODEL_LABELS if llm.is_cloud(m) and m in cloud]
    if llm.ollama_running():
        found += [m for m in MODEL_LABELS if not llm.is_cloud(m)]
    return found


MODELS = available_models()
if st.session_state.get("model_choice") not in MODELS:
    st.session_state.pop("model_choice", None)
model = st.session_state.get("model_choice") or (MODELS[0] if MODELS else "llama3.1:8b")
CLOUD = llm.is_cloud(model)

STATUS_ICON = {"yüksek": "🔴 Yüksek", "düşük": "🔵 Düşük", "sınırda yüksek": "🟠 Sınırda yüksek",
               "sınırda düşük": "🟠 Sınırda düşük", "normal": "🟢 Normal"}


# ---------------------------------------------------------------- üst bölüm
st.markdown(ui.HERO_HTML, unsafe_allow_html=True)

# ---------------------------------------------------------------- rapor ekleme
EXAMPLES = {"İtalyanca": "it_010", "Almanca": "de_011", "İngilizce": "en_012", "İspanyolca": "es_010"}
st.session_state.setdefault("report_text", "")
st.session_state.setdefault("mode", None)
st.markdown(ui.tile_highlight(st.session_state["mode"]), unsafe_allow_html=True)


def take_file(name, data):
    """Yüklenen dosyayı / fotoğrafı metne çevirip metin kutusuna koyar."""
    try:
        with st.spinner("Rapor okunuyor…"):
            text_, warning = ocr.file_to_text(name, data)
    except RuntimeError:
        st.session_state["ocr_msg"] = ocr.status()[1]
        return
    except Exception as err:                       # okunamayan dosya, Tesseract hatası vb.
        st.session_state["ocr_msg"] = f"Dosya okunamadı ({type(err).__name__}: {err})"
        return
    if not text_.strip():
        st.session_state["ocr_msg"] = ("Fotoğrafta yazı bulunamadı. Raporu düz bir yere koyup, "
                                       "bütün sayfa görünecek şekilde ve ışık yansımadan tekrar çekin.")
        return
    st.session_state["report_text"] = text_
    st.session_state["ocr_msg"] = warning


with st.container(border=True):
    st.markdown("### Raporunuzu nasıl eklemek istersiniz?")
    c1, c2, c3 = st.columns(3)
    for col, (key, label, sub) in zip((c1, c2, c3), [
            ("camera", "📷  Fotoğraf çek", "Telefonun kamerasıyla"),
            ("file", "📄  Dosya yükle", "PDF, fotoğraf ya da metin"),
            ("paste", "📋  Metni yapıştır", "Kopyaladığınız rapor")]):
        if col.button(label, key=f"tile_{key}"):
            st.session_state["mode"] = key
            st.rerun()
        col.caption(sub)

    mode = st.session_state["mode"]
    if mode == "camera":
        ok, msg = ocr.status()
        if not ok:
            st.warning(msg)
        photo = st.file_uploader("Raporun fotoğrafını çekin ya da galeriden seçin",
                                 type=["jpg", "jpeg", "png", "webp"], key="photo",
                                 help="Telefonda bu düğme kamerayı açar. Raporu düz bir yere koyun, "
                                      "bütün sayfa görünsün ve ışık yansımasın.")
        shot = None
        if st.toggle("Bilgisayarın kamerasını kullan"):
            shot = st.camera_input("Raporu kameraya tutun", label_visibility="collapsed")
        for item in (photo, shot):
            if item is not None and st.session_state.get("last_file") != (item.name, item.size):
                st.session_state["last_file"] = (item.name, item.size)
                take_file(item.name if "." in item.name else "foto.jpg", item.getvalue())
    elif mode == "file":
        up = st.file_uploader("Rapor dosyası", type=["pdf", "txt", "jpg", "jpeg", "png", "webp"],
                              key="upload")
        if up is not None and st.session_state.get("last_file") != (up.name, up.size):
            st.session_state["last_file"] = (up.name, up.size)
            take_file(up.name, up.getvalue())

    ex_cols = st.columns([2.2, 1, 1, 1, 1])
    ex_cols[0].caption("Denemek için örnek rapor:")
    for col, (lang_name, stem) in zip(ex_cols[1:], EXAMPLES.items()):
        if col.button(lang_name, key=f"ex_{stem}"):
            st.session_state["report_text"] = Path(f"data/reports_messy/{stem}.txt").read_text(encoding="utf-8")
            st.session_state["mode"] = "paste"
            st.session_state["ocr_msg"] = ""
            st.rerun()

    if st.session_state.get("ocr_msg"):
        st.markdown(ui.note(ui.esc(st.session_state["ocr_msg"]), "ocr"), unsafe_allow_html=True)
    if mode or st.session_state["report_text"]:
        text = st.text_area("Rapor metni (gerekirse düzeltebilirsiniz)", key="report_text", height=220,
                            placeholder="Raporunuzun metnini buraya yapıştırın.")
    else:
        text = st.session_state["report_text"]
    go = st.button("Raporumu açıkla", type="primary", disabled=not text.strip())
    if not text.strip():
        st.caption("Düğme, rapor metni kutuya gelince açılır.")
    if CLOUD:
        st.caption("Sonuçlarınız birkaç saniye içinde görünür.")
    else:
        st.caption("Değerleriniz yaklaşık yarım dakikada görünür; yapay zekâ açıklamaları "
                   "birkaç dakika içinde arka planda iyileştirir.")

st.markdown(ui.TRUST_CLOUD_HTML if CLOUD else ui.TRUST_HTML, unsafe_allow_html=True)

def local_address(port=8501):
    """Bu bilgisayarın ev ağındaki adresi (telefondan açmak için). İnternete veri göndermez:
    UDP 'bağlantısı' sadece hangi ağ kartının kullanılacağını öğrenmek içindir."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("10.255.255.255", 1))
            ip = sock.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith("127.") else f"http://{ip}:{port}"


with st.expander("📱 Telefondan açın"):
    url = local_address()
    if url:
        st.markdown(f"Telefonunuz bu bilgisayarla **aynı Wi-Fi ağındayken** telefonun tarayıcısında açın:  \n"
                    f"### {url}")
        try:
            import io
            import qrcode
            buf = io.BytesIO()
            qrcode.make(url).save(buf)
            st.image(buf.getvalue(), width=200, caption="Ya da telefonun kamerasıyla bu kodu okutun")
        except ImportError:
            st.caption("QR kod için: pip install qrcode")
        st.caption("Açılmazsa: Wi-Fi'nin Windows'ta \"Özel ağ\" olarak ayarlı olduğunu ve Windows "
                   "Güvenlik Duvarı'nın Python'a izin verdiğini kontrol edin. Okul, yurt ya da kafe "
                   "ağları cihazların birbirini görmesini engelleyebilir.")
    else:
        st.caption("Bu bilgisayar şu an bir ağa bağlı görünmüyor.")

with st.expander("Gelişmiş ayarlar"):
    if MODELS:
        st.selectbox("Yapay zekâ nerede çalışsın?", MODELS, key="model_choice",
                     format_func=MODEL_LABELS.get,
                     help="Bulut: çok hızlı, ama rapor Groq'a gönderilir. "
                          "Bu bilgisayar: rapor bilgisayardan çıkmaz, ama daha yavaştır.")
    else:
        st.warning("Yapay zekâ bulunamadı: Ollama kapalı ve Groq anahtarı yok. Değerler yine okunur, "
                   "açıklamaları uygulamanın kendisi yazar.")
warm(model)

@st.cache_resource
def ai_jobs():
    """Arka planda çalışan yapay zekâ işleri (rapor parmak izi + model → iş durumu)."""
    return {}


if go:
    st.session_state.pop("result", None)
    try:
        with st.status("Raporunuz okunuyor…", expanded=False) as status:
            lang = p.detect_lang(text)
            read = p.read_report(text, model, code_first=True)
            if not read["rows"]:
                status.update(label="Raporda tanınan bir tahlil bulunamadı.", state="error")
                st.stop()
            status.update(label=f"{len(read['rows'])} tahlil okundu ({read['seconds']:.0f} sn)",
                          state="complete")
    except urllib.error.URLError as err:
        if not CLOUD:
            st.error("Dil modeline bağlanılamadı. Ollama açık mı? "
                     "Görev çubuğunda lama simgesi görünmüyorsa Ollama uygulamasını başlatın.")
        elif getattr(err, "code", None) == 401:
            st.error("Groq API anahtarı geçersiz. .streamlit/secrets.toml dosyasındaki anahtarı kontrol edin.")
        else:
            st.error("Bulut yapay zekâ servisine (Groq) bağlanılamadı. İnternet bağlantınızı kontrol edin "
                     "ya da Gelişmiş ayarlar'dan \"Bu bilgisayarda\" seçeneğini deneyin.")
        st.stop()
    rid = tb.report_id(text)
    expl0 = p.quick_explanation(read["rows"])            # anında: kodun güvenli cümleleri
    job_key = f"{rid}:{model}"
    job = {"live": [], "expl": None, "ques": None, "done": False, "error": None}
    ai_jobs()[job_key] = job
    threading.Thread(target=p.ai_job, args=(read["rows"], lang, model, job), daemon=True).start()
    st.session_state["result"] = {"lang": lang, "read": read, "expl": expl0, "rid": rid, "job": job_key,
                                  "ques": p.template_questions(expl0["facts"], lang),
                                  "teach": tb.make_questions(expl0["facts"], seed=int(rid, 16) % 10_000)}

def current_job(res):
    return ai_jobs().get(res.get("job"))


@st.fragment(run_every=2)
def explanation_view(res):
    """Açıklama: önce kodun cümleleri; yapay zekânın doğrulanmış cümleleri geldikçe onların yerine geçer."""
    facts = res["expl"]["facts"]
    job = current_job(res)
    abnormal = [c for c, f in facts.items() if f["flag"] != "N"]
    if job and job["expl"]:
        model_by = {c: [x["text"] for x in job["expl"]["accepted"] if x["fact"] == c] for c in abnormal}
        code_by = {c: [x["text"] for x in job["expl"]["added"] if x["fact"] == c] for c in abnormal}
    else:
        live = job["live"] if job else []
        model_by = {c: [x["text"] for x in live if x["fact"] == c and not x["problem"]] for c in abnormal}
        code_by = {c: [] if model_by[c] else [x["text"] for x in res["expl"]["added"] if x["fact"] == c]
                   for c in abnormal}
    if abnormal:
        if job and not job["done"]:
            n = sum(1 for c in abnormal if model_by[c])
            st.caption(f"✍️ Yapay zekâ açıklamaları daha anlaşılır hale getiriyor ({n}/{len(abnormal)}). "
                       f"Bu sırada okumaya ve soruları cevaplamaya başlayabilirsiniz.")
        elif job and job["error"]:
            st.caption("Yapay zekâ şu an çalışmadığı için açıklamaları uygulamanın kendisi yazdı.")
        st.caption("Yeşil bant referans aralığını, renkli çizgi sizin değerinizi gösterir. "
                   "Aralıktan en çok uzaklaşan değerler en üsttedir.")
    order = sorted(abnormal, key=lambda c: (not facts[c].get("urgent"), -deviation(facts[c])))
    pending = bool(job and not job["done"])
    for code in order:
        st.markdown(ui.result_card(facts[code], model_by[code] + code_by[code],
                                   by_code=not model_by[code] and not pending),
                    unsafe_allow_html=True)
    low = [f["name"] for f in facts.values() if f["flag"] == "L"]
    if low:
        st.markdown(ui.note(f"Referans aralığının altındaki değerleriniz ({ui.esc(', '.join(low))}) "
                            f"için doktorunuza danışmanız önerilir."), unsafe_allow_html=True)
    sex = [f["name"] for f in facts.values() if f["flag"] != "N" and f.get("sex_specific")]
    if sex:
        st.markdown(ui.note(f"{ui.esc(', '.join(sex))}: {SEX_NOTE}"), unsafe_allow_html=True)
    normal = [f["name"] for f in facts.values() if f["flag"] == "N"]
    if normal:
        with st.expander(f"Referans aralığında olan {len(normal)} sonucunuz"):
            st.write(", ".join(normal) + ".")
    if abnormal:
        st.markdown(ui.note(EMERGENCY_NOTE, "emergency"), unsafe_allow_html=True)
    st.caption("Açıklamayı okuduktan sonra **✅ Anladım mı?** sekmesinde 3 kısa soruyla "
               "kendinizi kontrol edebilirsiniz.")


@st.fragment(run_every=2)
def questions_view(res):
    job = current_job(res)
    ques = job["ques"] if job and job["ques"] else res["ques"]
    lang_tr = p.LANG_NAMES_TR[res["lang"]]
    if job and not job["done"]:
        st.caption("Yapay zekâ size özel soruları hazırlıyor; şimdilik hazır sorular gösteriliyor.")
    st.caption(f"Soruları Türkçe okuyun; doktorunuza {lang_tr} hallerini gösterebilirsiniz.")
    for i, q in enumerate(ques["final"], 1):
        c1, c2 = st.columns(2)
        c1.markdown(f"**{i}.** {q['tr']}")
        c2.markdown(f"_{q['doc']}_")
    export = "\n".join(f"{i}. {q['doc']}\n   ({q['tr']})" for i, q in enumerate(ques["final"], 1))
    st.download_button("Soruları indir (.txt)", export, file_name="doktor_sorulari.txt")


@st.fragment(run_every=2)
def verification_view(res):
    job = current_job(res)
    if not job or not job["done"] or not job["expl"]:
        st.caption("Yapay zekâ henüz yazıyor. Bitince burada kaç cümlenin doğrulamadan geçtiği görünecek.")
        if job:
            for x in job["live"]:
                if x["problem"]:
                    st.warning(f"**{x['problem']}** — {x['text']}")
        return
    e, q = job["expl"], job["ques"] or res["ques"]
    n_model = len(e["accepted"]) + len(e["rejected"])
    st.markdown(f"- Modelin yazdığı cümle: **{n_model}**\n"
                f"- Doğrulamadan geçen: **{len(e['accepted'])}**\n"
                f"- Reddedilen: **{len(e['rejected'])}**\n"
                f"- Kodun eklediği güvenli cümle: **{len(e['added'])}**\n"
                f"- Reddedilen doktor sorusu: **{len(q['rejected'])}**")
    for r in e["rejected"]:
        st.warning(f"**{r['problem']}** — {r['text']}")
    for r in q["rejected"]:
        st.warning(f"**{r['problem']}** — {r['tr']}")
    st.caption(f"Okuma {res['read']['seconds']:.0f} sn (modele sorulan satır: {res['read']['asked']}) · "
               f"açıklama {e['seconds']:.0f} sn · sorular {q['seconds']:.0f} sn")


# ---------------------------------------------------------------- sonuçlar
res = st.session_state.get("result")
if res:
    facts = res["expl"]["facts"]
    abnormal = [f for f in facts.values() if f["flag"] != "N"]
    urgent = [f["name"] for f in facts.values() if f.get("urgent")]

    st.divider()
    n_ab = len(abnormal)
    summary = (f"{p.LANG_NAMES_TR[res['lang']]} raporunuzda <b>{len(facts)} tahlil</b> okundu; "
               + (f"<b>{n_ab} tanesi</b> referans aralığının dışında." if n_ab
                  else "hepsi referans aralığında."))
    st.markdown(f'<p class="ponte-summary">{summary}</p>', unsafe_allow_html=True)

    if urgent:
        st.markdown(ui.note(f"<b>Önemli:</b> {ui.esc(', '.join(urgent))} değeriniz referans aralığının üst "
                            f"sınırının iki katından fazla. Bu sonuçları doktorunuzla en kısa sürede "
                            f"konuşun.", "urgent"), unsafe_allow_html=True)
    if abnormal:
        ab_codes = [c for c, f in facts.items() if f["flag"] != "N"]
        top = sorted(ab_codes, key=lambda c: (not facts[c].get("urgent"), -deviation(facts[c])))[:3]
        st.markdown(ui.top_summary(facts, top, len(ab_codes)), unsafe_allow_html=True)
    if res["read"]["unread"]:
        with st.expander(f"{len(res['read']['unread'])} satır okunamadı. Lütfen raporunuzdan kontrol edin."):
            st.caption("Bu satırlarda bir tahlil sonucu var gibi görünüyor ama tahlilin adı, değeri ya da "
                       "referans aralığı tam okunamadı. Önemli bir değer olabilir.")
            for line in res["read"]["unread"]:
                st.code(line, language=None)

    tab1, tab_tb, tab2, tab3, tab4, tab_fb = st.tabs(["💬 Açıklama", "✅ Anladım mı?", "📋 Sonuçlar",
                                                     "❓ Doktora sorular", "🔍 Doğrulama", "📝 Değerlendirme"])

    with tab1:
        explanation_view(res)

    with tab_tb:
        st.markdown("Açıklamayı doğru anladığınızdan emin olmak için 3 kısa soru. "
                    "Yanlış cevap verirseniz doğru bilgi tekrar gösterilir.")
        st.caption("Cevaplarınız projenin değerlendirmesi için kaydedilir; raporunuz ve kişisel "
                   "bilgileriniz kaydedilmez.")
        questions = res["teach"]
        with st.form(f"teachback_{res['rid']}"):
            answers = [st.radio(f"**{i}.** {q['question']}", q["options"], index=None,
                                key=f"tb_{res['rid']}_{i}") for i, q in enumerate(questions, 1)]
            sent = st.form_submit_button("Cevapları kontrol et", type="primary")
        if sent:
            if any(a is None for a in answers):
                st.warning("Lütfen bütün soruları cevaplayın.")
            else:
                key = f"tb_attempt_{res['rid']}"
                st.session_state[key] = st.session_state.get(key, 0) + 1
                correct = tb.log_result(res["rid"], model, questions, answers, st.session_state[key])
                for i, (q, ok) in enumerate(zip(questions, correct), 1):
                    if ok:
                        st.success(f"**{i}.** Doğru: {q['answer']}", icon="✅")
                    else:
                        st.error(f"**{i}.** Doğru cevap: **{q['answer']}**  \n{q['explain']}", icon="❌")
                score = sum(correct)
                if score == len(questions):
                    st.balloons()
                    st.markdown(f"### {score}/{len(questions)} — Açıklamayı çok iyi anlamışsınız!")
                else:
                    st.markdown(f"### {score}/{len(questions)}")
                    st.markdown("Kırmızı kutulardaki bilgileri okuyup **Açıklama** sekmesine bir kez "
                                "daha göz atın; isterseniz soruları tekrar cevaplayabilirsiniz.")

    with tab2:
        table = p.results_table(facts)
        table["Durum"] = table["Durum"].map(STATUS_ICON)
        st.dataframe(table, hide_index=True)

    with tab3:
        questions_view(res)

    with tab4:
        verification_view(res)

    with tab_fb:
        st.markdown("Ponte'yi denediğiniz için teşekkürler! Bu kısa anket bitirme projesinin "
                    "değerlendirmesinde kullanılacak (yaklaşık 3 dakika).")
        st.caption("İsminiz kaydedilmez; size verilen katılımcı kodunu yazın (ör. K1). "
                   "1 = Kesinlikle katılmıyorum, 5 = Kesinlikle katılıyorum.")
        done_key = f"fb_done_{res['rid']}"
        if st.session_state.get(done_key):
            st.success("Cevaplarınız kaydedildi. Katkınız için çok teşekkürler!", icon="🙏")
        else:
            with st.form(f"feedback_{res['rid']}"):
                code = st.text_input("Katılımcı kodu", max_chars=10, placeholder="K1")
                st.markdown("**Uygulamayı kullanma deneyiminiz**")
                sus = [st.radio(f"{i}. {q}", fb.SCALE, index=None, horizontal=True, key=f"sus_{i}")
                       for i, q in enumerate(fb.SUS, 1)]
                st.markdown("**Ponte hakkında**")
                ponte = [st.radio(q, fb.SCALE, index=None, horizontal=True, key=f"pq_{i}")
                         for i, q in enumerate(fb.PONTE, 1)]
                comment = st.text_area("Neyi beğendiniz, neyi değiştirelim? (isteğe bağlı)")
                send = st.form_submit_button("Cevaplarımı gönder", type="primary")
            if send:
                if not code.strip() or any(a is None for a in sus + ponte):
                    st.warning("Lütfen katılımcı kodunu yazın ve bütün soruları cevaplayın.")
                else:
                    fb.save(code, res["rid"], [int(a) for a in sus], [int(a) for a in ponte], comment)
                    st.session_state[done_key] = True
                    st.rerun()

    st.markdown(ui.note(DISCLAIMER), unsafe_allow_html=True)

st.markdown(ui.FOOTER_CLOUD_HTML if CLOUD else ui.FOOTER_HTML, unsafe_allow_html=True)
