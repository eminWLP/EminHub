---
name: gorev-akisi
description: Küçük bir geliştirme veya kod incelemesini ölçülebilir sonuçla tamamla.
---
# Günlük görev

## When to use
Bir değişiklik, hata düzeltmesi veya inceleme istendiğinde aç.

## Steps
1. Dört satırlık sözleşmeyi netleştir. Mesajda bulunan bilgiyi tekrar sorma.
   - Hedef — Kullanıcı hangi sonucu görecek?
   - Kısıt — Neye dokunulmayacak, hangi kaynaklar kullanılabilir?
   - Ölçülebilir kabul kriteri — Hangi gözlem veya test başarıyı gösterecek?
   - Referans — İlgili dosya, mevcut davranış veya hata kaydı hangisi?
2. Yalnız ilgili dosyaları incele. Önceden bulunan değişiklikleri ayır.
3. Tek küçük parçayı uygula. İnceleme istendiyse bulguları bildir, kodu değiştirme.
4. İlgili test veya biçim kontrolünü ve teslimde `python scripts/kontrol.py` çalıştır.
5. Taze bağlamda şu denetimi iste. “Bize güvenme, git diff üzerinden hata bul.”
   Yalnız güvenli dosya yollarını seç. Yeni dosyalar diff dışında kalabilir.
   Kabul kriterini çürütmeye çalış. Başarısızlığı düzelt ve yeniden sına.

## Checkpoints
İlk sefer birlikte yap. İkinci sefer onaylı kararı hafızaya veya yöntemi tarife yaz.
Üçüncü sefer tekrarlanan mekanik kısmı `scripts/` altında betikleştir.

## Known errors
Çalıştırılmayan testi geçmiş sayma. Taze oturum yoksa denetimin aynı oturumda yapıldığını belirt.

## Delivery
Değişen dosyaları, gerçek sonuçları ve kalan riski kısa yaz. Otomatik gönderim yapma.
