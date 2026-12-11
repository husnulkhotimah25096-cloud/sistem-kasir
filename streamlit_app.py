import io
import time

import streamlit as st
from matplotlib.figure import Figure

import visual_simulasi
from buku import Buku, BukuFiksi, BukuNonFiksi
from data_contoh import buat_data_contoh
from exceptions import LiteraHouseError, PembayaranKurangError
from kategori import Kategori
from pelanggan import Pelanggan
from penjualan import Penjualan
from simulasi import PengamatSimulasi, SimulasiToko, ringkasan_teks
from transaksi import Transaksi

HIJAU = "#2e7d32"
HIJAU_TUA = "#1b5e20"
MERAH = "#b00020"
ORANYE = "#ef6c00"
BIRU = "#1565c0"
KECEPATAN_LIVE = {"30x": 30, "60x": 60, "120x": 120, "300x": 300}
TICK = 0.25  # detik nyata antar pembaruan tampilan live

st.set_page_config(page_title="Litera House - Bookstore POS", page_icon="📚", layout="wide")


# ------------------------------------------------------------ fungsi bantu
def rupiah(angka):
    return f"Rp{angka:,.0f}"


def format_waktu(detik):
    detik = int(detik)
    return f"{detik // 3600:02d}:{detik % 3600 // 60:02d}:{detik % 60:02d}"


def jenis_buku(buku):
    return "Fiksi" if isinstance(buku, BukuFiksi) else "Non-Fiksi"


def detail_jenis(buku):
    """Genre untuk buku fiksi, bidang untuk buku non-fiksi."""
    return buku.get_genre() if isinstance(buku, BukuFiksi) else buku.get_bidang()


def tampil_tabel(data):
    """Tabel selebar kontainer; aman untuk versi Streamlit lama maupun baru."""
    try:
        st.dataframe(data, hide_index=True, width="stretch")
    except TypeError:
        st.dataframe(data, hide_index=True, use_container_width=True)


def flash(tipe, teks):
    """Pesan yang tetap tampil setelah st.rerun(). tipe: success/error/info/warning."""
    st.session_state["pesan"] = (tipe, teks)


def tampilkan_pesan():
    pesan = st.session_state.pop("pesan", None)
    if pesan:
        getattr(st, pesan[0])(pesan[1])


def coba(fungsi):
    """Menjalankan fungsi; error dari class ditampilkan sebagai pesan, bukan crash."""
    try:
        fungsi()
        return True
    except (LiteraHouseError, ValueError) as e:
        st.error(str(e))
        return False


def init_state():
    ss = st.session_state
    if "kategori" in ss:
        return
    ss.kategori, ss.buku, ss.pelanggan = buat_data_contoh()
    ss.penjualan = Penjualan()
    ss.no_trx = 1
    ss.trx = Transaksi.buat_transaksi("T001")
    ss.struk_terakhir = None
    ss.hasil_sim = None
    ss.png_dashboard = None


def transaksi_baru():
    ss = st.session_state
    ss.no_trx += 1
    ss.trx = Transaksi.buat_transaksi(f"T{ss.no_trx:03d}")


def label_kategori(k):
    return f"{k.get_id_kategori()} - {k.get_nama_kategori()}"


def label_buku(b):
    return f"{b.get_kode_buku()} - {b.get_judul()}"


def label_pelanggan(p):
    return f"{p.get_id_pelanggan()} - {p.get_nama()}"


def peta_kategori():
    """label -> objek Kategori (untuk selectbox)."""
    return {label_kategori(k): k for k in st.session_state.kategori}


# --------------------------------------------------------------------- Kasir
def tab_kasir():
    ss = st.session_state
    trx = ss.trx
    st.caption("Langkah: 1) pilih pelanggan (boleh Umum), 2) pilih buku lalu tambah ke keranjang, "
               "3) cek keranjang, 4) isi uang bayar lalu klik BAYAR.")
    kiri, kanan = st.columns([1, 1.2], gap="large")

    with kiri:
        st.subheader("1. Pilih Pelanggan")
        opsi = {"Umum": None, **{label_pelanggan(p): p for p in ss.pelanggan}}
        pilihan = st.selectbox("Pelanggan", list(opsi), key=f"plg_{trx.get_id_transaksi()}",
                               help="Pilih 'Umum' bila pembeli bukan pelanggan terdaftar.")
        trx.pilih_pelanggan(opsi[pilihan])

        st.subheader("2. Pilih Buku")
        opsi_buku = {label_buku(b): b for b in ss.buku}
        buku = opsi_buku[st.selectbox("Buku", list(opsi_buku), key="kasir_buku")]
        st.caption(f"Harga {rupiah(buku.get_harga())}  |  Stok {buku.get_stok()}")
        jumlah = st.number_input("Jumlah", min_value=1, value=1, step=1, key="kasir_jumlah")
        if st.button("Tambah ke Keranjang", key="btn_tambah_keranjang", type="primary"):
            if coba(lambda: trx.tambah_detail_transaksi(buku, int(jumlah))):
                st.rerun()

    with kanan:
        st.subheader(f"3. Cek Keranjang  -  {trx.get_id_transaksi()}")
        detail = trx.get_daftar_detail()
        if detail:
            tampil_tabel([{"Judul": d.get_buku().get_judul(), "Jumlah": d.get_jumlah(),
                           "Harga": rupiah(d.get_harga_satuan()), "Subtotal": rupiah(d.get_subtotal())}
                          for d in detail])
            c1, c2, c3 = st.columns([2, 1, 1])
            opsi_item = {label_buku(d.get_buku()): d.get_buku() for d in detail}
            item = opsi_item[c1.selectbox("Item", list(opsi_item), key="kasir_item")]
            jumlah_baru = c2.number_input("Jumlah baru", min_value=1, value=1, step=1, key="kasir_jumlah_baru")
            if c3.button("Ubah jumlah", key="btn_ubah_jumlah"):
                if coba(lambda: trx.ubah_jumlah_detail(item, int(jumlah_baru))):
                    st.rerun()
            if c3.button("Hapus item", key="btn_hapus_item"):
                if coba(lambda: trx.hapus_detail_transaksi(item)):
                    st.rerun()
        else:
            st.info("Keranjang masih kosong. Pilih buku di sebelah kiri, lalu klik 'Tambah ke Keranjang'.")

        st.subheader("4. Pembayaran")
        st.markdown(f"<h2 style='margin:0'>Total: {rupiah(trx.hitung_total())}</h2>",
                    unsafe_allow_html=True)
        uang = st.number_input("Uang bayar (Rp)", min_value=0, value=0, step=5000,
                               key=f"uang_{trx.get_id_transaksi()}")
        if uang > 0 and detail:
            try:
                kembalian = trx.hitung_kembalian(int(uang))
                st.markdown(f"<h3 style='margin:0;color:{HIJAU}'>Kembalian: {rupiah(kembalian)}</h3>",
                            unsafe_allow_html=True)
            except PembayaranKurangError as e:
                st.markdown(f"<h3 style='margin:0;color:{MERAH}'>Kurang: "
                            f"{rupiah(e.total - e.dibayar)}</h3>", unsafe_allow_html=True)

        b1, b2 = st.columns(2)
        if b1.button("BAYAR", key="btn_bayar", type="primary", disabled=not detail):
            def aksi():
                trx.proses_pembayaran(int(uang))
                trx.simpan_transaksi(ss.penjualan)
            if coba(aksi):
                ss.struk_terakhir = trx.cetak_struk()
                flash("success", f"Transaksi {trx.get_id_transaksi()} selesai. "
                                 f"Kembalian {rupiah(trx.get_kembalian())}.")
                transaksi_baru()
                st.rerun()
        if b2.button("Batalkan Transaksi", key="btn_batalkan"):
            if detail and not coba(trx.batalkan_transaksi):
                return
            transaksi_baru()
            st.rerun()

    if ss.struk_terakhir:
        st.subheader("Struk Terakhir")
        st.code(ss.struk_terakhir, language=None)


# ---------------------------------------------------------------------- Buku
def tab_buku():
    ss = st.session_state
    st.caption("Cari buku di kolom pencarian. Untuk menambah buku, pakai form kiri; "
               "untuk mengubah, menghapus, atau menambah stok, pilih buku di form kanan.")
    cari = st.text_input("Cari buku (judul / kode)", key="cari_buku")
    data = Buku.cari_buku(ss.buku, cari.strip()) if cari.strip() else ss.buku
    tampil_tabel([{"Kode": b.get_kode_buku(), "Judul": b.get_judul(), "Penulis": b.get_penulis(),
                   "Jenis": jenis_buku(b), "Genre/Bidang": detail_jenis(b),
                   "Kategori": b.get_kategori().get_nama_kategori(),
                   "Harga": rupiah(b.get_harga()), "Stok": b.get_stok()} for b in data])
    st.caption("Buku dengan stok 0 tidak dapat dijual.")

    kiri, kanan = st.columns(2, gap="large")
    with kiri:
        st.subheader("Tambah Buku")
        if not ss.kategori:
            st.info("Tambahkan kategori dulu di tab Kategori.")
        else:
            with st.form("form_tambah_buku", clear_on_submit=True):
                kode = st.text_input("Kode buku")
                judul = st.text_input("Judul")
                penulis = st.text_input("Penulis")
                harga = st.number_input("Harga (Rp)", min_value=0, value=0, step=1000)
                stok = st.number_input("Stok", min_value=0, value=0, step=1)
                opsi_kat = peta_kategori()
                kat = st.selectbox("Kategori", list(opsi_kat))
                jenis = st.selectbox("Jenis", ["Fiksi", "Non-Fiksi"])
                extra = st.text_input("Genre (fiksi) / Bidang (non-fiksi)")
                if st.form_submit_button("Tambah Buku"):
                    def aksi():
                        if not kode.strip() or not extra.strip():
                            raise ValueError("Kode buku dan genre/bidang tidak boleh kosong.")
                        kelas = BukuFiksi if jenis == "Fiksi" else BukuNonFiksi
                        kelas(kode.strip(), judul, penulis, int(harga), int(stok), opsi_kat[kat],
                              extra.strip()).tambah_buku(ss.buku)
                    if coba(aksi):
                        flash("success", "Buku ditambahkan.")
                        st.rerun()

    with kanan:
        st.subheader("Ubah / Hapus / Tambah Stok")
        if not ss.buku:
            st.info("Belum ada buku.")
            return
        opsi_pilih = {label_buku(b): b for b in ss.buku}
        buku = opsi_pilih[st.selectbox("Pilih buku", list(opsi_pilih), key="pilih_buku")]
        kode_pilih = buku.get_kode_buku()
        with st.form(f"form_ubah_{kode_pilih}"):
            judul = st.text_input("Judul", value=buku.get_judul())
            penulis = st.text_input("Penulis", value=buku.get_penulis())
            harga = st.number_input("Harga (Rp)", min_value=0, value=int(buku.get_harga()), step=1000)
            stok = st.number_input("Stok", min_value=0, value=buku.get_stok(), step=1)
            opsi_kat = peta_kategori()
            kat = st.selectbox("Kategori", list(opsi_kat),
                               index=list(opsi_kat).index(label_kategori(buku.get_kategori())))
            if st.form_submit_button("Simpan Perubahan"):
                def aksi():
                    # Validasi dulu lewat objek sementara agar tidak terjadi perubahan setengah jalan
                    BukuFiksi(kode_pilih, judul, penulis, int(harga), int(stok), opsi_kat[kat], "-")
                    buku.edit_buku(judul=judul, penulis=penulis, harga=int(harga), stok=int(stok),
                                   kategori=opsi_kat[kat])
                if coba(aksi):
                    flash("success", "Buku diperbarui.")
                    st.rerun()

        c1, c2 = st.columns(2)
        tambah = c1.number_input("Tambah stok sebanyak", min_value=1, value=10, step=1,
                                 key=f"stok_{kode_pilih}")
        if c1.button("Tambah Stok", key="btn_tambah_stok"):
            if coba(lambda: buku.tambah_stok(int(tambah))):
                flash("success", f"Stok '{buku.get_judul()}' bertambah {int(tambah)}.")
                st.rerun()
        yakin = c2.checkbox("Ya, hapus buku ini", key=f"yakin_hapus_{kode_pilih}")
        if c2.button("Hapus Buku", key="btn_hapus_buku", disabled=not yakin):
            if coba(lambda: buku.hapus_buku(ss.buku)):
                flash("success", "Buku dihapus.")
                st.rerun()


# ------------------------------------------------------------------ Kategori
def tab_kategori():
    ss = st.session_state
    st.caption("Tambah kategori lewat form kiri. Untuk mengubah atau menghapus, pilih kategori di form kanan. "
               "Kategori yang masih dipakai buku tidak bisa dihapus.")
    tampil_tabel([{"ID": k.get_id_kategori(), "Nama": k.get_nama_kategori(), "Deskripsi": k.get_deskripsi()}
                  for k in ss.kategori])
    kiri, kanan = st.columns(2, gap="large")
    with kiri:
        st.subheader("Tambah Kategori")
        with st.form("form_tambah_kategori", clear_on_submit=True):
            id_k = st.text_input("ID kategori")
            nama = st.text_input("Nama kategori")
            desk = st.text_input("Deskripsi")
            if st.form_submit_button("Tambah Kategori"):
                def aksi():
                    if not id_k.strip():
                        raise ValueError("ID kategori tidak boleh kosong.")
                    Kategori(id_k.strip(), nama, desk).tambah_kategori(ss.kategori)
                if coba(aksi):
                    flash("success", "Kategori ditambahkan.")
                    st.rerun()
    with kanan:
        st.subheader("Ubah / Hapus Kategori")
        if not ss.kategori:
            st.info("Belum ada kategori.")
            return
        opsi_kat = peta_kategori()
        kat = opsi_kat[st.selectbox("Pilih kategori", list(opsi_kat), key="pilih_kategori")]
        pilih = kat.get_id_kategori()
        with st.form(f"form_ubah_kategori_{pilih}"):
            nama = st.text_input("Nama kategori", value=kat.get_nama_kategori())
            desk = st.text_input("Deskripsi", value=kat.get_deskripsi())
            if st.form_submit_button("Simpan Perubahan"):
                if coba(lambda: kat.edit_kategori(nama, desk)):
                    flash("success", "Kategori diperbarui.")
                    st.rerun()
        yakin = st.checkbox("Ya, hapus kategori ini", key=f"yakin_hapus_kat_{pilih}")
        if st.button("Hapus Kategori", key="btn_hapus_kategori", disabled=not yakin):
            if coba(lambda: kat.hapus_kategori(ss.kategori, ss.buku)):
                flash("success", "Kategori dihapus.")
                st.rerun()


# ----------------------------------------------------------------- Pelanggan
def tab_pelanggan():
    ss = st.session_state
    st.caption("Tambah pelanggan lewat form kiri. Untuk mengubah, menghapus, atau melihat riwayat "
               "pembelian, pilih pelanggan di form kanan.")
    tampil_tabel([{"ID": p.get_id_pelanggan(), "Nama": p.get_nama(), "Nomor HP": p.get_nomor_hp(),
                   "Alamat": p.get_alamat(), "Transaksi": len(p.lihat_riwayat_pembelian())}
                  for p in ss.pelanggan])
    kiri, kanan = st.columns(2, gap="large")
    with kiri:
        st.subheader("Tambah Pelanggan")
        with st.form("form_tambah_pelanggan", clear_on_submit=True):
            id_p = st.text_input("ID pelanggan")
            nama = st.text_input("Nama")
            hp = st.text_input("Nomor HP")
            alamat = st.text_input("Alamat")
            if st.form_submit_button("Tambah Pelanggan"):
                def aksi():
                    if not id_p.strip():
                        raise ValueError("ID pelanggan tidak boleh kosong.")
                    Pelanggan(id_p.strip(), nama, hp, alamat).tambah_pelanggan(ss.pelanggan)
                if coba(aksi):
                    flash("success", "Pelanggan ditambahkan.")
                    st.rerun()
    with kanan:
        st.subheader("Ubah / Hapus / Riwayat")
        if not ss.pelanggan:
            st.info("Belum ada pelanggan.")
            return
        opsi_plg = {label_pelanggan(x): x for x in ss.pelanggan}
        p = opsi_plg[st.selectbox("Pilih pelanggan", list(opsi_plg), key="pilih_pelanggan")]
        pilih = p.get_id_pelanggan()
        with st.form(f"form_ubah_pelanggan_{pilih}"):
            nama = st.text_input("Nama", value=p.get_nama())
            hp = st.text_input("Nomor HP", value=p.get_nomor_hp())
            alamat = st.text_input("Alamat", value=p.get_alamat())
            if st.form_submit_button("Simpan Perubahan"):
                def aksi():
                    # Validasi dulu lewat objek sementara agar tidak terjadi perubahan setengah jalan
                    Pelanggan(pilih, nama, hp, alamat)
                    p.edit_nama_pelanggan(nama)
                    p.edit_nomor_hp(hp)
                    p.edit_alamat(alamat)
                if coba(aksi):
                    flash("success", "Data pelanggan diperbarui.")
                    st.rerun()
        yakin = st.checkbox("Ya, hapus pelanggan ini", key=f"yakin_hapus_plg_{pilih}")
        if st.button("Hapus Pelanggan", key="btn_hapus_pelanggan", disabled=not yakin):
            if coba(lambda: p.hapus_pelanggan(ss.pelanggan)):
                flash("success", "Pelanggan dihapus.")
                st.rerun()
        with st.expander("Riwayat pembelian"):
            riwayat = p.lihat_riwayat_pembelian()
            if not riwayat:
                st.write("Belum ada riwayat pembelian.")
            for r in riwayat:
                st.write(f"**{r['id_transaksi']}** | {r['waktu']} | {rupiah(r['total'])}")
                for item in r["item"]:
                    st.write(f"- {item['judul']} x{item['jumlah']}")


# ------------------------------------------------------------------- Laporan
def tab_laporan():
    pj = st.session_state.penjualan
    st.caption("Ringkasan penjualan tampil otomatis. Pilih transaksi di kanan bawah untuk melihat struknya.")
    laporan = pj.buat_laporan_penjualan()
    terlaris = pj.buku_terlaris()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Jumlah transaksi", laporan["jumlah_transaksi"])
    m2.metric("Total pendapatan", rupiah(laporan["total_pendapatan"]))
    m3.metric("Pelanggan unik", laporan["jumlah_pelanggan_unik"])
    m4.metric("Buku terlaris", f"{terlaris[0]} ({terlaris[1]})" if terlaris else "-")
    kiri, kanan = st.columns(2, gap="large")
    with kiri:
        st.subheader("Laporan Penjualan")
        st.code(pj.cetak_laporan(), language=None)
    with kanan:
        st.subheader("Riwayat Penjualan")
        daftar = pj.get_daftar_penjualan()
        if not daftar:
            st.info("Belum ada transaksi. Lakukan penjualan di tab Kasir.")
            return
        for baris in pj.tampilkan_riwayat_penjualan():
            st.text(baris)
        pilih = st.selectbox("Lihat struk", [t.get_id_transaksi() for t in daftar], key="laporan_struk")
        st.code(next(t for t in daftar if t.get_id_transaksi() == pilih).cetak_struk(), language=None)


# ------------------------------------------------------------------ Simulasi
class PengamatStreamlit(PengamatSimulasi):
    """Menyimpan keadaan layar tiap kasir selama simulasi; digambar ulang tiap tick."""

    def __init__(self, jumlah_kasir):
        self.layar = {k: self._kosong() for k in range(1, jumlah_kasir + 1)}
        self.antrean = {}
        self.log = []
        self.struk = ""

    @staticmethod
    def _kosong(status="KOSONG"):
        return {"status": status, "warna": HIJAU, "info": "Menunggu pelanggan", "baris": [],
                "total": 0, "bayar": ""}

    def _catat(self, t, teks):
        self.log.append(f"[{format_waktu(t)}] {teks}")
        del self.log[:-14]  # simpan 14 baris terakhir

    def _isi(self, kasir, trx):
        self.layar[kasir]["baris"] = [
            {"Judul": d.get_buku().get_judul(), "Jml": d.get_jumlah(), "Subtotal": rupiah(d.get_subtotal())}
            for d in trx.get_daftar_detail()]
        self.layar[kasir]["total"] = trx.hitung_total()

    def pelanggan_tiba(self, t, nomor, jumlah_judul):
        self.antrean[nomor] = f"#{nomor:03d} ({jumlah_judul} judul)"
        self._catat(t, f"Pelanggan #{nomor:03d} tiba ({jumlah_judul} judul)")

    def pelanggan_pergi(self, t, nomor, alasan):
        self.antrean.pop(nomor, None)
        self._catat(t, f"Pelanggan #{nomor:03d} pergi: {alasan}")

    def mulai_dilayani(self, t, kasir, nomor, trx, nama_pelanggan):
        self.antrean.pop(nomor, None)
        self.layar[kasir] = dict(self._kosong("MELAYANI"), warna=ORANYE,
                                 info=f"#{nomor:03d} - {nama_pelanggan} ({trx.get_id_transaksi()})")
        self._catat(t, f"Kasir {kasir} melayani #{nomor:03d}")

    def buku_dipindai(self, t, kasir, trx, buku, jumlah):
        self._isi(kasir, trx)
        self._catat(t, f"Kasir {kasir}: {buku.get_judul()} x{jumlah}")

    def buku_gagal(self, t, kasir, trx, buku):
        self._isi(kasir, trx)
        self._catat(t, f"Kasir {kasir}: {buku.get_judul()} stok habis")

    def pembayaran(self, t, kasir, trx, total, uang, kembalian):
        self._isi(kasir, trx)
        self.layar[kasir].update(status="PEMBAYARAN", warna=BIRU,
                                 bayar=f"Bayar {rupiah(uang)} | Kembalian {rupiah(kembalian)}")
        self._catat(t, f"Kasir {kasir}: {trx.get_id_transaksi()} dibayar {rupiah(total)}")

    def transaksi_selesai(self, t, kasir, trx):
        self.layar[kasir].update(status="SELESAI - STRUK DICETAK", warna=HIJAU_TUA)
        self.struk = trx.cetak_struk()

    def transaksi_batal(self, t, kasir, trx):
        self.layar[kasir] = self._kosong("DIBATALKAN")
        self._catat(t, f"Kasir {kasir}: {trx.get_id_transaksi()} dibatalkan (stok habis)")

    def restock_tiba(self, t, judul, jumlah):
        self._catat(t, f"Restock tiba: {judul} +{jumlah}")


def gambar_live(sim, pengamat, ph_status, ph_kasir, ph_bawah):
    ph_status.markdown(
        f"**Waktu {format_waktu(sim.sekarang)}**  |  Datang {sim.datang}  |  "
        f"Selesai {sim.penjualan.hitung_jumlah_transaksi()}  |  Antre {len(pengamat.antrean)}")
    with ph_kasir.container():
        for kolom, (nomor, layar) in zip(st.columns(len(pengamat.layar)), pengamat.layar.items()):
            with kolom:
                st.markdown(f"**Kasir {nomor}**")
                st.markdown(
                    f'<div style="background:{layar["warna"]};color:white;padding:4px 10px;'
                    f'border-radius:4px;font-weight:bold">{layar["status"]}</div>',
                    unsafe_allow_html=True)
                st.caption(layar["info"])
                if layar["baris"]:
                    st.table(layar["baris"])
                else:
                    st.caption("(keranjang kosong)")
                st.markdown(f"**Total: {rupiah(layar['total'])}**")
                if layar["bayar"]:
                    st.caption(layar["bayar"])
    with ph_bawah.container():
        a, b, c, d = st.columns([1, 1, 2, 1.5])
        a.markdown("**Antrean**")
        a.text("\n".join(list(pengamat.antrean.values())[:10]) or "(kosong)")
        b.markdown("**Stok buku**")
        b.table([{"Judul": x.get_judul(), "Stok": x.get_stok()} for x in sim.buku])
        c.markdown("**Aktivitas**")
        c.code("\n".join(pengamat.log) or "-", language=None)
        d.markdown("**Struk terakhir**")
        d.code(pengamat.struk or "-", language=None)


def simpan_hasil(hasil):
    ss = st.session_state
    ss.hasil_sim = hasil
    fig = Figure(figsize=(12, 8.6))
    visual_simulasi.buat_dashboard(hasil, fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    ss.png_dashboard = buf.getvalue()


def tab_simulasi():
    ss = st.session_state
    st.caption("Simulasi ini menggambarkan antrean pembeli di kasir: pelanggan datang, mengantre, "
               "dilayani, lalu membayar. Dipakai untuk melihat berapa kasir yang dibutuhkan saat toko ramai. "
               "Simulasi memakai SimPy dan class asli proyek pada salinan data, jadi stok asli "
               "di tab Buku tidak berubah.")
    k1, k2, k3, k4 = st.columns(4)
    kasir = k1.number_input("Jumlah kasir", 1, 10, 2, key="sim_kasir",
                            help="Makin banyak kasir, antrean makin pendek.")
    antar = k2.number_input("Pelanggan datang tiap (detik)", 5, 600, 75, key="sim_antar",
                            help="Angka kecil = toko lebih ramai.")
    jam = k3.number_input("Durasi simulasi (jam)", 1, 24, 4, key="sim_jam",
                          help="Berapa lama waktu toko yang disimulasikan.")
    seed = k4.number_input("Seed acak", 0, 999999, 42, key="sim_seed",
                           help="Seed sama menghasilkan hasil yang sama.")
    b1, b2, b3 = st.columns([1.3, 1, 1])
    kecepatan = b3.selectbox("Kecepatan live (detik simulasi per detik nyata)", list(KECEPATAN_LIVE),
                             index=2, key="sim_kecepatan")
    live = b1.button("Mulai Simulasi Live (1-4 kasir)", key="btn_sim_live", type="primary")
    cepat = b2.button("Hitung Cepat (tanpa animasi)", key="btn_sim_cepat")

    def buat_simulasi():
        try:
            return SimulasiToko(ss.buku, ss.pelanggan, jumlah_kasir=int(kasir),
                                rata_antar_kedatangan=float(antar), durasi=int(jam) * 3600, seed=int(seed))
        except (LiteraHouseError, ValueError) as e:
            st.error(str(e))
            return None

    if live:
        if int(kasir) > 4:
            st.error("Tampilan live mendukung 1 sampai 4 kasir. Gunakan 'Hitung Cepat' untuk lebih dari 4.")
        else:
            sim = buat_simulasi()
            if sim is not None:
                pengamat = PengamatStreamlit(sim.jumlah_kasir)
                sim.mulai(pengamat)
                st.markdown("#### Tampilan Kasir (Live)")
                ph_status, ph_kasir, ph_bawah = st.empty(), st.empty(), st.empty()
                langkah = KECEPATAN_LIVE[kecepatan] * TICK
                while not sim.selesai:
                    sim.maju(sim.sekarang + langkah)
                    gambar_live(sim, pengamat, ph_status, ph_kasir, ph_bawah)
                    time.sleep(TICK)
                simpan_hasil(sim.hasil())
                st.success("Simulasi selesai. Ringkasan dan grafik ada di bawah.")
    elif cepat:
        sim = buat_simulasi()
        if sim is not None:
            simpan_hasil(sim.jalankan())

    hasil = ss.hasil_sim
    if hasil is None:
        st.info("Klik 'Mulai Simulasi Live' untuk melihat kasir bergerak, "
                "atau 'Hitung Cepat' untuk hasil langsung.")
        return

    st.markdown("---")
    st.subheader("Hasil Simulasi")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Transaksi selesai", hasil["jumlah_selesai"])
    m2.metric("Rata-rata waktu tunggu", f"{hasil['rata_tunggu'] / 60:.1f} menit")
    m3.metric("Utilisasi kasir", f"{hasil['utilisasi'] * 100:.0f}%")
    m4.metric("Antrean terpanjang", f"{hasil['antrian_maks']} orang")
    t_graf, t_replay, t_ring = st.tabs(["Grafik Statistik", "Replay Toko", "Ringkasan"])
    with t_graf:
        st.image(ss.png_dashboard)
        st.download_button("Unduh grafik (PNG)", ss.png_dashboard, "simulasi-litera-house.png",
                           "image/png", key="unduh_grafik")
    with t_replay:
        snapshot = hasil["snapshots"]
        idx = st.slider("Waktu simulasi (geser)", 0, len(snapshot) - 1, 0, key="sim_slider")
        fig = Figure(figsize=(11, 5))
        ax_kasir, ax_stok = visual_simulasi.siapkan_replay(fig)
        visual_simulasi.gambar_replay(ax_kasir, ax_stok, hasil, idx)
        st.pyplot(fig)
    with t_ring:
        st.code(ringkasan_teks(hasil), language=None)


# ---------------------------------------------------------------------- Utama
def main():
    init_state()
    st.title("📚 Litera House - Bookstore POS")
    tampilkan_pesan()
    with st.expander("Cara memakai aplikasi", expanded=False):
        st.markdown("1. **Kasir**: pilih pelanggan, pilih buku, tambah ke keranjang, isi uang bayar, klik BAYAR.\n"
                    "2. **Buku / Kategori / Pelanggan**: kelola data master.\n"
                    "3. **Laporan**: lihat hasil penjualan.\n"
                    "4. **Simulasi**: coba antrean kasir dengan SimPy.")
    tabs = st.tabs(["Kasir", "Buku", "Kategori", "Pelanggan", "Laporan", "Simulasi (SimPy)"])
    for tab, isi in zip(tabs, (tab_kasir, tab_buku, tab_kategori, tab_pelanggan, tab_laporan, tab_simulasi)):
        with tab:
            isi()


main()