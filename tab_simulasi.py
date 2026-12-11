"""Tab Simulasi untuk aplikasi Litera House.

Menjalankan SimulasiToko (SimPy) memakai data buku dan pelanggan dari aplikasi,
lalu menampilkan:
  - animasi antrean kasir di dalam jendela aplikasi (Canvas Tkinter),
  - dashboard grafik (matplotlib) yang tertanam di tab,
  - ringkasan hasil dalam bentuk teks.

Data asli aplikasi tidak diubah: SimulasiToko bekerja pada salinan.

Pemasangan di ui.py (dua baris):
    from tab_simulasi import TabSimulasi                  # bagian import
    "Simulasi": TabSimulasi(self.notebook, self),          # di dalam self.tab = {...}
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

WARNA_JUDUL = "#1f3a5f"
WARNA_HABIS = "#b00020"
WARNA_SIBUK = "#ef6c00"
WARNA_KOSONG = "#2e7d32"
WARNA_ANTRE = "#1f3a5f"
WARNA_DILAYANI = "#ffb74d"
WARNA_TEKS_REDUP = "#666666"

# nama kecepatan -> jumlah frame (satu frame = 30 detik waktu simulasi) per langkah animasi
KECEPATAN = {"Lambat": 1, "Normal": 3, "Cepat": 8, "Sangat cepat": 20}
JEDA_MS = 50


def rupiah(angka):
    return f"Rp{angka:,.0f}"


def format_jam(detik):
    d = int(detik)
    return f"{d // 3600:02d}:{d % 3600 // 60:02d}:{d % 60:02d}"


def baca_angka(teks, nama, tipe=int, minimum=None, maksimum=None):
    """Mengubah isi kolom menjadi angka, dengan pesan error yang mudah dipahami."""
    try:
        nilai = tipe(str(teks).strip().replace(",", "."))
    except ValueError:
        contoh = "bilangan bulat" if tipe is int else "angka"
        raise ValueError(f"{nama} harus berupa {contoh}.") from None
    if minimum is not None and nilai < minimum:
        raise ValueError(f"{nama} minimal {minimum}.")
    if maksimum is not None and nilai > maksimum:
        raise ValueError(f"{nama} maksimal {maksimum}.")
    return nilai


class TabSimulasi(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app = app
        self.hasil = None
        self.frame = 0
        self.sedang_putar = False
        self._job = None
        self._abaikan_geser = False

        # ------------------------------------------------------------ kolom kiri
        kiri = ttk.Frame(self)
        kiri.pack(side="left", fill="y", padx=(0, 10))

        ttk.Label(kiri, wraplength=300, justify="left", foreground=WARNA_TEKS_REDUP,
                  text="Simulasi ini menggambarkan antrean pembeli di kasir: pelanggan datang, "
                       "mengantre, dilayani, lalu membayar. Gunakan untuk melihat berapa kasir "
                       "yang dibutuhkan saat toko ramai.").pack(fill="x", pady=(0, 8))

        param = ttk.LabelFrame(kiri, text="Parameter Simulasi", padding=10)
        param.pack(fill="x")
        self.v_kasir = tk.StringVar(value="2")
        self.v_antar = tk.StringVar(value="75")
        self.v_jam = tk.StringVar(value="4")
        self.v_seed = tk.StringVar(value="42")
        baris = (("Jumlah kasir (1-8)", self.v_kasir, 1, 8, 1),
                 ("Pelanggan datang tiap (detik)", self.v_antar, 10, 600, 5),
                 ("Lama simulasi (jam)", self.v_jam, 1, 12, 1),
                 ("Angka acak / seed", self.v_seed, 0, 99999, 1))
        for i, (teks, var, awal, akhir, langkah) in enumerate(baris):
            ttk.Label(param, text=teks).grid(row=i, column=0, sticky="w", padx=(0, 8), pady=3)
            ttk.Spinbox(param, from_=awal, to=akhir, increment=langkah, textvariable=var,
                        width=8).grid(row=i, column=1, sticky="e", pady=3)
        ttk.Label(param, text="Angka detik lebih kecil = toko lebih ramai.\nSeed sama = hasil selalu sama.",
                  foreground=WARNA_TEKS_REDUP).grid(row=4, column=0, columnspan=2, sticky="w",
                                                    pady=(6, 0))
        ttk.Button(param, text="Jalankan Simulasi", command=self.jalankan).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.v_info = tk.StringVar()
        ttk.Label(param, textvariable=self.v_info, foreground=WARNA_TEKS_REDUP,
                  wraplength=260).grid(row=6, column=0, columnspan=2, sticky="w", pady=(8, 0))

        ringkas = ttk.LabelFrame(kiri, text="Ringkasan Hasil", padding=8)
        ringkas.pack(fill="both", expand=True, pady=(8, 0))
        self.teks = tk.Text(ringkas, width=40, height=14, font=("Courier New", 9),
                            state="disabled", wrap="none")
        self.teks.pack(fill="both", expand=True)
        simpan = ttk.Frame(ringkas)
        simpan.pack(fill="x", pady=(8, 0))
        ttk.Button(simpan, text="Simpan Grafik (PNG)", command=self.simpan_png).pack(
            side="left", padx=(0, 6))
        ttk.Button(simpan, text="Simpan Animasi (GIF)", command=self.simpan_gif).pack(side="left")

        # ----------------------------------------------------------- kolom kanan
        kanan = ttk.Notebook(self)
        kanan.pack(side="left", fill="both", expand=True)

        tab_anim = ttk.Frame(kanan, padding=6)
        kanan.add(tab_anim, text="Animasi Antrean")
        self.canvas = tk.Canvas(tab_anim, background="#f7f9fc", highlightthickness=1,
                                highlightbackground="#c5cdd8")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.gambar())

        kontrol = ttk.Frame(tab_anim)
        kontrol.pack(fill="x", pady=(8, 0))
        self.btn_putar = ttk.Button(kontrol, text="Putar", width=8, command=self.toggle_putar)
        self.btn_putar.pack(side="left")
        ttk.Button(kontrol, text="Ulang", width=8, command=self.ulang).pack(side="left", padx=(6, 12))
        self.slider = ttk.Scale(kontrol, from_=0, to=1, orient="horizontal", command=self._geser)
        self.slider.pack(side="left", fill="x", expand=True)
        ttk.Label(kontrol, text="Kecepatan:").pack(side="left", padx=(12, 4))
        self.v_kecepatan = tk.StringVar(value="Normal")
        ttk.Combobox(kontrol, textvariable=self.v_kecepatan, values=list(KECEPATAN),
                     state="readonly", width=12).pack(side="left")

        self.v_stat = tk.StringVar(value="")
        ttk.Label(tab_anim, textvariable=self.v_stat, foreground=WARNA_JUDUL,
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 0))

        self.bingkai_grafik = ttk.Frame(kanan, padding=6)
        kanan.add(self.bingkai_grafik, text="Grafik")
        ttk.Label(self.bingkai_grafik, text="Grafik muncul setelah simulasi dijalankan.",
                  foreground=WARNA_TEKS_REDUP).pack(pady=40)

        self.bind("<Destroy>", self._saat_hancur)
        self.refresh()

    # ----------------------------------------------------------------- siklus UI
    def refresh(self):
        """Dipanggil aplikasi saat tab dibuka atau data berubah."""
        self.v_info.set(f"Data dari aplikasi: {len(self.app.daftar_buku)} buku, "
                        f"{len(self.app.daftar_pelanggan)} pelanggan. "
                        "Data asli tidak diubah oleh simulasi.")

    def _saat_hancur(self, event):
        if event.widget is self:
            self._batalkan_job()

    def _batalkan_job(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    # ------------------------------------------------------------------ simulasi
    def jalankan(self):
        try:
            from simulasi import SimulasiToko, ringkasan_teks
        except ImportError as e:
            messagebox.showerror(
                "Pustaka belum terpasang",
                f"{e}\n\nJalankan di terminal:\npython -m pip install simpy matplotlib pillow")
            return

        hasil = {}

        def aksi():
            kasir = baca_angka(self.v_kasir.get(), "Jumlah kasir", int, 1, 8)
            antar = baca_angka(self.v_antar.get(), "Selang kedatangan", float, 1)
            jam = baca_angka(self.v_jam.get(), "Lama simulasi", float, 0.1, 24)
            seed = baca_angka(self.v_seed.get(), "Angka acak (seed)", int, 0)
            sim = SimulasiToko(self.app.daftar_buku, self.app.daftar_pelanggan,
                               jumlah_kasir=kasir, rata_antar_kedatangan=antar,
                               durasi=jam * 3600, seed=seed)
            hasil["isi"] = sim.jalankan()
            hasil["teks"] = ringkasan_teks(hasil["isi"])

        self._jeda()
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            berhasil = self.app.coba(aksi)
        finally:
            self.config(cursor="")
        if not berhasil:
            return

        self.hasil = hasil["isi"]
        self._tulis_ringkasan(hasil["teks"])
        self._buat_grafik()
        self.slider.config(to=len(self.hasil["snapshots"]) - 1)
        self._set_frame(0)
        self.app.status("Simulasi selesai dijalankan.")
        self._mulai_putar()

    def _tulis_ringkasan(self, isi):
        self.teks.config(state="normal")
        self.teks.delete("1.0", "end")
        self.teks.insert("1.0", isi)
        self.teks.config(state="disabled")

    def _buat_grafik(self):
        for widget in self.bingkai_grafik.winfo_children():
            widget.destroy()
        try:
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
            from matplotlib.figure import Figure
            import visual_simulasi

            fig = Figure(figsize=(9, 6), dpi=100)
            visual_simulasi.buat_dashboard(self.hasil, fig)
            kanvas = FigureCanvasTkAgg(fig, master=self.bingkai_grafik)
            bar = NavigationToolbar2Tk(kanvas, self.bingkai_grafik, pack_toolbar=False)
            bar.pack(side="bottom", fill="x")
            kanvas.get_tk_widget().pack(side="top", fill="both", expand=True)
            kanvas.draw_idle()
        except Exception as e:  # grafik gagal tidak boleh mematikan animasi
            ttk.Label(self.bingkai_grafik, foreground=WARNA_HABIS, wraplength=500,
                      text=f"Grafik tidak dapat ditampilkan:\n{e}").pack(pady=40)

    # ------------------------------------------------------------------ animasi
    def toggle_putar(self):
        if not self.hasil:
            messagebox.showinfo("Belum ada simulasi", "Klik 'Jalankan Simulasi' dulu.")
            return
        if self.sedang_putar:
            self._jeda()
        else:
            if self.frame >= len(self.hasil["snapshots"]) - 1:
                self._set_frame(0)
            self._mulai_putar()

    def _mulai_putar(self):
        self.sedang_putar = True
        self.btn_putar.config(text="Jeda")
        self._batalkan_job()
        self._job = self.after(JEDA_MS, self._langkah)

    def _jeda(self):
        self.sedang_putar = False
        self.btn_putar.config(text="Putar")
        self._batalkan_job()

    def ulang(self):
        if not self.hasil:
            return
        self._set_frame(0)
        self._mulai_putar()

    def _langkah(self):
        self._job = None
        if not self.sedang_putar or not self.hasil:
            return
        terakhir = len(self.hasil["snapshots"]) - 1
        self._set_frame(min(self.frame + KECEPATAN[self.v_kecepatan.get()], terakhir))
        if self.frame >= terakhir:
            self._jeda()
            return
        self._job = self.after(JEDA_MS, self._langkah)

    def _geser(self, nilai):
        if self._abaikan_geser or not self.hasil:
            return
        self.frame = int(round(float(nilai)))
        self.gambar()

    def _set_frame(self, indeks):
        self.frame = indeks
        self._abaikan_geser = True
        self.slider.set(indeks)
        self._abaikan_geser = False
        self.gambar()

    def gambar(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 420)
        h = max(c.winfo_height(), 260)
        if not self.hasil:
            c.create_text(w / 2, h / 2, fill=WARNA_TEKS_REDUP, font=("Segoe UI", 12),
                          text="Atur parameter di kiri, lalu klik 'Jalankan Simulasi'.")
            self.v_stat.set("")
            return

        snap = self.hasil["snapshots"][self.frame]
        n = self.hasil["parameter"]["jumlah_kasir"]
        atas, bawah = 76, h - 44
        kx0, kx1 = w * 0.64, w - 20

        c.create_text(20, 22, anchor="w", fill=WARNA_JUDUL, font=("Segoe UI", 16, "bold"),
                      text=f"Waktu simulasi  {format_jam(snap['t'])}")
        c.create_text(20, atas - 16, anchor="w", fill=WARNA_TEKS_REDUP,
                      font=("Segoe UI", 9, "bold"), text="ANTREAN")
        c.create_text(kx0, atas - 16, anchor="w", fill=WARNA_TEKS_REDUP,
                      font=("Segoe UI", 9, "bold"), text="KASIR")

        # --- kasir: sebanyak kasir_sibuk berwarna oranye, sisanya hijau
        slot = (bawah - atas) / n
        tinggi = max(24, min(64, slot - 10))
        for i in range(n):
            y = atas + i * slot + (slot - tinggi) / 2
            sibuk = i < snap["kasir_sibuk"]
            c.create_rectangle(kx0, y, kx1, y + tinggi, fill=WARNA_SIBUK if sibuk else WARNA_KOSONG,
                               outline="")
            c.create_text(kx0 + 12, y + tinggi / 2, anchor="w", fill="white",
                          font=("Segoe UI", 10, "bold"), text=f"Kasir {i + 1}")
            c.create_text(kx1 - 12, y + tinggi / 2, anchor="e", fill="white",
                          font=("Segoe UI", 9), text="Melayani" if sibuk else "Kosong")
            if sibuk:  # pelanggan yang sedang dilayani
                cy = y + tinggi / 2
                c.create_oval(kx0 - 28, cy - 9, kx0 - 10, cy + 9, fill=WARNA_DILAYANI, outline="")

        # --- antrean: pelanggan terdepan paling dekat dengan kasir
        jarak = 24
        kanan = kx0 - 52
        per_baris = max(1, int((kanan - 20) // jarak))
        baris_maks = max(1, int((bawah - atas) // 26))
        tampil = per_baris * baris_maks
        antre = snap["antrian"]
        for k in range(min(antre, tampil)):
            x = kanan - (k % per_baris) * jarak
            y = atas + 13 + (k // per_baris) * 26
            c.create_oval(x - 9, y - 9, x + 9, y + 9, fill=WARNA_ANTRE, outline="")
        if antre > tampil:
            c.create_text(20, bawah - 4, anchor="sw", fill=WARNA_ANTRE, font=("Segoe UI", 10, "bold"),
                          text=f"+{antre - tampil} orang lagi")
        elif antre == 0:
            c.create_text(20, atas + 13, anchor="w", fill=WARNA_TEKS_REDUP, font=("Segoe UI", 10),
                          text="(tidak ada antrean)")

        # --- legenda
        y = h - 20
        c.create_oval(20, y - 6, 32, y + 6, fill=WARNA_ANTRE, outline="")
        c.create_text(38, y, anchor="w", fill=WARNA_TEKS_REDUP, font=("Segoe UI", 9), text="Menunggu")
        c.create_oval(120, y - 6, 132, y + 6, fill=WARNA_DILAYANI, outline="")
        c.create_text(138, y, anchor="w", fill=WARNA_TEKS_REDUP, font=("Segoe UI", 9),
                      text="Sedang dilayani")

        self.v_stat.set(
            f"Antrean: {antre}   |   Kasir sibuk: {snap['kasir_sibuk']}/{n}   |   "
            f"Transaksi selesai: {snap['selesai']}   |   Pelanggan pergi: {snap['pergi']}   |   "
            f"Pendapatan: {rupiah(snap['pendapatan'])}")

    # ------------------------------------------------------------------- simpan
    def _simpan(self, judul, ekstensi, jenis, nama_awal, nama_fungsi):
        if not self.hasil:
            messagebox.showinfo("Belum ada simulasi", "Klik 'Jalankan Simulasi' dulu.")
            return
        path = filedialog.asksaveasfilename(parent=self, title=judul, defaultextension=ekstensi,
                                            filetypes=[(jenis, f"*{ekstensi}")], initialfile=nama_awal)
        if not path:
            return
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            import visual_simulasi
            getattr(visual_simulasi, nama_fungsi)(self.hasil, path)
        except Exception as e:
            messagebox.showerror("Gagal menyimpan", str(e))
        else:
            self.app.status(f"Disimpan: {path}")
        finally:
            self.config(cursor="")

    def simpan_png(self):
        self._simpan("Simpan grafik", ".png", "Gambar PNG", "dashboard_simulasi.png",
                     "simpan_dashboard")

    def simpan_gif(self):
        self._simpan("Simpan animasi (proses bisa beberapa detik)", ".gif", "Animasi GIF",
                     "replay_simulasi.gif", "simpan_gif")