import bisect
import math

import matplotlib
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

BIRU = "#1f3a5f"
ORANYE = "#ef6c00"
MERAH = "#b00020"
HIJAU = "#2e7d32"
ABU = "#888888"


# ------------------------------------------------------------------ fungsi bantu
def _judul(hasil):
    p = hasil["parameter"]
    return (f"Simulasi Litera House - {p['jumlah_kasir']} kasir, "
            f"kedatangan rata-rata tiap {p['rata_antar_kedatangan']:g} detik")


def _layout_otomatis(fig):
    try:
        fig.set_layout_engine("constrained")
    except AttributeError:  # matplotlib lama
        fig.set_constrained_layout(True)


def _warna(jumlah):
    peta = matplotlib.colormaps["tab10" if jumlah <= 10 else "tab20"]
    return [peta(i % peta.N) for i in range(jumlah)]


def _jam(detik):
    d = int(detik)
    return f"{d // 3600:02d}:{d % 3600 // 60:02d}:{d % 60:02d}"


# ---------------------------------------------------------------------- dashboard
def _panel_antrean(ax, hasil, jam, snaps):
    kasir = hasil["parameter"]["jumlah_kasir"]
    ax.step(jam, [s["antrian"] for s in snaps], where="post", color=BIRU, lw=1.6,
            label="Panjang antrean")
    ax.step(jam, [s["kasir_sibuk"] for s in snaps], where="post", color=ORANYE, lw=1.6,
            label="Kasir sibuk")
    ax.axhline(kasir, color=MERAH, ls="--", lw=1, label=f"Kapasitas ({kasir} kasir)")
    ax.set_title("Antrean dan Kasir Sibuk", fontsize=12)
    ax.set_xlabel("Waktu (jam)")
    ax.set_ylabel("Jumlah orang")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(loc="upper left", fontsize=8)


def _panel_tunggu(ax, hasil):
    data = [t / 60 for t in hasil["daftar_tunggu"]]
    ax.set_title("Distribusi Waktu Tunggu", fontsize=12)
    ax.set_xlabel("Waktu tunggu (menit)")
    ax.set_ylabel("Jumlah pelanggan")
    if not data:
        ax.text(0.5, 0.5, "Belum ada pelanggan yang dilayani", ha="center", va="center",
                transform=ax.transAxes, color=ABU)
        return
    ax.hist(data, bins=min(20, max(5, len(data) // 4)), color=BIRU, edgecolor="white")
    ax.axvline(hasil["rata_tunggu"] / 60, color=MERAH, ls="--", lw=1.6,
               label=f"Rata-rata {hasil['rata_tunggu'] / 60:.1f} menit")
    ax.legend(loc="upper right", fontsize=8)


def _panel_pendapatan(ax, hasil, jam, snaps):
    juta = [s["pendapatan"] / 1e6 for s in snaps]
    ax.plot(jam, juta, color=HIJAU, lw=1.8)
    ax.fill_between(jam, juta, color=HIJAU, alpha=0.15)
    ax.set_title("Pendapatan Kumulatif", fontsize=12)
    ax.set_xlabel("Waktu (jam)")
    ax.set_ylabel("Pendapatan (juta Rp)", color=HIJAU)
    ax.set_ylim(bottom=0)
    ax2 = ax.twinx()
    ax2.plot(jam, [s["selesai"] for s in snaps], color=BIRU, ls="--", lw=1.4)
    ax2.set_ylabel("Transaksi selesai", color=BIRU)
    ax2.set_ylim(bottom=0)


def _panel_stok(ax, hasil, jam, snaps):
    judul_buku = hasil["judul_buku"]
    warna = _warna(len(judul_buku))
    waktu = [s["t"] for s in snaps]
    for judul, w in zip(judul_buku, warna):
        ax.step(jam, [s["stok"][judul] for s in snaps], where="post", color=w, lw=1.3,
                label=judul)
    for t, judul, _jumlah in hasil["restock"]:  # segitiga = restock tiba
        if judul not in judul_buku:
            continue
        i = min(bisect.bisect_left(waktu, t), len(waktu) - 1)
        ax.plot(t / 3600, snaps[i]["stok"][judul], marker="^", ms=6, ls="",
                color=warna[judul_buku.index(judul)])
    ax.axhline(hasil["parameter"]["batas_restock"], color=MERAH, ls=":", lw=1)
    ax.set_title("Stok per Buku (^ = restock tiba)", fontsize=12)
    ax.set_xlabel("Waktu (jam)")
    ax.set_ylabel("Stok")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8, frameon=False)


def buat_dashboard(hasil, fig):
    """Menggambar dashboard 4 panel ke `fig` (Figure matplotlib apa pun)."""
    fig.clear()
    _layout_otomatis(fig)
    snaps = hasil["snapshots"]
    jam = [s["t"] / 3600 for s in snaps]
    durasi_jam = hasil["parameter"]["durasi"] / 3600

    ax1, ax2, ax3, ax4 = fig.subplots(2, 2).ravel()
    _panel_antrean(ax1, hasil, jam, snaps)
    _panel_tunggu(ax2, hasil)
    _panel_pendapatan(ax3, hasil, jam, snaps)
    _panel_stok(ax4, hasil, jam, snaps)
    for ax in (ax1, ax3, ax4):
        ax.set_xlim(0, durasi_jam)
    fig.suptitle(_judul(hasil), fontsize=14)
    return fig


def simpan_dashboard(hasil, path, dpi=150):
    fig = Figure(figsize=(12, 8))
    buat_dashboard(hasil, fig)
    fig.savefig(path, dpi=dpi)


# --------------------------------------------------------------------- animasi GIF
def simpan_gif(hasil, path, maks_frame=120, ms_per_frame=90):
    """Replay simulasi: grafik tumbuh mengikuti waktu, batang stok bergerak.

    Satu frame = satu atau beberapa snapshot (dibatasi `maks_frame` frame agar
    ukuran file dan waktu proses wajar). Butuh pustaka pillow.
    """
    import numpy as np
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from PIL import Image

    snaps = hasil["snapshots"]
    p = hasil["parameter"]
    kasir = p["jumlah_kasir"]
    batas = p["batas_restock"]
    judul_buku = hasil["judul_buku"]
    jam = [s["t"] / 3600 for s in snaps]
    antre = [s["antrian"] for s in snaps]
    sibuk = [s["kasir_sibuk"] for s in snaps]
    juta = [s["pendapatan"] / 1e6 for s in snaps]
    durasi_jam = p["durasi"] / 3600

    langkah = max(1, math.ceil(len(snaps) / maks_frame))
    indeks = list(range(0, len(snaps), langkah))
    if indeks[-1] != len(snaps) - 1:
        indeks.append(len(snaps) - 1)

    fig = Figure(figsize=(11, 6), dpi=80)
    canvas = FigureCanvasAgg(fig)
    _layout_otomatis(fig)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.35, 1])
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[1, 0])
    ax_s = fig.add_subplot(gs[:, 1])
    judul = fig.suptitle("", fontsize=13)

    # panel antrean
    ax_a.set_title("Antrean dan Kasir Sibuk", fontsize=11)
    ax_a.set_xlim(0, durasi_jam)
    ax_a.set_ylim(0, max(max(antre), kasir) + 1)
    ax_a.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax_a.set_ylabel("Jumlah orang")
    g_antre, = ax_a.step([], [], where="post", color=BIRU, lw=1.5, label="Panjang antrean")
    g_sibuk, = ax_a.step([], [], where="post", color=ORANYE, lw=1.5, label="Kasir sibuk")
    ax_a.axhline(kasir, color=MERAH, ls="--", lw=1, label=f"Kapasitas ({kasir} kasir)")
    ax_a.legend(loc="upper left", fontsize=7)
    garis_a = ax_a.axvline(0, color=ABU, lw=1)

    # panel pendapatan
    ax_b.set_title("Pendapatan Kumulatif", fontsize=11)
    ax_b.set_xlim(0, durasi_jam)
    ax_b.set_ylim(0, max(max(juta) * 1.1, 0.1))
    ax_b.set_xlabel("Waktu (jam)")
    ax_b.set_ylabel("Juta Rp")
    g_duit, = ax_b.plot([], [], color=HIJAU, lw=1.8)
    garis_b = ax_b.axvline(0, color=ABU, lw=1)

    # panel stok (batang horizontal)
    m = len(judul_buku)
    stok_maks = max(hasil["stok_maks"], batas + 1)
    batang = ax_s.barh(range(m), [0] * m, color=BIRU)
    ax_s.set_yticks(range(m))
    ax_s.set_yticklabels(judul_buku, fontsize=8)
    ax_s.invert_yaxis()
    ax_s.set_xlim(0, stok_maks * 1.18)
    ax_s.axvline(batas, color=MERAH, ls=":", lw=1)
    ax_s.set_title(f"Stok per Buku (garis merah = batas restock {batas})", fontsize=11)
    ax_s.set_xlabel("Stok")
    angka = [ax_s.text(0, i, "", va="center", fontsize=8) for i in range(m)]

    frames = []
    for i in indeks:
        s = snaps[i]
        g_antre.set_data(jam[:i + 1], antre[:i + 1])
        g_sibuk.set_data(jam[:i + 1], sibuk[:i + 1])
        g_duit.set_data(jam[:i + 1], juta[:i + 1])
        garis_a.set_xdata([jam[i], jam[i]])
        garis_b.set_xdata([jam[i], jam[i]])
        for k, nama in enumerate(judul_buku):
            nilai = s["stok"][nama]
            batang[k].set_width(nilai)
            batang[k].set_color(MERAH if nilai <= batas else BIRU)
            angka[k].set_position((nilai + stok_maks * 0.02, k))
            angka[k].set_text(str(nilai))
        judul.set_text(
            f"Waktu {_jam(s['t'])}  |  Antrean {s['antrian']}  |  Kasir sibuk {s['kasir_sibuk']}/{kasir}"
            f"  |  Selesai {s['selesai']}  |  Pergi {s['pergi']}  |  Rp{s['pendapatan']:,.0f}")
        canvas.draw()
        gambar = Image.fromarray(np.asarray(canvas.buffer_rgba())).convert("RGB")
        frames.append(gambar.quantize(colors=128))

    lama = [ms_per_frame] * (len(frames) - 1) + [1500]  # frame terakhir ditahan sebentar
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=lama, loop=0)


# ------------------------------------------------------ replay satu momen (statis)
WARNA_DILAYANI = "#ffb74d"


def siapkan_replay(fig):
    """Menyiapkan dua area gambar untuk gambar_replay: (area kasir+antrean, area stok)."""
    fig.clear()
    _layout_otomatis(fig)
    ax_kasir, ax_stok = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.25, 1]})
    return ax_kasir, ax_stok


def gambar_replay(ax_kasir, ax_stok, hasil, indeks):
    """Menggambar keadaan toko pada snapshot ke-`indeks`: antrean, kasir, dan stok buku."""
    snap = hasil["snapshots"][indeks]
    p = hasil["parameter"]
    _gambar_kasir(ax_kasir, snap, p["jumlah_kasir"])
    _gambar_stok(ax_stok, hasil, snap, p["batas_restock"])


def _gambar_kasir(ax, snap, kasir):
    from matplotlib.patches import Rectangle

    ax.clear()
    tinggi = max(kasir, 3) * 1.7 + 1.4
    ax.set_xlim(0, 20)
    ax.set_ylim(0, tinggi)
    ax.axis("off")
    ax.set_title(f"Waktu {_jam(snap['t'])}  |  Antrean {snap['antrian']}  |  "
                 f"Kasir sibuk {snap['kasir_sibuk']}/{kasir}", fontsize=11)
    ax.text(0.2, tinggi - 0.3, "ANTREAN", fontsize=9, fontweight="bold", color=ABU, va="center")
    ax.text(14.2, tinggi - 0.3, "KASIR", fontsize=9, fontweight="bold", color=ABU, va="center")

    for i in range(kasir):  # kasir sebanyak kasir_sibuk berwarna oranye
        yc = tinggi - 1.4 - i * 1.7
        sibuk = i < snap["kasir_sibuk"]
        ax.add_patch(Rectangle((14.2, yc - 0.6), 5.5, 1.2, color=ORANYE if sibuk else HIJAU))
        ax.text(14.5, yc, f"Kasir {i + 1}", color="white", fontsize=10, fontweight="bold", va="center")
        ax.text(19.5, yc, "Melayani" if sibuk else "Kosong", color="white", fontsize=9,
                ha="right", va="center")
        if sibuk:
            ax.scatter([13.4], [yc], s=150, color=WARNA_DILAYANI, zorder=3)

    per_baris = 12
    baris_maks = max(1, int((tinggi - 1.4) // 1.0))
    tampil = per_baris * baris_maks
    antre = snap["antrian"]
    for k in range(min(antre, tampil)):  # pelanggan terdepan paling dekat dengan kasir
        ax.scatter([12.4 - (k % per_baris) * 0.95], [tinggi - 1.4 - (k // per_baris) * 1.0],
                   s=120, color=BIRU, zorder=3)
    if antre > tampil:
        ax.text(0.2, 0.3, f"+{antre - tampil} orang lagi", fontsize=10, fontweight="bold", color=BIRU)
    elif antre == 0:
        ax.text(0.2, tinggi - 1.4, "(tidak ada antrean)", fontsize=10, color=ABU, va="center")
    ax.scatter([0.7], [0.2], s=60, color=BIRU)
    ax.text(1.1, 0.2, "Menunggu", fontsize=8, color=ABU, va="center")
    ax.scatter([4.2], [0.2], s=60, color=WARNA_DILAYANI)
    ax.text(4.6, 0.2, "Sedang dilayani", fontsize=8, color=ABU, va="center")


def _gambar_stok(ax, hasil, snap, batas):
    ax.clear()
    judul_buku = hasil["judul_buku"]
    nilai = [snap["stok"][j] for j in judul_buku]
    stok_maks = max(hasil["stok_maks"], batas + 1)
    ax.barh(range(len(judul_buku)), nilai, color=[MERAH if v <= batas else BIRU for v in nilai])
    ax.set_yticks(range(len(judul_buku)))
    ax.set_yticklabels(judul_buku, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, stok_maks * 1.18)
    ax.axvline(batas, color=MERAH, ls=":", lw=1)
    ax.set_title(f"Stok per Buku (garis merah = batas restock {batas})", fontsize=11)
    ax.set_xlabel("Stok")
    for i, v in enumerate(nilai):
        ax.text(v + stok_maks * 0.02, i, str(v), va="center", fontsize=8)