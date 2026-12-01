"""Data contoh untuk simulasi dan demo Litera House.

Dipanggil oleh simulasi.py:
    _, buku, pelanggan = buat_data_contoh()
"""

from buku import BukuFiksi, BukuNonFiksi
from kategori import Kategori
from pelanggan import Pelanggan

# (id_kategori, nama_kategori, deskripsi)
_DATA_KATEGORI = [
    ("K01", "Fiksi", "Novel dan cerita rekaan"),
    ("K02", "Nonfiksi", "Buku berbasis fakta dan pengetahuan"),
    ("K03", "Pengembangan Diri", "Buku pengembangan kebiasaan dan karakter"),
]

# Buku fiksi: (kode, judul, penulis, harga, stok, id_kategori, genre)
_DATA_FIKSI = [
    ("B001", "Laskar Pelangi", "Andrea Hirata", 89000, 30, "K01", "Drama"),
    ("B002", "Bumi Manusia", "Pramoedya Ananta Toer", 110000, 25, "K01", "Sejarah"),
    ("B003", "Laut Bercerita", "Leila S. Chudori", 105000, 20, "K01", "Sejarah"),
    ("B004", "Pulang", "Leila S. Chudori", 98000, 18, "K01", "Drama"),
    ("B005", "Cantik Itu Luka", "Eka Kurniawan", 115000, 12, "K01", "Realisme Magis"),
    ("B006", "Dilan 1990", "Pidi Baiq", 79000, 28, "K01", "Romansa"),
    ("B007", "Negeri 5 Menara", "A. Fuadi", 85000, 22, "K01", "Inspiratif"),
]

# Buku nonfiksi: (kode, judul, penulis, harga, stok, id_kategori, bidang)
_DATA_NONFIKSI = [
    ("B008", "Filosofi Teras", "Henry Manampiring", 98000, 35, "K03", "Filsafat"),
    ("B009", "Atomic Habits", "James Clear", 120000, 40, "K03", "Psikologi"),
    ("B010", "Sapiens", "Yuval Noah Harari", 150000, 8, "K02", "Sejarah"),  # stok tipis: memicu restock
]

# (id, nama, nomor_hp, alamat)
_DATA_PELANGGAN = [
    ("P001", "Budi Santoso", "081234567801", "Pekalongan"),
    ("P002", "Siti Aminah", "081234567802", "Batang"),
    ("P003", "Agus Prasetyo", "081234567803", "Pekalongan"),
    ("P004", "Dewi Lestari", "081234567804", "Pemalang"),
    ("P005", "Rizky Ramadhan", "081234567805", "Pekalongan"),
    ("P006", "Putri Anggraini", "081234567806", "Kendal"),
    ("P007", "Hendra Wijaya", "081234567807", "Batang"),
    ("P008", "Nur Azizah", "081234567808", "Pekalongan"),
]


def buat_data_contoh():
    """Mengembalikan (daftar_kategori, daftar_buku, daftar_pelanggan).

    Objek dibuat baru setiap dipanggil, jadi aman dipakai berulang kali.
    """
    kategori = {k[0]: Kategori(*k) for k in _DATA_KATEGORI}

    daftar_buku = []
    for kode, judul, penulis, harga, stok, id_kat, genre in _DATA_FIKSI:
        daftar_buku.append(BukuFiksi(kode, judul, penulis, harga, stok, kategori[id_kat], genre))
    for kode, judul, penulis, harga, stok, id_kat, bidang in _DATA_NONFIKSI:
        daftar_buku.append(BukuNonFiksi(kode, judul, penulis, harga, stok, kategori[id_kat], bidang))

    daftar_pelanggan = [Pelanggan(*p) for p in _DATA_PELANGGAN]
    return list(kategori.values()), daftar_buku, daftar_pelanggan


if __name__ == "__main__":
    _, buku, pelanggan = buat_data_contoh()
    print(f"{len(buku)} buku dan {len(pelanggan)} pelanggan berhasil dibuat.")
    for b in buku:
        print(f"  {b.get_kode_buku()}  {b.get_judul():<22} stok {b.get_stok()}")