---
name: kota-ve-model-yonlendirme
description: Ücretsiz kota daraldığında veya mimari karar gerektiğinde işi tek modele devret.
---
# Kota ve model devri

## When to use
Kota bittiğinde, mimari karar gerektiğinde veya aynı projeyi başka bir araçla sürdürürken.

## Steps
1. Tek yazıcı kullan. Önceki araçta dosyaları kaydet, düzenlemeyi durdur.
   Ücretsiz erişimi kullanıcı doğrular. Kota veya oturum durumunu tahmin etme.
2. Aşağıdaki yerel gözlemler 2026-12-18 tarihine ait. Başka bilgisayarda tekrar doğrula.
   - Codex — Planlama, zor kod ve bağımsız inceleme. Windows'ta
     `codex.cmd --version` ile 0.142.0 doğrulandı.
   - Antigravity — Aynı klasörde görsel inceleme ve küçük arayüz işi.
     Masaüstü 2.40.0.0 bulundu. CLI ve model erişimi doğrulanmadı.
   - OpenCode — Sınırları belli tek düzeltme ve test. `opencode.cmd --version`
     normal ortamda izin hatası verdi. Boş geçici profilde 2.4.3 ve
     `--help` çalıştı. Model erişimi doğrulanmadı.
3. Aynı klasörde `git status -sb`, `git rev-parse HEAD` ve yalnız izinli
   dosyalarda `git diff --stat -- <yollar>` kontrol et. İzlenmeyen yeni dosyaları
   ayrıca listele. Aşağıdaki iki cümleyi doldurup kullanıcıya göster.
4. Yeni araçta aynı klasörü aç. Kullanıcı onayladığı brifi elle aktarır.
   Dal, commit veya dosyalar uyuşmazsa yazmayı durdur. Önce hedefi, değişeni
   ve kalan işi geri anlat. Son kontrolü tekrarla. Yerelde yalnız betik ve test kullan.

## Checkpoints
**Devir metni**

“[klasör] içinde [dal]@[HEAD] üzerinde AGENTS.md ve yalnız izinli ise hafiza/dizin.md oku, [yollar ve yeni dosyalar] ile [tamamlanan iş ve karar] bilgisini diskte doğrula.
[Hedef ve kısıt] için [son test ve sonucu] kontrol edip yalnız [sıradaki adım] üzerinde çalış, [kabul ölçütü] ile doğrula ve uyuşmazlıkta dur.”

## Known errors
Geçmiş sohbet otomatik taşınmaz. Kişisel dizin yoksa veya erişim yasaksa atla.
Planı, açık riski ve kaydedilmemiş işi sessizce varsayma. Gizli veri, tam diff,
özel not veya sohbet dökümü aktarma. Otomatik gönderim ve ücretli geçiş yapma.

## Delivery
Sonuç, açık risk, güvenli dosya yolları ve tekrar edilebilir kontrolü bildir.
