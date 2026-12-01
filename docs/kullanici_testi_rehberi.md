# Ponte – Kullanıcı testi rehberi

**Amaç:** Gerçek kullanıcıların Ponte'yi kolay kullanıp kullanamadığını ve açıklamayı doğru anlayıp anlamadığını ölçmek.
**Katılımcı:** 3–5 kişi. Türkçe konuşan, tıp eğitimi almamış kişiler en iyisi (eş, akraba, arkadaş). Bilgisayar bilgisi gerekmez.
**Süre:** kişi başı 15–20 dakika (5 dakikası uygulamanın çalışmasını beklemek).

## Hazırlık (test başlamadan önce)
1. Ollama açık olsun, Streamlit'i başlat: `streamlit run app.py`.
2. Sayfa bir kez açılsın; model belleğe yüklensin (ilk raporu biraz hızlandırır).
3. Her katılımcıya bir kod ve **farklı** bir rapor ver (aynı rapor iki kişiye verilmesin, sonuçlar karışmasın):

| Kod | Rapor |
|---|---|
| K1 | "İtalyanca" örnek raporu |
| K2 | "Almanca" örnek raporu |
| K3 | "İngilizce" örnek raporu |
| K4 | "İspanyolca" örnek raporu |
| K5 | Fotoğraf: `data/sample_photos/ornek_foto_de_011.jpg` (📷 Fotoğraf çek ile) |

## Katılımcıya söyleyeceklerin
> "Yurt dışında yaşadığını ve doktorun sana bu kan tahlili raporunu verdiğini düşün. Rapor yabancı dilde. Bu uygulamayla raporunu anlamaya çalış. Ben seni değil uygulamayı test ediyorum; takılırsan bu uygulamanın kusurudur. Raporlar gerçek değil, uydurma. İsmin hiçbir yere kaydedilmeyecek; istediğin an bırakabilirsin."

## Test adımları
1. **Görev:** "Raporunu uygulamaya ekle ve açıklat." Katılımcı kendisi yapsın. Takılmadıkça yardım etme; nerede takıldığını not al.
2. **Bekleme (~5 dk):** Bu sırada sonuçlar hakkında konuşma. Değerler tablosu çıkınca kendi kendine bakabilir.
3. **Okuma:** Katılımcı "Açıklama" sekmesini kendi hızında okusun.
4. **Anlama kontrolü:** "✅ Anladım mı?" sekmesindeki 3 soruyu cevaplasın. **İlk deneme sayılır**, ipucu verme.
5. **Anket:** "📝 Değerlendirme" sekmesinde kodunu (K1 vb.) yazıp anketi doldursun.
6. **Kısa sohbet (2 dk):** "En çok neyi beğendin? Neyi değiştirirdin?" Cevapları anketin yorum alanına yazabilir.

## Senin not alacakların (kâğıda)
- Kod, tarih
- Rapor eklemeyi kendi başına yapabildi mi? (evet / yardımla / hayır)
- Nerede takıldı, ne sordu?
- Dikkatini çeken bir yorum ya da tepki

## Test bitince
Terminalde: `python src/user_test_report.py`
Her katılımcının SUS puanını, anlama kontrolü sonucunu ve anket ortalamalarını tablo halinde gösterir.

## Etik not (tezde yazılacak)
- Gerçek sağlık verisi kullanılmadı; bütün raporlar sentetik.
- Katılımcıların isimleri kaydedilmedi; yalnızca kod (K1–K5) kullanıldı.
- Katılım gönüllüydü; katılımcılar istedikleri an bırakabilirdi.
