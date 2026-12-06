import streamlit as st
import pandas as pd
from datetime import date, timedelta
from google import genai
from PIL import Image

# ---------------------------------------------------------------------
# ZeroFit - Smart Anti-Food Waste
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="ZeroFit - Smart Anti-Food Waste AI",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container {padding-top: 2rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {
        background: #f0f8f5 !important;
        border: 1px solid #d9eee5 !important;
        padding: 16px !important;
        border-radius: 12px !important;
    }
    /* Pastikan label, angka, delta, dan ikon metrik tetap kontras */
    [data-testid="stMetric"] label,
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p,
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] div,
    [data-testid="stMetricDelta"],
    [data-testid="stMetricDelta"] div {
        color: #173b2d !important;
        opacity: 1 !important;
    }
    [data-testid="stMetric"] svg {
        fill: #173b2d !important;
    }
    .small-note {color: #64748b; font-size: .9rem;}
</style>
""", unsafe_allow_html=True)

# --------------------------- State & Google Sheets -------------------
import requests

def freshness(exp_date):
    days_left = (exp_date - date.today()).days
    if days_left <= 1:
        return "Urgent", "🔴"
    if days_left <= 3:
        return "Warning", "🟡"
    return "Aman", "🟢"

def sheets_config():
    try:
        cfg = st.secrets["zerofit"]
        return str(cfg["api_url"]).strip(), str(cfg["api_key"])
    except Exception:
        return "", ""

def sheets_request(action, data=None):
    api_url, api_key = sheets_config()
    if not api_url or not api_key:
        raise RuntimeError("Secrets [zerofit] belum dikonfigurasi di Streamlit.")
    payload = {"key": api_key, "action": action}
    if data is not None:
        payload["data"] = data
    response = requests.post(api_url, json=payload, timeout=30)
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(result.get("error", "Google Sheets API error"))
    return result

def parse_sheet_date(value):
    if isinstance(value, date):
        return value
    if value is None or str(value).strip() == "":
        return date.today()
    return date.fromisoformat(str(value)[:10])

def normalize_inventory(rows):
    normalized = []
    for row in rows:
        normalized.append({
            "id": int(float(row.get("id") or 0)),
            "nama": str(row.get("nama") or ""),
            "kategori": str(row.get("kategori") or ""),
            "lokasi": str(row.get("lokasi") or ""),
            "tgl_masuk": parse_sheet_date(row.get("tgl_masuk")),
            "exp": parse_sheet_date(row.get("exp")),
            "jumlah": str(row.get("jumlah") or ""),
            "status": str(row.get("status") or ""),
        })
    return normalized

def inventory_payload():
    payload = []
    for item in st.session_state.inventory:
        payload.append({
            "id": int(item["id"]),
            "nama": item["nama"],
            "kategori": item["kategori"],
            "lokasi": item["lokasi"],
            "tgl_masuk": item["tgl_masuk"].isoformat(),
            "exp": item["exp"].isoformat(),
            "jumlah": item["jumlah"],
            "status": freshness(item["exp"])[0],
        })
    return payload

def save_inventory():
    try:
        sheets_request("replace_inventory", inventory_payload())
        st.session_state.sheets_connected = True
        return True
    except Exception as exc:
        st.session_state.sheets_error = str(exc)
        return False

def save_ecoscore():
    try:
        sheets_request("replace_ecoscore", [
            {"metric": "saved_money", "value": st.session_state.saved_money},
            {"metric": "saved_waste", "value": st.session_state.saved_waste},
        ])
        return True
    except Exception as exc:
        st.session_state.sheets_error = str(exc)
        return False

def sample_inventory():
    today = date.today()
    return [
        {"id": 1, "nama": "Bayam Hijau", "kategori": "Sayuran", "lokasi": "Chiller",
         "tgl_masuk": today - timedelta(days=3), "exp": today + timedelta(days=1), "jumlah": "1 Ikat"},
        {"id": 2, "nama": "Dada Ayam", "kategori": "Protein", "lokasi": "Freezer",
         "tgl_masuk": today - timedelta(days=2), "exp": today + timedelta(days=2), "jumlah": "500 gram"},
        {"id": 3, "nama": "Susu UHT", "kategori": "Olahan Susu", "lokasi": "Chiller",
         "tgl_masuk": today - timedelta(days=1), "exp": today + timedelta(days=10), "jumlah": "1 Liter"},
        {"id": 4, "nama": "Telur Ayam", "kategori": "Protein", "lokasi": "Suhu Ruang",
         "tgl_masuk": today, "exp": today + timedelta(days=14), "jumlah": "10 Butir"},
    ]

if "sheets_initialized" not in st.session_state:
    st.session_state.sheets_connected = False
    st.session_state.sheets_error = ""
    try:
        remote = sheets_request("read_all")
        remote_inventory = normalize_inventory(remote.get("inventory", []))
        eco_rows = remote.get("ecoscore", [])
        eco = {str(row.get("metric")): row.get("value") for row in eco_rows}
        if not remote_inventory and not eco_rows:
            # Seed the demo data only for a completely new, blank spreadsheet.
            st.session_state.inventory = sample_inventory()
            st.session_state.saved_money = 350_000
            st.session_state.saved_waste = 6.4
            save_inventory()
            save_ecoscore()
        else:
            st.session_state.inventory = remote_inventory
            st.session_state.saved_money = float(eco.get("saved_money", 350_000))
            st.session_state.saved_waste = float(eco.get("saved_waste", 6.4))
        st.session_state.sheets_connected = True
    except Exception as exc:
        # Keep the app usable in demo mode if Sheets is temporarily unavailable.
        st.session_state.inventory = sample_inventory()
        st.session_state.saved_money = 350_000
        st.session_state.saved_waste = 6.4
        st.session_state.sheets_error = str(exc)
    st.session_state.sheets_initialized = True

def next_id():
    return max((int(x["id"]) for x in st.session_state.inventory), default=0) + 1

def add_item(item):
    st.session_state.inventory.append(item)

def recipe_with_gemini(api_key, priority_items, all_items):
    if not api_key:
        return "Masukkan Gemini API Key pada sidebar untuk mengaktifkan AI Chef."
    if not all_items:
        return "Inventaris masih kosong. Tambahkan bahan makanan terlebih dahulu."
    prompt = f"""
Kamu adalah Chef AI ahli pengelolaan dapur zero-waste.
Bahan prioritas yang harus digunakan lebih dahulu: {', '.join(priority_items) or 'Tidak ada'}.
Bahan lain yang tersedia: {', '.join(all_items)}.
Buat 2 resep praktis dalam bahasa Indonesia. Untuk tiap resep, sertakan:
judul, estimasi waktu, bahan, maksimal 4 langkah, dan tips menyimpan sisa makanan.
Utamakan bahan prioritas. Jangan menyarankan penggunaan bahan yang sudah kedaluwarsa.
"""
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text or "AI tidak mengembalikan teks resep."
    except Exception as exc:
        return f"Gagal membuat resep. Periksa API key dan koneksi. Detail: {exc}"

def simulated_scan(_image):
    """Demo simulasi: bukan OCR sungguhan."""
    today = date.today()
    return [
        {"nama": "Wortel Segar", "kategori": "Sayuran", "lokasi": "Chiller",
         "exp": today + timedelta(days=5), "jumlah": "500 gram"},
        {"nama": "Keju Cheddar", "kategori": "Olahan Susu", "lokasi": "Chiller",
         "exp": today + timedelta(days=20), "jumlah": "1 Blok"},
        {"nama": "Tahu Putih", "kategori": "Protein", "lokasi": "Chiller",
         "exp": today + timedelta(days=3), "jumlah": "1 Plastik"},
    ]

# Refresh status every rerun so dates do not become stale.
for item in st.session_state.inventory:
    item["status"] = freshness(item["exp"])[0]

# --------------------------- Sidebar --------------------------------
st.sidebar.markdown("# 🌱 ZeroFit")
st.sidebar.caption("Smart Anti-Food Waste AI")
page = st.sidebar.radio(
    "Navigasi",
    ["📊 Beranda & Inventaris", "📸 Input Bahan", "🍳 AI Chef", "📈 Dampak & Eco-Score"],
)
st.sidebar.divider()
st.sidebar.subheader("⚙️ Konfigurasi AI")
api_key = st.sidebar.text_input(
    "Gemini API Key", type="password",
    help="Opsional. API key digunakan hanya untuk membuat rekomendasi resep.",
)
if st.session_state.sheets_connected:
    st.sidebar.success("Google Sheets terhubung · data tersimpan permanen")
else:
    st.sidebar.warning("Mode demo · Google Sheets belum terhubung")
    if st.session_state.get("sheets_error"):
        st.sidebar.caption(f"Detail: {st.session_state.sheets_error}")

# --------------------------- Dashboard ------------------------------
if page == "📊 Beranda & Inventaris":
    st.title("🌱 Dashboard Inventaris Dapur")
    st.caption("Pantau masa simpan bahan makanan dan kurangi pemborosan.")

    urgent_count = sum(x["status"] == "Urgent" for x in st.session_state.inventory)
    c1, c2, c3 = st.columns(3)
    c1.metric("Estimasi Hemat", f"Rp {st.session_state.saved_money:,.0f}".replace(",", "."))
    c2.metric("Sampah Diselamatkan", f"{st.session_state.saved_waste:.1f} kg")
    c3.metric("Bahan Prioritas", f"{urgent_count} item", delta_color="inverse")

    st.divider()
    st.subheader("⚠️ Prioritas Penggunaan")
    priority = [x for x in st.session_state.inventory if x["status"] in ("Urgent", "Warning")]
    if priority:
        cols = st.columns(min(3, len(priority)))
        for i, item in enumerate(priority):
            with cols[i % len(cols)]:
                st.warning(
                    f"**{item['nama']}**\n\n"
                    f"Status: **{item['status']}**\n\n"
                    f"Perkiraan kedaluwarsa: **{item['exp'].strftime('%d-%m-%Y')}**\n\n"
                    f"Lokasi: {item['lokasi']}"
                )
    else:
        st.success("Tidak ada bahan yang perlu diprioritaskan saat ini.")

    st.divider()
    st.subheader("📦 Daftar Stok Bahan Makanan")
    if st.session_state.inventory:
        rows = []
        for x in st.session_state.inventory:
            status, emoji = freshness(x["exp"])
            rows.append({
                "ID": x["id"], "Nama": x["nama"], "Kategori": x["kategori"],
                "Lokasi": x["lokasi"], "Jumlah": x["jumlah"],
                "Tanggal kedaluwarsa": x["exp"].strftime("%d-%m-%Y"),
                "Status": f"{emoji} {status}",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.caption("Status dihitung otomatis dari tanggal hari ini dan tanggal kedaluwarsa yang dimasukkan.")
        st.subheader("🍳 Tandai Bahan Sudah Digunakan")
        names = [x["nama"] for x in st.session_state.inventory]
        selected = st.selectbox("Pilih bahan", names, key="consume_item")
        if st.button("Hapus dari Stok", type="primary"):
            st.session_state.inventory = [
                x for x in st.session_state.inventory if x["nama"] != selected
            ]
            st.session_state.saved_waste += 0.5
            st.session_state.saved_money += 15_000
            inventory_saved = save_inventory()
            ecoscore_saved = save_ecoscore()
            if inventory_saved and ecoscore_saved:
                st.success(f"{selected} berhasil dikeluarkan dan perubahan tersimpan ke Google Sheets.")
            else:
                st.error("Perubahan hanya tersimpan sementara di sesi ini. Periksa koneksi Google Sheets.")
            st.rerun()
    else:
        st.info("Inventaris kosong. Tambahkan bahan melalui menu Input Bahan.")

# --------------------------- Add items --------------------------------
elif page == "📸 Input Bahan":
    st.title("📸 Input Bahan Makanan")
    st.caption("Tambahkan bahan melalui formulir manual atau gunakan demo pemindaian gambar.")
    tab_scan, tab_manual = st.tabs(["🧾 Scan gambar (demo)", "✍️ Input manual"])

    with tab_scan:
        st.info(
            "Mode scan pada contoh ini masih simulasi: aplikasi menampilkan contoh hasil "
            "ekstraksi, bukan benar-benar membaca teks atau mengenali objek dari foto."
        )
        uploaded = st.file_uploader("Unggah foto struk atau bahan makanan", type=["jpg", "jpeg", "png"])
        if uploaded:
            try:
                img = Image.open(uploaded)
                st.image(img, caption="Gambar yang diunggah", use_container_width=True)
                if st.button("Jalankan demo scan"):
                    detected = simulated_scan(img)
                    st.session_state.pending_scan = detected
                if st.session_state.get("pending_scan"):
                    st.markdown("#### Hasil demo")
                    for x in st.session_state.pending_scan:
                        st.write(f"- **{x['nama']}** · {x['kategori']} · Kedaluwarsa {x['exp']:%d-%m-%Y}")
                    if st.button("Tambahkan hasil demo ke inventaris"):
                        for x in st.session_state.pending_scan:
                            add_item({
                                "id": next_id(), **x, "tgl_masuk": date.today(),
                                "status": freshness(x["exp"])[0],
                            })
                        st.session_state.pending_scan = []
                        if save_inventory():
                            st.success("Contoh bahan berhasil ditambahkan dan disimpan ke Google Sheets.")
                        else:
                            st.error("Bahan ditambahkan di sesi ini, tetapi gagal disimpan ke Google Sheets.")
                        st.rerun()
            except Exception as exc:
                st.error(f"Gambar tidak dapat dibuka: {exc}")

    with tab_manual:
        with st.form("manual_add_form", clear_on_submit=True):
            name = st.text_input("Nama bahan makanan")
            category = st.selectbox("Kategori", ["Sayuran", "Protein", "Buah", "Olahan Susu", "Bumbu & Karbo"])
            location = st.selectbox("Lokasi penyimpanan", ["Chiller", "Freezer", "Suhu Ruang"])
            quantity = st.text_input("Jumlah / kuantitas", value="1 Pcs")
            expiry = st.date_input("Perkiraan tanggal kedaluwarsa", value=date.today() + timedelta(days=5))
            submitted = st.form_submit_button("Tambah ke Inventaris", type="primary")
        if submitted:
            if not name.strip():
                st.error("Nama bahan harus diisi.")
            elif expiry < date.today():
                st.error("Tanggal kedaluwarsa tidak boleh berada di masa lalu.")
            else:
                add_item({
                    "id": next_id(), "nama": name.strip(), "kategori": category,
                    "lokasi": location, "tgl_masuk": date.today(), "exp": expiry,
                    "jumlah": quantity.strip() or "1 Pcs",
                    "status": freshness(expiry)[0],
                })
                if save_inventory():
                    st.success(f"{name.strip()} berhasil ditambahkan dan disimpan ke Google Sheets.")
                else:
                    st.error("Bahan ditambahkan di sesi ini, tetapi gagal disimpan ke Google Sheets.")
                st.rerun()

# --------------------------- AI Chef ----------------------------------
elif page == "🍳 AI Chef":
    st.title("🍳 Zero-Waste AI Chef")
    st.caption("Buat rekomendasi resep dari bahan yang tersedia di dapur.")
    priority_inventory = [
        x for x in st.session_state.inventory
        if x["status"] in ("Urgent", "Warning")
    ]
    all_inventory = st.session_state.inventory
    # Nama dan kuantitas ditampilkan sebagai daftar yang mudah dibaca,
    # bukan representasi list/dictionary seperti JSON.
    priority_names = [x["nama"] for x in priority_inventory]
    all_names = [x["nama"] for x in all_inventory]

    left, right = st.columns(2)
    with left:
        st.subheader("⏳ Bahan Prioritas")
        if priority_inventory:
            for item in priority_inventory:
                emoji = "🔴" if item["status"] == "Urgent" else "🟡"
                st.markdown(
                    f"{emoji} **{item['nama']}** — {item['jumlah']}  \n"
                    f"<span style='color:#64748b;font-size:0.85rem'>"
                    f"{item['kategori']} · {item['lokasi']} · {item['status']}"
                    f"</span>",
                    unsafe_allow_html=True,
                )
        else:
            st.success("Tidak ada bahan mendesak.")
    with right:
        st.subheader("📦 Semua Stok")
        if all_inventory:
            for item in all_inventory:
                status_emoji = {"Urgent": "🔴", "Warning": "🟡", "Aman": "🟢"}.get(item["status"], "⚪")
                st.markdown(
                    f"{status_emoji} **{item['nama']}** — {item['jumlah']}  \n"
                    f"<span style='color:#64748b;font-size:0.85rem'>"
                    f"{item['kategori']} · {item['lokasi']} · Exp {item['exp']:%d-%m-%Y}"
                    f"</span>",
                    unsafe_allow_html=True,
                )
        else:
            st.info("Inventaris kosong.")
    if st.button("🪄 Buat Rekomendasi Resep", type="primary"):
        with st.spinner("AI sedang menyusun rekomendasi..."):
            st.session_state.recipe_result = recipe_with_gemini(api_key, priority_names, all_names)
    if st.session_state.get("recipe_result"):
        st.markdown("### 📜 Rekomendasi Resep")
        st.markdown(st.session_state.recipe_result)

# --------------------------- Impact ----------------------------------
elif page == "📈 Dampak & Eco-Score":
    st.title("📈 Dampak Finansial & Lingkungan")
    st.caption("Ringkasan estimasi kontribusi pengurangan sampah makanan.")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("💵 Penghematan Finansial")
        st.metric("Estimasi penghematan", f"Rp {st.session_state.saved_money:,.0f}".replace(",", "."))
        st.progress(min(st.session_state.saved_money / 500_000, 1.0))
        st.caption("Target demo bulanan: Rp 500.000")
    with c2:
        st.subheader("🌍 Pengurangan Sampah Organik")
        st.metric("Estimasi sampah dicegah", f"{st.session_state.saved_waste:.1f} kg")
        st.metric("Estimasi emisi dihindari", f"{st.session_state.saved_waste * 2.5:.2f} kg CO₂e")
        st.progress(min(st.session_state.saved_waste / 10, 1.0))
        st.caption("Target demo bulanan: 10 kg")
    st.divider()
    if st.session_state.saved_waste >= 5:
        st.success("🏅 **Zero-Waste Champion Level 2** — Anda telah melewati 5 kg pada data demo.")
    else:
        st.info("Terus gunakan bahan sebelum kedaluwarsa untuk meningkatkan Eco-Score.")

st.sidebar.divider()
st.sidebar.caption("🌿 ZeroFit · Prototype aplikasi")
