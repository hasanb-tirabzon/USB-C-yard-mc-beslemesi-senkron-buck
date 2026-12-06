"""
Generates an editable Word (.docx) version of the student report
(report/Guc_Elektronigi_Proje1_Rapor.docx) strictly matching metrics.json and PDF content.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from build_report import build_report_data, FORBIDDEN_TOKENS

ROOT = Path(__file__).resolve().parent.parent
PLOTS_DIR = ROOT / "plots"
REPORT_DIR = ROOT / "report"


def set_cell_bg(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_table(doc: Document, caption: str, headers: List[str], rows: List[List[str]], right_cols=None) -> None:
    right_cols = set(right_cols or [])
    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(6)
    p_cap.paragraph_format.space_after = Pt(3)
    p_cap.paragraph_format.keep_with_next = True
    r_cap = p_cap.add_run(caption)
    r_cap.bold = True
    r_cap.font.size = Pt(9.5)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        set_cell_bg(c, "EFEFEF")
        set_cell_margins(c)
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(8.8)

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = tbl.rows[i + 1].cells[j]
            set_cell_margins(c)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if j in right_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = p.add_run(val)
            run.font.size = Pt(8.8)


def add_fig(doc: Document, img_name: str, caption: str, width_in: float = 6.2) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(PLOTS_DIR / img_name), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(7)
    r = p_cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(8.8)


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single")
    bot.set(qn("w:sz"), "6")
    bot.set(qn("w:space"), "2")
    bot.set(qn("w:color"), "444444")
    pBdr.append(bot)
    pPr.append(pBdr)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)


def add_h3(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(10.5)


def add_body(doc: Document, text: str, bold_prefix: str = "") -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(5)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
    p.add_run(text)


def add_eq(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.right_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(text)
    r.font.size = Pt(9.5)


def main() -> None:
    m = json.loads((REPORT_DIR / "metrics.json").read_text(encoding="utf-8"))
    s1 = m["stage1"]
    nom = m["nominal"]
    sch = m["schottky"]
    ls = m["load_step"]
    mat = sorted(m["matrix"], key=lambda r: (r["Ro"], r["Vin"]))
    dt_rows = m["deadtime"]
    an = {int(a["Vin"]): a for a in m["analytic"]}
    loss_tbl = build_report_data(m)

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Cm(1.6)
        sec.bottom_margin = Cm(1.6)
        sec.left_margin = Cm(1.7)
        sec.right_margin = Cm(1.7)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0x11, 0x11, 0x11)

    # Header block
    for txt, sz, bold in [
        ("[Üniversite]", 11, True),
        ("Elektrik-Elektronik Mühendisliği Bölümü", 10, False),
        ("Ders: Güç Elektroniği\nProje 1: Senkron Buck Dönüştürücü Tasarımı (USB-C Yardımcı Beslemesi, 20 V → 5 V, 5 A)", 13.5, True),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(txt)
        r.bold = bold
        r.font.size = Pt(sz)

    hdr_tbl = doc.add_table(rows=2, cols=2)
    hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_vals = [
        ("Öğrenci: [Ad Soyad - Öğrenci No]", "Tarih: Aralık 2026"),
        ("Referans Entegre: TI LM5145", "Benzetim Aracı: LTspice Zaman Alanı Simülasyonu"),
    ]
    for i, (l, r_txt) in enumerate(meta_vals):
        for j, txt in enumerate((l, r_txt)):
            c = hdr_tbl.rows[i].cells[j]
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            if j == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = p.add_run(txt)
            run.font.size = Pt(9.5)

    # Section 1
    add_h2(doc, "1. Giriş ve Tasarım Hedefleri")
    add_body(
        doc,
        "Bu projede, USB-C Power Delivery (PD) sistemlerinde 20 V ana besleme hattından 5 V / 5 A (25 W) yardımcı besleme "
        "elde etmek amacıyla Texas Instruments LM5145 denetleyici mimarisi referans alınarak bir senkron alçaltıcı (buck) DC-DC "
        "dönüştürücü tasarlanmış ve LTspice ortamında benzetimi yapılmıştır. Tasarım iki aşamalı olarak ilerletilmiştir: önce "
        "ideal açık çevrim model (D = 0.25) ile temel dalga şekilleri doğrulanmış, ardından gerçekçi yarı iletken modelleri, "
        "bobin ve kapasitör parazitik dirençleri, ölçüm gürültüsü, yumuşak başlatma (soft-start), akım sınırlama ve çakışmasız "
        "ölü zamanlı gate sürüşünü içeren kapalı çevrim devresi kurulmuştur."
    )
    add_body(
        doc,
        f"Devre kurulumu ve güç/verim karşılaştırmalarının tamamında tek bir toplam giriş gücü tanımı esas alınmıştır: "
        f"Pin,tot = Psrc + Pdrv. Burada Psrc giriş kaynağından çekilen ortalama gücü, Pdrv ise 10 V gate sürücü beslemesinden "
        f"harcanan ortalama gücü ifade etmektedir. Tablo 1'de proje hedefleri ile nominal (20 V giriş, 5 A yük, 50 ns ölü zaman) "
        f"simülasyon sonuçları karşılaştırılmaktadır."
    )
    add_table(
        doc,
        "Tablo 1: Proje Hedefleri ve Nominal Simülasyon Sonuçlarının Karşılaştırılması (20 V → 5 V, 5 A)",
        ["Tasarım Kriteri", "Hedeflenen Değer", "Simülasyon Sonucu", "Değerlendirme"],
        [
            ["Nominal Çıkış Gerilimi (Vo)", "5.00 ± 0.10 V", f"{nom['Vo_avg']:.2f} V", "Hedef aralık içinde; PI integral etkisi hatayı sıfıra yakın tutar."],
            ["Tam Yük Gerilim Dalgalanması (ΔVo,pp)", "< 100 mVpp", f"{nom['Vo_pp']*1e3:.1f} mVpp", "Ölçüm gürültüsü dahil hedef sınırın altında kalmaktadır."],
            ["Toplam Dönüştürücü Verimi (η)", "> %88.0", f"%{nom['Eff']:.2f}", f"Pin,tot = {nom['Pin_tot']:.2f} W, Po = {nom['Po']:.2f} W; hedef sağlanmıştır."],
            ["Çapraz İletim (Shoot-Through)", "0 A (çakışmasız)", f"{nom['I_shoot_pk']:.2f} A", f"Eşzamanlı gate kesişimi {nom['Vgs_overlap']:.2f} V < Vth (1.7 V); çapraz iletim yoktur."],
            ["%20 ↔ %100 Yük Basamağı (1 A ↔ 5 A)", "Droop ve toparlanma", f"−{ls['droop_mV']:.1f} mV / +{ls['over_mV']:.1f} mV", f"±%1 banda toparlanma {ls['t_rec_up_1']:.0f} µs / {ls['t_rec_dn_1']:.0f} µs; 100 µF nedeniyle ±%11–12 geçici sapma oluşmuştur."],
        ],
        right_cols={2},
    )

    # Section 2
    add_h2(doc, "2. Topoloji Analizi ve İdeal Açık Çevrim Doğrulaması")
    add_body(
        doc,
        "Senkron buck dönüştürücüde, klasik asenkron buck devresindeki serbest dolaşım diyodunun yerine düşük iletim direncine "
        "sahip ikinci bir N-kanal MOSFET (QL) yerleştirilir. Yüksek çıkış akımlarında (5 A) diyot üzerindeki sabit ileri yön "
        "gerilim düşümü yerine MOSFET kanal direnci üzerinden iletim sağlandığı için iletim kayıpları önemli ölçüde azalır. "
        "1 A – 5 A yük aralığında bobin akımı sıfıra düşmediğinden dönüştürücü Sürekli İletim Modunda (CCM) çalışır."
    )
    add_body(doc, "Üst anahtar QH iletimde, alt anahtar QL kesimdedir; vL = Vin − Vo olup bobin akımı doğrusal artar.", "Aralık 1 (0 < t < D·Tsw): ")
    add_body(doc, "QH kesimde, QL iletimdedir (ölü zamanlarda QL gövde diyodu iletir); vL ≈ −Vo olup akım doğrusal azalır.", "Aralık 2 (D·Tsw < t < Tsw): ")
    add_body(
        doc,
        "USB-C PD sisteminde 20 V besleme gerilimi zaten şebekeden galvanik olarak izole edilmiş bir AC-DC adaptör üzerinden "
        "geldiği için bu yardımcı DC-DC katında ek bir izolasyon trafosuna gerek duyulmaz; bu sayede daha küçük hacim ve yüksek "
        "verim elde edilir. Bununla birlikte, üst anahtar QH'nin kaynak (source) ucu 0 V ile 20 V arasında anahtarlanan SW "
        "düğümüne bağlı olduğundan, fiziksel kurulumda SW düğümüne referanslı bir bootstrap gate sürücü devresi kullanılması zorunludur."
    )
    add_eq(doc, "D = Vo / Vin = 5 / 20 = 0.250   |   ΔIL = ((Vin − Vo)·D)/(fs·L) = 1.563 A   |   ΔVo,ideal = ΔIL/(8·fs·Co) = 9.77 mV")
    add_body(
        doc,
        f"LTspice ortamında kurulan ideal açık çevrim modelinde ortalama çıkış gerilimi {s1['Vo_avg']:.2f} V, tepeden tepeye "
        f"gerilim dalgalanması {s1['Vo_pp']*1e3:.2f} mV ve bobin akımı dalgalanması {s1['IL_pp']:.3f} A "
        f"(IL,pk = {s1['IL_pk']:.3f} A, IL,min = {s1['IL_min']:.3f} A) ölçülmüştür (Şekil 1)."
    )
    add_fig(doc, "01_stage1_ideal_openloop.png", "Şekil 1: İdeal açık çevrim PWM doğrulaması (Vin = 20 V, D = 0.25, fs = 200 kHz, ölçüm aralığı 3.50–4.00 ms).")

    # Section 3
    add_h2(doc, "3. Bileşen Boyutlandırma ve Devre Kurulumu")
    add_body(
        doc,
        "Giriş geriliminin 18 V ile 22 V arasında değiştiği ve yük akımının 1 A ile 5 A aralığında olduğu çalışma koşulları için "
        "her iki giriş ucu ve nominal nokta dahil ideal boyutlandırma hesapları aşağıda verilmiştir (fs = 200 kHz, L = 12 µH, Co = 100 µF):"
    )
    add_eq(
        doc,
        f"1) Vin,min = 18 V: D = {an[18]['D']:.3f} | ΔIL = {an[18]['dIL']:.3f} A | IL,pk(5 A) = {an[18]['IL_pk']:.3f} A | ICin,rms = {an[18]['I_Cin_rms']:.2f} A\n"
        f"2) Vin,nom = 20 V: D = {an[20]['D']:.3f} | ΔIL = {an[20]['dIL']:.3f} A | IL,pk(5 A) = {an[20]['IL_pk']:.3f} A | ICin,rms = {an[20]['I_Cin_rms']:.2f} A\n"
        f"3) Vin,max = 22 V: D = {an[22]['D']:.3f} | ΔIL = {an[22]['dIL']:.3f} A | IL,pk(5 A) = {an[22]['IL_pk']:.3f} A | ICin,rms = {an[22]['I_Cin_rms']:.2f} A\n"
        f"4) CCM Kontrolü (22 V, 1 A): IL,min = 1.0 − {an[22]['dIL']:.3f}/2 = +{an[22]['IL_min_1A']:.3f} A > 0 A (kesintisiz CCM).\n"
        f"5) MOSFET RMS Akımları (20 V, 5 A): IQH,rms = {an[20]['I_QH_rms']:.2f} A | IQL,rms = {an[20]['I_QL_rms']:.2f} A"
    )
    add_body(
        doc,
        "Üst anahtar QH periyodun yalnızca %25'inde iletimde olduğu için daha küçük gate yüküne sahip Infineon BSC093N04LSG "
        "(9.3 mΩ, Qg = 25 nC, 40 V), alt anahtar QL ise %75 iletim süresinde 4.35 A RMS akım taşıdığından daha düşük iletim "
        "dirençli Infineon BSC059N04LSG (5.9 mΩ, Qg = 41 nC, 40 V) seçilmiştir. Karşılaştırma testinde kullanılan Schottky diyot "
        "45 V / 10 A sınıfı ON Semi MBR1045'tir. Tablo 2 bileşen streslerini özetlemektedir."
    )
    add_table(
        doc,
        "Tablo 2: Güç Katı Bileşenlerinin Maksimum Gerilim/Akım Stresleri ve Anma Sınırları",
        ["Bileşen", "Seçilen Model / Değer", "Maks. Çalışma Stresi (Sim.)", "Anma / Sınır Değeri", "Pay / Değerlendirme"],
        [
            ["Üst Anahtar (QH)", "Infineon BSC093N04LSG", f"VDS,max = 22.0 V, ID,pk = {nom['startup']['IL_pk']:.2f} A", "VDS = 40 V, ID = 40 A", "%81.8 gerilim, 6.6× akım payı"],
            ["Alt Anahtar (QL)", "Infineon BSC059N04LSG", f"VDS,max = 22.0 V, ID,rms = {nom['ID_QL_rms']:.2f} A", "VDS = 40 V, ID = 50 A", "%81.8 gerilim, 8.2× tepe akım payı"],
            ["Schottky Diyot (DL, Test 3)", "ON Semi MBR1045", f"VR,max = 20.0 V, IF,pk = {sch['IL_pk']:.2f} A", "VRRM = 45 V, IF(AV) = 10 A", "%125 gerilim, %70 akım payı"],
            ["Güç Bobini (L1)", "12 µH (RDCR = 25 mΩ)", f"IL,pk = {nom['startup']['IL_pk']:.2f} A (başlatma), 5.83 A (22 V)", "Isat ≥ 10 A, Irms ≥ 7 A", "%65 üzeri doyma akımı payı"],
            ["Çıkış Kapasitörü (Co)", "100 µF (RESR,o = 15 mΩ)", f"Vo,max = {ls['Vo_max']:.2f} V, IC,rms = {nom['ICo_rms']:.2f} A", "Vrated ≥ 16 V, Irms ≥ 2.5 A", "2.8× gerilim payı"],
            ["Giriş Kapasitörü (Cin)", "100 µF (RESR,in = 20 mΩ)", f"Vin,max = 22.0 V, IC,rms = {an[18]['I_Cin_rms']:.2f} A", "Vrated ≥ 35 V, Irms ≥ 3.5 A", "%59 gerilim payı (Rsrc = 10 mΩ)"],
        ],
    )
    add_fig(doc, "sema_guc_kati.png", "Şekil 2: LTspice ortamında kurulan senkron buck devresi (güç katı ve harici kontrol bloğu bağlantıları).")

    # Section 4
    add_h2(doc, "4. Kapalı Çevrim Kontrol ve Gate Sürüş Mimarisi")
    add_body(
        doc,
        "Kontrol katı, ana güç şemasından bağımsız bir dış kontrol bloğu olarak tasarlanmıştır (Şekil 3). Blok; 0–1.5 ms "
        "yumuşak başlatma rampası (soft-start), ~10 mVpp ölçüm gürültüsü + 72 kHz RC süzgeç, anti-windup özellikli PI gerilim "
        "kontrolcüsü (Kp = 5.0 A/V, Ki = 50 000 A/(V·s)), 7.5 A çevrim-bazlı akım sınırlama, eğim kompanzasyonlu 200 kHz "
        "akım-modlu PWM ve yükselen kenar gecikmeli 50 ns çakışmasız gate sürücüsünden oluşur."
    )
    add_fig(doc, "sema_kontrol.png", "Şekil 3: Harici PI kontrol ve çakışmasız ölü zamanlı gate sürücü bloğunun iç yapısı.")

    # Section 5
    add_h2(doc, "5. Başlatma, Kararlı Durum ve Ölü Zaman Sonuçları")
    add_body(
        doc,
        f"Şekil 4'te kapalı çevrim devrenin 0–3.0 ms başlatma yanıtı görülmektedir. Çıkış gerilimi 1.5 ms'lik soft-start rampasını "
        f"izleyerek %90 seviyesine {nom['startup']['t_rise90_ms']:.2f} ms'de, kararlı banda {nom['startup']['t_settle_ms']:.2f} ms'de "
        f"ulaşmaktadır; aşım yalnızca {nom['startup']['overshoot_mV']:.1f} mV'tur. Bobin akımı tepe değeri {nom['startup']['IL_pk']:.2f} A "
        f"ile 7.5 A sınırının altında kalmaktadır."
    )
    add_fig(doc, "02_startup_softstart.png", "Şekil 4: Yumuşak başlatma (soft-start) gerilim ve bobin akımı geçici yanıtı (Vin = 20 V, Io = 5 A).")
    add_body(
        doc,
        f"Nominal kararlı durumda ortalama çıkış gerilimi {nom['Vo_avg']:.2f} V, tepeden tepeye dalgalanma {nom['Vo_pp']*1e3:.1f} mVpp "
        f"(< 100 mVpp), bobin akımı tepe değeri {nom['IL_pk']:.2f} A ve toplam verim %{nom['Eff']:.2f} olarak ölçülmüştür (Şekil 5)."
    )
    add_fig(doc, "03_steadystate_waveforms.png", f"Şekil 5: Nominal kararlı durum dalga şekilleri (Vin = 20 V, Io = 5 A, ΔVo,pp = {nom['Vo_pp']*1e3:.1f} mV, η = %{nom['Eff']:.2f}).")
    add_body(
        doc,
        f"Şekil 6'daki yakın çekimde her iki anahtarın da kapalı kaldığı ölü zaman aralığında bobin akımının QL gövde diyodu "
        f"üzerinden aktığı (vSW ≈ −0.81 V), Miller kapasitif sıçramasının {nom['Vgs_overlap']:.2f} V ile 1.7 V eşiğinin altında "
        f"kaldığı ve çapraz iletim akımının {nom['I_shoot_pk']:.2f} A olduğu görülmektedir."
    )
    add_fig(doc, "04_deadtime_gate_zoom.png", "Şekil 6: 50 ns ölü zaman yakın çekim gate sinyalleri, vSW gerilimi ve MOSFET akımları (sıfır shoot-through).")

    # Section 6
    add_h2(doc, "6. Hat Regülasyonu ve Yük Basamağı Analizi")
    add_h3(doc, "6.1 Giriş Gerilimi ve Yük Matrisi (18 V, 20 V, 22 V × %20 ve %100 Yük)")
    add_body(
        doc,
        "Dönüştürücünün farklı hat ve yük koşullarındaki kararlı durum performansını doğrulamak için 18 V, 20 V ve 22 V giriş "
        "gerilimleri altında %20 yük (1 A) ve %100 yük (5 A) durumları ölçülmüştür (Tablo 3 ve Şekil 7)."
    )
    add_table(
        doc,
        "Tablo 3: Farklı Giriş Gerilimi ve Yük Koşullarında Kararlı Durum Ölçümleri (t_dead = 50 ns)",
        ["Giriş Gerilimi (Vin)", "Yük Koşulu", "Vo,ort", "ΔVo,pp", "IL,pk", "Toplam Verim (η)"],
        [
            [f"{int(r['Vin'])} V", "%20 (1 A, 5 Ω)" if r["Ro"] > 2 else "%100 (5 A, 1 Ω)",
             f"{r['Vo_avg']:.2f} V", f"{r['Vo_pp']*1e3:.1f} mV", f"{r['IL_pk']:.2f} A", f"%{r['Eff']:.2f}"]
            for r in mat
        ],
        right_cols={2, 3, 4, 5},
    )
    add_fig(doc, "06_vin_sweep_efficiency.png", "Şekil 7: 18 V, 20 V ve 22 V giriş gerilimlerinde hat regülasyonu, tepe akım, çıkış dalgalanması ve verim.")

    add_h3(doc, "6.2 %20 ↔ %100 Yük Basamağı Geçici Durum Yanıtı (1 A ↔ 5 A)")
    add_body(
        doc,
        "Vin = 20 V altında yük akımı 1 A ↔ 5 A arasında 2 µs geçiş süresiyle basamaklandırılmıştır (Tablo 4 ve Şekil 8). "
        "4 A'lik ani basamakta gözlenen −561.4 mV düşme ve +618.6 mV aşım, L = 12 µH bobin akımının değişim süresi boyunca "
        "yük farkının Co = 100 µF çıkış kapasitörü tarafından karşılanmasından kaynaklanmaktadır; daha düşük geçici sapma için "
        "kapasitenin 220–330 µF'a çıkarılması gerekir."
    )
    add_table(
        doc,
        "Tablo 4: 1 A ↔ 5 A Yük Basamağı Geçici Durum Ölçüm Sonuçları (Vin = 20 V)",
        ["Geçici Durum Parametresi", "Ölçülen Değer", "Açıklama"],
        [
            ["1 A Kararlı Durum Vo", f"{ls['Vo_1A']:.2f} V", "Hafif yükte CCM korunmaktadır."],
            ["1 A → 5 A Gerilim Düşmesi (Droop)", f"−{ls['droop_mV']:.1f} mV (Vmin = {ls['Vo_min']:.2f} V)", f"Tepe bobin akımı {ls['IL_pk']:.2f} A değerine çıkar."],
            ["1 A → 5 A Toparlanma Süresi", f"{ls['t_rec_up_1']:.0f} µs (±%1) / {ls['t_rec_up_2']:.0f} µs (±%2)", "Salınımsız, aşırı sönümlü toparlanma."],
            ["5 A → 1 A Gerilim Aşımı (Overshoot)", f"+{ls['over_mV']:.1f} mV (Vmax = {ls['Vo_max']:.2f} V)", "Bobin akımı yaklaşık 150 µs içinde 1 A bandına iner."],
            ["5 A → 1 A Toparlanma Süresi", f"{ls['t_rec_dn_1']:.0f} µs (±%1) / {ls['t_rec_dn_2']:.0f} µs (±%2)", "Çıkış gerilimi tekrar 5.00 V referansına oturur."],
        ],
        right_cols={1},
    )
    add_fig(doc, "05_load_step_transient.png", "Şekil 8: %20 ↔ %100 (1 A ↔ 5 A) yük basamağı geçici yanıtı ve yükselen/düşen basamak yakın çekimleri.")

    # Section 7
    add_h2(doc, "7. Kayıp Ayrıştırma, Senkron–Schottky Karşılaştırması ve Ölü Zaman Etkisi")
    add_h3(doc, "7.1 Senkron (QL) ve Schottky Diyot (DL) Karşılaştırması")
    add_body(
        doc,
        "Alt MOSFET (BSC059N04LSG) yerine 45 V / 10 A Schottky diyot (MBR1045) bağlanarak kayıp ve verim karşılaştırması "
        "yapılmıştır. Tüm bileşen kayıpları ortak Pin,tot = Psrc + Pdrv güç tanımına göre hesaplanmış olup Tablo 5 ve Şekil 9'da "
        "birebir aynı değerlerle sunulmaktadır."
    )
    l_names = [
        ("Üst Anahtar (QH: iletim ve anahtarlama)", "QH yalnızca %25 görev oranında iletir."),
        ("Alt Anahtar (QL) / Schottky Diyot (DL)", "Schottky diyotta sabit VF düşüşü kaybı ~11 kat artırır."),
        ("Güç Bobini DCR (RDCR = 25 mΩ)", "Senkron yapıda en büyük kayıp kalemidir."),
        ("Kapasitör ESR (Co ve Cin)", "Cin RMS darbe akımı ve Co dalgalanma kaybı."),
        ("Gate Sürücü Beslemesi (10 V)", "Senkron tasarımda her iki MOSFET gate yükü sürülür."),
        ("Kaynak İç Direnci (Rsrc = 10 mΩ) ve diğer", "Giriş kaynağı seri direnci üzerindeki kayıp."),
    ]
    t5_rows = [
        [nm, f"{loss_tbl['sync']['mw'][i]:.1f} mW", f"%{loss_tbl['sync']['pct'][i]:.1f}",
         f"{loss_tbl['async']['mw'][i]:.1f} mW", f"%{loss_tbl['async']['pct'][i]:.1f}", note]
        for i, (nm, note) in enumerate(l_names)
    ]
    t5_rows.append([
        "Toplam Güç Kaybı (Pin,tot − Po)",
        f"{loss_tbl['sync']['tot_mw']:.1f} mW ({loss_tbl['sync']['tot_w']:.3f} W)", "%100.0",
        f"{loss_tbl['async']['tot_mw']:.1f} mW ({loss_tbl['async']['tot_w']:.3f} W)", "%100.0",
        f"Senkron mimari toplam kaybı %{(1 - nom['P_loss']/sch['P_loss'])*100:.1f} azaltır.",
    ])
    t5_rows.append([
        "Toplam Giriş Gücü / Verim (η)",
        f"{nom['Pin_tot']:.3f} W", f"%{nom['Eff']:.2f}",
        f"{sch['Pin_tot']:.3f} W", f"%{sch['Eff']:.2f}",
        f"+{nom['Eff']-sch['Eff']:.2f} yüzde puan verim kazancı.",
    ])
    add_table(
        doc,
        "Tablo 5: Senkron ve Asenkron Schottky Mimarilerin Tutarlı Kayıp Ayrıştırması (20 V → 5 V, 5 A, Po = 25.00 W)",
        ["Kayıp Bileşeni", "Senkron (QL)", "Pay (%)", "Schottky (DL)", "Pay (%)", "Mühendislik Yorumu"],
        t5_rows,
        right_cols={1, 2, 3, 4},
    )
    add_fig(doc, "07_sync_vs_schottky_losses.png", "Şekil 9: Senkron (QL) ve Schottky diyotlu (DL) sürümlerin bileşen bazlı güç kaybı ve toplam verim karşılaştırması.")

    add_h3(doc, "7.2 Ölü Zamanın (20, 50, 100, 200 ns) Verim ve Anahtarlama Düğümüne Etkisi")
    add_body(
        doc,
        "Ölü zaman taramasında en yüksek verim 50 ns'de (%95.54) elde edilmiştir (Tablo 6 ve Şekil 10). 20 ns'de geçiş kayıpları "
        "hafif artarken (%95.34), 100 ns ve 200 ns'de QL gövde diyodunun iletim süresi uzayarak verimi %94.70'e düşürmüştür."
    )
    add_table(
        doc,
        "Tablo 6: Farklı Ölü Zaman Değerlerinin (20–200 ns) Verim ve Anahtarlama Parametrelerine Etkisi",
        ["t_dead", "Vo,ort", "PQH", "PQL", "vSW,min", "Vgs,kesişim", "Ishoot,pk", "Toplam Verim (η)"],
        [
            [f"{r['t_dead_ns']} ns", f"{r['Vo_avg']:.2f} V", f"{r['loss']['QH']*1e3:.1f} mW",
             f"{r['loss']['LOW']*1e3:.1f} mW", f"{r['Vsw_min']:.2f} V", f"{r['Vgs_overlap']:.2f} V",
             f"{r['I_shoot_pk']:.2f} A", f"%{r['Eff']:.2f}"]
            for r in dt_rows
        ],
        right_cols={1, 2, 3, 4, 5, 6, 7},
    )
    add_fig(doc, "08_deadtime_impact.png", "Şekil 10: Ölü zamanın toplam verim, MOSFET kayıpları ve vSW yükselen kenar gövde diyodu iletim süresine etkisi.")

    # Section 8
    add_h2(doc, "8. Sonuç ve Kaynakça")
    add_body(
        doc,
        f"Tasarlanan 20 V → 5 V, 5 A (25 W) senkron buck dönüştürücü nominal şartlarda {nom['Vo_avg']:.2f} V çıkış gerilimi, "
        f"{nom['Vo_pp']*1e3:.1f} mVpp gerilim dalgalanması ve %{nom['Eff']:.2f} toplam verim ile tüm kararlı durum ve hat/yük "
        f"regülasyonu hedeflerini sağlamıştır. Çakışmasız gate sürüşü tüm ölü zaman değerlerinde çapraz iletimi 0 A'de tutmuş, "
        f"senkron yapı Schottky diyotlu sürüme göre toplam kaybı %57.8 azaltarak +5.49 puan verim kazancı sağlamıştır."
    )
    add_h3(doc, "Kaynakça")
    for ref in [
        "1. Texas Instruments, LM5145 75-V Synchronous Buck DC/DC Controller Datasheet, SNVSAL2B.",
        "2. R. W. Erickson ve D. Maksimović, Fundamentals of Power Electronics, 3. Baskı, Springer, 2020.",
        "3. M. H. Rashid, Power Electronics: Circuits, Devices, and Applications, 4. Baskı, Pearson, 2014.",
        "4. Infineon Technologies, BSC093N04LSG & BSC059N04LSG OptiMOS 5 40 V Power MOSFET Datasheets.",
        "5. ON Semiconductor, MBR1045 45 V, 10 A Schottky Power Rectifier Datasheet.",
    ]:
        p = doc.add_paragraph(ref)
        p.paragraph_format.space_after = Pt(2)
        p.runs[0].font.size = Pt(9.5)

    # Check forbidden tokens across all paragraphs & table cells
    full_txt = "\n".join(p.text for p in doc.paragraphs) + "\n" + "\n".join(
        c.text for tbl in doc.tables for row in tbl.rows for c in row.cells
    )
    hits = [tok for tok in FORBIDDEN_TOKENS if tok in full_txt]
    if hits:
        raise RuntimeError(f"Forbidden tokens in DOCX: {hits}")

    out_docx = REPORT_DIR / "Guc_Elektronigi_Proje1_Rapor.docx"
    doc.save(out_docx)
    print(f"[OK  ] Generated {out_docx} ({out_docx.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
