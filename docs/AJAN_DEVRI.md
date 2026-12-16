# Ücretsiz ajanlarla görev devri

EminHub masaüstünde **Görev devri** menüsünü aç. İngilizce arayüzde adı **Agent handoff**. Bu ekran yerelde çalışır. Ajan hesabına bağlanmaz, istemi göndermez ve kota tüketmez.

1. Görevi ve her iki uygulamada gördüğün kota durumunu seç. Emin değilsen bilinmiyor bırak.
2. Amacı, doğrulanmış işleri, kalan adımı ve kabul testini yaz. Dosya adları ve hata mesajları dahil özel bilgileri ayıkla.
3. Dış ajan önerisi istiyorsan paylaşılabilir kutusunu işaretle. Bu seçim gönderim onayı vermez.
4. Önizlemeyi güncelle. Metni kontrol edip uygun bölümünü seçerek Ctrl+C ile kopyala. Ajanı yalnız paylaşmayı kabul ettiğin dosyalara erişebildiği bir çalışma alanında aç. Ajanın kendi araçları ayrıca dosya okuyabilir.
5. Sonucu yerelde doğrula. Kota biterse tamamlanan testleri ve kalan işi güncelle, kota durumunu değiştirip yeniden önizle. Pencere kapanınca form saklanmaz.

| İş | Varsayılan öneri |
|---|---|
| Test çalıştırma, dosya sayımı, paketleme | Yerel araçlar |
| Hassas çalışma ve yerel hazırlık | Yerel işlem veya mevcut Ollama |
| Kod ve inceleme | Önce Codex |
| Araştırma ve tasarım | Önce Antigravity |

Bu sıra başlangıç tercihidir. İki ajanın kalitesini karşılaştıran bir ölçüm değildir. Uygun kotası olan ajan önceliklidir. Düşük kota yalnız acil seçiminde değerlendirilir. Her iki hak da tükenmiş veya bilinmiyorsa zor iş bekler. Ücretli API ya da ek kredi kullanılmaz.

## PowerShell örneği

Depo kökünde aşağıdaki örnek yalnızca bir önizleme üretir. Terminal geçmişi komutları saklayabildiği için özel içerik girme.

```powershell
$env:PYTHONPATH = "src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run --offline --no-project --python 3.12 python -m eminhub handoff "Oturum geçişini incele" --kind code --codex exhausted --antigravity available --shareable --done "Hata sentetik veride tekrarlandı" --remaining "Başarılı geçişte bekleyen eki temizle" --check "Yeni sohbet eski eki almamalı"
```

Kota durumları unknown, available, low ve exhausted. Önceliği değiştirmek için --preferred codex veya --preferred antigravity kullan. --urgent düşük kotayı da değerlendirir. --shareable olmadan dış ajan önerilmez. Otomatik gizli bilgi denetimi sınırlıdır.

## Kota bilgisi

[Codex plan bilgisi](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) ve [Antigravity planları](https://antigravity.google/docs/plans/) değişebilir. Hesabındaki güncel göstergeyi esas al. [Antigravity CLI](https://antigravity.google/docs/cli/commands/usage/) kullanıyorsan /usage veya /quota ile kontrol edebilirsin. Uygulamadaki kullanım hakkını ayrı API bakiyesi sayma.
