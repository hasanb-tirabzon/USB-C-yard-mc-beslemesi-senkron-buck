# Güç Elektroniği Proje 1 — Senkron Buck Dönüştürücü (20 V → 5 V, 5 A, 25 W)

USB-C Power Delivery (PD) sistemlerinde 20 V ana baradan 5 V / 5 A (25 W) yardımcı besleme üretmek amacıyla **TI LM5145** denetleyici mimarisi referans alınarak tasarlanmış senkron alçaltıcı (buck) DC-DC dönüştürücü projesi.

## Tasarım Parametreleri
- **Giriş Gerilimi ($V_{in}$):** 18–22 V (nominal 20 V)
- **Çıkış Gerilimi / Akımı ($V_o / I_o$):** 5.00 V / 1–5 A (25 W, $R_o = 1\ \Omega$)
- **Anahtarlama Frekansı ($f_s$):** 200 kHz
- **Güç Katı:** $L_1 = 12\ \mu\text{H}$ ($R_{\text{DCR}} = 25\text{ m}\Omega$), $C_o = 100\ \mu\text{F}$ ($R_{\text{ESR},o} = 15\text{ m}\Omega$), $C_{in} = 100\ \mu\text{F}$ ($R_{\text{ESR},in} = 20\text{ m}\Omega$)
- **Anahtarlar:** Üst anahtar $Q_H$: `BSC093N04LSG` (40 V, $9.3\text{ m}\Omega$), Alt anahtar $Q_L$: `BSC059N04LSG` (40 V, $5.9\text{ m}\Omega$), Test 3 Schottky diyot $D_L$: `MBR1045` (45 V, 10 A)

## Özet Simülasyon Sonuçları ($P_{in,\text{tot}} = P_{\text{src}} + P_{\text{drv}}$)

| Test / Koşul | Ölçülen Sonuç |
| :--- | :--- |
| İdeal Açık Çevrim ($D = 0.25$) | $V_o = 5.00\text{ V}$, $\Delta I_L = 1.563\text{ A}$, $\Delta V_{o,\text{pp}} = 9.77\text{ mV}$ |
| Nominal Kapalı Çevrim (20 V, 5 A, $t_{\text{dead}} = 50\text{ ns}$) | $V_o = 5.00\text{ V}$, $\Delta V_{o,\text{pp}} = 25.0\text{ mV}$, $\eta = \%95.54$, $I_{\text{shoot,pk}} = 0.00\text{ A}$ |
| Hat × Yük Matrisi (18–22 V × 1 A & 5 A) | $V_o = 5.00\text{ V}$, $\eta = \%95.51\text{–}\%95.83$ |
| Yük Basamağı (1 A ↔ 5 A) | Droop: $-561.4\text{ mV}$, Aşım: $+618.6\text{ mV}$, $\pm\%1$ toparlanma: $335\ \mu\text{s}$ / $287\ \mu\text{s}$ |
| Senkron ($Q_L$) vs. Schottky ($D_L$) | $\%95.54$ ($1.167\text{ W}$ kayıp) vs. $\%90.05$ ($2.763\text{ W}$ kayıp) → $+5.49$ puan kazanç |
| Ölü Zaman Taraması (20 / 50 / 100 / 200 ns) | $\eta = \%95.34 / \%95.54\text{ (optimum)} / \%95.26 / \%94.70$, $I_{\text{shoot,pk}} = 0.00\text{ A}$ |

## Klasör Yapısı
- `sim/` — LTspice ana şema (`sync_buck_main.asc`), özel kontrol sembolü (`PI_Control_Block.asy`), model/kontrol kütüphaneleri (`models.lib`, `control_blocks.lib`) ve test devreleri
- `plots/` — Güç katı ve kontrol şemaları ile 300 DPI simülasyon grafikleri
- `scripts/` — LTspice çıktı okuyucu, tutarlı kayıp/verim hesaplayıcı, grafik ve rapor üretici Python betikleri
- `report/` — Teknik rapor (`PDF` ve düzenlenebilir `.docx`), sözlü sunum metni (`sunum_metni.md`) ve ölçüm özeti (`metrics.json`)

## Çalıştırma
```powershell
python scripts/run_all_sims.py
python scripts/compute_metrics.py
python scripts/draw_schematics.py
python scripts/generate_plots.py
python scripts/build_report.py
python scripts/build_docx.py
```
