---
name: kota-ve-model-yonlendirme
description: Ücretsiz kota daraldığında veya mimari karar gerektiğinde işi tek modele devret.
---
# Kota ve model devri

## When to use
Kullanıcı kota sınırı bildirdiğinde veya zor bir mimari kararda aç.

## Steps
1. Kotayı tahmin etme. Zor planlama ve kodlama için kullanıcının erişebildiği
   ücretsiz bulut modelini seç. Yerelde yalnız mekanik betik, test ve lint çalıştır.
2. Etkin düzenlemeyi durdur. Güvenli dosyaların durumunu ve son kontrolü kaydet.
3. Kısa devir metni hazırla. Hedef, kısıt, kabul ölçütü, ilgili yollar,
   tamamlanan parça, son test sonucu, açık karar ve tek sonraki adımı yaz.
4. Kullanıcı aynı klasörü seçtiği diğer araçta açar. Yeni araç önce AGENTS.md
   ve hafiza/dizin.md okur, ilgili yolları diskte doğrular, tek parçayı uygular.
   CLI yoksa kurma. Onaylanmış kısa brifi elle aktarmak yeterlidir.

## Checkpoints
Aynı anda tek yazıcı çalışsın. Dosya değiştiyse eski brifi uygulamadan önce yeniden incele.

## Known errors
Tüm sohbeti, kişisel notları veya depo dökümünü modele taşıma. Onaysız dış aktarım,
otomatik model geçişi ve ücretli yedek kullanma.

## Delivery
Kopyalanabilir kısa brifi kullanıcıya göster. Gönderimi kullanıcıya bırak.
