# EminHub geliştirme ve sürüm planı

16 Aralık 2026 · Başlangıç sürümü 0.4.0.dev0 · İncelenen main b801b0d

## Ürün hedefi

Tek kullanıcı Windows bilgisayarında Türkçe sohbet edebilmeli, not ve belgelerinde kaynaklı yanıt bulabilmeli, dosya değişikliklerini inceleyip geri alabilmeli. İlk başarı ölçüsü, temiz kurulumdan sonra örnek bir dosya üzerinden bu akışın veri kaybı olmadan tamamlanmasıdır.

- Hedef donanım i5-12400F, RTX 4060 ve 32 GB RAM. Ölçüm yapılmadan model boyutu veya hız garantisi verilmez.
- Zorunlu hizmet bütçesi 0 TL. Mevcut Python, Tkinter, SQLite ve yerel Ollama korunur. Model lisansı ve disk ihtiyacı kurulum belgesine eklenir. Otomatik model indirme yapılmaz.
- Yerel kullanım varsayılandır. İsteğe bağlı SearxNG dışarı sorgu iletebilir. Her sorgu önce gösterilir. İnternetsiz temel akış ayrı sınanır.
- Bulut çıkarımı, GPU kiralama, hesap sistemi, kendiliğinden komut çalıştırma ve MCP üzerinden yazma kapsam dışıdır.

## Mevcut durum ve kanıt

Sohbet, profil, notlar, yedekleme, onaylı düzenleme, araştırma, hibrit arama, salt okunur MCP ve Windows paketi mevcut. Ayrıntılı envanter [yol haritasında](ROADMAP.md). [Windows testi](https://github.com/eminWLP/EminHub/actions/runs/49797016815) başlangıç revizyonunda geçti. Son yerel tam koşuda 136 testin biri atlandı. Bu sonuçlar sonraki yerel düzenlemeleri kapsamaz.

Gerçek Ollama bağlantısı reddedildi. Model kalitesi ve hedef donanım performansı açık. İlk tasarım arşivi eminhub_codex_full_pack_v1.4.1.zip okunamadı. Erişim sağlandığında her gereksinimi kod, test ve eksik durumuyla eşleştir. Belirsiz kalan kapsamı sürüm notunda açıkça belirt. Bu sırada güvenlik ve kurtarma çalışmaları ilerleyebilir.

## İş sırası ve kabul ölçütleri

Süreler tek geliştirici için tahmini aktif iş günüdür. İlk ölçümden sonra güncellenir. Her aşamanın sorumlusu uygulamayı geliştiren kişidir. Özel veri kullanımı ve dış sorgular için son karar kullanıcıdadır.

### 0.4.0 · Güvenli yerel kullanım

| Sıra | İş ve bağımlılık | Bitti sayılacağı koşul | Gün |
| --- | --- | --- | --- |
| 1 | Yarım kalan dosya koruması ve MCP sınırları | Gizli dosyalar doğrudan okuma, listeleme, arama ve dizinde görünmez. 4096 karakter kabul edilir, 4097 tarama başlamadan reddedilir. Normal dosyalar erişilebilir. | 1 |
| 2 | Windows dosya yarışları ve toplu geri alma, 1 sonrası | Junction, bağlantı, eşzamanlı değişiklik ve ikinci dosyada yazma hatası test edilir. Harici değişiklik korunur. Yeni oluşturulan ve geri alınamayan dosyalar tek tek raporlanır. | 2–3 |
| 3 | Oturum, not ve yedek kurtarma, 1 sonrası | Bozuk ZIP, disk doluluğu, çakışan not kimliği ve iki açık pencere denenir. Önceki kayıt korunur. Yedekten yeni klasöre dönüşte içerik karşılaştırılır. | 1–2 |
| 4 | Gerçek yerel model doğrulaması, 1 sonrası | Kurulu model listesi, ilk yanıt öncesi iptal, akış, JSON planı, gömme ve çevrimdışı sohbet geçer. Uzak model ve bilinmeyen takma adlara içerik gönderilmez. Başarısız deneme geçmişi değiştirmez. | 1–2 |
| 5 | Model değişimi ve dizin yenileme, 3 ve 4 sonrası | Eski veya farklı modelle üretilen dizin ayrı konumda yeniden oluşturulur. Yarım kalınca önceki dizin korunur. Kaynak değişmişse eski alıntı gösterilmez. | 1–2 |
| 6 | Türkçe ilk kullanım ve paket, 2–5 sonrası | Temiz Windows hesabında kurulum, profil, sohbet, araştırma, değişikliği reddetme, uygulama, geri yükleme ve güncelleme tamamlanır. Eksik sunucu ile eksik model için ayrı yardım gösterilir. | 2–3 |

İlk teslim tahmini 8–13 iş günü. Gerçek model veya temiz Windows ortamı bulunamazsa ilgili doğrulama açık kalır. Sürüm adayı yalnızca doğrulanan kapsamla paylaşılır.

### 0.5 · Arama kalitesi ve kullanılabilirlik

0.4 veri biçimleri ve kurtarma testleri kararlı olunca başlar. Tahmin 5–8 gün.

1. Türkçe ve İngilizce, en az 30 etiketli sentetik sorgu hazırla. Yazım varyantları, aynı isimli dosyalar, uzun belgeler ve cevapsız sorular yer alsın. Özel veri yalnızca izinli yerel değerlendirmede kullanılır.
2. Aynı dosya kümesinde sözcük ve hibrit aramayı karşılaştır. İlk beş farklı dosyada geri çağırma, ilk doğru sonucun ters sırası, medyan ve yüzde 95 gecikme ölç. Sonuçsuz sorguları ayrı say. Hibrit arama iki kalite ölçüsünde de gerilemeden en az birini iyileştirirse varsayılan olmayı değerlendirmek için adaydır.
3. Araştırmada kaynak yolunu, satırı ve kesilen içeriği göster. Onay iptalinde dosya okunmadığını ve web sorgusu yapılmadığını test et. Kaynağı bulunmayan yanıtları işaretle.
4. Masaüstünde profil, bekleyen ek, iptal ve kayıt hatası durumlarını görünür yap. Klavye ile gezinme, yüzde 125 ve 150 ekran ölçeği, Türkçe metin taşması ve bağlantı kesilmesini doğrula.

### 1.0 · Kararlılık ve bakım

0.5 ölçümleri ve ilk şartname incelemesi sonrası 4–7 gün öngörülür. Şartnameden doğabilecek yeni kapsam bu tahmine dahil değildir.

- Temiz kurulumdan ve önceki sürümden geçişi ayrı dene. Oturum, profil ve notları önce yedekle. Uyumsuz dizini yeniden üret. Yükseltme başarısızsa eski pakete ve doğrulanmış veri kopyasına dön.
- İki saatlik geçici dosya yük testini çalıştır. Ayrıca aynı dosyaya çakışan değişiklikler ve art arda sohbet iptalleri için ayrı test yap. Süre, tekrar sayısı, bellek kullanımı ve hataları kaydet. Sessiz veri kaybı ve izinsiz işlem kabul edilmez.
- [Sürüm kontrol listesini](../RELEASE_CHECKLIST.md) tamamla. Sürüm, paket özeti, kaynak commit'i, test ortamı, bilinen sorunlar ve geri dönüş adımlarını yayımla. İmzasız sağlama toplamının yayıncı kimliğini doğrulamadığını belirt.

## Mimari ve veri yönetimi

- CLI ve Tkinter aynı kullanım kurallarını çağırmalı. Onay, model seçimi ve giriş sınırları arayüzler arasında kopyalanmamalı. Önce davranış testlerini yaz, sonra ortak işlemleri ayır.
- Dosya erişimi Workspace üzerinden, çıkarım Ollama üzerinden, notlar ve dizin ayrı SQLite dosyalarında kalır. MCP yalnızca belgelenmiş okuma araçlarını sunar. Yeni araç için izin, veri kaynağı, boyut sınırı, iptal ve hata senaryosu tanımlanmadan etkinleştirme.
- Kullanıcı notları ve sohbetleri asıl veridir. Dizini yeniden üretilebilir önbellek olarak yönet. Not ve sohbet yedekleri düz metin içerir. Özel klasörde tut, otomatik silme veya dış eşitleme yapma.
- Uzun işlemler arka planda yürür. Tk güncellemeleri ana iş parçacığında kalır. İptal sonrası gelen sonuçlar yeni sohbeti değiştiremez. Hatalarda kullanıcının yazısı ve bekleyen eki korunur.

## Teslim ve bakım düzeni

Her bağımsız adımda önce hata örneğini ve kabul testini yaz. Hedefli testleri, tam testleri ve git diff --check kontrolünü çalıştır. İlgili belgeleri güncelle, yalnızca o adıma ait dosyaları GitHub'a aktar ve aynı commit için Windows 3.11, 3.12, 3.13 sonuçlarını doğrula. Başarısız testi düzeltmeden bağımlı aşamayı kapatma.

Her teslim kaydında tarih, commit, değişen davranış, test sayısı, atlama gerekçesi, bilinen risk ve geri dönüş yöntemi yer alır. Kişisel yollar, notlar, istemler ve model yanıtları herkese açık kayıtlara girmez.

Veri kaybı, onaysız erişim veya dışarı içerik gönderimi sürümü durdurur. Önce etkilenen akışı devre dışı bırak, son çalışan pakete dön, veriyi ayrı kopyada doğrula ve tekrarı önleyen test ekle. Diğer hataları kullanıcı etkisine göre sırala. Her sürümden sonra açık riskleri ve ölçümleri yeniden incele.
