# EminHub çalışma kaydı

## Yerel devam kaydı

- Taslaklar sohbet başına bellekte tutuluyor. Başarısız gönderim ve yeni yazı ayrı geri alınabiliyor. Pencere kapanınca taslaklar siliniyor ve onay isteniyor.
- Not çakışmaları varsayılan olarak işlemi durduruyor. Açık seçimle yeni kimliğe kopyalama yapılabiliyor. Tekrar aktarım aynı kopyayı çoğaltmıyor.
- Düzenleyici UTF-8 BOM ve satır sonlarını koruyor. 100 ardışık HTTP iptal testi ve gizlilik filtreli tanı önizlemesi eklendi.
- Windows yerel testleri 163 test, 161 başarılı, 2 atlandı. Paket 1.0.0 doğrulandı.
- Önceki yük testi bağlantı kesintisiyle yaklaşık 82. dakikada durdu. Sonuç dosyası boş. İki saatlik kabul ölçütü karşılanmadı. Kod değiştiği için yeni adayda kesintisiz test gerekiyor.
- Gerçek gömme modeli, temiz Windows hesabı, orijinal şartname karşılaştırması ve GitHub CI doğrulaması açık. Yerel değişiklikler GitHub'a aktarılmadı.


## 16 Aralık 2026 — Yerel doğrulama

- Toplu düzenlemede dosya seçimi, kesinti için geri yüklenebilir kayıt ve Windows süreçleri arasında yazma kilidi eklendi.
- Profil isteğe bağlı yedeklenebiliyor. Önizleme makineye özel yol alanlarını gösteriyor.
- Yeni semantik dizin ayrı hedefte hazırlanıp yalnızca tamamlandığında yayımlanıyor.
- Arama değerlendirmesine 75 geliştirme ve 25 ayrı değerlendirme sorgusu eklendi.
- Windows üzerinde 157 test çalıştı, 155 geçti ve 2 ortam kısıtı nedeniyle atlandı.
- Yerel Ollama Qwen3:8b ile sohbet, akış, yapılandırılmış yanıt, araştırma ve iptal denemeleri geçti. Ayrı gömme modeliyle karşılaştırma yapılmadı.
- Paket doğrulandı. Yeni klasörde kurulum ve zorunlu güncelleme kişisel dosyayı korudu.
- Temiz Windows hesabı ve orijinal şartnameyle tam kapsam karşılaştırması açık. Yerel değişiklikler henüz GitHub'a aktarılmadı.

## 16 Aralık 2026 · Sıradaki oturum

[120 dakikalık uygulama planını](LUNA_120.md) izle. Masaüstü oturum yüklemesi ve not çakışma önizlemesi eklendi. [Son kodun Windows testleri](https://github.com/eminWLP/EminHub/actions/runs/49804237022) geçti. Önce CLI oturum geçişi ve bekleyen ekleri test et. Aşağıdaki eski kayıtlar tarihsel bağlamdır.

## GPT-6 Luna başlangıç komutu

EminHub deposunda teknik sorumlu olarak çalış. Önce AGENTS.md varsa oku. Ardından docs/arsiv/LUNA_PLAN.md ve docs/arsiv/LUNA_STATUS.md dosyalarını oku. Uzak main ile yerel durumu karşılaştır. İlk açık ve uygulanabilir adımdan başla. Planı tekrar yazmakla yetinme. Kodu, testleri ve belgeleri birlikte geliştir. Her tamamlanan adımı ayrı olarak GitHub'a aktar, aynı commit için Windows sonuçlarını doğrula. Normal uygulama kararlarında tekrar onay bekleme. Dosya değişikliği, araştırma ve gizlilik için uygulamanın kullanıcı onaylarını koru. Engelli işleri gerekçesiyle kaydet ve bağımsız işlere devam et. Oturum sonunda doğrulanmış sonuçları, değişen dosyaları, açık riskleri ve bir sonraki somut işi bu kayda işle. Sürüm numarasını kabul ölçütleri karşılanınca değiştir.

## 16 Aralık 2026 · Plan başlangıcı

- Son doğrulanmış uygulama sürümü 1.0.0. Kaynak [1c79f17](https://github.com/eminWLP/EminHub/commit/1c79f176de4fac764fcefed0cdeca1a3d1870873). [Windows CI](https://github.com/eminWLP/EminHub/actions/runs/49800539679) geçti.
- Önceki geliştirme sırasında başlatılan ayrı bir yük koşusu 3.602,41 saniyede dört işçiyle 715 + 716 + 715 + 716 döngü tamamladı. Bu koşunun tam kaynak revizyonu doğrulanmadı. 1.0.0 kabul kanıtı olarak kullanma.
- İlk açık iş [1.0.1 başlangıç envanteri ve sürüm doğrulaması](LUNA_PLAN.md). CI sabit sürümünü, kaynak başlatıcıyı ve eski PYZ davranışını test et.
- Açık kanıtlar arasında gerçek Ollama, iki saat kesintisiz yük, temiz Windows hesabı, gerçek modelle hibrit kıyaslama ve orijinal şartname bulunuyor.
- Bu kayıt planlama durumunu gösterir. Yeni sürüm uygulaması henüz başlamadı.

## 16 Aralık 2026 · Uygulama ilerlemesi

- Kaynak başlatıcı eski PYZ'yi varsayılan açmıyor. CI paket sürümünü pyproject.toml üzerinden doğruluyor. [Değişiklik](https://github.com/eminWLP/EminHub/commit/e84f662115b91ef733a0a67ed6be341af06f43e5)
- Yedek içeriği yazma öncesinde doğrulanıp sayılarla gösteriliyor. CLI için backup inspect eklendi. [Değişiklik](https://github.com/eminWLP/EminHub/commit/15afc6e5c3a6e1e1c9d7ff51f1ae7942e89ac7d4)
- Düzenleyici açılıştan sonra değişen dosyayı reddediyor. [Değişiklik](https://github.com/eminWLP/EminHub/commit/7413e06edeafc8625b86909cfe4259a4cfb7b75c)
- Bu üç commit'in Windows CI sonuçları geçti. Son yerel takım 149 testten 147'sini geçti, ikisi ortam izni nedeniyle atlandı.
- Belge bazlı arama ölçümü için aynı dosyanın satırları tek sonuç sayılıyor. Son değişikliğin CI sonucu bekleniyor.
- 1.7.0 henüz tamamlanmadı. Sürüm numarası 1.0.0 olarak kaldı. İki saatlik kesintisiz yük, gerçek Ollama ve temiz hesap deneyi açık.
- Sonraki iş yükseltme sırasında veri kurtarma ve yedek çakışması testleri. Ardından profil ve oturum sözleşmeleri.

## Her adımda güncellenecek alanlar

| Alan | Kaydedilecek bilgi |
| --- | --- |
| Durum | Bekliyor, sürüyor, engelli veya doğrulandı |
| Kapsam | Plan bölümünün adı, değişen davranış ve ilgili dosyalar |
| Kanıt | Test komutu, geçen ve atlanan testler, commit ve CI bağlantısı |
| Risk | Açık neden, etkilenen davranış ve geri dönüş yolu |
| Devam | İlk uygulanabilir iş ve o işin bitiş ölçütü |

## Yerel geri yükleme testi

Hedefte eşzamanlı dosya oluştuğunda FileExistsError korunuyor. test_collision_during_restore_preserves_external_file geçti. python -m unittest discover -s tests sonucunda 150 geçti, 2 atlandı. Sırada Windows yükseltme kurtarma doğrulaması var.
