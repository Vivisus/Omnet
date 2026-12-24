#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Olcum araci: video kosusunun pcap kayitlarindan metrikleri hesaplar.

Kullanim (simulations klasorunde):
    python3 olcum.py <config> [run] [--log cmdenv.log] [--esik 0.3]

Ornek:
    python3 olcum.py Small_Video_S5b_EbgpNodeAS2
    python3 olcum.py Small_Video_S4_OspfNode 3
    python3 olcum.py Large_Video_S3_EbgpLink 0 --log s3.log

Okunan dosyalar (omnetpp.ini'deki pcap ayarlari):
    Kucuk: results/<config>-<run>-Router0.pcap (giris), -Router4.pcap (cikis), -Router5.pcap (sinir)
    Buyuk: results/<config>-<run>-R1.pcap      (giris), -R6.pcap      (cikis), -R4.pcap      (sinir)
Ariza ani omnetpp.ini'den okunur (run numarasina gore).

Yazilan dosyalar: olcum/<config>-<run>-*.csv ve olcum/<config>-<run>-ozet.txt

Metrikler:
    Packet Loss Rate     : giriste gorulup cikista gorulmeyen video paketleri / giristeki x 100
    End-to-End Delay     : ayni paketin (RTP sira no) cikis zamani - giris zamani (simulasyon zamani)
    Jitter               : RFC 3550 interarrival jitter + ardisik gecikme farklarinin ortalamasi
    Interruption Count   : cikista paketler arasi bosluk > esik (varsayilan 0.3 s) olan kesinti sayisi
    Stall Duration       : her kesintide son paket ile akisin yeniden basladigi paket arasi sure
    Route Convergence    : t_stable - t_failure; t_stable = arizadan sonra kaybolan son paketten
                           sonraki ilk ulasan paketin giris zamani
    Protocol Overhead    : sinir router'inda saniye basina OSPF (Hello, LS Update, LSA sayisi) ve
                           BGP (UPDATE, KEEPALIVE) mesajlari ve bayt
    Real-Time Drift      : Cmdenv logundaki (--cmdenv-status-frequency=1s) Elapsed - t
Sadece Python 3 standart kutuphanesi kullanir.
"""
import os, re, sys, struct, argparse
from collections import defaultdict

VIDEO_PORT = 5004
GIRIS_HEDEF = "10.1.100.1"   # VLC'nin gonderdigi adres (NAT oncesi)
CIKIS_HEDEF = "10.2.100.2"   # alici (NAT sonrasi)

# ---------------------------------------------------------------- pcap okuma
def pcap_oku(yol):
    """(zaman_s, linktype, bayt) uretir. pcap ve pcapng destekler."""
    with open(yol, "rb") as f:
        veri = f.read()
    if len(veri) < 24:
        return
    sihir = veri[:4]
    if sihir == b"\x0a\x0d\x0d\x0a":
        yield from _pcapng(veri)
    else:
        yield from _pcap(veri)

def _pcap(v):
    m = struct.unpack("<I", v[:4])[0]
    if m in (0xa1b2c3d4, 0xa1b23c4d):
        e = "<"
    else:
        e = ">"; m = struct.unpack(">I", v[:4])[0]
    nano = (m == 0xa1b23c4d)
    lt = struct.unpack(e + "I", v[20:24])[0] & 0xFFFF
    i = 24
    while i + 16 <= len(v):
        s, us, incl, _ = struct.unpack(e + "IIII", v[i:i+16])
        i += 16
        yield s + us * (1e-9 if nano else 1e-6), lt, v[i:i+incl]
        i += incl

def _pcapng(v):
    i = 0; e = "<"; arayuz = []
    while i + 12 <= len(v):
        if v[i:i+4] == b"\x0a\x0d\x0d\x0a":
            e = "<" if v[i+8:i+12] == b"\x4d\x3c\x2b\x1a" else ">"
            arayuz = []
        tip, uz = struct.unpack(e + "II", v[i:i+8])
        if uz < 12:
            break
        govde = v[i+8:i+uz-4]
        if tip == 1:  # Interface Description Block
            lt = struct.unpack(e + "H", govde[:2])[0]
            cozunurluk = 1e-6
            j = 8
            while j + 4 <= len(govde):
                kod, ol = struct.unpack(e + "HH", govde[j:j+4])
                if kod == 0:
                    break
                if kod == 9 and ol >= 1:
                    b = govde[j+4]
                    cozunurluk = 2.0 ** -(b & 0x7f) if b & 0x80 else 10.0 ** -b
                j += 4 + ((ol + 3) & ~3)
            arayuz.append((lt, cozunurluk))
        elif tip == 6:  # Enhanced Packet Block
            ifid, th, tl, cap, _ = struct.unpack(e + "IIIII", govde[:20])
            lt, coz = arayuz[ifid] if ifid < len(arayuz) else (1, 1e-6)
            yield ((th << 32) | tl) * coz, lt, govde[20:20+cap]
        i += uz

def ip_bul(lt, p):
    """Cerceve icindeki IPv4 baslangicini dondurur (yoksa None)."""
    adaylar = []
    if lt == 1:            # Ethernet
        o = 12
        while len(p) >= o + 2 and p[o:o+2] in (b"\x81\x00", b"\x88\xa8"):
            o += 4
        adaylar.append(o + 2)
    elif lt == 9:          # PPP
        adaylar += [4, 2]
    elif lt == 204:        # PPP_WITH_DIR
        adaylar += [5, 3]
    elif lt in (101, 228, 12, 14):
        adaylar.append(0)
    adaylar += [0, 2, 3, 4, 5, 14, 18, 22]  # yedek: sezgisel arama
    for o in adaylar:
        if len(p) >= o + 20 and p[o] == 0x45:
            # baslik saglama toplamini dogrula
            h = p[o:o+20]
            t = sum(struct.unpack("!10H", h))
            while t >> 16:
                t = (t & 0xFFFF) + (t >> 16)
            if t == 0xFFFF or h[10:12] == b"\x00\x00":
                return o
    return None

def ip_str(b):
    return ".".join(str(x) for x in b)

# ---------------------------------------------------------------- video paketleri
def video_paketleri(yol, hedef):
    """{rtp_sira: zaman} ; ayni paket birden fazla arayuzde goruldiyse
    giriste en erken, cikista en gec zaman tutulur (cagiran secer)."""
    kayit = defaultdict(list)
    for t, lt, p in pcap_oku(yol):
        o = ip_bul(lt, p)
        if o is None:
            continue
        ihl = (p[o] & 0x0F) * 4
        if p[o+9] != 17 or ip_str(p[o+16:o+20]) != hedef:
            continue
        u = o + ihl
        if len(p) < u + 8 + 12:
            continue
        dport = struct.unpack("!H", p[u+2:u+4])[0]
        if dport != VIDEO_PORT:
            continue
        rtp = u + 8
        if (p[rtp] >> 6) == 2:     # RTP surum 2
            anahtar = struct.unpack("!H", p[rtp+2:rtp+4])[0]
        else:                      # RTP yoksa IP identification
            anahtar = struct.unpack("!H", p[o+4:o+6])[0]
        kayit[anahtar].append(t)
    return kayit

def sira_ac(anahtarlar_zaman):
    """16 bit sira numaralarini (tasmaya karsi) zamana gore sirali tam sayilara cevirir."""
    sirali = sorted(anahtarlar_zaman, key=lambda x: x[1])
    sonuc = {}; onceki = None; ofset = 0
    for k, t in sirali:
        if onceki is not None and k < onceki and onceki - k > 32768:
            ofset += 65536
        sonuc[k] = k + ofset
        onceki = k
    return sonuc

# ---------------------------------------------------------------- overhead
def overhead(yol):
    """saniye -> sayaclar"""
    s = defaultdict(lambda: defaultdict(int))
    tcp_gorulen = set()
    for t, lt, p in pcap_oku(yol):
        o = ip_bul(lt, p)
        if o is None:
            continue
        ihl = (p[o] & 0x0F) * 4
        proto = p[o+9]
        toplam = struct.unpack("!H", p[o+2:o+4])[0]
        sn = int(t)
        if proto == 89:                       # OSPF
            op = o + ihl
            tip = p[op+1]
            ad = {1: "ospf_hello", 2: "ospf_dbd", 3: "ospf_lsr", 4: "ospf_lsu", 5: "ospf_lsack"}.get(tip, "ospf_diger")
            s[sn][ad] += 1
            s[sn]["ospf_bayt"] += toplam
            if tip == 4 and len(p) >= op + 28:
                s[sn]["ospf_lsa"] += struct.unpack("!I", p[op+24:op+28])[0]
        elif proto == 6:                      # TCP / BGP
            tp = o + ihl
            sport, dport = struct.unpack("!HH", p[tp:tp+4])
            if 179 not in (sport, dport):
                continue
            seq = struct.unpack("!I", p[tp+4:tp+8])[0]
            th = (p[tp+12] >> 4) * 4
            yuk = p[tp+th:o+toplam]
            if not yuk:
                continue
            # ayni TCP segmentini iki arayuzde iki kez saymamak icin
            k = (ip_str(p[o+12:o+16]), sport, ip_str(p[o+16:o+20]), dport, seq, len(yuk))
            if k in tcp_gorulen:
                continue
            tcp_gorulen.add(k)
            j = 0
            while j + 19 <= len(yuk) and yuk[j:j+16] == b"\xff" * 16:
                ml = struct.unpack("!H", yuk[j+16:j+18])[0]
                mt = yuk[j+18]
                ad = {1: "bgp_open", 2: "bgp_update", 3: "bgp_notification", 4: "bgp_keepalive"}.get(mt, "bgp_diger")
                s[sn][ad] += 1
                s[sn]["bgp_bayt"] += ml
                if ml < 19:
                    break
                j += ml
    return s

# ---------------------------------------------------------------- ini'den ariza ani
def ariza_ani(ini, config, run):
    try:
        metin = open(ini, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = re.search(r"^\[Config\s+%s\]\s*$(.*?)(?=^\[Config|\Z)" % re.escape(config), metin, re.S | re.M)
    if not m:
        return None
    a = re.search(r"<at t='([^']*)'", m.group(1))
    if not a:
        return None
    deger = a.group(1)
    it = re.search(r"\$\{\s*\w+\s*=\s*([^}]*)\}", deger)
    if it:
        liste = [x.strip() for x in it.group(1).split(",")]
        deger = deger.replace(it.group(0), liste[run % len(liste)])
    return float(deger.rstrip("s"))

# ---------------------------------------------------------------- drift
def drift(log):
    satirlar = []
    rx = re.compile(r"t=([\d.eE+-]+)\s+Elapsed:\s*([\d.]+)s")
    for line in open(log, encoding="utf-8", errors="replace"):
        m = rx.search(line)
        if m:
            satirlar.append((float(m.group(1)), float(m.group(2))))
    return satirlar


# ---------------------------------------------------------------- OMNeT++ sonuc dosyasi
def omnet_yaz(results, config, run, vektorler, skalerler):
    """Sonuclari OMNeT++ .vec/.sca bicimiyle results/<config>-<run>-olcum.* olarak yazar.
    Simulasyonun kendi .sca dosyasindaki run kimligi ve ozellikleri kopyalanir; boylece
    IDE'de ayni kosunun sonuclari olarak gorunurler (Experiment/Measurement/Replication)."""
    baslik = []
    sca = os.path.join(results, "%s-%d.sca" % (config, run))
    if os.path.exists(sca):
        for line in open(sca, encoding="utf-8", errors="replace"):
            if line.startswith(("run ", "attr ", "itervar ")):
                baslik.append(line.rstrip("\n"))
            elif line.startswith(("param ", "config ", "scalar ", "statistic ", "vector ", "par ")):
                break
    if not any(l.startswith("run ") for l in baslik):
        baslik = ["run %s-%d-olcum" % (config, run), "attr configname %s" % config,
                  "attr runnumber %d" % run, "attr experiment %s" % config,
                  "attr measurement \"\"", "attr replication #%d" % run]
    ag = "LargeTopology" if config.startswith("Large") else "SmallTopology"
    modul = ag + ".olcum"
    on = os.path.join(results, "%s-%d-olcum" % (config, run))
    with open(on + ".vec", "w") as f:
        f.write("version 3\n" + "\n".join(baslik) + "\n\n")
        olay = 0
        for vid, (ad, veri) in enumerate(vektorler):
            f.write("vector %d %s %s ETV\n" % (vid, modul, ad))
        for vid, (ad, veri) in enumerate(vektorler):
            for t, v in sorted(veri):
                olay += 1
                f.write("%d\t%d\t%.6f\t%.6g\n" % (vid, olay, t, v))
    with open(on + ".sca", "w") as f:
        f.write("version 3\n" + "\n".join(baslik) + "\n\n")
        for ad, v in skalerler:
            f.write("scalar %s %s %.6g\n" % (modul, ad, v))
    return on

# ---------------------------------------------------------------- ana
def main():
    ap = argparse.ArgumentParser(description="Video kosusu olcum araci")
    ap.add_argument("config")
    ap.add_argument("run", nargs="?", type=int, default=0)
    ap.add_argument("--log", help="Cmdenv logu (drift icin)")
    ap.add_argument("--esik", type=float, default=0.3, help="kesinti esigi (s), varsayilan 0.3")
    ap.add_argument("--results", default="results")
    ap.add_argument("--ini", default="omnetpp.ini")
    a = ap.parse_args()

    buyuk = a.config.startswith("Large")
    rg, rc, rs = ("R1", "R6", "R4") if buyuk else ("Router0", "Router4", "Router5")
    on = os.path.join(a.results, "%s-%d-" % (a.config, a.run))
    f_g, f_c, f_s = on + rg + ".pcap", on + rc + ".pcap", on + rs + ".pcap"
    for f in (f_g, f_c):
        if not os.path.exists(f):
            sys.exit("Dosya bulunamadi: " + f)

    os.makedirs("olcum", exist_ok=True)
    cik = os.path.join("olcum", "%s-%d" % (a.config, a.run))
    ozet = []
    VEK = []   # (ad, [(zaman, deger)])  -> OMNeT .vec
    SKA = []   # (ad, deger)             -> OMNeT .sca
    def yaz(s=""):
        print(s); ozet.append(s)

    giris_ham = video_paketleri(f_g, GIRIS_HEDEF)
    cikis_ham = video_paketleri(f_c, CIKIS_HEDEF)
    giris = {k: min(v) for k, v in giris_ham.items()}
    cikis = {k: max(v) for k, v in cikis_ham.items()}
    if not giris:
        sys.exit("Giris pcap'inde video paketi bulunamadi (%s)." % f_g)

    ac = sira_ac(list(giris.items()))
    paket = sorted(((ac[k], giris[k], cikis.get(k)) for k in giris), key=lambda x: x[0])
    ulasan = [p for p in paket if p[2] is not None]
    t_ariza = ariza_ani(a.ini, a.config, a.run)

    yaz("=" * 64)
    yaz("Olcum: %s  run %d" % (a.config, a.run))
    yaz("Ariza ani: %s" % ("%.3f s" % t_ariza if t_ariza is not None else "yok"))
    yaz("=" * 64)

    # ---- baslangic: ilk ulasan pakete kadar (yonlendirme hazir degil)
    if not ulasan:
        yaz("Hic paket ulasmadi!"); open(cik + "-ozet.txt", "w").write("\n".join(ozet)); return
    t_ilk_gonderim = paket[0][1]
    t_ilk_ulasan = ulasan[0][1]
    # Simulasyon bittiginde hala yolda olan paketler kayip sayilmaz:
    # son gonderimden onceki 50 ms (en buyuk gecikmenin cok uzerinde) disarida birakilir.
    t_son = paket[-1][1]
    olcum_paket = [p for p in paket if t_ilk_ulasan <= p[1] <= t_son - 0.05]
    son_yolda = sum(1 for p in paket if p[1] > t_son - 0.05)
    bas_kayip = sum(1 for p in paket if p[1] < t_ilk_ulasan)
    yaz("Ilk gonderim (giris)          : %.3f s" % t_ilk_gonderim)
    yaz("Ilk ulasan paketin gonderimi  : %.3f s" % t_ilk_ulasan)
    yaz("Baslangic kaybi (yonlendirme hazir olmadan): %d paket  [olcume katilmadi]" % bas_kayip)
    yaz("Simulasyon sonunda son 50 ms'de gonderilen: %d paket  [olcume katilmadi]" % son_yolda)
    yaz("")

    # ---- kayip
    gonderilen = len(olcum_paket)
    alinan = sum(1 for p in olcum_paket if p[2] is not None)
    kayip = gonderilen - alinan
    SKA += [("packetLossRatePercent", 100.0 * kayip / gonderilen if gonderilen else 0),
            ("videoSent", gonderilen), ("videoReceived", alinan), ("videoLost", kayip),
            ("startupLoss", bas_kayip), ("firstDeliveredTime", t_ilk_ulasan)]
    yaz("Packet Loss Rate   : %d / %d = %%%.3f   (gonderilen %d, alinan %d)"
        % (kayip, gonderilen, 100.0 * kayip / gonderilen if gonderilen else 0, gonderilen, alinan))

    VEK_kayip, VEK_g, VEK_r = [], [], []
    with open(cik + "-kayip_zaman.csv", "w") as f:
        f.write("saniye,gonderilen,alinan,kayip,kayip_yuzde\n")
        kova = defaultdict(lambda: [0, 0])
        for _, tg, tc in olcum_paket:
            kova[int(tg)][0] += 1
            if tc is not None:
                kova[int(tg)][1] += 1
        for sn in range(int(t_ilk_ulasan), int(paket[-1][1]) + 1):
            g, r = kova.get(sn, [0, 0])
            VEK_kayip.append((sn, 100.0 * (g - r) / g if g else 0)); VEK_g.append((sn, g)); VEK_r.append((sn, r))
            f.write("%d,%d,%d,%d,%.2f\n" % (sn, g, r, g - r, 100.0 * (g - r) / g if g else 0))

    VEK += [("packetLossRatePercent", VEK_kayip), ("videoSentPerSec", VEK_g), ("videoReceivedPerSec", VEK_r)]
    VEK.append(("lostPacket", [(p[1], 1) for p in olcum_paket if p[2] is None]))

    # ---- gecikme ve jitter
    gec = [(tg, (tc - tg)) for _, tg, tc in olcum_paket if tc is not None]
    d = [x[1] for x in gec]
    J = 0.0; jit = []; fark = []
    for i in range(1, len(d)):
        D = abs(d[i] - d[i-1])
        fark.append(D)
        J += (D - J) / 16.0
        jit.append(J)
    d_sirali = sorted(d)
    yaz("End-to-End Delay   : ort %.3f ms, min %.3f ms, maks %.3f ms, medyan %.3f ms"
        % (1000 * sum(d) / len(d), 1000 * d_sirali[0], 1000 * d_sirali[-1], 1000 * d_sirali[len(d)//2]))
    if fark:
        yaz("Jitter             : ardisik fark ort %.4f ms, RFC 3550 J (son) %.4f ms, J maks %.4f ms"
            % (1000 * sum(fark) / len(fark), 1000 * jit[-1], 1000 * max(jit)))
    VEK.append(("endToEndDelayMs", [(tg, 1000 * dd) for tg, dd in gec]))
    VEK.append(("jitterRfc3550Ms", [(gec[i][0], 1000 * jit[i-1]) for i in range(1, len(gec))]))
    SKA += [("endToEndDelayMeanMs", 1000 * sum(d) / len(d)), ("endToEndDelayMaxMs", 1000 * d_sirali[-1]),
            ("jitterMeanMs", 1000 * sum(fark) / len(fark) if fark else 0)]
    with open(cik + "-gecikme.csv", "w") as f:
        f.write("gonderim_s,gecikme_ms,jitter_rfc3550_ms\n")
        for i, (tg, dd) in enumerate(gec):
            f.write("%.6f,%.4f,%.4f\n" % (tg, 1000 * dd, 1000 * (jit[i-1] if i > 0 else 0)))

    # ---- kesintiler (cikista paket bosluklari)
    varis = sorted(p[2] for p in olcum_paket if p[2] is not None)
    kesinti = [(varis[i-1], varis[i]) for i in range(1, len(varis)) if varis[i] - varis[i-1] > a.esik]
    SKA += [("interruptionCount", len(kesinti)), ("stallDurationTotal", sum(e - b for b, e in kesinti)),
            ("stallDurationMax", max([e - b for b, e in kesinti] or [0]))]
    VEK.append(("stallDuration", [(e, e - b) for b, e in kesinti]))
    yaz("Interruption Count : %d  (esik %.2f s)" % (len(kesinti), a.esik))
    for n, (b, s) in enumerate(kesinti, 1):
        yaz("   kesinti %d: %.3f s -> %.3f s  (stall %.3f s)" % (n, b, s, s - b))
    if kesinti:
        yaz("Stall Duration     : toplam %.3f s, en uzun %.3f s" %
            (sum(s - b for b, s in kesinti), max(s - b for b, s in kesinti)))
    else:
        yaz("Stall Duration     : 0 s")
    with open(cik + "-kesintiler.csv", "w") as f:
        f.write("no,baslangic_s,bitis_s,sure_s\n")
        for n, (b, s) in enumerate(kesinti, 1):
            f.write("%d,%.6f,%.6f,%.6f\n" % (n, b, s, s - b))

    # ---- yakinsama
    if t_ariza is not None:
        sonra = [p for p in olcum_paket if p[1] >= t_ariza]
        kayiplar = [p for p in sonra if p[2] is None]
        if kayiplar:
            son_kayip = kayiplar[-1][0]
            t_stable = next((p[1] for p in sonra if p[0] > son_kayip and p[2] is not None), None)
            if t_stable is not None:
                SKA.append(("routeConvergenceTime", t_stable - t_ariza))
                yaz("Route Convergence  : %.3f s  (t_failure %.3f, t_stable %.3f, arizadan sonra %d paket kayip)"
                    % (t_stable - t_ariza, t_ariza, t_stable, len(kayiplar)))
            else:
                yaz("Route Convergence  : yakinsamadi (simulasyon sonuna kadar kayip)")
        else:
            SKA.append(("routeConvergenceTime", 0))
            yaz("Route Convergence  : 0 s (arizadan sonra kayip yok)")
    yaz("")

    # ---- overhead
    if os.path.exists(f_s):
        ov = overhead(f_s)
        alanlar = ["ospf_hello", "ospf_lsu", "ospf_lsa", "ospf_lsack", "ospf_dbd", "ospf_lsr", "ospf_bayt",
                   "bgp_update", "bgp_keepalive", "bgp_open", "bgp_notification", "bgp_bayt"]
        toplam = defaultdict(int)
        with open(cik + "-overhead.csv", "w") as f:
            f.write("saniye," + ",".join(alanlar) + "\n")
            if ov:
                for sn in range(0, max(ov) + 1):
                    f.write("%d,%s\n" % (sn, ",".join(str(ov[sn][x]) for x in alanlar)))
                    for x in alanlar:
                        toplam[x] += ov[sn][x]
        if ov:
            for x, ad in [("ospf_lsa", "ospfLsaPerSec"), ("ospf_lsu", "ospfLsUpdatePerSec"), ("ospf_hello", "ospfHelloPerSec"),
                          ("bgp_update", "bgpUpdatePerSec"), ("bgp_keepalive", "bgpKeepalivePerSec"),
                          ("ospf_bayt", "ospfBytesPerSec"), ("bgp_bayt", "bgpBytesPerSec")]:
                VEK.append((ad, [(sn, ov[sn][x]) for sn in range(0, max(ov) + 1)]))
        SKA += [("ospfLsaTotal", toplam["ospf_lsa"]), ("bgpUpdateTotal", toplam["bgp_update"]),
                ("ospfBytesTotal", toplam["ospf_bayt"]), ("bgpBytesTotal", toplam["bgp_bayt"])]
        yaz("Protocol Overhead (%s, tum kosu):" % rs)
        yaz("   OSPF: Hello %d, LS Update %d (LSA %d), LS Ack %d, DBD %d, LSR %d, toplam %d bayt"
            % tuple(toplam[x] for x in alanlar[:7]))
        yaz("   BGP : UPDATE %d, KEEPALIVE %d, OPEN %d, NOTIFICATION %d, toplam %d bayt"
            % tuple(toplam[x] for x in alanlar[7:]))
        if t_ariza is not None:
            pen = range(int(t_ariza), int(t_ariza) + 15)
            yaz("   Arizadan sonraki 15 s: OSPF LSA %d, BGP UPDATE %d"
                % (sum(ov[s]["ospf_lsa"] for s in pen), sum(ov[s]["bgp_update"] for s in pen)))
    else:
        yaz("Protocol Overhead  : %s bulunamadi" % f_s)

    # ---- drift
    if a.log:
        dr = drift(a.log)
        if dr:
            with open(cik + "-drift.csv", "w") as f:
                f.write("t_sim_s,t_wall_s,drift_ms\n")
                for ts, tw in dr:
                    f.write("%.3f,%.3f,%.3f\n" % (ts, tw, 1000 * (tw - ts)))
            VEK.append(("realTimeDriftMs", [(ts, 1000 * abs(tw - ts)) for ts, tw in dr]))
            dd = [abs(tw - ts) for ts, tw in dr]
            yaz("Real-Time Drift    : |t_wall - t_sim| ort %.1f ms, maks %.1f ms (%d olcum)"
                % (1000 * sum(dd) / len(dd), 1000 * max(dd), len(dd)))
        else:
            yaz("Real-Time Drift    : logda 'Elapsed' satiri yok (--cmdenv-status-frequency=1s ile calistir)")

    on = omnet_yaz(a.results, a.config, a.run, VEK, SKA)
    yaz("")
    yaz("Dosyalar: %s-*.csv" % cik)
    yaz("OMNeT++ IDE icin: %s.vec / .sca  (modul: *.olcum)" % on)
    with open(cik + "-ozet.txt", "w") as f:
        f.write("\n".join(ozet) + "\n")

if __name__ == "__main__":
    main()
