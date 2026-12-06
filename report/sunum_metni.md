# Güç Elektroniği Proje 1 — Sözlü Sunum Metni (3–5 Dakika)

**Konu:** USB-C Yardımcı Beslemesi İçin Senkron Buck Dönüştürücü Tasarımı (20 V → 5 V, 5 A, 25 W — TI LM5145 Referanslı)  
**Tahmini Süre:** ~4 dakika (~520 kelime)

---

### [0:00 – 0:40] Giriş ve Tasarım Hedefleri
Merhaba, bu sunumda USB-C Power Delivery (PD) sistemlerinde 20 V ana baradan 5 V / 5 A (25 W) yardımcı besleme üreten **senkron buck (alçaltıcı) dönüştürücü** tasarımımızı ve LTspice benzetim sonuçlarını paylaşacağım. Tasarımda TI **LM5145** denetleyici mimarisi referans alınmıştır.

Çalışma şartlarımız 18–22 V giriş (nominal 20 V), 5 V çıkış, 1–5 A yük, 200 kHz anahtarlama frekansı, 12 µH bobin ve 100 µF giriş/çıkış kapasitörleridir. 20 V giriş izole edilmiş bir USB-C adaptörden geldiği için ek galvanik izolasyon gerekmemektedir. Hedeflerimiz; çıkış geriliminin 5.00 ± 0.10 V aralığında kalması, tam yük dalgalanmasının 100 mVpp altında olması, toplam verimin %88'i aşması ve gate sürüşünde çapraz iletim (shoot-through) olmamasıdır.

---

### [0:40 – 1:35] Topoloji, Bileşen Seçimi ve Kontrol Mimarisi
Önce ideal açık çevrim modelde (D = 0.25) çıkış gerilimi 5.00 V, bobin akımı dalgalanması 1.563 A ve çıkış dalgalanması 9.77 mVpp ölçülerek teorik boyutlandırma doğrulandı.

Ardından gerçekçi kapalı çevrim devresi kuruldu. Periyodun %75'ini taşıyan alt anahtar $Q_L$'de düşük iletim dirençli 40 V, 5.9 mΩ **BSC059N04LSG**; üst anahtar $Q_H$'de ise anahtarlama kayıplarını azaltmak için düşük gate yüklü (25 nC) 40 V, 9.3 mΩ **BSC093N04LSG** kullanıldı. Bobin DCR'si 25 mΩ, kapasitör ESR'leri 15 mΩ ve 20 mΩ olarak eklendi. $Q_H$'nin kaynağı anahtarlanan SW düğümüne bağlı olduğundan fiziksel olarak bootstrap gate sürücü yapısı kullanıldı.

Dış kontrol bloğumuz; 1.5 ms soft-start, ~10 mVpp ölçüm gürültüsü + 72 kHz RC süzgeç, anti-windup PI kontrolcüsü, eğim kompanzasyonlu akım-modlu PWM, 7.5 A akım sınırlama ve **50 ns çakışmasız ölü zaman** sürücüsünü içermektedir.

---

### [1:35 – 2:30] Başlatma, Kararlı Durum ve Ölü Zaman Doğrulaması
Soft-start sırasında çıkış gerilimi 1.50 ms'de kararlı banda yerleşmekte, aşım yalnızca 9.6 mV ve tepe bobin akımı 6.05 A (< 7.5 A) olmaktadır.

Nominal kararlı durumda (20 V, 5 A) ortalama çıkış gerilimi **5.00 V**, ölçüm gürültüsü dahil dalgalanma **25.0 mVpp** (< 100 mVpp) ölçülmüştür. Giriş kaynağı ve 10 V gate sürücü gücü birlikte hesaba katıldığında ($P_{in,tot} = P_{src} + P_{drv} = 26.17\text{ W}$) toplam verim **%95.54** olarak elde edilmiştir. Ölü zaman yakın çekiminde Miller sıçramasının 0.98 V ile 1.7 V eşiğinin altında kaldığı ve **shoot-through akımının 0.00 A** olduğu görülmüştür.

---

### [2:30 – 3:45] Hat/Yük Testleri, Schottky Karşılaştırması ve Ölü Zaman
1. **Hat ve Yük Matrisi (18–22 V × 1 A & 5 A):** Tüm noktalarda çıkış gerilimi 5.00 V'ta sabit kalmış, toplam verim 5 A'de **%95.51–%95.56**, 1 A'de **%95.55–%95.83** aralığında ölçülmüştür.
2. **Yük Basamağı (1 A ↔ 5 A):** Kontrol döngüsü salınımsız olarak ~287–335 µs içinde ±%1 banda toparlanmıştır. 100 µF çıkış kapasitesi nedeniyle 4 A ani basamakta −561.4 mV düşme ve +618.6 mV aşım oluşmuştur; pratikte daha sıkı sapma sınırı için kapasite 220–330 µF'a çıkarılabilir.
3. **Senkron ($Q_L$) vs. Schottky ($D_L$, MBR1045):** Schottky diyot tek başına **1.896 W** (%68.6 pay) kaybederek toplam kaybı 2.763 W'a ve verimi **%90.05**'e düşürmüştür. Senkron MOSFET bu kaybı **170.7 mW**'a indirerek toplam kaybı %57.8 azaltmış ve **+5.49 puan** verim kazancı sağlamıştır. Senkronda ana kayıp kalemi %54.0 payla bobin DCR'sidir (630.4 mW).
4. **Ölü Zaman Taraması (20–200 ns):** En yüksek verim **50 ns**'de (%95.54) elde edilmiştir. 200 ns'de gövde diyodu iletim süresi uzayarak $Q_L$ kaybını 402.8 mW'a çıkarmış ve verimi %94.70'e düşürmüştür.

---

### [3:45 – 4:10] Kapanış
Özetle; tasarlanan 25 W senkron buck dönüştürücü tüm kararlı durum, verim ve sıfır shoot-through hedeflerini sağlamıştır. Dinlediğiniz için teşekkür ederim.
