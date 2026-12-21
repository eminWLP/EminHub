---
name: arayuz-kalite
description: Studio WebView2 veya klasik Tk arayüzündeki bir değişikliği denetle.
---
# Arayüz kalitesi

## When to use
Kullanıcıya görünen bir kontrol, ekran veya etkileşim değişecekse aç.

## Steps
1. Studio için `desktop/src/index.html`, `style.css` ve `app.js` içindeki ilgili öğeyi,
   Python için `src/eminhub/gui.py` veya `workspace_ui.py` içindeki ttk örneğini bul.
2. Mevcut bileşeni ve renk, yazı tipi, boşluk düzenini kullan. Yeni bir kütüphane ekleme.
3. Ana eylemi anlaşılır kıl. Boş, bekleyen, hata ve başarı durumlarını ayır.
   Sırf alan doldurmak için kart, rozet, gradyan veya dekoratif sayaç ekleme.

## Checkpoints
Dar pencerede uzun Türkçe metni, klavye odağını, okunabilir kontrastı ve ekran
okuyucu adlarını denetle. Durumu yalnız renkle anlatma. Taslağı koru.

## Known errors
Eski sonuçlar yeni sorguyla karışabilir. Yeni aramayı ve iptali ayrı sına.

## Delivery
Studio için mevcut `desktop/src/check.js` senaryosunu, Tk için
`python -m unittest discover -s tests -p test_gui_smoke.py` sonucunu ilgiliyse bildir.
Python testleri için proje kökünde PYTHONPATH değerini yalnız o süreçte src yap.
