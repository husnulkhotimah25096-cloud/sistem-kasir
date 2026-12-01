"""Data contoh untuk simulasi dan demo Litera House.

Format kode buku: <KATEGORI>-<NOMOR URUT>, misalnya NVL-001 (Novel), SCI-001 (Sains).
Prefix kode sama dengan id kategori, jadi petugas langsung tahu jenis buku dari kodenya.

Dipanggil oleh simulasi.py dan ui.py:
    kategori, buku, pelanggan = buat_data_contoh()
"""

from buku import BukuFiksi, BukuNonFiksi
from kategori import Kategori
from pelanggan import Pelanggan

# (id_kategori = prefix kode, nama_kategori, deskripsi)
_DATA_KATEGORI = [
    ("NVL", "Novel", "Buku cerita panjang"),
    ("SLF", "Pengembangan Diri", "Buku pengembangan kebiasaan dan karakter"),
    ("HIS", "Sejarah", "Buku sejarah dan peradaban"),
    ("SCI", "Sains", "Buku ilmu pengetahuan alam"),
    ("CMP", "Komputer", "Buku pemrograman dan teknologi"),
    ("CHD", "Anak-anak", "Buku bacaan anak"),
]

# (kelas, kode, judul, penulis, harga, stok, id_kategori, genre/bidang)
_DATA_BUKU = [
    (BukuFiksi, "NVL-001", "Laskar Pelangi", "Andrea Hirata", 89000, 30, "NVL", "Drama"),
    (BukuFiksi, "NVL-002", "Bumi Manusia", "Pramoedya Ananta Toer", 110000, 25, "NVL", "Sejarah"),
    (BukuFiksi, "NVL-003", "Laut Bercerita", "Leila S. Chudori", 105000, 20, "NVL", "Sejarah"),
    (BukuFiksi, "NVL-004", "Pulang", "Leila S. Chudori", 98000, 18, "NVL", "Drama"),
    (BukuFiksi, "NVL-005", "Dilan 1990", "Pidi Baiq", 79000, 28, "NVL", "Romansa"),
    (BukuFiksi, "NVL-006", "Negeri 5 Menara", "A. Fuadi", 85000, 22, "NVL", "Inspiratif"),
    (BukuNonFiksi, "SLF-001", "Filosofi Teras", "Henry Manampiring", 98000, 35, "SLF", "Filsafat"),
    (BukuNonFiksi, "SLF-002", "Atomic Habits", "James Clear", 120000, 40, "SLF", "Psikologi"),
    (BukuNonFiksi, "HIS-001", "Sapiens", "Yuval Noah Harari", 150000, 8, "HIS", "Sejarah"),  # stok tipis: memicu restock
    (BukuNonFiksi, "SCI-001", "Cosmos", "Carl Sagan", 135000, 15, "SCI", "Astronomi"),
    (BukuNonFiksi, "CMP-001", "Python Crash Course", "Eric Matthes", 175000, 12, "CMP", "Pemrograman"),
    (BukuFiksi, "CHD-001", "Pangeran Kecil", "Antoine de Saint-Exupery", 65000, 20, "CHD", "Fantasi"),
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
    for kelas, kode, judul, penulis, harga, stok, id_kat, detail in _DATA_BUKU:
        if kode.split("-")[0] != id_kat:  # penjaga: prefix kode harus sama dengan kategori
            raise ValueError(f"Kode {kode} tidak cocok dengan kategori {id_kat}.")
        daftar_buku.append(kelas(kode, judul, penulis, harga, stok, kategori[id_kat], detail))

    daftar_pelanggan = [Pelanggan(*p) for p in _DATA_PELANGGAN]
    return list(kategori.values()), daftar_buku, daftar_pelanggan


if __name__ == "__main__":
    _, buku, pelanggan = buat_data_contoh()
    print(f"{len(buku)} buku dan {len(pelanggan)} pelanggan berhasil dibuat.")
    for b in buku:
        print(f"  {b.get_kode_buku():<8} {b.get_judul():<22} stok {b.get_stok()}")