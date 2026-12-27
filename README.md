# Bloodshot × HyperFrames Cloud Studio

Render video gabungan **Bloodshot** (3D path tracing, simulasi, audio) dan **HyperFrames** (HTML/CSS/GSAP motion graphics & title cards) langsung dari HP menggunakan **GitHub Actions** (`macos-15` Apple Silicon).

## Cara Render dari HP

1. Buka repositori ini di **aplikasi GitHub** atau browser HP.
2. Masuk ke tab **Actions** → pilih workflow **Render Video (Bloodshot + HyperFrames)**.
3. Tekan **Run workflow**, lalu pilih:
   - **`mode`**:
     - `combined` *(default)* — Render klip di **Bloodshot**, lalu gabungkan dengan overlay motion graphics di **HyperFrames** (`final.mp4`).
     - `bloodshot-only` — Hanya render film Bloodshot (`bloodshot_<film>.mp4`).
     - `hyperframes-only` — Hanya render komposisi HTML/GSAP HyperFrames (`final.mp4`).
   - **`bloodshot_film`**: `copper_relay` (cepat, 2.5 detik 2D+audio), `celadon` (2 detik 3D path-traced), atau nama film buatanmu di `bloodshot/films/`.
   - **`headline` / `subheadline`**: Teks judul & subjudul overlay HyperFrames.
   - **`quality`**: `draft`, `looks` *(default)*, atau `delivery`.
4. Setelah selesai (status centang hijau ✅), buka run tersebut, scroll ke bagian **Artifacts**, lalu tap **`rendered-videos-...`** untuk mengunduh file `.mp4` ke HP.

## Struktur Proyek

```text
.
├── .github/workflows/render.yml       # Workflow cloud render (macOS 15 Apple Silicon)
├── bloodshot/films/                   # Taruh file film .blood buatanmu di sini
└── hyperframes/
    ├── index.html                     # Komposisi utama (mount klip Bloodshot + overlay)
    └── compositions/overlay.html      # Motion graphics overlay (badge + judul GSAP)
```
