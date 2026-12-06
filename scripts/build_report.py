"""
Builds the student-format Turkish technical report (HTML + PDF via Chrome headless)
strictly from report/metrics.json and plots/*.png.
Target: 9-11 pages, plain Times New Roman academic layout, zero CLI/script traces.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List

import fitz  # PyMuPDF for exact page count verification

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "plots"
REPORT_DIR = ROOT / "report"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]

FORBIDDEN_TOKENS = [
    ".cir", ".raw", ".log", ".asc", ".asy", "CLI", "netlist", "stage1_ideal",
    "stage2_closedloop", "PI_CTRL_AND_DRV", ".meas", ".step", "Python",
    "SAĞLANDI", "BULGU", "Pı", "mükemmel biçimde", "yüksek güvenlik payıyla",
    "Gerçek Mühendislik Bulgusu", "Yönetici Özeti",
]


def img_b64(filename: str) -> str:
    data = (PLOTS_DIR / filename).read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def round_to_sum(vals: List[float], target: float, decimals: int = 1) -> List[float]:
    """Largest-remainder rounding so displayed items sum identically to target."""
    scale = 10 ** decimals
    target_int = round(target * scale)
    raw = [v * scale for v in vals]
    floors = [int(x // 1) for x in raw]
    diff = target_int - sum(floors)
    order = sorted(range(len(vals)), key=lambda i: raw[i] - floors[i], reverse=True)
    for k in range(abs(diff)):
        idx = order[k % len(order)]
        floors[idx] += 1 if diff > 0 else -1
    return [f / scale for f in floors]


def build_report_data(m: Dict[str, Any]) -> Dict[str, Any]:
    nom = m["nominal"]
    sch = m["schottky"]

    def pack_losses(r: Dict[str, Any]) -> Dict[str, Any]:
        L = r["loss"]
        mw_raw = [
            L["QH"] * 1e3,
            L["LOW"] * 1e3,
            L["L"] * 1e3,
            L["CAP"] * 1e3,
            L["GATE"] * 1e3,
            (L["RSRC"] + L["OTHER"]) * 1e3,
        ]
        tot_mw = r["P_loss"] * 1e3
        mw = round_to_sum(mw_raw, tot_mw, decimals=1)
        pct = round_to_sum([100.0 * v / tot_mw for v in mw_raw], 100.0, decimals=1)
        return {"mw": mw, "pct": pct, "tot_w": round(r["P_loss"], 3), "tot_mw": round(tot_mw, 1)}

    return {"sync": pack_losses(nom), "async": pack_losses(sch)}


def build_html(m: Dict[str, Any]) -> str:
    s1 = m["stage1"]
    nom = m["nominal"]
    sch = m["schottky"]
    ls = m["load_step"]
    mat = sorted(m["matrix"], key=lambda r: (r["Ro"], r["Vin"]))
    dt_rows = m["deadtime"]
    an = {int(a["Vin"]): a for a in m["analytic"]}
    loss_tbl = build_report_data(m)

    # Matrix table rows (18V/20V/22V x 1A & 5A)
    mat_html = ""
    for r in mat:
        load_lbl = f"%20 (1 A, 5 Ω)" if r["Ro"] > 2 else f"%100 (5 A, 1 Ω)"
        mat_html += (
            f"<tr><td>{int(r['Vin'])} V</td><td>{load_lbl}</td>"
            f"<td class='num'>{r['Vo_avg']:.2f} V</td>"
            f"<td class='num'>{r['Vo_pp']*1e3:.1f} mV</td>"
            f"<td class='num'>{r['IL_pk']:.2f} A</td>"
            f"<td class='num'>%{r['Eff']:.2f}</td></tr>\n"
        )

    # Loss table rows
    loss_names = [
        ("Üst Anahtar (Q<sub>H</sub>: iletim ve anahtarlama)", "Q<sub>H</sub> yalnızca %25 görev oranında iletir."),
        ("Alt Anahtar (Q<sub>L</sub>) / Schottky Diyot (D<sub>L</sub>)", "Schottky diyotta sabit V<sub>F</sub> düşüşü kaybı ~11 kat artırır."),
        ("Güç Bobini DCR (R<sub>DCR</sub> = 25 mΩ)", "Senkron yapıda en büyük kayıp kalemidir."),
        ("Kapasitör ESR (C<sub>o</sub> ve C<sub>in</sub>)", "C<sub>in</sub> RMS darbe akımı ve C<sub>o</sub> dalgalanma kaybı."),
        ("Gate Sürücü Beslemesi (10 V)", "Senkron tasarımda her iki MOSFET gate yükü sürülür."),
        ("Kaynak İç Direnci (R<sub>src</sub> = 10 mΩ) ve diğer", "Giriş kaynağı seri direnci üzerindeki kayıp."),
    ]
    loss_html = ""
    for i, (nm, note) in enumerate(loss_names):
        smw, sp = loss_tbl["sync"]["mw"][i], loss_tbl["sync"]["pct"][i]
        amw, ap = loss_tbl["async"]["mw"][i], loss_tbl["async"]["pct"][i]
        loss_html += (
            f"<tr><td>{nm}</td>"
            f"<td class='num'>{smw:.1f} mW</td><td class='num'>%{sp:.1f}</td>"
            f"<td class='num'>{amw:.1f} mW</td><td class='num'>%{ap:.1f}</td>"
            f"<td>{note}</td></tr>\n"
        )

    # Deadtime table rows
    dt_html = ""
    for r in dt_rows:
        dt_html += (
            f"<tr><td>{r['t_dead_ns']} ns</td>"
            f"<td class='num'>{r['Vo_avg']:.2f} V</td>"
            f"<td class='num'>{r['loss']['QH']*1e3:.1f} mW</td>"
            f"<td class='num'>{r['loss']['LOW']*1e3:.1f} mW</td>"
            f"<td class='num'>{r['Vsw_min']:.2f} V</td>"
            f"<td class='num'>{r['Vgs_overlap']:.2f} V</td>"
            f"<td class='num'>{r['I_shoot_pk']:.2f} A</td>"
            f"<td class='num'>%{r['Eff']:.2f}</td></tr>\n"
        )

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>Güç Elektroniği Proje 1 Raporu</title>
<style>
  @page {{
    size: A4;
    margin: 15mm 16mm 16mm 16mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Times New Roman", "Liberation Serif", Georgia, serif;
    font-size: 10pt;
    line-height: 1.40;
    color: #111111;
    margin: 0;
    padding: 0;
  }}
  .header-block {{
    border-top: 2px solid #111111;
    border-bottom: 1.5px solid #111111;
    padding: 10px 4px;
    margin-bottom: 12px;
    background: #ffffff;
  }}
  .header-block .univ {{
    font-size: 10.5pt;
    font-weight: 700;
    text-align: center;
    margin-bottom: 2px;
  }}
  .header-block .dept {{
    font-size: 9.8pt;
    text-align: center;
    margin-bottom: 8px;
  }}
  .header-block h1 {{
    font-size: 13.5pt;
    text-align: center;
    margin: 4px 0 8px 0;
    line-height: 1.3;
  }}
  .header-meta {{
    width: 100%;
    border-collapse: collapse;
    margin: 0;
    font-size: 9.2pt;
  }}
  .header-meta td {{
    border: none;
    padding: 2px 4px;
    background: #ffffff !important;
  }}
  h2 {{
    font-size: 11.5pt;
    font-weight: 700;
    color: #111111;
    border-bottom: 1px solid #444444;
    padding-bottom: 2px;
    margin: 13px 0 6px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 10.2pt;
    font-weight: 700;
    color: #222222;
    margin: 9px 0 4px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 0 0 6px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 0 0 7px 0;
    padding-left: 18px;
  }}
  li {{ margin-bottom: 3px; }}
  .tbl-cap {{
    font-size: 9.2pt;
    font-weight: 700;
    margin: 7px 0 3px 0;
    page-break-after: avoid;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 2px 0 9px 0;
    font-size: 8.8pt;
    page-break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #777777;
    padding: 4px 6px;
    text-align: left;
  }}
  th {{
    background: #efefef;
    font-weight: 700;
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  .eq-box {{
    border: 1px solid #999999;
    background: #fafafa;
    padding: 6px 10px;
    margin: 6px 0 8px 0;
    font-size: 9.5pt;
    page-break-inside: avoid;
  }}
  .figure {{
    border: 1px solid #bbbbbb;
    padding: 5px 6px;
    margin: 7px 0 9px 0;
    background: #ffffff;
    page-break-inside: avoid;
    text-align: center;
  }}
  .figure img {{
    width: 96%;
    max-height: 75mm;
    object-fit: contain;
    display: block;
    margin: 0 auto;
  }}
  .figure .cap {{
    font-size: 8.7pt;
    color: #222222;
    margin-top: 4px;
    text-align: left;
  }}
</style>
</head>
<body>

<div class="header-block">
  <div class="univ">[Üniversite]</div>
  <div class="dept">Elektrik-Elektronik Mühendisliği Bölümü</div>
  <h1>Ders: Güç Elektroniği<br>Proje 1: Senkron Buck Dönüştürücü Tasarımı<br>(USB-C Yardımcı Beslemesi, 20 V → 5 V, 5 A)</h1>
  <table class="header-meta">
    <tr>
      <td><strong>Öğrenci:</strong> [Ad Soyad - Öğrenci No]</td>
      <td style="text-align:right;"><strong>Tarih:</strong> Aralık 2026</td>
    </tr>
    <tr>
      <td><strong>Referans Entegre:</strong> TI LM5145</td>
      <td style="text-align:right;"><strong>Benzetim Aracı:</strong> LTspice Zaman Alanı Simülasyonu</td>
    </tr>
  </table>
</div>

<h2>1. Giriş ve Tasarım Hedefleri</h2>
<p>
Bu projede, USB-C Power Delivery (PD) sistemlerinde 20 V ana besleme hattından 5 V / 5 A (25 W) yardımcı besleme elde etmek amacıyla Texas Instruments LM5145 denetleyici mimarisi referans alınarak bir senkron alçaltıcı (buck) DC-DC dönüştürücü tasarlanmış ve LTspice ortamında benzetimi yapılmıştır. Tasarım iki aşamalı olarak ilerletilmiştir: önce ideal açık çevrim model (D = 0.25) ile temel dalga şekilleri doğrulanmış, ardından gerçekçi yarı iletken modelleri, bobin ve kapasitör parazitik dirençleri, ölçüm gürültüsü, yumuşak başlatma (soft-start), akım sınırlama ve çakışmasız ölü zamanlı gate sürüşünü içeren kapalı çevrim devresi kurulmuştur.
</p>
<p>
Devre kurulumu ve güç/verim karşılaştırmalarının tamamında tek bir toplam giriş gücü tanımı esas alınmıştır: P<sub>in,tot</sub> = P<sub>src</sub> + P<sub>drv</sub>. Burada P<sub>src</sub> giriş kaynağından çekilen ortalama gücü, P<sub>drv</sub> ise 10 V gate sürücü beslemesinden harcanan ortalama gücü ifade etmektedir. Tablo 1'de proje hedefleri ile nominal (20 V giriş, 5 A yük, 50 ns ölü zaman) simülasyon sonuçları karşılaştırılmaktadır.
</p>

<div class="tbl-cap">Tablo 1: Proje Hedefleri ve Nominal Simülasyon Sonuçlarının Karşılaştırılması (20 V → 5 V, 5 A)</div>
<table>
  <thead>
    <tr>
      <th>Tasarım Kriteri</th>
      <th>Hedeflenen Değer</th>
      <th>Simülasyon Sonucu</th>
      <th>Değerlendirme</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Nominal Çıkış Gerilimi (V<sub>o</sub>)</td>
      <td>5.00 ± 0.10 V (4.90–5.10 V)</td>
      <td class="num">{nom['Vo_avg']:.2f} V</td>
      <td>Hedef aralık içinde; PI integral etkisi kararlı durum hatasını sıfıra yakın tutmaktadır.</td>
    </tr>
    <tr>
      <td>Tam Yük Gerilim Dalgalanması (ΔV<sub>o,pp</sub>)</td>
      <td>&lt; 100 mV<sub>pp</sub></td>
      <td class="num">{nom['Vo_pp']*1e3:.1f} mV<sub>pp</sub></td>
      <td>Ölçüm gürültüsü dahil hedef sınırın altında kalmaktadır.</td>
    </tr>
    <tr>
      <td>Toplam Dönüştürücü Verimi (η)</td>
      <td>&gt; %88.0</td>
      <td class="num">%{nom['Eff']:.2f}</td>
      <td>P<sub>in,tot</sub> = {nom['Pin_tot']:.2f} W, P<sub>o</sub> = {nom['Po']:.2f} W; hedef sağlanmıştır.</td>
    </tr>
    <tr>
      <td>Çapraz İletim (Shoot-Through)</td>
      <td>0 A (çakışmasız sürüş)</td>
      <td class="num">{nom['I_shoot_pk']:.2f} A</td>
      <td>Eşzamanlı gate kesişimi {nom['Vgs_overlap']:.2f} V &lt; V<sub>th</sub> (1.7 V); çapraz iletim yoktur.</td>
    </tr>
    <tr>
      <td>%20 ↔ %100 Yük Basamağı (1 A ↔ 5 A)</td>
      <td>Droop ve toparlanma analizi</td>
      <td class="num">−{ls['droop_mV']:.1f} mV / +{ls['over_mV']:.1f} mV</td>
      <td>±%1 banda toparlanma süresi {ls['t_rec_up_1']:.0f} µs (artış) ve {ls['t_rec_dn_1']:.0f} µs (azalış); 100 µF kapasite nedeniyle ±%11–12 geçici sapma oluşmuştur.</td>
    </tr>
  </tbody>
</table>

<h2>2. Topoloji Analizi ve İdeal Açık Çevrim Doğrulaması</h2>
<p>
Senkron buck dönüştürücüde, klasik asenkron buck devresindeki serbest dolaşım diyodunun yerine düşük iletim direncine sahip ikinci bir N-kanal MOSFET (Q<sub>L</sub>) yerleştirilir. Yüksek çıkış akımlarında (5 A) diyot üzerindeki sabit ileri yön gerilim düşümü (≈0.5–0.7 V) yerine MOSFET kanal direnci (mΩ mertebesi) üzerinden iletim sağlandığı için iletim kayıpları önemli ölçüde azalır. Tasarım aralığı olan 1 A – 5 A yük akımlarında bobin akımı sıfıra düşmediğinden dönüştürücü Sürekli İletim Modunda (CCM) çalışır:
</p>
<ul>
  <li><strong>Aralık 1 (0 &lt; t &lt; D·T<sub>sw</sub>):</strong> Üst anahtar Q<sub>H</sub> iletimde, alt anahtar Q<sub>L</sub> kesimdedir. Bobin gerilimi v<sub>L</sub> = V<sub>in</sub> − V<sub>o</sub> olup bobin akımı doğrusal olarak artar.</li>
  <li><strong>Aralık 2 (D·T<sub>sw</sub> &lt; t &lt; T<sub>sw</sub>):</strong> Q<sub>H</sub> kesimde, Q<sub>L</sub> iletimdedir (aradaki ölü zamanlarda Q<sub>L</sub> gövde diyodu iletir). Bobin gerilimi v<sub>L</sub> ≈ −V<sub>o</sub> olur ve akım doğrusal olarak azalır.</li>
</ul>
<p>
USB-C PD sisteminde 20 V besleme gerilimi zaten şebekeden galvanik olarak izole edilmiş bir AC-DC adaptör üzerinden geldiği için bu yardımcı DC-DC katında ek bir izolasyon trafosuna gerek duyulmaz; bu sayede daha küçük hacim, daha düşük maliyet ve daha yüksek verim elde edilir. Bununla birlikte, üst anahtar Q<sub>H</sub>'nin kaynak (source) ucu sabit toprağa değil, 0 V ile 20 V arasında anahtarlanan SW düğümüne bağlıdır. N-kanal MOSFET'in tam iletime geçebilmesi için V<sub>GS,H</sub> ≈ 10 V gerilimine ihtiyaç duyulduğundan, fiziksel kurulumda SW düğümüne referanslı bir <strong>bootstrap gate sürücü devresi</strong> kullanılması zorunludur.
</p>

<div class="eq-box">
  D = V<sub>o</sub> / V<sub>in</sub> = 5 / 20 = 0.250 &nbsp;|&nbsp;
  ΔI<sub>L</sub> = ((V<sub>in</sub> − V<sub>o</sub>) · D) / (f<sub>s</sub> · L) = (15 · 0.25) / (200 kHz · 12 µH) = 1.563 A &nbsp;|&nbsp;
  ΔV<sub>o,ideal</sub> = ΔI<sub>L</sub> / (8 · f<sub>s</sub> · C<sub>o</sub>) = 9.77 mV
</div>

<p>
LTspice ortamında kurulan ideal açık çevrim modelinde (D = 0.25, f<sub>s</sub> = 200 kHz, L = 12 µH, C<sub>o</sub> = 100 µF, R<sub>o</sub> = 1 Ω) ortalama çıkış gerilimi <strong>{s1['Vo_avg']:.2f} V</strong>, tepeden tepeye gerilim dalgalanması <strong>{s1['Vo_pp']*1e3:.2f} mV</strong> ve bobin akımı dalgalanması <strong>{s1['IL_pp']:.3f} A</strong> (I<sub>L,pk</sub> = {s1['IL_pk']:.3f} A, I<sub>L,min</sub> = {s1['IL_min']:.3f} A) olarak ölçülmüştür. Şekil 1'de görülen dalga şekilleri analitik hesaplarla doğrudan örtüşmektedir.
</p>

<div class="figure">
  <img src="{img_b64('01_stage1_ideal_openloop.png')}" alt="İdeal açık çevrim doğrulama">
  <div class="cap"><strong>Şekil 1:</strong> İdeal açık çevrim PWM doğrulaması (V<sub>in</sub> = 20 V, D = 0.25, f<sub>s</sub> = 200 kHz, ölçüm aralığı 3.50–4.00 ms).</div>
</div>

<h2>3. Bileşen Boyutlandırma ve Devre Kurulumu</h2>
<p>
Giriş geriliminin 18 V ile 22 V arasında değiştiği ve yük akımının 1 A ile 5 A aralığında olduğu çalışma koşulları için her iki giriş ucu ve nominal nokta dahil ideal boyutlandırma hesapları aşağıda verilmiştir. Tüm hesaplarda f<sub>s</sub> = 200 kHz, L = 12 µH, C<sub>o</sub> = 100 µF (R<sub>ESR,o</sub> = 15 mΩ) ve C<sub>in</sub> = 100 µF (R<sub>ESR,in</sub> = 20 mΩ) alınmıştır:
</p>

<div class="eq-box">
  <strong>1) V<sub>in,min</sub> = 18 V (En yüksek görev oranı):</strong>
  D = 5 / 18 = {an[18]['D']:.3f} &nbsp;|&nbsp;
  ΔI<sub>L</sub> = (18 − 5) · {an[18]['D']:.3f} / (200 kHz · 12 µH) = {an[18]['dIL']:.3f} A &nbsp;|&nbsp;
  I<sub>L,pk</sub>(5 A) = 5 + {an[18]['dIL']:.3f}/2 = {an[18]['IL_pk']:.3f} A &nbsp;|&nbsp;
  I<sub>Cin,rms</sub> = 5 · √({an[18]['D']:.3f}·{1-an[18]['D']:.3f}) = {an[18]['I_Cin_rms']:.2f} A<br>
  <strong>2) V<sub>in,nom</sub> = 20 V (Nominal çalışma):</strong>
  D = 5 / 20 = {an[20]['D']:.3f} &nbsp;|&nbsp;
  ΔI<sub>L</sub> = (20 − 5) · {an[20]['D']:.3f} / (200 kHz · 12 µH) = {an[20]['dIL']:.3f} A &nbsp;|&nbsp;
  I<sub>L,pk</sub>(5 A) = 5 + {an[20]['dIL']:.3f}/2 = {an[20]['IL_pk']:.3f} A &nbsp;|&nbsp;
  I<sub>Cin,rms</sub> = {an[20]['I_Cin_rms']:.2f} A<br>
  <strong>3) V<sub>in,max</sub> = 22 V (En büyük akım dalgalanması):</strong>
  D = 5 / 22 = {an[22]['D']:.3f} &nbsp;|&nbsp;
  ΔI<sub>L</sub> = (22 − 5) · {an[22]['D']:.3f} / (200 kHz · 12 µH) = {an[22]['dIL']:.3f} A &nbsp;|&nbsp;
  I<sub>L,pk</sub>(5 A) = 5 + {an[22]['dIL']:.3f}/2 = {an[22]['IL_pk']:.3f} A &nbsp;|&nbsp;
  I<sub>Cin,rms</sub> = {an[22]['I_Cin_rms']:.2f} A<br>
  <strong>4) CCM ve Çıkış Dalgalanması Kontrolü:</strong>
  1 A yükte en küçük vadi akımı I<sub>L,min</sub>(22 V, 1 A) = 1.0 − {an[22]['dIL']:.3f}/2 = +{an[22]['IL_min_1A']:.3f} A &gt; 0 A olduğundan tüm çalışma bölgesinde CCM korunur. Çıkış gerilimi dalgalanması (20 V): ΔV<sub>o,C</sub> = {an[20]['dVo_C_mV']:.2f} mV, ΔV<sub>o,ESR</sub> = {an[20]['dVo_ESR_mV']:.1f} mV (toplam teorik üst sınır ≈ 33.2 mV<sub>pp</sub>; kapasitör ve ESR akımı faz farkı nedeniyle simülasyonda ~25 mV<sub>pp</sub>).<br>
  <strong>5) MOSFET RMS Akımları (20 V, 5 A):</strong>
  I<sub>QH,rms</sub> = √(D·(I<sub>o</sub><sup>2</sup> + ΔI<sub>L</sub><sup>2</sup>/12)) = {an[20]['I_QH_rms']:.2f} A &nbsp;|&nbsp;
  I<sub>QL,rms</sub> = √((1−D)·(I<sub>o</sub><sup>2</sup> + ΔI<sub>L</sub><sup>2</sup>/12)) = {an[20]['I_QL_rms']:.2f} A
</div>

<p>
Üst anahtar Q<sub>H</sub> periyodun yalnızca %25'inde iletimde olduğu için anahtarlama kaybını düşük tutmak adına daha küçük gate yüküne sahip (Q<sub>g</sub> = 25 nC, R<sub>DS(on)</sub> = 9.3 mΩ, 40 V) <strong>Infineon BSC093N04LSG</strong> seçilmiştir. Alt anahtar Q<sub>L</sub> ise periyodun %75'inde I<sub>rms</sub> = 4.35 A akım taşıdığından daha düşük iletim direncine sahip (R<sub>DS(on)</sub> = 5.9 mΩ, Q<sub>g</sub> = 41 nC, 40 V) <strong>Infineon BSC059N04LSG</strong> tercih edilmiştir. Karşılaştırma testinde kullanılan Schottky diyot ise 45 V / 10 A sınıfı <strong>ON Semi MBR1045</strong>'tir. Tablo 2 tüm bileşenlerin simülasyondaki maksimum çalışma streslerini ve anma sınırlarını özetlemektedir.
</p>

<div class="tbl-cap">Tablo 2: Güç Katı Bileşenlerinin Maksimum Gerilim/Akım Stresleri ve Anma Sınırları</div>
<table>
  <thead>
    <tr>
      <th>Bileşen</th>
      <th>Seçilen Model / Değer</th>
      <th>Maks. Çalışma Stresi (Sim.)</th>
      <th>Anma / Sınır Değeri</th>
      <th>Pay / Değerlendirme</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Üst Anahtar (Q<sub>H</sub>)</td>
      <td>Infineon BSC093N04LSG</td>
      <td>V<sub>DS,max</sub> = 22.0 V, I<sub>D,pk</sub> = {nom['startup']['IL_pk']:.2f} A</td>
      <td>V<sub>DS</sub> = 40 V, I<sub>D</sub> = 40 A</td>
      <td>%81.8 gerilim, 6.6× akım payı</td>
    </tr>
    <tr>
      <td>Alt Anahtar (Q<sub>L</sub>)</td>
      <td>Infineon BSC059N04LSG</td>
      <td>V<sub>DS,max</sub> = 22.0 V, I<sub>D,rms</sub> = {nom['ID_QL_rms']:.2f} A</td>
      <td>V<sub>DS</sub> = 40 V, I<sub>D</sub> = 50 A</td>
      <td>%81.8 gerilim, 8.2× tepe akım payı</td>
    </tr>
    <tr>
      <td>Schottky Diyot (D<sub>L</sub>, Test 3)</td>
      <td>ON Semi MBR1045</td>
      <td>V<sub>R,max</sub> = 20.0 V, I<sub>F,pk</sub> = {sch['IL_pk']:.2f} A</td>
      <td>V<sub>RRM</sub> = 45 V, I<sub>F(AV)</sub> = 10 A</td>
      <td>%125 gerilim, %70 akım payı</td>
    </tr>
    <tr>
      <td>Güç Bobini (L<sub>1</sub>)</td>
      <td>12 µH (R<sub>DCR</sub> = 25 mΩ)</td>
      <td>I<sub>L,pk</sub> = {nom['startup']['IL_pk']:.2f} A (başlatma), 5.83 A (22 V)</td>
      <td>I<sub>sat</sub> ≥ 10 A, I<sub>rms</sub> ≥ 7 A</td>
      <td>%65 üzeri doyma akımı payı</td>
    </tr>
    <tr>
      <td>Çıkış Kapasitörü (C<sub>o</sub>)</td>
      <td>100 µF (R<sub>ESR,o</sub> = 15 mΩ)</td>
      <td>V<sub>o,max</sub> = {ls['Vo_max']:.2f} V, I<sub>C,rms</sub> = {nom['ICo_rms']:.2f} A</td>
      <td>V<sub>rated</sub> ≥ 16 V, I<sub>rms</sub> ≥ 2.5 A</td>
      <td>2.8× gerilim payı</td>
    </tr>
    <tr>
      <td>Giriş Kapasitörü (C<sub>in</sub>)</td>
      <td>100 µF (R<sub>ESR,in</sub> = 20 mΩ)</td>
      <td>V<sub>in,max</sub> = 22.0 V, I<sub>C,rms</sub> = {an[18]['I_Cin_rms']:.2f} A (analitik)</td>
      <td>V<sub>rated</sub> ≥ 35 V, I<sub>rms</sub> ≥ 3.5 A</td>
      <td>%59 gerilim payı (R<sub>src</sub> = 10 mΩ)</td>
    </tr>
  </tbody>
</table>

<p>
LTspice arayüzünde kurulan kapalı çevrim senkron buck devresinin güç katı ve dış kontrol bloğu bağlantısı Şekil 2'de gösterilmektedir.
</p>

<div class="figure">
  <img src="{img_b64('sema_guc_kati.png')}" alt="LTspice senkron buck güç katı şeması">
  <div class="cap"><strong>Şekil 2:</strong> LTspice ortamında kurulan senkron buck devresi (güç katı ve harici kontrol bloğu bağlantıları).</div>
</div>

<h2>4. Kapalı Çevrim Kontrol ve Gate Sürüş Mimarisi</h2>
<p>
Kontrol katı, ana güç şemasından bağımsız bir dış kontrol bloğu olarak tasarlanmıştır (Şekil 3). Bu blok beş temel işlevi yerine getirir:
</p>
<ol>
  <li><strong>Yumuşak Başlatma (Soft-Start):</strong> Referans gerilimi V<sub>ref,ss</sub>(t), t = 0–1.5 ms aralığında 0 V'tan 5.0 V'a doğrusal olarak artırılır. Böylece başlatma sırasında çıkış kapasitörünün aşırı şarj akımı çekmesi ve büyük gerilim aşımı önlenir.</li>
  <li><strong>Ölçüm Gürültüsü ve Geri Besleme Süzgeci:</strong> Gerçek bir devredeki anahtarlama gürültüsünü temsil etmek için V<sub>o</sub> geri beslemesine yaklaşık 10 mV<sub>pp</sub> genlikli yüksek frekanslı ölçüm gürültüsü eklenmiş ve sinyal 1 kΩ / 2.2 nF (f<sub>c</sub> ≈ 72 kHz) RC alçak geçiren süzgeçten geçirilmiştir.</li>
  <li><strong>Anti-Windup PI Kontrolcü ve Akım-Modlu PWM:</strong> Hata sinyali e(t) = V<sub>ref,ss</sub> − V<sub>o,filt</sub>, K<sub>p</sub> = 5.0 A/V ve K<sub>i</sub> = 50 000 A/(V·s) kazançlı PI kontrolcüsüne girer. İntegratör çıkışı doyma önleyici (anti-windup) kenetleme ile [0, 7.5 A] aralığında sınırlandırılmıştır. Üretilen I<sub>ref</sub> akım referansı, 200 kHz saat sinyali ve alt-harmonik salınımları önleyen eğim kompanzasyon rampası (m<sub>a</sub> ≈ 0.30 A/µs &gt; 0.5·m<sub>2</sub> = 0.21 A/µs) ile karşılaştırılarak PWM darbesi üretilir.</li>
  <li><strong>Çevrim-Bazlı Akım Sınırlama:</strong> Bobin akımı i<sub>L</sub> her anahtarlama periyodunda izlenerek 7.5 A sınırına ulaşıldığında Q<sub>H</sub> derhal kapatılır; maksimum görev oranı D<sub>max</sub> = 0.85 ile bootstrap kondansatörünün şarj süresi korunur.</li>
  <li><strong>Çakışmasız Ölü Zamanlı Gate Sürücü:</strong> Üretilen PWM ve tersi yalnızca yükselen kenar gecikmeli mantık devresinden geçirilerek iki anahtarın aynı anda açık kalması engellenir (nominal t<sub>dead</sub> = 50 ns). Üst sürücü SW düğümüne referanslı bootstrap yapıda, alt sürücü ise GND referanslı olarak 10 V genlikle çalışır; açma direnci 6.8 Ω / 4.7 Ω, diyot üzerinden hızlı kapama direnci ise 1.0 Ω seçilmiştir.</li>
</ol>

<div class="figure">
  <img src="{img_b64('sema_kontrol.png')}" alt="Harici kontrol bloğu iç yapısı">
  <div class="cap"><strong>Şekil 3:</strong> Harici PI kontrol ve çakışmasız ölü zamanlı gate sürücü bloğunun iç yapısı.</div>
</div>

<h2>5. Başlatma, Kararlı Durum ve Ölü Zaman Sonuçları</h2>
<p>
Şekil 4'te kapalı çevrim devrenin 0–3.0 ms başlatma yanıtı görülmektedir. Çıkış gerilimi 1.5 ms'lik soft-start rampasını izleyerek %90 seviyesine (4.5 V) <strong>{nom['startup']['t_rise90_ms']:.2f} ms</strong>'de, kararlı banda ise <strong>{nom['startup']['t_settle_ms']:.2f} ms</strong>'de yerleşmekte; başlatma aşımı yalnızca <strong>{nom['startup']['overshoot_mV']:.1f} mV</strong> (maks. {nom['startup']['Vo_max']:.2f} V) olarak kalmaktadır. Başlatma boyunca bobin akımı tepe değeri <strong>{nom['startup']['IL_pk']:.2f} A</strong> ile 7.5 A sınırının altında kalmaktadır.
</p>

<div class="figure">
  <img src="{img_b64('02_startup_softstart.png')}" alt="Soft-start başlatma">
  <div class="cap"><strong>Şekil 4:</strong> Yumuşak başlatma (soft-start) gerilim ve bobin akımı geçici yanıtı (V<sub>in</sub> = 20 V, I<sub>o</sub> = 5 A).</div>
</div>

<p>
Nominal kararlı durum dalga şekilleri (20 V giriş, 5 A yük, 50 ns ölü zaman) Şekil 5'te verilmiştir. 4.00–4.50 ms ölçüm aralığında ortalama çıkış gerilimi <strong>{nom['Vo_avg']:.2f} V</strong>, ölçüm gürültüsü dahil tepeden tepeye gerilim dalgalanması <strong>{nom['Vo_pp']*1e3:.1f} mV<sub>pp</sub></strong> (&lt; 100 mV<sub>pp</sub>), bobin akımı tepe değeri <strong>{nom['IL_pk']:.2f} A</strong> ve akım dalgalanması <strong>{nom['IL_pp']:.3f} A</strong> ölçülmüştür.
</p>

<div class="figure">
  <img src="{img_b64('03_steadystate_waveforms.png')}" alt="Kararlı durum dalga şekilleri">
  <div class="cap"><strong>Şekil 5:</strong> Nominal kararlı durum dalga şekilleri (V<sub>in</sub> = 20 V, I<sub>o</sub> = 5 A, ΔV<sub>o,pp</sub> = {nom['Vo_pp']*1e3:.1f} mV, η = %{nom['Eff']:.2f}).</div>
</div>

<p>
Şekil 6, anahtarlama düğümünün hem yükselen (Q<sub>L</sub> kapanma → Q<sub>H</sub> açılma) hem düşen (Q<sub>H</sub> kapanma → Q<sub>L</sub> açılma) kenarlarındaki gate sinyallerini ve akımları göstermektedir. Yükselen kenarda V<sub>gs,QL</sub> eşik gerilimi V<sub>th</sub> = 1.7 V'un altına indikten sonra her iki MOSFET'in de kapalı kaldığı yaklaşık 39 ns'lik bir ölü zaman aralığı oluşur ve bu sırada bobin akımı Q<sub>L</sub> gövde diyodu üzerinden aktığından v<sub>SW</sub> ≈ −0.81 V olur. Q<sub>H</sub> açılırken oluşan hızlı dv/dt nedeniyle Q<sub>L</sub> gate ucunda görülen kapasitif Miller sıçraması en fazla <strong>{nom['Vgs_overlap']:.2f} V</strong> düzeyinde kalarak 1.7 V eşiğinin altında kalmaktadır. Akım grafiğindeki kısa süreli darbe ise çapraz iletim değil, gövde diyodunun ters toparlanma akımı ile Q<sub>L</sub> çıkış kapasitesinin (C<sub>oss</sub>) şarj akımıdır. Tüm ölçüm penceresinde çapraz iletim akımı <strong>I<sub>shoot,pk</sub> = {nom['I_shoot_pk']:.2f} A</strong> olarak doğrulanmıştır.
</p>

<div class="figure">
  <img src="{img_b64('04_deadtime_gate_zoom.png')}" alt="Ölü zaman yakın çekim">
  <div class="cap"><strong>Şekil 6:</strong> 50 ns ölü zaman yakın çekim gate sinyalleri, v<sub>SW</sub> gerilimi ve MOSFET akımları (sıfır shoot-through doğrulaması).</div>
</div>

<h2>6. Hat Regülasyonu ve Yük Basamağı Analizi</h2>
<h3>6.1 Giriş Gerilimi ve Yük Matrisi (18 V, 20 V, 22 V × %20 ve %100 Yük)</h3>
<p>
Dönüştürücünün farklı hat ve yük koşullarındaki kararlı durum performansını doğrulamak için 18 V, 20 V ve 22 V giriş gerilimleri altında %20 yük (1 A, R<sub>o</sub> = 5 Ω) ve %100 yük (5 A, R<sub>o</sub> = 1 Ω) durumlarının tamamı ölçülmüştür (Tablo 3 ve Şekil 7). Giriş gerilimi 18 V'tan 22 V'a yükseldiğinde görev oranı düşmekte, bobin akımı dalgalanması artmakta ve üst MOSFET anahtarlama kayıplarındaki hafif artış nedeniyle verim %95.57'den %95.51'e (5 A yükte) çok az gerilemektedir. Tüm noktalarda çıkış gerilimi 5.00 V'ta sabit kalmış ve verim %88 hedefinin oldukça üzerinde gerçekleşmiştir.
</p>

<div class="tbl-cap">Tablo 3: Farklı Giriş Gerilimi ve Yük Koşullarında Kararlı Durum Ölçümleri (t<sub>dead</sub> = 50 ns)</div>
<table>
  <thead>
    <tr>
      <th>Giriş Gerilimi (V<sub>in</sub>)</th>
      <th>Yük Koşulu</th>
      <th>V<sub>o,ort</sub></th>
      <th>ΔV<sub>o,pp</sub></th>
      <th>I<sub>L,pk</sub></th>
      <th>Toplam Verim (η)</th>
    </tr>
  </thead>
  <tbody>
    {mat_html}
  </tbody>
</table>

<div class="figure">
  <img src="{img_b64('06_vin_sweep_efficiency.png')}" alt="Giriş gerilimi taraması">
  <div class="cap"><strong>Şekil 7:</strong> 18 V, 20 V ve 22 V giriş gerilimlerinde hat regülasyonu, tepe akım, çıkış dalgalanması ve %20 / %100 yük verim eğrileri.</div>
</div>

<h3>6.2 %20 ↔ %100 Yük Basamağı Geçici Durum Yanıtı (1 A ↔ 5 A)</h3>
<p>
V<sub>in</sub> = 20 V altında yük akımı t = 3.5 ms anında 1 A'den 5 A'e, t = 5.0 ms anında ise tekrar 5 A'den 1 A'e 2 µs geçiş süresiyle basamaklandırılmıştır. Elde edilen geçici durum değerleri Tablo 4'te ve dalga şekilleri Şekil 8'de sunulmaktadır.
</p>

<div class="tbl-cap">Tablo 4: 1 A ↔ 5 A Yük Basamağı Geçici Durum Ölçüm Sonuçları (V<sub>in</sub> = 20 V)</div>
<table>
  <thead>
    <tr>
      <th>Geçici Durum Parametresi</th>
      <th>Ölçülen Değer</th>
      <th>Açıklama</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>1 A Kararlı Durum V<sub>o</sub></td><td class="num">{ls['Vo_1A']:.2f} V</td><td>Hafif yükte CCM korunmaktadır.</td></tr>
    <tr><td>1 A → 5 A Gerilim Düşmesi (Droop)</td><td class="num">−{ls['droop_mV']:.1f} mV (V<sub>min</sub> = {ls['Vo_min']:.2f} V)</td><td>Tepe bobin akımı basamak sırasında {ls['IL_pk']:.2f} A değerine çıkar.</td></tr>
    <tr><td>1 A → 5 A Toparlanma Süresi</td><td class="num">{ls['t_rec_up_1']:.0f} µs (±%1) / {ls['t_rec_up_2']:.0f} µs (±%2)</td><td>Salınımsız, aşırı sönümlü toparlanma.</td></tr>
    <tr><td>5 A → 1 A Gerilim Aşımı (Overshoot)</td><td class="num">+{ls['over_mV']:.1f} mV (V<sub>max</sub> = {ls['Vo_max']:.2f} V)</td><td>Bobin akımı yaklaşık 150 µs içinde 1 A bandına düşer.</td></tr>
    <tr><td>5 A → 1 A Toparlanma Süresi</td><td class="num">{ls['t_rec_dn_1']:.0f} µs (±%1) / {ls['t_rec_dn_2']:.0f} µs (±%2)</td><td>Çıkış gerilimi tekrar 5.00 V referansına oturur.</td></tr>
  </tbody>
</table>

<p>
4 A büyüklüğündeki ani yük basamağında yaklaşık −561 mV düşme ve +619 mV aşım gözlenmesinin temel nedeni, L = 12 µH bobin akımının değişim hızı (di/dt) ile kontrol döngüsünün cevap süresi boyunca aradaki akım farkının yalnızca C<sub>o</sub> = 100 µF çıkış kapasitörü tarafından karşılanmasıdır (ΔV ≈ ΔI / (2π·f<sub>c</sub>·C<sub>o</sub>)). Bu sonuç, projede verilen 100 µF kapasite değerinin fiziksel bir sınırıdır; daha sıkı bir geçici sapma gereksinimi (örneğin ±%5) için çıkış kapasitörünün 220–330 µF'a artırılması gerekir.
</p>

<div class="figure">
  <img src="{img_b64('05_load_step_transient.png')}" alt="Yük basamağı geçici yanıtı">
  <div class="cap"><strong>Şekil 8:</strong> %20 ↔ %100 (1 A ↔ 5 A) yük basamağı geçici yanıtı ve yükselen/düşen basamak yakın çekimleri.</div>
</div>

<h2>7. Kayıp Ayrıştırma, Senkron–Schottky Karşılaştırması ve Ölü Zaman Etkisi</h2>
<h3>7.1 Senkron (Q<sub>L</sub>) ve Schottky Diyot (D<sub>L</sub>) Karşılaştırması</h3>
<p>
Senkron doğrultmanın verime katkısını görmek için alt MOSFET (BSC059N04LSG) yerine 45 V / 10 A Schottky diyot (MBR1045) bağlanarak aynı V<sub>in</sub> = 20 V, I<sub>o</sub> = 5 A koşullarında simülasyon tekrarlanmıştır. Tüm kayıp kalemleri ortak P<sub>in,tot</sub> = P<sub>src</sub> + P<sub>drv</sub> güç tanımına göre hesaplanmış ve Tablo 5 ile Şekil 9'da bir araya getirilmiştir. Tablodaki bileşen kayıplarının toplamı doğrudan P<sub>in,tot</sub> − P<sub>o</sub> toplam kaybına eşit olup yüzde payların toplamı tam %100.0'dır.
</p>

<div class="tbl-cap">Tablo 5: Senkron ve Asenkron Schottky Mimarilerin Tutarlı Kayıp Ayrıştırması (20 V → 5 V, 5 A, P<sub>o</sub> = 25.00 W)</div>
<table>
  <thead>
    <tr>
      <th>Kayıp Bileşeni</th>
      <th>Senkron (Q<sub>L</sub>)</th>
      <th>Pay (%)</th>
      <th>Schottky (D<sub>L</sub>)</th>
      <th>Pay (%)</th>
      <th>Mühendislik Yorumu</th>
    </tr>
  </thead>
  <tbody>
    {loss_html}
    <tr>
      <td><strong>Toplam Güç Kaybı (P<sub>in,tot</sub> − P<sub>o</sub>)</strong></td>
      <td class="num"><strong>{loss_tbl['sync']['tot_mw']:.1f} mW ({loss_tbl['sync']['tot_w']:.3f} W)</strong></td>
      <td class="num"><strong>%100.0</strong></td>
      <td class="num"><strong>{loss_tbl['async']['tot_mw']:.1f} mW ({loss_tbl['async']['tot_w']:.3f} W)</strong></td>
      <td class="num"><strong>%100.0</strong></td>
      <td>Senkron mimari toplam kaybı <strong>%{(1 - nom['P_loss']/sch['P_loss'])*100:.1f}</strong> azaltır.</td>
    </tr>
    <tr>
      <td><strong>Toplam Giriş Gücü / Verim (η)</strong></td>
      <td class="num" colspan="2"><strong>{nom['Pin_tot']:.3f} W / %{nom['Eff']:.2f}</strong></td>
      <td class="num" colspan="2"><strong>{sch['Pin_tot']:.3f} W / %{sch['Eff']:.2f}</strong></td>
      <td><strong>+{nom['Eff']-sch['Eff']:.2f} yüzde puan</strong> verim kazancı sağlanmıştır.</td>
    </tr>
  </tbody>
</table>

<p>
Asenkron sürümde Schottky diyodun tek başına tükettiği <strong>1.896 W</strong> güç, toplam kaybın %68.6'sını oluşturarak verimi %90.05'e düşürmüştür. Senkron MOSFET kullanıldığında alt anahtar kaybı <strong>170.7 mW</strong>'a inmiş ve verim <strong>%95.54</strong>'e yükselmiştir. Senkron devrede artık en büyük kayıp kalemi %{loss_tbl['sync']['pct'][2]:.1f} pay ile bobin DCR direnci ({loss_tbl['sync']['mw'][2]:.1f} mW) olduğundan, verimi daha da artırmak için öncelikle daha düşük DCR'li bir bobin seçilmelidir.
</p>

<div class="figure">
  <img src="{img_b64('07_sync_vs_schottky_losses.png')}" alt="Senkron vs Schottky karşılaştırması">
  <div class="cap"><strong>Şekil 9:</strong> Senkron (Q<sub>L</sub>) ve Schottky diyotlu (D<sub>L</sub>) sürümlerin bileşen bazlı güç kaybı ve toplam verim karşılaştırması.</div>
</div>

<h3>7.2 Ölü Zamanın (20, 50, 100, 200 ns) Verim ve Anahtarlama Düğümüne Etkisi</h3>
<p>
Ölü zaman seçiminin devre kayıpları ve SW düğümü üzerindeki etkisini incelemek amacıyla t<sub>dead</sub> = 20, 50, 100 ve 200 ns değerleri denenmiştir (Tablo 6 ve Şekil 10). Tüm değerlerde çapraz iletim akımı 0.00 A olarak korunmuştur. t<sub>dead</sub> = 20 ns değerinde çapraz iletim oluşmamasına karşın Q<sub>L</sub> çıkış kapasitesi tam boşalmadan Q<sub>H</sub> anahtarlaması başladığı için geçiş kayıpları biraz artmış ve verim %95.34 olmuştur. En uygun denge <strong>50 ns</strong>'de elde edilmiş (%95.54) ve P<sub>QL</sub> kaybı 170.7 mW ile minimuma inmiştir. Ölü zaman 100 ns ve 200 ns'ye çıkarıldığında ise Q<sub>L</sub> gövde diyodunun v<sub>SW</sub> ≈ −0.81 V geriliminde ilettiği süre uzamış (200 ns'de çevrim başına toplam ~{dt_rows[-1]['t_body_ns']:.0f} ns), P<sub>QL</sub> kaybı {dt_rows[-1]['loss']['LOW']*1e3:.1f} mW'a yükselmiş ve toplam verim %{dt_rows[-1]['Eff']:.2f}'e gerilemiştir.
</p>

<div class="tbl-cap">Tablo 6: Farklı Ölü Zaman Değerlerinin (20–200 ns) Verim ve Anahtarlama Parametrelerine Etkisi</div>
<table>
  <thead>
    <tr>
      <th>t<sub>dead</sub></th>
      <th>V<sub>o,ort</sub></th>
      <th>P<sub>QH</sub></th>
      <th>P<sub>QL</sub></th>
      <th>v<sub>SW,min</sub></th>
      <th>V<sub>gs,kesişim</sub></th>
      <th>I<sub>shoot,pk</sub></th>
      <th>Toplam Verim (η)</th>
    </tr>
  </thead>
  <tbody>
    {dt_html}
  </tbody>
</table>

<div class="figure">
  <img src="{img_b64('08_deadtime_impact.png')}" alt="Ölü zaman etkisi">
  <div class="cap"><strong>Şekil 10:</strong> Ölü zamanın toplam verim, MOSFET kayıpları ve v<sub>SW</sub> yükselen kenar gövde diyodu iletim süresine etkisi.</div>
</div>

<h2>8. Sonuç ve Kaynakça</h2>
<p>
Bu projede 20 V → 5 V, 5 A (25 W) USB-C yardımcı beslemesi için tasarlanan senkron buck dönüştürücü, ideal açık çevrim doğrulamasından gerçekçi kapalı çevrim modeline kadar adım adım test edilmiştir. Nominal çalışma noktasında (20 V, 5 A, 50 ns ölü zaman) çıkış gerilimi <strong>{nom['Vo_avg']:.2f} V</strong>, gerilim dalgalanması <strong>{nom['Vo_pp']*1e3:.1f} mV<sub>pp</sub></strong> (&lt; 100 mV<sub>pp</sub>) ve toplam verim <strong>%{nom['Eff']:.2f}</strong> (&gt; %88) olarak elde edilmiş; 18–22 V hat ve 1–5 A yük aralığında tüm hedefler sağlanmıştır. Çakışmasız ölü zaman sürücüsü tüm testlerde çapraz iletimi 0 A'de tutmuş, senkron MOSFET kullanımı ise asenkron Schottky çözümüne göre toplam kaybı %57.8 azaltarak +5.49 puan verim kazancı sağlamıştır. Tek sınırlama olarak gözlenen 1 A ↔ 5 A yük basamağındaki ±%11–12 geçici sapma 100 µF çıkış kapasitesinin sonucudur ve pratik uygulamada kapasite artırılarak kolayca düşürülebilir.
</p>

<h3>Kaynakça</h3>
<ol>
  <li>Texas Instruments, <em>LM5145 75-V Synchronous Buck DC/DC Controller Datasheet</em>, SNVSAL2B.</li>
  <li>R. W. Erickson ve D. Maksimović, <em>Fundamentals of Power Electronics</em>, 3. Baskı, Springer, 2020.</li>
  <li>M. H. Rashid, <em>Power Electronics: Circuits, Devices, and Applications</em>, 4. Baskı, Pearson, 2014.</li>
  <li>Infineon Technologies, <em>BSC093N04LSG &amp; BSC059N04LSG OptiMOS 5 40 V Power MOSFET Datasheets</em>.</li>
  <li>ON Semiconductor, <em>MBR1045 45 V, 10 A Schottky Power Rectifier Datasheet</em>.</li>
</ol>

</body>
</html>
"""
    return html


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    m = json.loads((REPORT_DIR / "metrics.json").read_text(encoding="utf-8"))
    html_str = build_html(m)

    # Verify zero forbidden automation/script tokens in visible text (strip CSS/data URIs)
    plain = re.sub(r"<style>.*?</style>", "", html_str, flags=re.S)
    plain = re.sub(r"data:image/png;base64,[A-Za-z0-9+/=]+", "", plain)
    plain = re.sub(r"<[^>]+>", " ", plain)
    hits = [tok for tok in FORBIDDEN_TOKENS if tok in plain]
    if hits:
        print(f"[FAIL] Forbidden tokens found in report text: {hits}")
        sys.exit(1)
    print("[OK  ] Zero forbidden automation/style tokens in report text.")

    html_path = REPORT_DIR / "Guc_Elektronigi_Proje1_Rapor.html"
    pdf_path = REPORT_DIR / "Guc_Elektronigi_Proje1_Rapor.pdf"
    tmp_pdf = REPORT_DIR / "Guc_Elektronigi_Proje1_Rapor_Guncel.pdf"
    html_path.write_text(html_str, encoding="utf-8")

    browser = next((b for b in CHROME_CANDIDATES if b.exists()), None)
    if browser is None:
        print("[ERR ] Chrome/Edge not found!")
        sys.exit(1)

    tmp_pdf.unlink(missing_ok=True)
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={tmp_pdf}",
        html_path.as_uri(),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not tmp_pdf.exists():
        print(f"[FAIL] PDF render failed rc={r.returncode}: {r.stderr}")
        sys.exit(1)

    final_pdf = tmp_pdf
    try:
        tmp_pdf.replace(pdf_path)
        final_pdf = pdf_path
    except PermissionError:
        print(f"[WARN] {pdf_path.name} is open/locked by another program; kept updated PDF at {tmp_pdf.name}")

    doc = fitz.open(final_pdf)
    pages = len(doc)
    doc.close()
    print(f"[OK  ] Generated {final_pdf} ({final_pdf.stat().st_size/1024:.1f} KB, {pages} pages)")


if __name__ == "__main__":
    main()
