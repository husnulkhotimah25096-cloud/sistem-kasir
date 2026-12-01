"""Simulasi antrean kasir Litera House dengan SimPy.

Pelanggan datang secara acak, mengantre di kasir (simpy.Resource), dilayani,
lalu membayar. Selain itu:
  - Waktu layanan bergantung pada jumlah buku yang dibeli.
  - Transaksi diproses oleh class asli proyek: Transaksi, Buku, Penjualan.
    Bila stok ternyata sudah diambil pelanggan lain saat antre, StokTidakCukupError
    ditangani dan buku itu tidak jadi dibeli.
  - Proses pemantau stok memesan ulang buku yang hampir habis (restock tiba
    setelah jeda tertentu).

Menjalankan dari terminal:
    python simulasi.py                 # ringkasan + jendela grafik
    python simulasi.py --png hasil.png --gif replay.gif --tanpa-tampilan
"""
import argparse
import copy
import math
import random

import simpy

from exceptions import StokTidakCukupError
from penjualan import Penjualan
from transaksi import Transaksi


class SimulasiToko:
    def __init__(self, daftar_buku, daftar_pelanggan=None, jumlah_kasir=2,
                 rata_antar_kedatangan=75.0, durasi=4 * 3600, seed=42,
                 batas_restock=5, jumlah_restock=30, waktu_restock=600.0,
                 interval_catat=30.0, peluang_member=0.4):
        daftar_buku = list(daftar_buku)
        if not daftar_buku:
            raise ValueError("Daftar buku tidak boleh kosong.")
        if jumlah_kasir < 1:
            raise ValueError("Jumlah kasir minimal 1.")
        if rata_antar_kedatangan <= 0:
            raise ValueError("Rata-rata selang kedatangan harus lebih dari 0.")
        if durasi <= 0:
            raise ValueError("Durasi simulasi harus lebih dari 0.")
        if interval_catat <= 0:
            raise ValueError("Interval pencatatan harus lebih dari 0.")

        # Simpan salinan awal: data asli aplikasi tidak pernah diubah oleh simulasi
        self._buku_awal = copy.deepcopy(daftar_buku)
        self._pelanggan_awal = copy.deepcopy(list(daftar_pelanggan or []))
        self.jumlah_kasir = jumlah_kasir
        self.rata_antar_kedatangan = float(rata_antar_kedatangan)
        self.durasi = float(durasi)
        self.seed = seed
        self.batas_restock = batas_restock
        self.jumlah_restock = jumlah_restock
        self.waktu_restock = float(waktu_restock)
        self.interval_catat = float(interval_catat)
        self.peluang_member = peluang_member
        self.penjualan = None  # terisi setelah jalankan()

    # ------------------------------------------------------------ proses SimPy
    def _kedatangan(self):
        """Membangkitkan pelanggan baru selama simulasi berjalan."""
        nomor = 0
        while True:
            yield self.env.timeout(self.rng.expovariate(1.0 / self.rata_antar_kedatangan))
            nomor += 1
            self.datang += 1
            self.env.process(self._pelanggan(nomor))

    def _pelanggan(self, nomor):
        tiba = self.env.now
        tersedia = [b for b in self.buku if b.get_stok() > 0]
        if not tersedia:  # semua rak kosong, pelanggan langsung pulang
            self.pergi_stok_habis += 1
            return
        banyak_judul = min(len(tersedia), self.rng.choice((1, 1, 1, 2, 2, 3)))
        belanja = [(b, self.rng.randint(1, 2)) for b in self.rng.sample(tersedia, banyak_judul)]
        kesabaran = self.rng.uniform(300, 900)

        with self.kasir.request() as antre:
            hasil = yield antre | self.env.timeout(kesabaran)
            if antre not in hasil:  # kesabaran habis sebelum dilayani
                self.pergi_bosan += 1
                return
            self.tunggu.append(self.env.now - tiba)
            mulai = self.env.now
            jumlah_item = sum(jumlah for _, jumlah in belanja)
            yield self.env.timeout(max(15.0, self.rng.gauss(40 + 25 * jumlah_item, 10)))
            self.interval_sibuk.append((mulai, self.env.now))
            self._proses_transaksi(nomor, belanja)

    def _proses_transaksi(self, nomor, belanja):
        """Memakai class asli proyek untuk memproses satu transaksi."""
        pelanggan = None
        if self.pelanggan and self.rng.random() < self.peluang_member:
            pelanggan = self.rng.choice(self.pelanggan)
        trx = Transaksi.buat_transaksi(f"S{nomor:04d}", pelanggan)
        for buku, jumlah in belanja:
            try:
                trx.tambah_detail_transaksi(buku, jumlah)
            except StokTidakCukupError:
                # stok diambil pelanggan lain saat antre: buku ini tidak jadi dibeli
                self.item_gagal += 1
        if not trx.get_daftar_detail():
            trx.batalkan_transaksi()
            self.pergi_stok_habis += 1
            return
        uang = math.ceil(trx.hitung_total() / 50000) * 50000  # dibayar dengan kelipatan 50 ribu
        trx.proses_pembayaran(uang)
        trx.simpan_transaksi(self.penjualan)

    def _pantau_stok(self):
        """Memesan ulang buku yang stoknya di bawah batas (satu pesanan per judul)."""
        while True:
            yield self.env.timeout(60.0)
            for buku in self.buku:
                kode = buku.get_kode_buku()
                if buku.get_stok() <= self.batas_restock and kode not in self.sedang_restock:
                    self.sedang_restock.add(kode)  # set: mencegah pesanan ganda
                    self.env.process(self._restock(buku))

    def _restock(self, buku):
        yield self.env.timeout(self.waktu_restock)
        buku.tambah_stok(self.jumlah_restock)
        self.sedang_restock.discard(buku.get_kode_buku())
        self.log_restock.append((self.env.now, buku.get_judul(), self.jumlah_restock))

    def _pencatat(self):
        while True:
            self._ambil_snapshot()
            yield self.env.timeout(self.interval_catat)

    def _ambil_snapshot(self):
        self.snapshots.append({
            "t": self.env.now,
            "antrian": len(self.kasir.queue),
            "kasir_sibuk": self.kasir.count,
            "stok": {b.get_judul(): b.get_stok() for b in self.buku},
            "pendapatan": self.penjualan.hitung_total_pendapatan(),
            "selesai": self.penjualan.hitung_jumlah_transaksi(),
            "pergi": self.pergi_stok_habis + self.pergi_bosan,
        })

    # ------------------------------------------------------------------ jalankan
    def jalankan(self):
        """Menjalankan satu simulasi penuh. Hasil sama bila seed sama."""
        self.rng = random.Random(self.seed)
        self.env = simpy.Environment()
        self.kasir = simpy.Resource(self.env, capacity=self.jumlah_kasir)
        self.buku = copy.deepcopy(self._buku_awal)
        self.pelanggan = copy.deepcopy(self._pelanggan_awal)
        self.penjualan = Penjualan()

        self.datang = self.pergi_stok_habis = self.pergi_bosan = self.item_gagal = 0
        self.tunggu = []
        self.interval_sibuk = []
        self.snapshots = []
        self.log_restock = []
        self.sedang_restock = set()
        stok_awal = {b.get_judul(): b.get_stok() for b in self.buku}

        self.env.process(self._kedatangan())
        self.env.process(self._pantau_stok())
        self.env.process(self._pencatat())
        self.env.run(until=self.durasi)
        self._ambil_snapshot()  # keadaan akhir

        sibuk = sum(min(selesai, self.durasi) - mulai
                    for mulai, selesai in self.interval_sibuk if mulai < self.durasi)
        laporan = self.penjualan.buat_laporan_penjualan()
        return {
            "parameter": {
                "jumlah_kasir": self.jumlah_kasir,
                "rata_antar_kedatangan": self.rata_antar_kedatangan,
                "durasi": self.durasi, "seed": self.seed,
                "batas_restock": self.batas_restock,
                "jumlah_restock": self.jumlah_restock,
                "waktu_restock": self.waktu_restock,
                "interval_catat": self.interval_catat,
            },
            "jumlah_datang": self.datang,
            "jumlah_selesai": laporan["jumlah_transaksi"],
            "pergi_stok_habis": self.pergi_stok_habis,
            "pergi_bosan": self.pergi_bosan,
            "item_gagal": self.item_gagal,
            "daftar_tunggu": list(self.tunggu),
            "rata_tunggu": sum(self.tunggu) / len(self.tunggu) if self.tunggu else 0.0,
            "tunggu_maks": max(self.tunggu) if self.tunggu else 0.0,
            "utilisasi": sibuk / (self.jumlah_kasir * self.durasi),
            "antrian_maks": max(s["antrian"] for s in self.snapshots),
            "pendapatan": laporan["total_pendapatan"],
            "buku_terjual": laporan["buku_terjual"],
            "buku_terlaris": self.penjualan.buku_terlaris(),
            "pelanggan_unik": laporan["jumlah_pelanggan_unik"],
            "snapshots": self.snapshots,
            "restock": list(self.log_restock),
            "judul_buku": [b.get_judul() for b in self.buku],
            "stok_awal": stok_awal,
            "stok_akhir": {b.get_judul(): b.get_stok() for b in self.buku},
            "stok_maks": max(max(s["stok"].values()) for s in self.snapshots),
        }


def ringkasan_teks(hasil):
    p = hasil["parameter"]
    jam = p["durasi"] / 3600
    terlaris = hasil["buku_terlaris"]
    baris = [
        f"Kasir: {p['jumlah_kasir']}   Durasi: {jam:g} jam   Seed: {p['seed']}",
        f"Pelanggan datang        : {hasil['jumlah_datang']}",
        f"Transaksi selesai       : {hasil['jumlah_selesai']}",
        f"Pergi (stok habis)      : {hasil['pergi_stok_habis']}",
        f"Pergi (antre terlalu lama): {hasil['pergi_bosan']}",
        f"Buku gagal dibeli (stok): {hasil['item_gagal']}",
        f"Rata-rata waktu tunggu  : {hasil['rata_tunggu'] / 60:.1f} menit",
        f"Waktu tunggu terlama    : {hasil['tunggu_maks'] / 60:.1f} menit",
        f"Antrean terpanjang      : {hasil['antrian_maks']} orang",
        f"Utilisasi kasir         : {hasil['utilisasi'] * 100:.0f}%",
        f"Total pendapatan        : Rp{hasil['pendapatan']:,.0f}",
        f"Buku terlaris           : {terlaris[0]} ({terlaris[1]})" if terlaris else "Buku terlaris           : -",
        f"Restock dilakukan       : {len(hasil['restock'])} kali",
    ]
    return "\n".join(baris)


def main():
    from data_contoh import buat_data_contoh

    ap = argparse.ArgumentParser(description="Simulasi antrean kasir Litera House (SimPy)")
    ap.add_argument("--kasir", type=int, default=2, help="jumlah kasir (default 2)")
    ap.add_argument("--antar", type=float, default=75, help="rata-rata selang kedatangan, detik (default 75)")
    ap.add_argument("--jam", type=float, default=4, help="durasi simulasi, jam (default 4)")
    ap.add_argument("--seed", type=int, default=42, help="seed acak (default 42)")
    ap.add_argument("--png", help="simpan dashboard grafik ke file PNG")
    ap.add_argument("--gif", help="simpan animasi replay ke file GIF")
    ap.add_argument("--tanpa-tampilan", action="store_true", help="jangan membuka jendela grafik")
    a = ap.parse_args()

    _, buku, pelanggan = buat_data_contoh()
    sim = SimulasiToko(buku, pelanggan, jumlah_kasir=a.kasir, rata_antar_kedatangan=a.antar,
                       durasi=a.jam * 3600, seed=a.seed)
    hasil = sim.jalankan()
    print(ringkasan_teks(hasil))

    if a.png or a.gif or not a.tanpa_tampilan:
        import visual_simulasi
        if a.png:
            visual_simulasi.simpan_dashboard(hasil, a.png)
            print("Dashboard disimpan:", a.png)
        if a.gif:
            visual_simulasi.simpan_gif(hasil, a.gif)
            print("Animasi disimpan:", a.gif)
        if not a.tanpa_tampilan:
            import matplotlib.pyplot as plt
            visual_simulasi.buat_dashboard(hasil, plt.figure(figsize=(12, 8)))
            plt.show()


if __name__ == "__main__":
    main()