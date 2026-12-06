# ZeroFit — Smart Anti-Food Waste AI

Prototype aplikasi Streamlit untuk mencatat inventaris bahan makanan, memprioritaskan bahan yang segera kedaluwarsa, membuat ide resep dengan Gemini, dan menampilkan estimasi dampak.

## Menjalankan aplikasi

1. Install Python 3.10 atau lebih baru.
2. Ekstrak folder/ZIP ini.
3. Buka terminal di folder proyek.
4. Jalankan:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

Aplikasi akan terbuka di browser lokal.

## Mengaktifkan AI Chef

- Buat API key Gemini melalui Google AI Studio.
- Masukkan API key pada kolom **Gemini API Key** di sidebar.
- Buka menu **AI Chef** lalu pilih **Buat Rekomendasi Resep**.
- Jangan membagikan API key kepada orang lain atau mengunggahnya ke repositori publik.

## Catatan penting tentang prototype

- Data inventaris disimpan di `st.session_state`, sehingga hanya bertahan selama sesi aplikasi aktif. Belum ada database permanen.
- Fitur scan gambar masih **simulasi**. Aplikasi belum benar-benar melakukan OCR struk atau object detection.
- Nilai penghematan, sampah yang diselamatkan, dan emisi adalah angka demo/estimasi, bukan pengukuran ilmiah.
- Status kedaluwarsa dihitung dari tanggal yang dimasukkan. Untuk keamanan pangan, ikuti label penyimpanan, kondisi makanan, dan panduan keamanan pangan; tanggal saja tidak selalu menentukan apakah makanan aman dikonsumsi.
