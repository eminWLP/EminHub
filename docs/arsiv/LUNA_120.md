# EminHub · GPT-6 Luna için 120 dakikalık uygulama oturumu

16 Aralık 2026 · [Başlangıç kodu](https://github.com/eminWLP/EminHub/commit/2a12154a4e8d30bd8aad510dcfe7e72baafd8475) · [Başarılı Windows koşusu](https://github.com/eminWLP/EminHub/actions/runs/49804237022)

## Luna'ya verilecek görev

EminHub deposunda bu belgedeki işleri uygula. Varsayılan hedef iki saatlik aktif geliştirme. İlk 60 dakika ana teslim, sonraki 60 dakika devam bölümüdür. Kullanıcı açıkça bir saat seçmedikçe 60. dakikada durum bildirip devam et. Önce [güncel kaydı](LUNA_STATUS.md) ve [uzun vadeli planı](LUNA_PLAN.md) kontrol et. Bu belge, 1.7 hedefine giden tek bir çalışma oturumunu kapsar. Sürüm numarasını değiştirme.

Başlarken yerel saat ve UTC zamanını, main SHA'sını ve mevcut kullanıcı değişikliklerini kaydet. Süreyi araçtan ölç. Dakikalar tahmini bütçedir. Erken biten dilimin kalanını sıradaki işe aktar. Test veya CI çalışırken başka bir bağımsız işin testini hazırla. Tamamlanmış bir işi yeniden yapma. Bir commit veya geçen test oturum sonu anlamına gelmez.

Her 15 dakikada ilerlemeyi değerlendir. Kullanıcıya neyin doğrulandığını ve devam eden işi kısa bildir. Bir iş engellenirse somut nedeni yaz ve bağımsız sıraya geç. Yalnızca süre doldurmak için bekleme, aynı testi sebepsiz tekrarlama veya kapsam dışı özellik üretme. Oturum teknik olarak kesilirse kayıt üzerinden kalan süre ve ilk eksik kabul örneğiyle devam et.

## Çalışma sınırları

- Windows, yerel Ollama, Python 3.11–3.13, SQLite, Tkinter, ücretsiz kullanım ve salt okunur MCP korunur.
- Gerçek kullanıcı verisini açma. Geçici klasör, sentetik Türkçe içerik ve sahte sağlayıcı kullan. Gerçek model mevcutsa yalnızca sentetik örneklerle doğrula. Otomatik indirme veya dış sorgu yapma.
- Kullanıcı onayını kaldırma. Ekranda incelenen içerikle uygulanan içerik aynı olmalı. Hata, ret ve iptal durumunda önceki veriyi koru.
- Yerel Git tabanı eski olabilir. Uzak main ile karşılaştır, bilinmeyen farkları koru. Sadece ilgili dosyaları gönder. Zorla gönderme yapma. Onaylı GitHub bağlantısında beklenen SHA değişmişse yeniden karşılaştır.
- Her bağımsız teslimde hedefli test, tam test, fark kontrolü, ilgili belge ve ayrı commit gerekir. Aynı SHA'nın Windows sonuçlarını kontrol et. Hatalı CI işini düzeltmeden doğrulandı yazma.

## İlk saat · Oturum ve yedek güvenliği

### 00–06 · Başlangıç ölçümü

1. Get-Date -Format o, git status --short, uzak main ve son CI sonucunu kaydet. Kaynak ile çalışan paketin sürümlerini karşılaştır.
2. Tam testleri başlat. Önceki yerel referans 151 test, 149 geçen ve 2 atlanan. Yeni sayıyı çıktıya göre kaydet. Hardlink ve junction atlamalarını ayrıca göster.
3. Beklerken cli.py içindeki başlangıç, /load, /save ve bekleyen ek dallarını oku. session.py içindeki SessionGuard.load ile GUI'nin kullanımını karşılaştır.
4. Güncel kod aşağıdaki kusurları zaten kapatmışsa bunu testle doğrula ve yedek işlere geç.

### 06–20 · Terminalde sohbetler arasında veri taşınmasını engelle

Mevcut başlangıçta SessionGuard oluşturuluyor, oturum ayrı load_session çağrısıyla okunuyor. Başarılı /load sonrasında önceki ek değişkende kalabiliyor. Önce bu davranışları tests/test_cli_session.py içinde göster.

- A sohbetine bir dosya veya not bağla, B'yi yükle, mesaj gönder. Sağlayıcıya giden bütün iletilerde A'nın benzersiz işareti bulunmamalı.
- B'ye geçiş reddedilirse A'nın geçmişi ve eki korunmalı. Bozuk B dosyası da aynı sonucu vermeli.
- Otomatik kaydı başlangıçta ve aynı dosya yeniden açılırken SessionGuard.load ile tek okumadan yükle. Var olmayan dosya yeni sohbet açabilmeli. Geçersiz dosya sessizce boş sohbetle değişmemeli.
- Başka bir dosya açıldığında asıl otomatik kayıt hedefini koru. Onay sonrası dışarıdan değişen hedef üzerine yazılmamalı. Farklı kaydet yolu çalışmalı.
- CLI ve GUI oturum testlerini çalıştır. Başarılı geçiş, ret, hata ve dış değişiklik için ayrı kanıt kaydet.

### 20–37 · Yedek önizlemesini geri yüklemeye bağla

Mevcut inspect_backup ve restore_backup aynı yolu farklı zamanlarda okuyor. Arşiv A onay penceresi açıkken geçerli bir B arşiviyle değiştirilirse eski onay B için geçerli olmamalı.

1. tests/test_portable_backup.py içinde mesaj sayıları aynı, içerikleri farklı iki arşiv üret. Sadece özet sayılarının karşılaştırılmasının hatayı yakalamadığını doğrula.
2. Sınırlı tek okumadan doğrulanmış, değiştirilemeyen bir anlık kopya üret veya geri yükleme sırasında okunan aynı baytları önizleme özetiyle doğrula. Kontrol sonrası dosyayı tekrar açma.
3. Masaüstü onayını bu kopyaya bağla. Dosya değiştiyse yeniden onay iste veya yalnızca onaylanan kopyayı kullan. Kullanıcıya hangi davranışın seçildiğini açıkça bildir.
4. Komut satırındaki backup inspect ve restore uyumluluğunu koru. Önizlemede içerik, tam özel yol ve istem gösterme.
5. Bozuk ZIP, aynı adlı iki üye, yanlış özet, fazla boyut, mevcut hedef ve ikinci dosyada yazma hatasını dene. Başarısız işlem mevcut hedefe dokunmamalı. Temizlik sadece işlemde oluşturulan dosyalara uygulanmalı.

### 37–52 · Not aktarımında onay ve çakışma

- memory.py içindeki preview_import ve import_file için ortak doğrulama kullan. Dosyayı önizlemeden sonra değiştiren regresyon testi yaz.
- Görüşme sırasında veritabanı değişebilir. Yazma işlemi başlarken hedef kimliklerini aynı SQLite işlemi içinde yeniden kontrol et. Önizleme geçersizse işlemi iptal et ve yeni özet sun.
- Yeni, aynı ve çakışan kayıt sayılarını Türkçe göster. Uzun kimlik listesini sınırla. Not içeriklerini tanı çıktısına ekleme.
- Terminal için mevcut memory komutuna salt okunur önizleme ekle. Olmayan veritabanına önizleme yapıldığında dosya oluşturma. Mevcut içe aktarma davranışı korunmalı.
- Aynı yedeğin ikinci aktarımında sıfır yeni kayıt, son satırda çakışmada sıfır kısmi yazım ve yinelenen kimlikte açık hata beklenir.

### 52–60 · İlk teslim kontrolü

Geçici profilde iki sohbet ve beş not oluştur. Yedekle, önizle, yeni klasöre yükle, mesajları ve notları kimlikleriyle karşılaştır. Geçiş reddi ve değiştirilen arşiv senaryolarını da çalıştır. Önceki üç teslimin CI sonuçlarını kontrol et. İlk saatlik raporda geçen, atlanan ve engelli maddeleri ayır. İki saatlik oturumda sonraki bölüme doğrudan geç.

## İkinci saat · Performans, araştırma ve dağıtım

### 60–75 · Büyük not dışa aktarımını sınırla

Memory.export şu anda satırları fetchall ile topluyor ve boyutu en son denetliyor. Çok sayıda büyük notta gereksiz bellek kullanımı oluşabiliyor.

- Sınırın hemen altı ve üstü için UTF-8 Türkçe, emoji, tırnak, ters eğik çizgi ve çok satırlı not örnekleri oluştur. Karakter sayısını bayt sayısıyla karıştırma.
- Satırları sırayla işle. Sürüm 1 JSON sözleşmesini ve id sırasını koru. 4 MiB ve 10.000 kayıt sınırlarını yazarken uygula. Geçici dosyayı aynı klasörde oluştur, doğrulama tamamlanınca atomik değiştir.
- Disk doluluğu, değiştirme hatası ve işlem kesintisi testlerinde eski yedeğin SHA-256 değeri sabit kalmalı. Geçici dosya kalmamalı.
- Aynı sentetik kümede önce ve sonra tracemalloc tepe değerini ve geçen süreyi ölç. Mutlak hız iddiası kurma. Büyük veri üretimini ölçüm penceresinden ayır.

### 75–90 · Araştırma adımlarına ayrı onay

- assistant.py içindeki mevcut araç listesini ve PLAN_SCHEMA kullanımını incele. Her istek için yalnızca açık kaynakları içeren bağımsız şema üret. Global şemayı değiştirme.
- Her adımda araç, tam argüman ve hedefi okunabilir göster. Dış sorgular varsayılan kapalı olsun. Araç adını veya argümanı değiştiren yeni plan yeniden onay gerektirsin.
- GUI içinde seçilen adımlardan değişmez bir liste oluştur. CLI'da mevcut tümünü kabul ve ret akışlarını koruyarak alt küme seçimi ekle. Geçersiz, yinelenen veya sınır dışındaki seçimleri reddet.
- Onaylanan belge okuması ile reddedilen web sorgusunu aynı testte dene. Sahte web sağlayıcısında çağrı sayısı sıfır olmalı. Tüm adımlar reddedildiğinde okuma yapılmaz. İkinci tur ilk turun kararını devralamaz.
- Çok uzun ve yön değiştiren Unicode karakterleri içeren argümanların onay ekranında yanıltıcı görünmediğini doğrula. Model yanıtındaki sahte kaynakları gerçek kanıt listesine katma.

### 90–102 · MCP oturum sürekliliği

- mcp_server.py içinde üst sınırı aşan bir satırdan sonra geçerli ping gönder. Mevcut davranışı alt süreç testiyle kaydet. Hatalı satırın devamını yeni komut olarak yorumlama.
- Satır sonuna kadar sınırlı parçalarla tüket. Tek hata üret, sonraki isteği işle. EOF durumunda sonsuz döngüye girme. Fazla iç içe JSON, bozuk UTF-8 ve geçersiz kimliklerde işlem ayakta kalmalı.
- Bildirimlere gereksiz yanıt verme. stdout yalnızca JSON-RPC mesajları içersin. Salt okunur araç kümesini değişmeden doğrula.
- Testte geçersiz satır, geçerli ping ve araç listesi aynı süreçte çalışsın. Süre aşımıyla takılmayı yakala.

### 102–112 · Paket ve geçiş deneyi

1. Kaynaktan yeni PYZ ve ZIP'i ayrı geçici hedeflere üret. scripts/verify_bundle.py ile --project-version kullan. Paketli yardım ve çevrimdışı önizleme komutlarını kaynakla karşılaştır.
2. Boşluk ve Türkçe karakter içeren geçici kurulum yolunda temiz kurulum ve güncellemeyi dene. Deneme dosyası ve kullanıcı ayarlarının korunduğunu kontrol et.
3. Önceki güvenilir sürüm paketi erişilebilirse gerçek sürümler arası yükseltmeyi ayrıca sına. Aynı paketin yeniden kurulumunu yükseltme kanıtı olarak yazma.
4. Kilitli dosyada geri alma, bozuk paketin reddi ve önceki paketin açılması için ayrı sonuç kaydet. Gerçek kullanıcı kurulumunu değiştirme.

### 112–120 · Son denetim ve devir

- Tam testleri, git diff --check ve paket doğrulamasını tamamla. Yeni dosyaları ve özel içeriği ayrıca kontrol et.
- GitHub'da her kod commit'inin Windows 3.11, 3.12 ve 3.13 sonuçlarını kontrol et. Kuyruktakini bekliyor olarak göster. Kırmızı koşu varsa önce hata günlüğünü incele.
- docs/arsiv/LUNA_STATUS.md içinde tarih, gerçek aktif süre, tamamlanan davranışlar, kalan kabul örnekleri, testler, commit bağlantıları ve ilk açık işi güncelle. Durum belgesinin kendi commit kimliği için yeni commit döngüsü oluşturma.
- Son raporda gerçek Ollama, temiz Windows hesabı, hibrit arama ve iki saatlik yük koşusunun hangilerinin gerçekten çalıştığını ayrı yaz. İki saat kod geliştirmek iki saatlik yük testi kanıtı değildir.

## Erken biten dilimler için öncelikli ek işler

Sıradaki ana iş de tamamlandıysa veya engelliyse aşağıdaki sıradan devam et. Her satır için ayrı test ve teslim gerekir.

| Sıra | İş | Bitti sayılacağı koşul |
| --- | --- | --- |
| 1 | Sohbet taslağını koru | Yanıt beklerken yeni yazı gir, eski istek başarısız olsun. Her iki metin ayrı geri alınabilir ve ek yanlış sohbete gitmez. |
| 2 | Yedekte isteğe bağlı profil | Makineye özgü yollar önizlenir. İçe aktarmak profili otomatik etkinleştirmez. Eski ZIP açılır. |
| 3 | Çakışan notu kopyala | Yalnızca açık seçimle yeni kimlik atanır. Tekrar aktarım kopyayı çoğaltmaz. Varsayılan çakışmada durur. |
| 4 | Toplu düzenleme seçimi | Beş öneriden ikisi seçilir. Yalnız o iki dosya değişir. Seçim sonrası değişmiş dosyada iş başlamaz. |
| 5 | Satır sonları | BOM, CRLF, LF ve son satır sonlandırıcısı olmayan dosyalarda tek satır düzenle. İlgisiz baytlar aynı kalır. |
| 6 | Arama ölçüm kümesi | Mevcut 35 sorguyu koru. En az 100 anlamlı örneğe ulaş. En az 20 örneği ayrı son değerlendirme dosyasında tut. Beklenen yolları doğrula. |
| 7 | İptal dayanıklılığı | Sahte yerel HTTP sağlayıcısıyla 100 ardışık iptal çalıştır. Gecikmiş yanıt sohbete eklenmez. İşçi ve soketler kapanır. |
| 8 | Gizlilik kontrollü tanı | Yalnız izin verilen alanları içeren yerel önizleme oluştur. Sentetik gizli veri, kullanıcı adı, tam yol ve istem çıktıda bulunmaz. |

## Komutlar ve başarı kaydı

PowerShell'de depo kökünden çalış. Kaynak testlerinde aşağıdaki ortamı kullan. Hedefli örnekte dosya adını işe göre değiştir.

~~~powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:PYTHONPATH = "src"
Get-Date -Format o
uv run --no-project --python 3.12 python -m unittest discover -s tests -p test_cli_session.py -v
if ($LASTEXITCODE) { throw "Hedefli test başarısız" }
uv run --no-project --python 3.12 python -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw "Tam test başarısız" }
git diff --check
if ($LASTEXITCODE) { throw "Fark denetimi başarısız" }
~~~

Her devirde şu beş satırı doldur.

- Başlangıç, son ölçüm, geçen süre ve kalan bütçe
- Son doğrulanmış davranış ve test adı
- Yerel test sayısı, atlama gerekçesi ve GitHub CI bağlantısı
- Açık engel ve önceki veriyi koruyan geri dönüş yolu
- Sonraki dosya, ilk başarısız örnek ve beklenen sonuç
