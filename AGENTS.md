# EminHub

- Tek ana ürün `desktop/` (EminHub Studio). `src/eminhub/` dondurulmuştur. Açıkça istenmedikçe yeni özellik ekleme.
- Tamamen ücretsiz çalış. Minimum gerekmedikçe yerel ajan, Ollama, Docker veya arka plan servisi başlatma.
- Dış gönderim ve süreç başlatma yerel onay gerektirir. Silme, push ve lisans seçimi için kullanıcı onayı al.
- IPC ve arayüz işinde önce `docs/IPC_CONTRACT.md` oku.
- Hafıza için varsa `hafiza/dizin.md` oku, yoksa `hafiza/kararlar-sablon.md` ile devam et.
- Çift geliştirme, dev dosya, `unwrap()`, `'unsafe-inline'` ve izlenmeyen `include_str!` dosyası ekleme.

## Teslim kapısı
- Geliştirme sırasında `python scripts/gate.py --fast`
- Teslim öncesi `python scripts/gate.py --full`
- Hata ayıklarken sözleşmedeki ilgili testi çalıştır.
