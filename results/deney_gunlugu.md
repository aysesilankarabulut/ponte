# Ponte – Deney günlüğü (tez için ham malzeme)

Bütün sayılar sentetik raporlarla ölçüldü (gerçek hasta verisi yok).
Donanım: dizüstü bilgisayar, Intel Iris Xe (tümleşik), 16 GB RAM, sadece işlemci (CPU).
Modeller Ollama ile yerel olarak çalıştı, sıcaklık 0.

## 1. Veri
- `tests.csv`: 30 tahlil; LOINC kodu, 4 dilde ad, birim ve referans aralığı.
- Temiz raporlar: 4 dil × 25 = 100 rapor (seed 42).
- Dağınık raporlar: 4 dil × 25 = 100 rapor (seed 43).
  - 4 biçim: classic, dots, colon, columns.
  - Kısaltmalar, büyük harf, OCR hataları, H/L işaretleri ve farklı aralık yazımları içerir.
- Ayrım: her dilde 001–005 geliştirme (20 rapor), 006–025 test (80 rapor).

## 2. Rapor okuma (20 geliştirme raporu, 248 normal dışı değer)
| Yöntem | Alan doğruluğu | Kaçırılan anormal | sn/rapor |
|---|---|---|---|
| Kural tabanlı (regex) | %9,8 | 224 | – |
| 3B, rapor modu | %63,0 | 107 | 102 |
| 3B, satır modu | %61,2 | 99 | 134 |
| 3B, karma v1 | %41,5 | 150 | 152 |
| 3B, karma + JSON şeması | %69,7 | 74 | 65 |
| 3B, daraltmalı | %71,1 | 62 | 128 |
| **8B, karma + JSON şeması** | **%96,9** | **9** | 144 |

Notlar:
- Model büyüklüğü, tasarım hilelerinden daha belirleyici çıktı.
- 3B daraltmalı denemede model döngüye girdi: 460 satıra 857 cevap verdi.

## 3. Bağımsız test (8B karma, 80 rapor, 911 normal dışı değer)
- Doğruluk: **%96,2**. Kaçırılan anormal değer: 44/911 (%4,8). Ortalama 136 sn/rapor.
- Dillere göre: Almanca %94,0 · İngilizce %98,4 · İspanyolca %95,9 · İtalyanca %96,6.
- Biçimlere göre: classic %96,5 · colon %98,1 · columns %94,9 · dots %95,5.
- Kaçırılan 44 değerin 41'i satır hiç okunamadığı için kaçtı. Sadece 3'ü yanlış okunup "normal" denen değerdi.
- Okunamayan değerlerin dağılımı (100 raporda toplam 98): HbA1c 31, ürik asit 14, MCV 10, trombosit 8.

### 3a. Birim onarımı
Kural: modelin seçtiği tahlilin birimi satırda yoksa, satırdaki birime uyan tahliller arasından adı en çok benzeyen seçilir. Onarım, modelin kendi yaptığı bir atamanın üzerine yazmaz.

| | Onarımsız | Onarımlı |
|---|---|---|
| Geliştirme doğruluk | %96,9 | %98,7 |
| Geliştirme kaçırılan anormal | 9 | 4 |
| Test doğruluk | %96,2 | %97,9 |
| Test kaçırılan anormal | 44 | 25 |

- 52 satır onarıldı; 52'si de doğru.
- **Sınırlılık:** Bu kural, test setindeki hatalara bakılarak tasarlandı. Son ölçüm, hiç kullanılmamış yeni bir rapor setiyle (yeni seed) tekrarlanmalı.

### 3b. Ad tutarlılığı kontrolü
Bazı satırlarda model, birimi tutan ama adı tutmayan bir tahlil seçti. Örnekler: "Harnsäure" (ürik asit) satırına kalsiyum, "Gamma-GT" satırına ALP. Bu hata "okunamayan satır" uyarısı vermez, çünkü değer makul görünür.
- Kural: satırdaki ad, aynı birimdeki başka bir tahlille çok daha iyi uyuyorsa (benzerlik ≥ 0,85 ve en az 0,20 fark), kod modelin seçimini düzeltir.
- Aynı tahlile iki satır atanmışsa, adı daha iyi uyan satır kalır.

| | Onarımsız | Ad + birim onarımı |
|---|---|---|
| Geliştirme doğruluk | %96,9 | %100 |
| Test (80) doğruluk | %96,2 | %99,8 |
| Test (80) kaçırılan anormal | 44 | 2 |

- 111 düzeltme yapıldı; 111'i de doğru.
- Bu kural da 100 rapordaki hatalara bakılarak tasarlandı, bu yüzden son test yeni raporlarla yapıldı (bölüm 9).

## 4. Türkçe açıklama ve doğrulama (8B, 20 rapor, 248 normal dışı değer)
| Talimat sürümü | Reddedilen cümle | Kodun eklediği | sn/rapor |
|---|---|---|---|
| v1: ilk talimat | 77 (%31) | 131 | 183 |
| v2: "hiçbirine normal deme" + örnek | 44 (%18) | 44 | 194 |
| v3: uzman önerileri + düşük/yüksek/sınırda örnekleri | **1 (%0,4)** | 1 | 287 |

(Üç sürüm de güncel doğrulayıcıyla yeniden kontrol edildi.)

- v1'de 20 raporun 5'inde model, normal dışı **bütün** değerlere "normal aralığındadır" dedi (57 cümle). İlk doğrulayıcı bunları kaçırıyordu; "normal" iddiası kontrolü eklendi.
- v1'de bir raporda model yüzde hesapladı (13 cümle). Hepsi sayı hatası olarak reddedildi.
- v2'deki hataların çoğu, talimattaki tek örneğin (düşük değer) yüksek değerlere kopyalanmasıydı: "altında, yani yüksek".
- v3'te kalan tek hata: 217 mg/dL trigliserite "sınırda yüksek" denmesi (doğrusu "yüksek"). Kategori kontrolü bunu yakaladı.
- Bedel: talimat uzadıkça rapor başına süre arttı (183 → 287 sn).

### 4a. Hata ekleme deneyi (doğrulayıcının yakalama oranı)
| Kaynak | Cümle | Sayı | Yön | Normal | Teşhis | Küçümseme | Yanlış alarm |
|---|---|---|---|---|---|---|---|
| Kod cümleleri | 1159 | %100 | %100 | %100 | %100 | %100 | 0/1159 |
| 8B v3 cümleleri | 247 | %100 | %100 | %100 | %100 | %100 | 0/247 |

- Bilinen sınır: anlam hatalarını (ör. yanlış tıbbi tanım) doğrulayıcı yakalayamaz; bunun için uzman değerlendirmesi yapıldı.

### 4b. Küçük model (3B) ile açıklama
- İlk denemede 3B ilk raporda döngüye girdi ve 20 dakikalık zaman aşımına takıldı. Bunun üzerine cevap uzunluğu sınırı ve yarım cevaptan cümle kurtarma eklendi.
- Sınırla tekrar çalıştırıldı:
  - Süre: 142 sn/rapor (8B'nin yarısı).
  - 248 sonuçtan sadece 150'si için cümle yazdı; 7 cevap döngü nedeniyle yarıda kesildi.
  - Yazdığı cümlelerin 58'i reddedildi (%39), çoğu yön hatası ("altında, yani yüksek"). Ayrıca İngilizce parçalar ve bozuk kelimeler ("Şlksek") içeriyordu.
  - Kod 156 güvenli cümle eklemek zorunda kaldı.
- Sonuç: açıklama için 8B gerekli. Doğrulama katmanı sayesinde 3B'nin hataları kullanıcıya ulaşmadı.

## 5. Doktora sorulacak sorular
- v1 (4 rapor): 5 soru reddedildi (1 yön hatası, 4 çok cümleli). Ek sorunlar:
  - Bazı sorular doktor ağzından yazıldı ("seviyeniz").
  - İlaç/beslenme soruları çoğu raporda eksik kaldı.
  - Hangi tahlillerin sorulacağı seçimi gelişigüzeldi.
- v2:
  - Sorular, en çok sapan 3 sonuç için yazılıyor.
  - "Yanlış kişi" kontrolü eklendi.
  - 3 genel soru (tedavi, beslenme, tekrar) her raporda sabit.
  - Sonuç: 12/12 model sorusu kabul edildi.
- Arayüz denemesinde samimi hitap ("ALP değerin") görüldü; bunun için kural ve test eklendi.

## 6. Uzman değerlendirmesi
Ayrıntılar: `uzman_degerlendirme_ozeti.md`.
- Doğruluk 4,39/5 · anlaşılırlık 4,66/5 · tanımlar 4,67/5 · doktor soruları 14/14 uygun.
- "Majör bir hata yoktu."

## 7. Hız (it_010 raporu, 8B, CPU)
| Adım | Süre |
|---|---|
| Model yükleme (bellekteyken) | 2 sn |
| Okuma, bütün satırlar modele | 126 sn |
| Okuma, tek birimli satırları kod atıyor | **100 sn** (doğruluk aynı, 145/150) |
| Açıklama, tek istek | 195 sn |
| Açıklama, 3 paralel istek | 195 sn (kazanç yok: Ollama CPU'da istekleri sırayla işliyor) |
| Doktor soruları | 32 sn |

- Arayüzde okuma bitince değerler tablosu hemen gösteriliyor. Açıklama cümleleri yazıldıkça, doğrulandıktan sonra ekranda beliriyor.
- Kullanıcının boş ekrana baktığı süre ~1,5–2 dakika.

## 8. Yazılım testleri
- `tests/test_verify.py`: 28 birim testi. Gerçek model hatalarından türetilmiş regresyon testleri de var.

## 9. Son test (hiç görülmemiş raporlar)
- 60 yeni dağınık rapor: 4 dil × 15, yeni tohum (seed 44), `data/reports_final`. Geliştirme sırasında hiçbirine bakılmadı.
- Okuma web arayüzüyle aynı yoldan yapıldı: 8B karma okuyucu, tek birimli satırları kod atıyor, ardından ad ve birim onarımı.

| Ölçüt | Sonuç |
|---|---|
| Alan doğruluğu (genel) | **%100** |
| Her dil (de, en, es, it) | %100 |
| Her biçim (classic, colon, columns, dots) | %100 |
| Kaçırılan anormal değer | **0 / 692** |
| Okunamayan satır uyarısı | 0 |
| Kodun düzelttiği satır | 28 / 1800 |
| Ortalama okuma süresi | 113 sn/rapor |

**Yorum ve sınırlılık:**
- Sonuç, sistemin sentetik rapor üreticisinin içerdiği çeşitliliği tamamen çözebildiğini gösteriyor: 4 dil, 4 biçim, kısaltmalar, OCR hataları, aralık yazımları.
- Ama yeni tohum yalnızca değerleri ve birleşimleri değiştirir; tahlil adları, kısaltma listesi ve biçimler aynıdır.
- Bu yüzden %100, gerçek laboratuvar raporlarında da %100 anlamına gelmez. Gerçek raporlarda şunlar olabilir: başka biçimler, PDF/fotoğraf kaynaklı hatalar, listede olmayan tahliller, farklı birimler.
- Gerçek dünya başarısı ancak gerçek (anonim) raporlarla ölçülebilir. Bu, gelecek çalışma olarak önerilir.

## 10. Fotoğraftan okuma (kamera özelliği)
Akış: telefon fotoğrafı → Tesseract OCR (ita+deu+eng+spa, bu bilgisayarda) → OCR birim temizliği → 8B karma okuyucu → kullanıcı metni kontrol edip düzeltebilir.

Deney verisi:
- **Test:** son testteki 60 raporun "telefon fotoğrafı" hali (`make_photos.py`, seed 45). Her fotoğrafta farklı eğiklik (±2,5°), bulanıklık, kumlanma, kenar gölgesi, düşük çözünürlük ve JPEG sıkıştırması var.
- **Geliştirme:** ayarlar, `reports_messy` raporlarından ayrıca üretilen fotoğraflarla seçildi (seed 46). Test fotoğraflarına bakılarak ayar yapılmadı.

| Sürüm | Genel | classic | colon | columns | dots | Kaçırılan anormal | Uyarıda görünen | **Sessiz kayıp** | Yanlış sayı |
|---|---|---|---|---|---|---|---|---|---|
| v1: psm 6 | %86,0 | %95,7 | %98,5 | %86,2 | %64,1 | 78/692 | 11 | **67** | 32 |
| v2: psm 4 + "tahlile benzeyen satır" uyarısı | %89,0 | %93,4 | %98,7 | %79,3 | %83,2 | 69/692 | 48 | **21** | 15 |
| **v3: psm 4 ve 6, iyi olan seçilir (son)** | **%89,6** | %94,6 | %98,9 | %80,2 | %83,2 | 69/692 | 48 | **21** | 15 |

Bulgular:
- Noktalı biçimdeki ("Hemoglobin ........ 12,9") noktaları OCR harf ya da sayı sanıyor ("Eisen ve. essen 41,4"). Bazen bu sayıları değere karıştırıyor (kreatinin 0,8 → 58).
- psm 4 ("sütunlu metin") noktalı biçimi çok iyileştiriyor, ama boşluklu klasik tabloları kötüleştiriyor.
- Geliştirme fotoğraflarında (36 foto, değerin satırdan doğru çıkarılabilme oranı): psm 6 %84,3 · psm 4 %91,2 · **seçimli %94,5** (mümkün olan en iyi sonuç).
  - Seçim ölçütü: birimi ve değeri birlikte okunabilen satır sayısı.
- **Güvenlik:** v1'de kaçırılan anormal değerlerin çoğu kullanıcıya hiç gösterilmeden kayboluyordu (67). "Adı bir tahlile benzeyen, sayı içeren ama okunamayan satırı göster" kuralıyla sessiz kayıp 21'e indi.
  - Bu kural temiz metinde (60 rapor) 0 yanlış uyarı verdi.
- Siyah-beyaza çevirme (eşikleme) OCR'ı kötüleştirdi (%83–87); kullanılmadı.
- Son sürümde (v3) 60 fotoğrafta ortalama süre: OCR 6 sn + okuma 120 sn.
- Kalan en zayıf biçim, "columns" (%80,2). Bu biçimdeki dar sütunları OCR bazen kaydırıyor; düzeltme denenmedi (zaman).
- Karşılaştırma: aynı 60 rapor metin olarak verildiğinde %100 (bölüm 9). Yani fotoğraftaki kayıp tamamen OCR aşamasından geliyor.
- **Sınırlılık:** Fotoğraflar sentetik bozulmalarla üretildi; gerçek telefon fotoğraflarında (perspektif, buruşuk kâğıt, el yazısı notlar) sonuç farklı olabilir. Bu yüzden arayüzde OCR metni analizden önce kullanıcıya gösterilir ve düzeltilebilir.

## 11. Hızlandırma: önce kod okur, model sadece emin olunamayan satıra bakar
Sorun: Kullanıcı testi sırasında uygulamanın çok yavaş olduğu görüldü. Okuma ~2 dakika, açıklama 3–5 dakika sürüyordu ve kullanıcı bu sürede boş ekrana bakıyordu.

Yapılan değişiklik:
- **Kod-önce okuma:** Satırdaki birime uyan tek bir tahlil varsa, kod onu doğrudan atar. Birden fazla aday varsa, adı en çok benzeyen aday seçilir; ama benzerlik en az 0,7 olmalı. Kodun emin olamadığı satırlar (çoğunlukla "HB", "ALP" gibi kısaltmalar) modele sorulur.
- **Anında sonuç:** Okuma biter bitmez ekranda şunlar hazır olur: sonuç kartları, kodun yazdığı güvenli açıklama cümleleri, hazır doktor soruları ve "Anladım mı?" soruları.
- **Arka planda yapay zekâ:** Model açıklamaları ve doktor sorularını arka planda yazar. Her cümle doğrulamadan geçince ekrandaki kod cümlesinin yerine geçer.

| Ölçüt | Sonuç |
|---|---|
| Kodun doğrudan atadığı satır | %94 |
| Kodun yanlış atadığı satır (eşik 0,7; dağınık + son setler, 4800 satır) | **0** |
| Rapor başına modele sorulan satır | ~1,9 (önceden bütün satırlar) |
| Alan doğruluğu | %99,8 (önceki yöntemle aynı düzeyde) |

- Kullanıcının ilk sonucu görme süresi ~2 dakikadan yaklaşık yarım dakikaya indi (arayüzde gözlem; ayrıca ölçülmedi).
- Bu değişiklik, kullanıcı testinden gelen geri bildirimle yapıldı. K5 ve K4 testi hızlandırılmış sürümle yaptı.

## 12. Kullanıcı testi
Yöntem: Ayrıntılar `kullanici_testi_rehberi.md` dosyasında.
- Katılımcı rapor okuyup açıklamayı inceledi, "Anladım mı?" bölümündeki 3 soruyu cevapladı, sonra anketi doldurdu.
- Anket: SUS (10 madde, 0–100) ve Ponte'ye özel 3 soru (1–5).
- Katılımcılar kodla kaydedildi, isim tutulmadı. Testte sadece sentetik örnek raporlar kullanıldı.
- Uzaktaki katılımcılar, uygulamaya bu test için geçici açılan bir bağlantıyla telefondan girdi (Cloudflare geçici tüneli). Normal kullanımda uygulama internete açık değildir.

| Katılımcı | Tarih | Sürüm | SUS | Anlama (ilk deneme) | S1 | S2 | S3 |
|---|---|---|---|---|---|---|---|
| K3 | 30.11 | ilk (yavaş) | 77,5 | 1/3 (2. denemede 3/3) | 5 | 5 | 5 |
| K2 | 30.11 | ilk (yavaş) | 62,5 | 3/3 | 3 | 2 | 1 |
| K5 | 01.12 | hızlı | 95,0 | 3/3 | 5 | 5 | 5 |
| K4 | 01.12 | hızlı | 92,5 | 3/3 | 5 | 4 | 5 |
| **Ortalama** | | | **81,9** | **%83** (10/12) | **4,5** | **4,0** | **4,0** |

S1: "Açıklama, tahlil sonuçlarımı anlamama yardımcı oldu." · S2: "Açıklamadaki bilgilere güvendim." · S3: "Yurt dışında bir hastanede bu uygulamayı kullanırdım."

Yorum:
- SUS ortalaması 81,9. Genel ortalama 68 kabul edilir; 80'in üstü iyi kullanılabilirlik sayılır.
- En düşük puan (62,5) ilk, yavaş sürümü kullanan bir katılımcıdan geldi. Hızlı sürümü kullanan iki katılımcının puanı 95 ve 92,5.
  - Ancak katılımcı sayısı çok az olduğu için bu fark hızlandırmaya bağlanamaz, sadece bir gözlemdir.
- Anlama kontrolünde 12 sorudan 10'u ilk denemede doğru cevaplandı (%83).

Açık uçlu yorumlar (özet):
- K3: Her şeyi beğendi.
- K2:
  - Hızın internete göre değişmesini garip buldu. İnternet zorunluluğu olmasın istedi.
  - Açıklamalar güzel ama biraz karışık. Bu kadar yüksek/düşük değeri akılda tutmak zor. Sonda, sağlığı en çok etkileyen değerlerin kısa bir özeti olmalı.
  - Türkiye'ye gelen turistler için başka dil seçenekleri olsun.
- K5: Telefonda ekranın tamamını göremedi; kaydırabildiğini fark etmeseydi devam edemeyebilirdi.
- K4: Yorum yazmadı.

Bu yorumlardan çıkan iyileştirmeler:
- (yapıldı) Telefonda sekmeler artık yana taşmıyor, alt satıra geçiyor; hepsi görünür.
- (yapıldı) Sonuçların en üstüne "En önemli 3 sonucunuz" özet kutusu eklendi (en çok sapan değerler; kodla üretilir, model kullanılmaz).
- (gelecek çalışma) Ters yön: Türkiye'ye gelen yabancılar için Türkçe raporu kendi dillerinde açıklama.

**Sınırlılık:** Sadece 4 katılımcı var, hepsi kullanıcının yakın çevresinden. Sonuçlar ön çalışma (pilot) niteliğindedir; genellenemez.

## 13. İnternet sürümü (bulut modeli)
Kullanıcı testindeki geri bildirim üzerine uygulamaya sabit bir internet adresi verildi.
- **Sorun:** Ücretsiz internet sunucuları 8B modeli çalıştıracak kadar güçlü değil.
- **Çözüm:** Dil modeli bulutta, Groq servisinde çalışır. Arayüz Streamlit Community Cloud'da yayında. İkisi de ücretsiz.
- **Adres:** https://ponte-tahlil.streamlit.app
- **İki çalışma modu:** Gelişmiş ayarlardan seçilir.
  - **Bulut (Groq):** Çok hızlı. Rapor metni Groq'a gönderilir, Ponte raporu kaydetmez.
  - **Bu bilgisayar (Ollama):** Rapor bilgisayardan çıkmaz, ama daha yavaştır.
  - Ekrandaki "güven" metni seçilen moda göre değişir. Kullanıcıya hangi durumda raporunun nereye gittiği açıkça söylenir.
- **Model değişikliği:** Groq, deneylerde kullanılan Llama 3.1 8B'yi artık sunmuyor. Bulutta `openai/gpt-oss-20b` kullanıldı (kısa düşünme ayarıyla), daha güçlü seçenek olarak `openai/gpt-oss-120b`.
  - Okuma, açıklama ve doktor soruları kodu iki modda da aynıdır. Doğrulama katmanı her iki modelin cümlelerini de aynı kurallarla denetler.

İlk ölçüm (GPT-OSS 20B, 2 örnek rapor, `src/groq_check.py`):

| Rapor | Okuma | Açıklama + doktor soruları | Kabul edilen cümle | Reddedilen | Kodun eklediği |
|---|---|---|---|---|---|
| it_010 | 0,6 sn | 1,9 sn | 13 | 0 | 0 |
| de_011 | 0,4 sn | 1,7 sn | 8 | 0 | 0 |

- Karşılaştırma: aynı iş bilgisayarda (Ollama, CPU) okuma için ~30 sn, açıklama için 3–5 dk sürüyor.
- Ücretsiz Groq kotası dakikalık istek ve kelime sayısıyla sınırlı. Kota dolunca uygulama birkaç saniye bekleyip tekrar dener.

### 13a. Bulut modeliyle testlerin tekrarı (`src/cloud_test.py`, GPT-OSS 20B)
Aynı testler, aynı raporlarla bulut modeliyle tekrarlandı.

| Test | Llama 3.1 8B (bilgisayar) | GPT-OSS 20B (bulut) |
|---|---|---|
| Son test, alan doğruluğu (60 rapor) | %100 | **%99,9** |
| Son test, kaçırılan anormal değer | 0 / 692 | 1 / 692 (kullanıcıya "okunamadı" uyarısıyla gösterildi) |
| Okuma süresi | 113 sn/rapor | **4,4 sn/rapor** |
| Açıklama: modelin yazdığı cümle (20 rapor, 248 normal dışı değer) | 248 | 248 |
| Açıklama: reddedilen cümle | 1 (%0,4) | **0** |
| Açıklama: kodun eklediği güvenli cümle | 1 | 0 |
| Açıklama süresi | 287 sn/rapor | **16 sn/rapor** |
| Doktor soruları (4 rapor): kabul / red | 12 / 0 | 12 / 0 |

Notlar:
- Okuma, arayüzün bugünkü yoluyla yapıldı (kod-önce). 60 raporda toplam 116 satır modele soruldu (rapor başına ~1,9). Llama sütunundaki okuma sonucu ise önceki yolla (bölüm 9) ölçülmüştü.
- Tek hata: İtalyanca raporda "GOT 51,2 U/L (< 40,0)" satırı. "GOT", AST'nin İtalyanca kısaltmasıdır (glutammico-ossalacetica transaminasi). Model bu kısaltmayı tanımadı.
  - Satır sessizce kaybolmadı: "tahlile benzeyen ama okunamayan satır" kuralı onu kullanıcıya uyarı olarak gösterdi.
  - Kısaltma listesine "GOT/GPT" eklemek bu hatayı giderir. Ama test setindeki bir hataya bakarak yapılacağı için, ölçüm bu hâliyle bırakıldı.
- Açıklamada süre 16 sn/rapor. Bunun büyük kısmı ücretsiz kotadaki bekleme. Arayüzde tek bir raporun açıklaması ~2 sn sürüyor (bkz. ilk ölçüm).
- **Sınırlılık:**
  - Doğrulayıcı sayıları, yönü, "normal" iddiasını, teşhis ve küçümseme ifadelerini denetler. Cümlenin tıbbi anlam kalitesini denetlemez.
  - Uzman değerlendirmesi (bölüm 6) Llama cümleleriyle yapıldı. GPT-OSS cümleleri için ayrıca uzman değerlendirmesi yapılmadı.
