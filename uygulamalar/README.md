# Uygulamalar

Claude'da tasarlanan tarayıcı uygulamalarının kaynak dosyaları. Her klasör bir uygulamadır; giriş dosyası `index.html`.

| Klasör | Uygulama | Claude'daki adresi |
|---|---|---|
| `kasm-asistani-v2` | KASM Asistanı – Kurumsal Olay Analiz Programı (son sürüm) | https://claude.ai/artifact/Az3Knc9SfPKKftvh7PShek |
| `kasm-asistani-v1` | KASM Asistanı – ilk sürüm | https://claude.ai/artifact/QQkP4Yd3reAQrystnDgUGL |
| `kasm-olay-degerlendirme` | KASM Olay Değerlendirme | https://claude.ai/artifact/FzgG6KuJwc1MLx1v53uCtP |
| `kasm-karar-destek` | KASM Karar Destek | https://claude.ai/artifact/UGSTFUDF3Uu1jMEqSzvuEG |
| `okul-isg-takip-sistemi` | Okul İSG Takip Sistemi (`seed.json`: başlangıç kontrol listeleri) | https://claude.ai/artifact/DrEWBLz5F8c4X1xpq2RrHc |
| `rsu-surec-uyum-takip` | RSU Süreç ve Uyum Takip | https://claude.ai/artifact/Y4s3sx1zezMusqDdSjMdwE |
| `hijyen-su-uyum-takibi` | Hijyen ve Su Uyum Takibi | https://claude.ai/artifact/Dh227QUTK1Qg99Wy9TxvKa |
| `kidem-ihbar-izin-hesaplama-v2` | Kıdem İhbar İzin Hesaplama (son sürüm) | https://claude.ai/artifact/X5oNUcauWhfqjncv1DndaW |
| `kidem-ihbar-izin-hesabi-v1` | Kıdem, İhbar, İzin Hesabı – ilk sürüm | https://claude.ai/artifact/K5NbKk5iureRRDMy8bVrvq |
| `temizlik-vardiya-planlayici` | Temizlik Vardiya Planlayıcı | https://claude.ai/artifact/5gJzgnBqVvo1UVC3RN2c2K |
| `ara-dinlenmesi-programi` | Ara Dinlenmesi Programı | https://claude.ai/artifact/XYHn48nWneWRy3CETQtct1 |
| `prompt-uretim-programi` | Prompt Üretim Programı (PWA: manifest, service worker, simgeler) | https://claude.ai/artifact/VjeDU8pCQ4dmZEUAr2EjJT |
| `surec-yz-firsat-analizi` | Süreç ve YZ Fırsat Analizi | https://claude.ai/artifact/FKtW1vHCNwnr3jdL7WSGEk |
| `kvkk-psodonim` | KVKK Psödonimleştirme Aracı (Windows masaüstü programı, Python; kullanım: `BENIOKU.md`) | — |
| `appsheet-kurulum-rehberi` | AppSheet Kurulum Rehberi (uygulama değil, rehber sayfası) | https://claude.ai/artifact/EtgVgvY3RC4Kyk52ofLwku |

## Çalıştırma notu

Uygulamaların çoğu Claude'un sayfa özelliklerini (`window.claude`: kayıt veritabanı, yapay zekâ çağrısı, dosya indirme) kullanır. Bu nedenle tam işlevli olarak yalnızca Claude içindeki adreslerinde çalışırlar. Bu klasördeki dosyalar yedek ve sürüm takibi içindir.

`kvkk-psodonim` bir tarayıcı sayfası değil, bilgisayarda çalışan bir programdır: klasörü indirip `KVKK_Psodonim_Baslat.bat` ile açın.

Bu özellikleri kullanmayan, doğrudan tarayıcıda açılabilen sayfalar: `kidem-ihbar-izin-hesabi-v1`, `prompt-uretim-programi`, `appsheet-kurulum-rehberi`.

Kullanıcıların girdiği kayıtlar (veritabanı içeriği) bu depoda yoktur; yalnızca uygulama kodu vardır.

Dosyalar 3 Aralık 2026'daki yayın sürümlerinden alınmıştır.
