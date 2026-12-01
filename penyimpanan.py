"""Penyimpanan data Litera House ke file JSON.

Yang disimpan: kategori, buku (termasuk stok), dan pelanggan.
File: data_litera.json, di folder yang sama dengan program.

  simpan_data(app)  menulis data aplikasi ke file (aman: tulis ke file sementara dulu)
  muat_data(app)    mengisi data aplikasi dari file; True bila berhasil dimuat

Bila file belum ada, muat_data mengembalikan False (aplikasi memakai data contoh).
Bila file rusak, file diganti namanya menjadi data_litera.json.rusak dan
aplikasi mulai dari data contoh, jadi tidak crash dan data lama tidak terhapus.
Untuk kembali ke data awal, cukup hapus data_litera.json.
"""
import json
import os

from buku import BukuFiksi, BukuNonFiksi
from exceptions import LiteraHouseError
from kategori import Kategori
from pelanggan import Pelanggan

FILE_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_litera.json")
VERSI = 1


def _angka(nilai):
    """Harga 85000.0 disimpan sebagai 85000 agar file mudah dibaca."""
    return int(nilai) if float(nilai).is_integer() else nilai


def simpan_data(app, path=FILE_DATA):
    data = {
        "versi": VERSI,
        "kategori": [
            {"id": k.get_id_kategori(), "nama": k.get_nama_kategori(),
             "deskripsi": k.get_deskripsi()}
            for k in app.daftar_kategori],
        "buku": [
            {"jenis": "fiksi" if isinstance(b, BukuFiksi) else "nonfiksi",
             "kode": b.get_kode_buku(), "judul": b.get_judul(), "penulis": b.get_penulis(),
             "harga": _angka(b.get_harga()), "stok": b.get_stok(),
             "kategori": b.get_kategori().get_id_kategori(),
             "detail": b.get_genre() if isinstance(b, BukuFiksi) else b.get_bidang()}
            for b in app.daftar_buku],
        "pelanggan": [
            {"id": p.get_id_pelanggan(), "nama": p.get_nama(), "hp": p.get_nomor_hp(),
             "alamat": p.get_alamat()}
            for p in app.daftar_pelanggan],
    }
    sementara = path + ".tmp"
    with open(sementara, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(sementara, path)  # penggantian atomik: file lama tidak setengah tertulis


def muat_data(app, path=FILE_DATA):
    if not os.path.exists(path):
        return False
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        return False
    except ValueError:  # JSON rusak
        _amankan_file_rusak(path)
        return False

    kategori, buku, pelanggan = [], [], []
    try:
        for k in data["kategori"]:
            Kategori(k["id"], k["nama"], k["deskripsi"]).tambah_kategori(kategori)
        peta = {k.get_id_kategori(): k for k in kategori}
        for b in data["buku"]:
            kelas = BukuFiksi if b["jenis"] == "fiksi" else BukuNonFiksi
            kelas(b["kode"], b["judul"], b["penulis"], b["harga"], b["stok"],
                  peta[b["kategori"]], b["detail"]).tambah_buku(buku)
        for p in data["pelanggan"]:
            Pelanggan(p["id"], p["nama"], p["hp"], p["alamat"]).tambah_pelanggan(pelanggan)
    except (KeyError, TypeError, ValueError, LiteraHouseError):
        _amankan_file_rusak(path)
        return False

    # isi daftar yang sudah ada (bukan membuat daftar baru) supaya semua tab tetap merujuk daftar yang sama
    app.daftar_kategori[:] = kategori
    app.daftar_buku[:] = buku
    app.daftar_pelanggan[:] = pelanggan
    return True


def _amankan_file_rusak(path):
    try:
        os.replace(path, path + ".rusak")
    except OSError:
        pass