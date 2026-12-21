# Yerel geliştirme ve kurtarma

PowerShell'de depo kökünde `$env:PYTHONPATH = "src"` ayarla.
Python 3.11 veya üstü gerekir. Komutlar ücretli servis gerektirmez.

## Hafıza ve paylaşım

`python -m eminhub clone init-memory` başlangıç şablonlarını listeler.
`--approve` ile boş yerel hafıza oluşturulur. Var olan kişisel notlara dokunulmaz.
Kişisel hafıza Git dışında kalır. Daha önce izlenmiş dosyalar için
`git ls-files memory` ile durumu ayrıca kontrol et. Geçmişi değiştirmek
ayrı bir işlemdir.

`python -m eminhub clone export --output paylasim.zip` dosya listesini ve
özet değerini gösterir. İçeriği incele, sonra aynı komuta
`--approve --snapshot OZET` ekle. Kaynak değişirse tekrar incele.
Arşiv kişisel hafızayı içermez. AGENTS.md ve diğer paylaşılan dosyaları
kişisel bilgi açısından ayrıca kontrol et. Arşiv şifrelenmez.
İçe aktarmada yeni klasör seç. İçindeki ajan talimatlarını açmadan önce incele.
Checksum kaynağın kimliğini doğrulamaz.

SQLite notları serbest çalışma notları olarak kalır. Kalıcı bir kuralı
inceleyerek Markdown'a aktarmak için aşağıdaki komutu kullan. Kaynak not
silinmez. Uzun notlarda `--rule` ile kısa kural yazabilirsin.

```powershell
python -m eminhub memory --database C:\Private\notes.sqlite3 promote 1 --root . --topic tests --reason "Tutarlılık" --application "Değişiklikten sonra testleri çalıştır" --dry-run
```

`--dry-run` kaldırıldığında gösterilen fark için onay istenir.

## Yerel modelin yanıt süresi

Ollama çalışırken kurulu model adını kullan. Aşağıdaki komutlar model indirmez.

```powershell
python -m eminhub chat --model qwen3:8b --stream --no-think
python -m eminhub gui --model qwen3:8b --stream --no-think --language tr
python -m eminhub smoke --model qwen3:8b --no-think
python scripts/arsiv/benchmark_models.py --model qwen3:8b --runs 6 --think
python scripts/arsiv/benchmark_models.py --model qwen3:8b --runs 6 --no-think
```

`--think` ve `--no-think` yalnızca o çalıştırmada geçerlidir. İkisini de
vermezsen Ollama modelin varsayılanını kullanır. Seçim yönlendirilen
modellere ve yapılandırılmış yanıt isteklerine de uygulanır. Desteklemeyen
modellerde seçeneği kaldır. Modu değiştirmek ilk yüklemeyi ortadan kaldırmaz.

Her ölçümde ilk istek ayrı tutulur. `subsequent_first_text_median_ms`
sonraki isteklerde boşluk dışındaki ilk metnin görünmesine kadar geçen
medyan süreyi, `subsequent_median_ms` ise yanıtın tamamlanmasına kadar
geçen medyan süreyi milisaniye cinsinden verir. Küçük örneklerde yüzde 95
değeri en yavaş istek olabilir. Aynı sorunun tekrarı önbellekten yararlanabilir.
Hız testi yanıt doğruluğunu ölçmez. Rapor istemin SHA-256 özetini içerir.
Komut satırı geçmişine hassas istemler yazma.

## Kesinti sonrası

```powershell
python -m eminhub checkpoint pending --root .
python -m eminhub checkpoint pending --root . --summary
python -m eminhub checkpoint recover --root . KAYIT_YOLU --dry-run
python -m eminhub checkpoint recover --root . KAYIT_YOLU
```

Kayıtlar sistemin geçici dizininde düz metin saklanır. Yalnızca beklenen
sonuçla eşleşen eski dosyalar için geri alma önerilir. Başka işlemlerin
değiştirdiği dosyalar ve yeni oluşturulan dosyalar elle incelenir.
Geçici dizin işletim sistemi tarafından temizlenebilir.

`--summary` dosya içeriğini göstermeden mevcut durumu sayar. `clear` tüm
dosyaların ilk durumunda olduğunu, `review` geri alma adayları bulunduğunu,
`manual` en az bir dosyanın elle incelenmesi gerektiğini belirtir.
`unavailable` görünen kaydın içeriği veya dosyaları doğrulanamadı.
Özet yalnızca bu çalışma alanıyla eşleştirilebilen ilk 100 günlüğü kapsar.
Bozuk JSON veya okunamayan kayıtlar listede görünmeyebilir.
İkinci sürüm günlüklerinde kayıtların SHA-256 özeti kontrol edilir.
Birinci sürümde bu kontrol yoktur. Her iki durumda da geri almadan önce
`--dry-run` ile farkları incele. Günlük yolunu paylaşırken gizliliğe dikkat et.

## Görev devri

Python ve Studio en fazla beş ayrı UTF-8 kaynak dosyasını denetler.
Sonuçlar dosya yoluna göre sıralanır. Eski kayıtlardaki tekrarlanan JSON
alanları, aynı yolun farklı yazımları, özel klasörler ve desteklenmeyen
dosya türleri reddedilir. Eski kaydı koruyup uygun kaynaklarla yeni bir
kayıt oluştur. Sonradan okunamaz hâle gelen bir kaynak için diğer dosyalar
denetlenmeye devam eder. Bu durumda inceleme gerekir.

İki sürümü geçici bir projede sınamak için
`python scripts/verify_handoff_exchange.py --cli desktop/target/debug/eminhub-cli.exe`
komutunu kullan. Denetim Türkçe yolları, emojileri, ters sıralı seçimleri,
değişen, kaybolan ve okunamayan kaynakları kapsar.

```powershell
python -m eminhub handoff-save --root . --name ornek --kind code --goal "Testleri incele" --path src/eminhub/chat.py --approve
python -m eminhub handoff-resume --root . --name ornek
```

Devir kaydı `workspaces/handoffs` altında yerelde kalır. Değişen kaynaklar
yeniden incelenmelidir. Kota bilgisi otomatik okunmaz. Gönderilecek metni
`handoff` komutuyla ayrıca önizle.

## Varlık doğrulama

Medya dosyalarını `assets/files` altında tut. `assets/manifest.json` içine
kimlik, dosya adı ve SHA-256 ekle. Dosyalar Git dışında kalır.

```powershell
python -m eminhub clone tool-run --name asset-verify --approve
python -m eminhub clone tool-run --name asset-verify --approve --media-info
```

İkinci komut yerel ffprobe kuruluysa medya bilgisi okur. Boş manifest
doğrulanacak dosya olmadığı anlamına gelir.

## Görev ölçümleri

Gerçek görevlerin sürelerini isteğe bağlı olarak yerelde kaydet.
Metin ve hesap bilgileri kayda girmez.

```powershell
python -m eminhub metrics record --root . --kind code --agent codex --period baseline --seconds 120 --reexplanations 1 --quota-interrupted no --accepted yes --approve
python -m eminhub metrics report --root .
```

Benzer görevleri karşılaştır. Grupların görev dağılımı farklıysa süre farkı
tek başına bir iyileşme kanıtı değildir.

## Doğrulama

`python -m unittest discover -s tests` testleri çalıştırır.
`python -m eminhub clone audit` sözleşmeyi denetler.
`python scripts/build_bundle.py` Windows paketini oluşturur.
Paket doğrulaması ve temiz hesap testleri için [sürüm kontrol listesine](RELEASE_CHECKLIST.md) bak.

## Yerel model ölçümü

```powershell
python scripts/arsiv/benchmark_models.py --model MODEL_ADI --runs 5
```

Komut kurulu yerel modeli sırayla çalıştırır. İlk gözlenen istek önceden
yüklenmiş bir modeli kullanabilir. GPU ölçümü varsa tüm sistemin anlık
kullanımını gösterir. Model indirme veya boşaltma yapılmaz. Rapor istem ve
yanıt metnini içermez. `--output` ile yeni bir JSON dosyası seçilebilir.

## Ajan performansını karşılaştırma

Ölçümler elle girilir. İlk dönemde `baseline`, değişikliklerden sonraki
dönemde `followup` kullan. Aşağıdaki örnek onaysız çalıştığında kayıt yazmaz.
Gerçek görev bilgilerini girdikten sonra kaydetmek için `--approve` ekle.

```powershell
python -m eminhub metrics record --root . --kind code --agent codex --period baseline --seconds 120 --reexplanations 1 --quota-interrupted no --accepted yes
python -m eminhub metrics report --root . --kind code
python -m eminhub metrics report --root . --kind code --agent antigravity
```

`changes` alanı her görev türü ve ajan için ikinci dönemden ilk dönemi çıkarır.
Süre farkı yalnızca kabul edilen görevlerin ortanca sürelerini kullanır.
Negatif süre farkı hızlanmayı gösterir. Kabul ve kota kesintisi oranlarının
farkı yüzde puan cinsindendir. Veri eksikse ilgili fark `null` olur.
Görev zorluğu ve örnek sayısı farklıysa bu ölçümler tek başına ajanları sıralamaya yetmez.

## Medya teslim kontrolü

`python -m eminhub clone tool-run --name asset-verify --strict --approve`
komutu yerel envanter boşsa, dosya eksikse, özet eşleşmezse veya klasörde
kayıt dışı dosya varsa başarısız olur. Dosyaları değiştirmez. Güvendiğin medya
için `--media-info` ekleyebilirsin. Bu modda sıkı kontrol için ffprobe gerekir.
Raporda dosya adları bulunabileceğinden paylaşmadan önce içeriği incele.
