# EminHub 1.0 sonrası geliştirme programı

16 Aralık 2026 · GPT-6 Luna uygulama rehberi · Başlangıç [1c79f17](https://github.com/eminWLP/EminHub/commit/1c79f176de4fac764fcefed0cdeca1a3d1870873)

## Ürün kararı

EminHub'ın önceliği tek bilgisayarda güvenilir bir kişisel çalışma alanı olmak. Kullanıcı yarım kalan bir araştırmayı bulabilmeli, hangi not ve dosyaların yanıtı etkilediğini görebilmeli, birden fazla dosyada önerilen değişiklikleri ayrı ayrı onaylayabilmeli ve hata sonrası verisini kurtarabilmeli.

Hedef Windows 11, i5-12400F, RTX 4060, 32 GB RAM. Zorunlu hizmet maliyeti sıfır. Mevcut Python 3.11–3.13, SQLite, Tkinter, Ollama ve salt okunur MCP korunur. Bulut çıkarımı, GPU kiralama, otomatik model indirme, abonelik, izinsiz telemetri ve model çıktısından komut çalıştırma kapsam dışı. SearxNG kapalı başlar. Açıldığında dışarı gidebilecek her sorgu ayrı gösterilir. Makinedeki özel veri, günlük ve model yanıtı GitHub'a gönderilmez.

## Başlangıç ve açık kanıtlar

[Windows iş akışı](https://github.com/eminWLP/EminHub/actions/runs/49800539679) üç Python sürümünde geçti. Yerelde 146 testten 144'ü geçti. Hardlink ve junction testleri ortam izni nedeniyle atlandı. Dört işçili 120 saniyelik denemede 3.245 döngü tamamlandı. Bunlar iki saatlik yük, gerçek model, kişisel belge kalitesi veya temiz Windows hesabı kanıtı sağlamaz.

Önceki [plan](PLAN.md) tarihsel bağlamdır. Orijinal eminhub_codex_full_pack_v1.4.1.zip erişilebilir olursa gereksinimleri mevcut modül, test ve eksikle eşleştir. Arşiv okunana kadar uyum durumunu açık tut. Aşağıdaki sürümler önerilen kapsamdır. Numaraları iş tamamlandığında ver.

## Uygulama düzeni

Her satır bağımsız bir geliştirme adımıdır. Satırlar kendi bölümünde yukarıdan aşağı uygulanır. Bir satır birden fazla oturum gerektirirse kabul ölçütüne göre böl. Her bölüm sonunda çalışan bir kullanıcı akışı göster. Süreler tek geliştirici için tahmini aktif iş günleridir. Model oturumu süresi veya teslim taahhüdü değildir.

| Hedef | Ön koşul | Tahmin | Kullanıcıya teslim |
| --- | --- | ---: | --- |
| 1.0.1 | Güncel main | 4–6 | Kurulum ve dayanıklılık kanıtı |
| 1.1 | Kurtarma testleri | 5–8 | Veriyi güvenle taşıma |
| 1.2 | Profil ve oturum sözleşmesi | 6–9 | Günlük masaüstü iş akışı |
| 1.3 | Veri geçişi ve ölçüm altyapısı | 6–10 | Kaynaklı yerel arama |
| 1.4 | Arama ve bağlam görünürlüğü | 5–8 | Denetlenebilir araştırma |
| 1.5 | Kurtarma ve onay akışı | 6–9 | Güvenli çoklu dosya düzenleme |
| 1.6 | Kararlı uygulama servisleri | 4–7 | MCP ve model yönlendirme |
| 1.7 | Önceki kapsamın doğrulanması | 5–8 | Dağıtım ve bakım |

Toplam 41–65 iş günü. İlk iki bölümde gerçekleşen süreyi kaydet ve kalan tahmini güncelle. Gerçek modele erişim yoksa ölçümü engelli olarak kaydet, bağımsız işlere geç. Bir sonraki sürümün kodu hazırlanabilir, eksik doğrulamayı geçmiş sayma.

## 1.0.1 · Kurulum ve dayanıklılık

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Başlangıç envanteri | Yerel dosyaları uzak main ile karşılaştır. Eski yerel Git tabanını ve kullanıcı değişikliklerini ayır. Sürümün pyproject, paket, PYZ, ZIP ve CI içindeki kaynaklarını incele. | Aynı kaynak sürümü bütün çıktılarda görülür. Eski PYZ ile kaynak çalıştırma farkı test edilir. |
| Sürüm doğrulama | Önce CI içindeki sabit 1.0.0 değerini kaldır. Beklenen sürümü pyproject.toml üzerinden oku. verify_bundle.py ile iç paketi karşılaştır. | Doğru sürüm geçer. Yanlış sürüm, eksik modül, bozuk ZIP, değiştirilmiş başlatıcı reddedilir. Doğrulayıcı paket kodunu çalıştırmaz. |
| Yükseltme deneyi | Geçici hedefte 0.5.0 paketinden 1.0.0'a ve aday sürüme geç. Önceki paketi sakla. Kilitli hedef, yetersiz alan ve yarıda kesilen işlem senaryolarını ayrı dene. | Önceki sürüm çalıştırılabilir veya kurtarma yolu gösterilir. Profil, sohbet ve notların içerikleri aynı kalır. Kaynak paket bulunamazsa gerçek yükseltme testini açık bırak. |
| Dosya çakışması | scripts/arsiv/soak_workspace.py içine aynı dosyayı hedefleyen iki işçi ve kontrollü işlem sırası ekle. Mevcut ayrı dosya testini koru. | İki teklif aynı içeriği okuduktan sonra ilk yazma tamamlanır, eski teklif reddedilir. Eşzamanlı yazma yarışı ayrıca ölçülür. Harici değişiklik kaybında koşu başarısız olur. |
| Uzun koşu | Önce 120 saniyelik kontrol, sonra geçici klasörde 7.200 saniye, dört işçi. Dakikalık ilerleme, bellek, hata, çakışma ve toplam döngü sayısını yerelde kaydet. | En az 7.200 saniye kesintisiz ölçüm, her işçide ilerleme, sıfır sessiz veri kaybı. Kesilen koşuları toplama. Yük testini her push için çalıştırma. |
| Gerçek Ollama | doctor ile sunucu, model ve masaüstünü ayır. smoke ile sohbet, akış, JSON, gömme, kaynak okuma ve iptali dene. İnternet kapalıyken hazır modelle tekrar et. | Model adı, özet kimliği, sürüm, ilk yanıt gecikmesi ve sonuç kaydedilir. Sunucu yoksa indirme önerilmez. Sahte sağlayıcı sonuçları ayrı raporlanır. |

**Çıkış deneyi** Temiz Windows hesabında ZIP'i aç, profil oluştur, örnek belgeyi sorgula, değişikliği reddet, tekrar önerip uygula, yedekten dön. Otomatik CI ile fiziksel makine sonuçlarını ayrı tut.

## 1.1 · Veri taşıma ve kurtarma

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Veri sözleşmesi | session.py, memory.py, profile.py ve backup.py için mevcut biçimlerden küçük sentetik örnekler üret. Okuma ve yazma doğrulamasını ortaklaştır. | Eski kayıtlar açılır. Gelecek sürümler ve geçersiz alanlar özgün dosyayı değiştirmeden reddedilir. |
| Yedek önizleme | ZIP içeriğini yazmadan doğrula. Oturum, not sayısı, sürüm ve doğrulama sonucunu göster. Profil isteğe bağlı olsun. Makineye özel yolları ayrıca göster. | Yazma öncesi iptalde hedef oluşmaz. Zararlı yollar, yinelenen üyeler, bozuk özet ve aşırı boyut reddedilir. |
| Geri yükleme | Önce yeni klasöre aç. Not kimliği çakışmalarını önceden göster. Kullanıcı seçerse kopya kimliği üret. Varsayılan durumda çakışmada dur. | Aynı yedeğin ikinci aktarımı tekrar kayıt oluşturmaz. Son kayıtta hata tüm işlemi geri alır. |
| Oturum kurtarma | Açık sohbetin değişiklik işaretini ve kilidini aynı okuma anına bağla. Harici değişiklikte farklı kaydet seçeneği sun. | İki pencereden eski kayıt yeni kaydı ezmez. Kayıt hatasında yazılan metin ve ekler korunur. |
| Büyük not koleksiyonu | Dışa aktarım boyutunu satır satır denetle. Sınırı aşan notları sessizce atlama. Geçici dosyaları temizle. | Sınır altı, sınır üstü, disk dolu ve salt okunur hedef testleri geçer. Önceki yedek korunur. |

**Çıkış deneyi** Sentetik profil, iki sohbet ve Türkçe notları farklı kullanıcı klasörüne taşı. Kaynak ve hedefte içerik eşitliğini, çakışma kararlarını ve geri dönüşü doğrula.

## 1.2 · Masaüstü deneyimi

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Arayüzü böl | Önce mevcut Tk davranışlarını testlerle sabitle. gui.py içinden görev yönetimi, sohbet, notlar ve düzenleyiciyi aşamalı ayır. Her taşıma ayrı commit olsun. | Aynı CLI ve GUI senaryoları aynı onay ve sınır kurallarını uygular. Arka plan işçileri Tk nesnesine dokunmaz. |
| İlk açılış | Sunucu kapalı, model yok, profil bozuk ve hazır durumları için ayrı Türkçe yönlendirme sun. Sohbet kapalıyken notları ve dosya aramayı erişilebilir tut. | Ollama olmadan kullanıcı notunu bulur, dışa aktarır ve mevcut oturumu açar. Otomatik indirme veya kurulum yapılmaz. |
| Sohbet listesi | Kullanıcı seçtiği klasörde son sohbetleri görebilsin. Başlık, son işlem, arama ve klavye gezinmesi ekle. | Klasör dışına çıkılmaz. Bozuk kayıt diğerlerini engellemez. Farklı sohbete geçerken kaydedilmemiş metin sessizce kaybolmaz. |
| Gönderim önizleme | Dosya, not ve otomatik bağlamı ayrı göster. Her eki kaldırma ve bu mesaj için otomatik notları kapatma ekle. | Kaldırılan içerik sağlayıcıya ulaşmaz. Başarısız gönderimde yeni taslak ve eski ileti birbirini ezmez. |
| İptal ve erişilebilirlik | Geciken işlem sonuçlarını istek kimliğiyle ayır. Pencere kapanınca zamanlayıcıları temizle. Klavye sırası, odak ve Türkçe durumları gözden geçir. | 100 ardışık iptal sonrası artık çalışan işçi sayısı başlangıca döner. 125 ve 150 yüzde ölçeklerinde düğmeler görünür ve erişilebilir. |

**Çıkış deneyi** Fare olmadan sohbet aç, ek seç, gönderimi iptal et, bağlantıyı yeniden kur ve sohbeti başka adla kaydet. Dar pencere ve uzun Türkçe metinlerle tekrarla.

## 1.3 · Yerel arama ve dizin

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Ölçümü düzelt | evaluate.py içinde ilk 20 satırın tek belgeye ait olabileceği durumu test et. Belge bazında ilk beşi topla. Üretim aramasıyla aynı sınırları raporla. | İlk belgede 30 eşleşme olması diğer doğru belgeleri görünmez kılmaz. Boş beklenen liste ayrı değerlendirilir. |
| Sorgu seti | Mevcut 35 sorguyu koru. Türkçe çekim, yazım farkı, kod, benzer isim, uzun satır ve yanıtsız örneklerle en az 100 sorguya çık. En az 20 sorguyu son değerlendirmeye ayır. | Beklenen yolların varlığı denetlenir. Ayar ve son değerlendirme verileri ayrıdır. Özel belgeler depoya girmez. |
| Dizin güvenilirliği | semantic.py içinde model özeti, boyut ve kök kontrollerini koru. Özet değişiminde yeni veritabanına oluştur, doğrula ve sonra profil geçişi öner. | İptal, kayıp dosya, dolu disk veya model değişimi eski dizini kullanılabilir bırakır. Eski içerik kaynak doğrulanmadan gösterilmez. |
| Sıralama deneyi | Türkçe normalizasyon, dosya adı katkısı ve hibrit ağırlıkları birer birer dene. Kısa ve uzun belgeleri ayrı ölç. | Aynı sorgularda Recall@5, MRR, yanlış sonuç sayısı, medyan ve p95 kaydedilir. Kazanç göstermeyen değişiklik varsayılan olmaz. |
| Kaynak görünümü | Dosya ve satırdan ilgili metni aç. Belge sonradan değiştiyse uyar, sonuçları yenile. | Eski satır yanlış alıntı olarak sunulmaz. Kaynak dışarı taşınmışsa açılmaz. |

**Karar kuralı** Mevcut 35 örnekte sözcük araması için geçmiş Recall@5 0,96875 ve MRR 0,953125. Yeni veri setiyle doğrudan kıyaslama yapma. Aynı sette iki kalite ölçüsünden en az biri yükselmeden, diğeri ve yanlış sonuç sayısı korunmadan hibriti varsayılan yapma. Gecikme artışını ayrıca raporla.

## 1.4 · Araştırma ve hafıza

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Plan doğrulama | assistant.py içinde yalnızca açık kaynakları plan şemasına dahil et. Onaydan hemen önce araç, yol, sorgu ve boyut sınırlarını yeniden doğrula. | Onaylanmayan adım sıfır okuma ve sıfır web çağrısı üretir. Sonradan değişen plan yeniden onay ister. |
| Seçimli onay | Araştırma ekranında her adımı ayrı seçilebilir yap. Dış sorguda tam metni ve hedefi göster. | Kullanıcı dosyaya izin verip web sorgusunu kapatabilir. İkinci tur ilk turun iznini devralmaz. |
| Kanıt günlüğü | Yanıtın altında gerçekten okunan kaynakları, satırları, eksik ve kesilmiş bölümleri göster. Kaynağın yanıtı desteklediğini otomatik varsayma. | Uydurulmuş dosya adları doğrulanmış kaynak listesine eklenmez. Sıfır sonuçta belirsizlik görünür. |
| Not yaşam döngüsü | Not düzenleme, etiket, sabitleme ve otomatik bağlamdan hariç tutma ekle. Veri geçişini 1.1 örnekleriyle test et. | Hariç tutulan notlar otomatik gönderilmez. Eski yedekler açılır. Silme öncesi doğru not gösterilir. |
| Araştırmayı sürdürme | Yalnızca kullanıcı isterse soru, seçili kaynak kimlikleri ve kararları yerelde kaydet. Yeniden açıldığında önceki izni geçersiz say. | Kaynak değişimi görünür. Yeniden açma kendi başına ağ veya model çağrısı yapmaz. |

## 1.5 · Dosya değişiklikleri

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| Düzenleyici tutarlılığı | Açılan dosyanın ilk özetini ve satır sonlarını koru. Elle düzenleme sırasında harici değişikliği inceleme öncesinde yakala. | Eski metin yeni dosyanın üzerine sessizce yazılmaz. UTF-8, BOM, CRLF ve son satır testleri geçer. |
| Seçimli toplu uygulama | Her öneriye yol, değişiklik özeti, tam fark ve seçim kutusu ekle. Yalnızca seçilenleri tekrar doğrula. | Beş öneriden ikisi seçildiğinde yalnızca o ikisi yazılır. Eksik veya değişmiş kaynakta işlem başlamaz. |
| Kurtarma kaydı | İlk yazmadan önce seçili dosyaların özgün içeriklerini ve yeni dosya durumunu çalışma alanı dışında sakla. Konum ve saklama süresini göster. | İşlem ortasında kapanıştan sonra kullanıcı kurtarmayı inceleyebilir. Sonradan değiştirilen dosya otomatik silinmez veya ezilmez. |
| Çakışma çözümü | Önceki, güncel ve önerilen metni karşılaştır. Yeni fark üret ve yeniden onay iste. | Aynı dosyaya iki pencere yazdığında ikinci pencere güncel sürümü gösterir. İlk onay yeni içerik için kullanılamaz. |

## 1.6 · Entegrasyon ve kaynak kullanımı

| İş | Uygulama | Kabul kanıtı |
| --- | --- | --- |
| MCP dayanıklılığı | Salt okunur araçları koru. Hatalı JSON, fazla derin veri, uzun satır, bilinmeyen yöntem ve istemci kapanışını dene. | Hatalı istek sonrası geçerli isteğe yanıt verilir. stdout yalnızca protokol verisi içerir. |
| Model seçimi | Yerel listede doğrulanan modelin yeteneklerini kullan. Sohbet ve gömmeyi ayır. Kullanıcı seçimini ve geri dönüş gerekçesini göster. | İstenen model yoksa izinsiz geçiş yapılmaz. Uzak model, eksik yerel model veya değişen kimliğe özel veri gitmez. |
| Performans | Aynı örneklerle soğuk ve sıcak açılış, ilk yanıt, toplam süre, RAM ve erişilebiliyorsa VRAM ölç. İş kuyruğu ve bellek sınırlarını sonuçlara göre ayarla. | Ölçülemeyen değer bilinmiyor olarak kalır. Tekrarlı işlemlerde işçi ve kuyruk büyümesi sınanır. |
| Gizlilik | İsteğe bağlı yerel tanı çıktısını beyaz listeyle oluştur. Paylaşım öncesi önizleme göster. | Sentetik parola, istem, kullanıcı adı, tam yol ve not metni rapora sızmaz. Otomatik gönderim yoktur. |

## 1.7 · Dağıtım ve sürdürülebilir bakım

- Temiz Windows hesabı, 1.0.0'dan yükseltme, bir önceki sürümden yükseltme ve geri dönüşü ayrı koş. Boşluk ve Türkçe karakter içeren kurulum yollarını kullan.
- Paket içeriğini, beklenen sürümü ve SHA-256 değerini kaynak commit'iyle birlikte kaydet. İmzasız sağlama toplamının yayıncı kimliğini doğrulamadığını belirt.
- Başlangıç rehberini gerçek ekrandaki adlarla güncelle. Çevrimdışı kullanım, yedek kurtarma, veri silme, model değişimi ve arama sınırlarını örneklerle anlat.
- Son adayda iki saatlik yük, iptal ve çakışma deneylerini yinele. Testlerin geçme, atlama ve engel sayılarını ayrı bildir. Kişisel bilgilerden arındırılmış sonuçları sürüm kaydına koy.
- Her bakım döngüsünde önce veri kaybı ve onaysız erişimi, sonra çökme ve yanlış yanıtı, ardından hız ve görünümü ele al. Büyük arayüz veya teknoloji değişikliği için ölçülebilir gerekçe ve geri dönüş yolu iste.

## Her oturumun çalışma sözleşmesi

1. Depo talimatlarını, bu planı, [durum kaydını](LUNA_STATUS.md) ve ilgili modülü oku. GitHub main ile yerel farkları doğrula. Uzakta değişen dosyaları ezme. Kullanıcının bağımsız düzenlemelerine dokunma.
2. Tek davranış seç. Beklenen sonucu ve başarısızlık durumunu yaz. Hata düzeltmesinde önce hatayı gösteren testi çalıştır. Uygulama, CLI ve GUI arasında yinelenen davranışı ortak serviste tut.
3. Hedefli testlerden sonra tam takımı çalıştır. Mevcut ortamda PowerShell örneği aşağıdadır.

~~~powershell
$env:PYTHONPATH = "src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run --no-project --python 3.12 python -m unittest discover -s tests -v
if ($LASTEXITCODE) { exit $LASTEXITCODE }
git diff --check
~~~

4. Testlerin izlemediği yeni dosyaları ve Git'e girmeyen çıktıları ayrıca denetle. Paket değişikliği varsa PYZ ve ZIP oluştur, izole Python ile yardım komutunu ve paket doğrulayıcıyı çalıştır.
5. Her tamamlanan bağımsız adımı ilgili test ve belgelerle GitHub'a aktar. Zorla gönderme yapma. Git yazılamıyorsa yetkili GitHub bağlantısıyla beklenen main SHA'sını kontrol et. CI çalışmasını aynı commit üzerinden izle. Başarısızsa nedeni düzelt.
6. Durum belgesinde son doğrulanmış işi, sıradaki adımı, engeli ve kanıtı kaydet. Bir commit'in kendi SHA'sını kendi içine yazma. Önceki commit'i sonraki kayıtta göster. Yalnızca kayıt güncellemek için sonsuz commit zinciri oluşturma.
7. Gerçek donanım, ilk şartname veya kullanıcı izni gerektiren işi engelli olarak kaydet ve bağımsız görevleri sürdür. Güvenlik sınırlarını aşma. Yapay bekleme, uydurma ölçüm veya yalnızca sürüm numarası değiştirme kabul edilmez.

## İlk oturumun somut hedefi

Önce pyproject.toml ile CI'daki sabit sürüm ilişkisini test et. Ardından eski dist/eminhub.pyz varken scripts/start.ps1 ile kaynak kodun farklı sürümleri çalıştırabildiğini doğrula. Kurulu uygulama davranışını koruyarak kaynak klasöründe başlatma tercihini açık hale getir. İki farklı sürüm içeren geçici test örneğiyle doğrula. Bu adım bittiğinde kurtarma ve yük testlerine geç.
