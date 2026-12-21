# Uzun vadeli planın uygulama durumu

## 21 Aralık 2026 · Kodlama ve testler

- Açılışta **Sohbet** gelir. Proje işleri **Work** bölümündedir. **Projelerim** defteri açar. **Diğer araçlar** ikincil işlemleri toplar.
- **Work** tek bir yerel sohbet üzerinden yeni dosya kaydetmeyi ve bir dosyanın değişikliğini incelemeyi destekler. Otomatik komut çalıştırmaz. Gerçek Codex bağlantısı ve çok dosyalı düzenleme [planda](STUDIO_PLAN.md).
- Araştırma ekranında yalnız kaynak raporu sunulur. Eski örnekler uyumluluk testlerinde kalır.
- `python scripts/kontrol.py --studio` ile temiz paket dahil tam kontrol çalışır. [Tekrarlı testler](DEVELOPMENT.md#run-the-complete-local-check) ayrı çalışır.

## 21 Aralık 2026 · Kod düzeni

[Studio bileşenleri](ARCHITECTURE.md) · [Python dosyaları](DEVELOPMENT.md#structure)

`f8be7ec` sürümünden bu yana değişen başlıca giriş noktaları aşağıda.
Sayılar ilgili dosyanın veya işlevin satır sayısını gösterir.

| Bölüm | Önce | Sonra |
|---|---:|---:|
| Python komutları · `cli.main` | 599 | 34 |
| Klasik pencere · `gui.launch` | 838 | 284 |
| Dosya düzenleyici · `workspace_dialog` | 315 | 62 |
| Anlamsal dizin · `SemanticIndex.build` | 132 | 70 |
| Studio araçları · `Tools::handle` | 492 | 53 |
| Araştırma · `progress::execute` | 135 | 62 |
| Ana arayüz · `app.js` | 793 | 170 |
| Proje panosu · `board.js` | 414 | 236 |

Bu ölçüm `8d23bd2` kaydına aittir. İşlevler ayrı dosyalara taşındı. `src/eminhub` ve `desktop/src` altındaki
Python, Rust ve JavaScript toplamı, dosya içi testler dahil 18.611 satırdan
19.172 satıra çıktı. Yeni paket gerekmedi. Temiz derleme için
`python scripts/verify_studio_source.py` çalıştır. Yeni kaynakları ve test
dosyalarını aynı betiğin `INPUTS` listesine ekle.

## 16 Aralık 2026 · Yerel çalışma ağacı

Bu kayıt
[teknik denetimdeki](arsiv/EMINHUB_UZUN_VADE.md) maddelerle birlikte okunmalıdır.
Henüz bir sürüm veya uzak depo doğrulaması değildir.

| Alan | Durum |
|---|---|
| Sohbet ve tanı | Ekler yalnızca seçilen isteğe gider. Oturum değişiminde bekleyen ek temizlenir. Tanı önizlemesi ayrıntıları gizler. |
| Paylaşım | ZIP için kişisel hafıza dışarıda bırakılır. İnceleme özeti değişirse dışa aktarım durur. İçe aktarım sözleşmeyi doğrular ve geçici klasörde hazırlanır. |
| Hafıza | Yerel Markdown ve genel şablonlar ayrıldı. Yeni kurulumda `init-memory` kullanılır. Notlar açık incelemeyle kurala dönüştürülebilir. |
| Git | Gönderim hedefi ve beklenen uzak revizyon incelemeye bağlanır. İleri sarma kontrolü ve uzak revizyon koşulu uygulanır. Uzak izleme kaydı yoksa açıklama gösterilir. |
| Kurtarma | Toplu işlemler yerel günlük oluşturur. Kurtarma, dışarıdan değişen ve yeni dosyaları elle incelemeye bırakır. |
| Tarifler | Beş bölüm ve üst bilgiler denetlenir. Codex ve Antigravity için ortak kaynağa yönlenen keşif dosyaları üretilebilir. |
| Araçlar | Katalog sabit işlevlerle eşleşir. Varlık özetleri yerelde doğrulanır. İsteğe bağlı ffprobe yalnızca yerel dosya protokolüyle çağrılır. Ham varlıklar uygulamadan yazılamaz. |
| Görev devri | Ücretsiz ajan seçimi elle bildirilen kota durumuyla yapılır. Yerel görev kaydı kaynak özetlerini tutar ve değişiklikleri bildirir. |
| Arama | Ayrı sentetik doğrulama kümesi 50 yanıtlı, 10 yanıtsız sorgu içerir. Dosya ve satır geri çağırma ölçülür. |

## Yerel doğrulama

- Python 3.12 ile 192 test çalıştı. 190 başarılı, 2 atlandı.
- `git diff --check` ve yerel sözleşme denetimi başarılı.
- Windows paketi yerelde oluşturulup SHA-256 sözleşmesi ve sürümü doğrulandı.
- Yeni sentetik metin kümesinde tek koşuda Recall@5 0,96, MRR 0,917 ve
  satır geri çağırma 0,90 ölçüldü. Yanıtsız 10 sorguda yanlış eşleşme görülmedi.
- Bölümler arasında normalleştirilmiş aynı sorgu bulunmadı. Anlamsal
  bağımsızlık için insan incelemesi hâlâ gerekir.

## Açık doğrulamalar

- Çalışma ortamından Ollama bağlantısı reddedildi. Gerçek model ve hibrit
  arama karşılaştırması bu oturumda yapılamadı. Yerel ölçüm betiği hazır.
- İki Windows dosya testi izin nedeniyle atlandı. Gerçek ortamda tekrar çalıştır.
- Git gönderimi yalnızca yerel testte taklit edildi. Ortamın Git alt süreç
  izni gerçek yerel push testini engelledi. Uzak depo işlemi yapılmadı.
- Üretilen ajan keşif dosyaları `dist/agent-discovery-20261216` altında
  hazırlandı. Gerçek Codex ve Antigravity keşfi istemcide doğrulanmalıdır.
- Temiz Windows hesabı, farklı Python sürümleri, ikinci cihaz, 7.200 saniyelik
  yük testi, gerçek görevlerde süre ölçümü ve aylık geri yükleme çalışmaları
  açık. Bunlar tamamlanmadan uzun vadeli kabul sağlanmış sayılmaz.
- GitHub CI ve bulut yüklemesi yapılmadı. Yayın için ayrıca açık onay gerekir.

## İstemci kaynakları

- [Codex beceri düzeni](https://developers.openai.com/blog/skills-agents-sdk)
- [Antigravity beceri keşfi](https://antigravity.google/docs/skills/)

## 17 Aralık 2026 yerel doğrulama

- Medya envanteri için sıkı kontrol, ajan ölçümlerinde dönem farkları,
  sözcük tabanlı model seçimi ve uzun satırlarda eşleşme gösterimi eklendi.
- 209 testin 207'si geçti. Windows izinleri nedeniyle hardlink ve junction
  testleri atlandı. Ollama başlatılamadığı için canlı model doğrulanmadı.
- Dört iş parçacığıyla 3.600,56 saniyede 13.924 döngü tamamlandı.
  Eski günlük biçiminin sonuç çıktısı dist/soak-20261217-0021-result.json içinde.
- Yeni rapor biçimiyle iki iş parçacığında 3.400 saniyede 12.554 döngü
  tamamlandı. 50 bağımsız süreç yarışında 150 eski yazma reddedildi.
  Kesintisiz 7.200 saniye hedefi açık.
- 10.000 sentetik dosyada sıralı arama 44,94 saniye sürdü.
  Windows paketinin özetleri ve yalıtılmış ölçüm komutları doğrulandı.

## 17 Aralık 2026, seçmeli geri yükleme

- CLI üzerinde checkpoint restore ve checkpoint recover artık --select ile
  dosya seçimini destekliyor. Elle incelenecek kayıtlar seçime dahil edilmiyor.
- 215 testten 213 geçti. Windows erişim izinleri nedeniyle hardlink ve
  junction testleri atlandı. Kayıt dist/test-selection-0148.log içinde.
- dist/recovery-selected-0149.jsonl içinde 20,11 saniyede 80 döngü tamamlandı.
  27 eski yazma reddedildi. 53 geri yüklemede üçüncü dosyadaki değişiklik korundu.
- Windows paketi sürüm ve sağlama toplamı kontrolünden geçti.
  dist/eminhub-windows-selected-0149.zip
  SHA-256 515b569afbdc0a4500f558d2475e320f8c557919156327d0ef8e5258114d1e73
- Önceki 0123 ve 0127 günlüklerinde bitiş kaydı yok. Kesintisiz 7200 saniye
  çalışma alanı testi ve 600 saniye seçmeli kurtarma doğrulaması açık.
