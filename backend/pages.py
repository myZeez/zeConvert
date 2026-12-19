import html
import os

from .config import FRONTEND_DIR

SITE_URL = os.getenv("SITE_URL", "https://www.zeconvert.cloud").rstrip("/")
ALLOWED_HOSTS = {
    "zeconvert.cloud": "https://zeconvert.cloud",
    "www.zeconvert.cloud": "https://www.zeconvert.cloud",
    "zeconvert.vercel.app": "https://zeconvert.vercel.app",
}


def resolve_base_url(host: str | None = None) -> str:
    if host:
        clean_host = host.split(":", 1)[0].strip().lower()
        if clean_host in ALLOWED_HOSTS:
            return ALLOWED_HOSTS[clean_host]
    return SITE_URL


HOME_DEFAULT = {
    "title": "zeConvert — Ubah Video, Gambar & Dokumen PDF/Word Gratis",
    "description": "Konverter file online yang mudah dipakai: ubah PDF ke Word, Word ke PDF, gambar PNG/JPG/WebP/SVG, serta video ke MP3 dan MP4 secara gratis dan privat.",
    "h1": "Ubah video jadi musik",
    "sub": "Ubah video, gambar, dan dokumen PDF atau Word langsung dari browser. Gratis, cepat, dan tanpa perlu daftar akun.",
    "default_tab": "media",
    "default_img_out": "png",
    "default_doc_out": "docx",
    "extra": "",
}

HOME_PAGES = {
    "": HOME_DEFAULT,
    "hapus-background": {
        "title": "Hapus Background Foto Online Gratis (AI di Browser) — zeConvert",
        "description": "Hapus latar belakang foto otomatis dengan AI langsung di browser tanpa unggah ke server. Hasil PNG transparan atau ganti warna latar pas foto putih, merah, biru.",
        "h1": "Hapus background foto",
        "sub": "Pisahkan objek dari latar belakang secara otomatis dengan AI langsung di perangkatmu. Gratis, privat, dan bisa ganti warna pas foto.",
        "default_tab": "rmbg",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Cara Menghapus Background Foto di zeConvert</h2>
<ol><li>Pilih foto dari HP atau laptop (format JPG, PNG, atau WebP).</li><li>Klik <strong>Hapus Background</strong> dan setujui unduhan model AI satu kali (~40 MB, setelah itu tersimpan di cache browser).</li><li>Setelah selesai, pilih latar <strong>Transparan (PNG)</strong> atau warna pas foto (<strong>Putih</strong>, <strong>Merah</strong>, <strong>Biru</strong>, atau warna bebas), lalu klik <strong>Download PNG</strong>.</li></ol>
<h2>Mengapa Foto Tetap 100% Privat?</h2>
<p>Seluruh proses pemisahan latar belakang berjalan langsung di browser perangkatmu menggunakan WebAssembly/WebGPU. Foto tidak pernah dikirim ke server pihak ketiga sehingga aman untuk pas foto, dokumen identitas, maupun foto produk toko online.</p>""",
    },
    "pisah-pdf": {
        "title": "Pisah, Hapus & Putar Halaman PDF Online Gratis — zeConvert",
        "description": "Ambil halaman tertentu, hapus halaman tidak terpakai, atau putar halaman PDF yang miring secara gratis tanpa watermark.",
        "h1": "Pisah & atur halaman PDF",
        "sub": "Ekstrak halaman tertentu, hapus halaman kosong, atau putar halaman PDF 90°–270° langsung dari browser.",
        "default_tab": "document",
        "default_doc_sub": "merge",
        "default_img_out": "png",
        "default_doc_out": "pdf",
        "extra": """<h2>Cara Memisah atau Memutar Halaman PDF</h2><p>Unggah file PDF, pilih tab <strong>Pisah / Hapus / Putar Halaman</strong>, masukkan nomor halaman (mis. <code>1-3, 5</code>), lalu klik <strong>Proses PDF</strong>.</p>""",
    },
    "kunci-pdf": {
        "title": "Kunci Password, Buka Kunci & Watermark PDF Gratis — zeConvert",
        "description": "Lindungi PDF dengan kata sandi AES-256, hapus kata sandi PDF, atau tambahkan watermark teks dan nomor halaman otomatis.",
        "h1": "Kunci & watermark PDF",
        "sub": "Beri password keamanan pada dokumen PDF penting, buka password PDF, atau tempelkan watermark dan nomor halaman.",
        "default_tab": "document",
        "default_doc_sub": "security",
        "default_img_out": "png",
        "default_doc_out": "pdf",
        "extra": """<h2>Keamanan Dokumen PDF</h2><p>Gunakan enkripsi AES-256 untuk melindungi dokumen rahasia, atau tambahkan watermark teks dan penomoran halaman otomatis dalam hitungan detik.</p>""",
    },
    "resize-foto": {
        "title": "Ubah Ukuran Foto & Pas Foto 3×4, 4×6 Online Gratis — zeConvert",
        "description": "Ubah ukuran dan potong foto otomatis menjadi pas foto 3×4, 4×6, 2×3, 1080×1080, atau piksel bebas secara gratis.",
        "h1": "Resize & pas foto instan",
        "sub": "Ubah ukuran gambar ke pas foto 3×4, 4×6, 2×3, kotak Instagram, Full HD, atau ukuran piksel bebas.",
        "default_tab": "image",
        "default_img_sub": "resize",
        "default_img_out": "jpg",
        "default_doc_out": "docx",
        "extra": """<h2>Ukuran Pas Foto Standar (300 DPI)</h2><ul><li><strong>3×4 cm:</strong> 354 × 472 piksel</li><li><strong>4×6 cm:</strong> 472 × 709 piksel</li><li><strong>2×3 cm:</strong> 236 × 354 piksel</li></ul>""",
    },
    "buat-qr": {
        "title": "Buat QR Code Gratis Online (Download PNG & SVG) — zeConvert",
        "description": "Buat QR Code instan untuk link website, WhatsApp, menu, atau teks langsung di browser dan unduh sebagai PNG atau SVG.",
        "h1": "Buat QR Code gratis",
        "sub": "Masukkan tautan atau teks apa saja, QR Code langsung muncul dan siap diunduh sebagai PNG atau vektor SVG.",
        "default_tab": "image",
        "default_img_sub": "qr",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>QR Code Permanen Tanpa Batas Scan</h2><p>QR Code dibuat langsung di browser tanpa tautan perantara sehingga aktif selamanya dan tidak pernah kedaluwarsa.</p>""",
    },
    "kompres-video": {
        "title": "Kompres Video MP4 Online Gratis (Hemat Kuota / WhatsApp) — zeConvert",
        "description": "Perkecil ukuran video MP4 agar mudah dikirim lewat WhatsApp dan Telegram dengan pilihan 480p, 720p, atau 1080p.",
        "h1": "Kompres video jadi ringan",
        "sub": "Perkecil ukuran file video agar lancar dikirim lewat WhatsApp, Telegram, atau email tanpa ribet.",
        "default_tab": "media",
        "default_media_sub": "compress",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Tips Kompres Video untuk WhatsApp</h2><p>Pilih preset <strong>Hemat kuota / WhatsApp (480p)</strong> untuk memangkas ukuran video secara drastis sambil tetap menjaga suara dan gambar jelas di layar HP.</p>""",
    },
    "gambar-ke-pdf": {
        "title": "Convert JPG, JPEG, PNG & Gambar ke PDF Online Gratis — zeConvert",
        "description": "Ubah satu atau banyak foto JPG, JPEG, PNG, WebP, BMP, GIF, TIFF, dan SVG menjadi satu file PDF A4 rapi secara gratis tanpa watermark.",
        "h1": "Ubah gambar jadi PDF",
        "sub": "Satukan foto JPG, JPEG, PNG, WebP, atau SVG menjadi satu dokumen PDF rapi. Bisa atur urutan halaman dan pilih ukuran A4 atau asli.",
        "default_tab": "document",
        "default_doc_sub": "img2pdf",
        "default_img_out": "png",
        "default_doc_out": "pdf",
        "extra": """<h2>Cara Mengubah JPG / PNG ke PDF di zeConvert</h2>
<ol><li>Pilih satu atau beberapa foto sekaligus (JPG, JPEG, PNG, WebP, BMP, TIFF, GIF, atau SVG).</li><li>Atur urutan halaman foto dengan tombol panah naik/turun sesuai kebutuhan.</li><li>Pilih ukuran halaman <strong>A4 rapi</strong> (otomatis potret atau lanskap) atau <strong>Sesuai ukuran asli</strong>, lalu klik <strong>Ubah ke PDF</strong>.</li></ol>""",
    },
    "kompres-dokumen": {
        "title": "Kompres PDF, Word, Foto & Semua Dokumen Online Gratis — zeConvert",
        "description": "Perkecil ukuran file PDF, Word (.docx), PowerPoint (.pptx), Excel (.xlsx), foto JPG/PNG/WebP, dan dokumen lainnya secara gratis, cepat, tanpa watermark.",
        "h1": "Kompres dokumen & foto",
        "sub": "Perkecil ukuran PDF, dokumen Office, dan foto langsung dari browser agar mudah dikirim lewat email atau WhatsApp.",
        "default_tab": "document",
        "default_doc_sub": "compress",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Format yang Bisa Dikompres di zeConvert</h2>
<ul><li><strong>PDF (.pdf):</strong> Mengoptimalkan gambar dan struktur internal PDF agar jauh lebih ringan untuk dikirim atau diunggah ke portal lamaran/kampus.</li><li><strong>Foto &amp; Gambar (JPG, PNG, WebP, SVG, BMP, TIFF):</strong> Menghapus metadata tidak penting dan mengecilkan ukuran file dengan ketajaman tetap terjaga.</li><li><strong>Dokumen Office (.docx, .pptx, .xlsx):</strong> Mengompres gambar di dalam file Word, PowerPoint, dan Excel sambil tetap mempertahankan format aslinya.</li><li><strong>Dokumen lainnya (.txt, .csv, .json, .html, dll.):</strong> Dikemas dengan kompresi maksimal ke dalam arsip <code>.zip</code>.</li></ul>""",
    },
    "gabungkan-pdf": {
        "title": "Gabungkan PDF Online Gratis (Merge PDF) — zeConvert",
        "description": "Gabungkan beberapa file PDF menjadi satu dokumen secara online, gratis, cepat, tanpa watermark, dan bisa atur urutan halaman.",
        "h1": "Gabungkan beberapa PDF",
        "sub": "Satukan 2 hingga 30 file PDF menjadi satu berkas utuh. Atur urutan naik-turun lalu unduh langsung tanpa watermark.",
        "default_tab": "document",
        "default_doc_sub": "merge",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Cara Menggabungkan File PDF di zeConvert</h2>
<ol><li>Pilih dua atau lebih berkas <strong>.pdf</strong> dari perangkatmu.</li><li>Gunakan tombol panah atas/bawah untuk mengatur urutan dokumen sesuai keinginan.</li><li>Isi nama file hasil (opsional) lalu klik <strong>Gabungkan PDF</strong> untuk langsung mengunduh hasilnya.</li></ol>""",
    },
    "tanda-tangan-pdf": {
        "title": "Tanda Tangan Digital PDF Online Gratis — zeConvert",
        "description": "Buat tanda tangan digital langsung di browser atau unggah gambar TTD, tempel tepat di halaman PDF yang diinginkan, lalu unduh gratis tanpa watermark.",
        "h1": "Tanda tangan digital PDF",
        "sub": "Gambar tanda tangan langsung dari HP atau laptop, geser posisinya tepat di atas halaman PDF, lalu simpan hasilnya.",
        "default_tab": "document",
        "default_doc_sub": "sign",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Cara Menempelkan Tanda Tangan di PDF</h2>
<ol><li>Unggah dokumen <strong>.pdf</strong> yang ingin ditandatangani.</li><li>Gambar tanda tangan langsung pada papan kanvas (atau unggah gambar TTD PNG transparan).</li><li>Pilih halaman tujuan, geser kotak tanda tangan ke posisi yang pas, atur ukurannya, lalu klik <strong>Tempel TTD &amp; Download PDF</strong>.</li></ol>""",
    },
    "pdf-ke-word": {
        "title": "Convert PDF ke Word (.docx) Online Gratis — zeConvert",
        "description": "Ubah file PDF menjadi dokumen Microsoft Word (.docx) yang mudah diedit secara gratis, cepat, tanpa daftar akun, dan privat.",
        "h1": "Convert PDF ke Word (.docx)",
        "sub": "Ubah dokumen PDF menjadi berkas Word (.docx) yang siap disunting ulang di Microsoft Word, Google Docs, atau WPS Office.",
        "default_tab": "document",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Cara Mengubah PDF ke Word (.docx)</h2>
<ol><li>Pilih file <strong>.pdf</strong> dari perangkatmu pada kotak unggah Dokumen di atas (mendukung hingga 200 halaman).</li><li>Pastikan format tujuan dipilih ke <strong>Word (.docx)</strong>, atau pilih <strong>Gambar PNG/JPG</strong> jika ingin menyimpan tiap halaman sebagai gambar.</li><li>Klik <strong>Konversi Dokumen</strong>, tunggu beberapa detik, dan file <code>.docx</code> akan otomatis terunduh.</li></ol>
<h2>Tips Hasil Konversi PDF ke Word yang Rapi</h2>
<p>Dokumen PDF yang dibuat langsung dari pengolah kata (bukan hasil foto miring) akan mempertahankan paragraf, tabel, serta struktur judul dengan jauh lebih akurat. Jika PDF terkunci kata sandi, buka proteksinya terlebih dahulu sebelum mengunggah.</p>""",
    },
    "word-ke-pdf": {
        "title": "Convert Word (.docx) ke PDF Online Gratis — zeConvert",
        "description": "Simpan dokumen Word (.docx) menjadi PDF siap cetak dan kirim secara online, cepat, gratis, dan tanpa watermark.",
        "h1": "Convert Word ke PDF",
        "sub": "Ubah berkas Microsoft Word (.docx) menjadi dokumen PDF standar A4 yang rapi, bebas watermark, dan aman dibagikan.",
        "default_tab": "document",
        "default_img_out": "png",
        "default_doc_out": "pdf",
        "extra": """<h2>Mengapa Mengubah Dokumen Word ke PDF?</h2>
<ul><li><strong>Tampilan konsisten:</strong> Font, paragraf, dan tabel tidak bergeser saat dibuka di HP, tablet, atau komputer penerima.</li><li><strong>Siap kirim &amp; cetak:</strong> Format standar untuk lamaran kerja, laporan kuliah, proposal bisnis, dan arsip administrasi.</li><li><strong>Tanpa watermark:</strong> Hasil PDF bersih tanpa cap tambahan dan langsung terhapus otomatis dari server setelah diunduh.</li></ul>""",
    },
    "konverter-gambar": {
        "title": "Konverter Gambar Online Gratis (PNG, JPG, WebP, SVG, ICO, PDF) — zeConvert",
        "description": "Ubah format gambar antara PNG, JPG, WebP, SVG, ICO, BMP, dan PDF secara instan dengan pilihan kualitas tinggi atau kompres hemat.",
        "h1": "Konverter Gambar Serbaguna",
        "sub": "Ubah gambar ke PNG transparan, JPG ringkas, WebP modern untuk website, vektor SVG, favicon ICO, atau PDF dalam hitungan detik.",
        "default_tab": "image",
        "default_img_out": "webp",
        "extra": """<h2>Kapan Memakai PNG, JPG, WebP, atau SVG?</h2>
<ul><li><strong>WebP:</strong> Ukuran 25–35% lebih ringan dibanding JPG/PNG dengan ketajaman setara dan mendukung latar transparan—sangat disarankan untuk website dan toko online.</li><li><strong>PNG:</strong> Terbaik untuk logo, ilustrasi, tangkapan layar teks, dan desain yang membutuhkan latar belakang transparan tanpa artefak kompresi.</li><li><strong>JPG:</strong> Kompatibel di semua perangkat lawas maupun modern, ideal untuk foto kamera dan unggahan media sosial.</li><li><strong>SVG &amp; ICO:</strong> SVG menjaga ketajaman ikon vektor di ukuran apa pun, sedangkan ICO siap dipakai langsung sebagai <code>favicon.ico</code> situs web.</li></ul>""",
        "default_doc_out": "docx",
    },
    "jpg-ke-png": {
        "title": "Convert JPG ke PNG & WebP Online Gratis — zeConvert",
        "description": "Ubah foto JPG/JPEG menjadi PNG jernih atau WebP ringan tanpa instal aplikasi, langsung dari browser.",
        "h1": "Convert JPG ke PNG & WebP",
        "sub": "Konversi gambar JPG/JPEG ke PNG bebas kompresi berulang, WebP hemat ukuran, atau jadikan dokumen PDF siap kirim.",
        "default_tab": "image",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Keuntungan Mengubah JPG ke PNG atau WebP</h2>
<p>Format JPG memakai kompresi <em>lossy</em> yang dapat menurunkan ketajaman setiap kali disimpan ulang. Mengubahnya ke <strong>PNG</strong> menjaga piksel tetap utuh saat proses desain lanjutan, sedangkan mengubahnya ke <strong>WebP</strong> memperkecil ukuran berkas secara signifikan untuk mempercepat waktu muat halaman web.</p>""",
    },
    "svg-ke-png": {
        "title": "Convert SVG ke PNG, JPG, WebP & PDF Resolusi Tinggi — zeConvert",
        "description": "Render file vektor SVG menjadi gambar PNG transparan beresolusi tajam, JPG, WebP, atau PDF vektor secara gratis.",
        "h1": "Convert SVG ke PNG & PDF",
        "sub": "Ubah ikon atau logo vektor SVG menjadi PNG transparan resolusi tinggi, WebP, JPG, maupun PDF vektor siap cetak.",
        "default_tab": "image",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Render Vektor SVG Tajam dengan Transparansi Utuh</h2>
<p>Tidak semua aplikasi presentasi atau media sosial menerima unggahan file <code>.svg</code>. Dengan konverter SVG di zeConvert, grafik vektor dirender pada kepadatan piksel tinggi sehingga garis dan teks tetap tajam saat disimpan ke <strong>PNG transparan</strong>, <strong>WebP</strong>, maupun <strong>PDF vektor</strong>.</p>""",
    },
    "mp4-ke-mp3": {
        "title": "Convert MP4 ke MP3 Online Gratis — zeConvert",
        "description": "Ubah file MP4 ke MP3 online gratis tanpa daftar. Pilih bitrate 128–320 kbps, hasil cepat dan privat.",
        "h1": "Convert MP4 ke MP3",
        "sub": "Ambil audio dari video MP4 dan simpan sebagai MP3 berkualitas tinggi. Unggah file atau tempel tautan, pilih bitrate, lalu proses.",
        "default_tab": "media",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Cara mengubah MP4 ke MP3</h2>
<ol><li>Unggah file MP4 lewat panel upload lokal atau tempel tautan langsung ke kotak input di atas.</li><li>Pilih format <strong>Audio MP3</strong> dan bitrate yang diinginkan (128–320 kbps).</li><li>Tekan tombol konversi, lalu unduh hasilnya.</li></ol>
<h2>Bitrate mana yang sebaiknya dipilih?</h2>
<p>Bitrate menentukan kualitas dan ukuran file MP3. <strong>128 kbps</strong> cukup untuk suara seperti podcast atau ceramah. <strong>192 kbps</strong> seimbang untuk musik sehari-hari. <strong>256–320 kbps</strong> memberi kualitas terbaik untuk musik, dengan ukuran file lebih besar.</p>""",
    },
    "video-ke-musik": {
        "title": "Ubah Video jadi Musik MP3 Online — zeConvert",
        "description": "Ubah video jadi musik atau audio MP3 dengan mudah. Gratis, cepat, tanpa daftar, dan privat.",
        "h1": "Ubah video jadi musik",
        "sub": "Pisahkan suara dari video dan simpan sebagai file musik MP3. Cocok untuk rekaman video milikmu sendiri.",
        "default_tab": "media",
        "default_img_out": "png",
        "default_doc_out": "docx",
        "extra": """<h2>Kapan konversi video ke musik berguna?</h2>
<ul><li>Menyimpan rekaman konser, acara, atau kelas yang kamu rekam sendiri sebagai audio.</li><li>Mengambil suara dari video wawancara atau rapat agar mudah didengar di perjalanan.</li><li>Membuat file audio yang lebih kecil untuk dibagikan atau dipakai di editor.</li></ul>
<h2>Format yang didukung</h2>
<p>zeConvert menerima format video dan audio yang umum seperti MP4, MKV, MOV, WebM, AVI, MP3, M4A, dan WAV, dengan ukuran file hingga 2 GB. Hasilnya dalam format MP3 atau MP4.</p>""",
    },
}

STATIC_PAGES = {
    "panduan-konversi": ("Panduan Lengkap Konversi Dokumen, Gambar, Video & Audio — zeConvert", "Panduan praktis mengubah PDF ke Word, gambar PNG/JPG/WebP/SVG, dan video ke MP3/MP4 dari browser.", """
<h1>Panduan Lengkap Konversi File di zeConvert</h1>
<p>zeConvert dirancang sebagai pusat konversi berkas serbaguna langsung dari browser. Kamu dapat memproses tiga kategori berkas utama—<strong>Dokumen</strong>, <strong>Gambar</strong>, serta <strong>Video &amp; Audio</strong>—tanpa memasang aplikasi tambahan di ponsel maupun komputer.</p>
<h2>1. Konversi Dokumen Kerja &amp; Kuliah (PDF, Word, Teks)</h2>
<ul><li><strong><a href="/pdf-ke-word">PDF ke Word (.docx)</a>:</strong> Memudahkan penyuntingan ulang laporan, makalah, atau formulir PDF di Microsoft Word dan Google Docs.</li><li><strong><a href="/word-ke-pdf">Word (.docx) ke PDF</a>:</strong> Mengunci tata letak paragraf dan tabel ke halaman A4 standar sebelum dikirim ke dosen, klien, atau percetakan.</li><li><strong>PDF ke Gambar (PNG/JPG/WebP):</strong> PDF satu halaman langsung disimpan sebagai gambar; PDF banyak halaman otomatis dikemas rapi ke dalam arsip <code>.zip</code>.</li><li><strong>Catatan TXT/Markdown ke PDF atau Word:</strong> Mengubah catatan teks biasa menjadi dokumen rapi siap bagikan.</li></ul>
<h2>2. Konversi &amp; Optimasi Gambar (PNG, JPG, WebP, SVG, ICO, PDF)</h2>
<ul><li>Gunakan tab <a href="/konverter-gambar">Gambar</a> untuk mengubah foto kamera (JPG/PNG) menjadi <strong>WebP</strong> agar pemuatan situs web lebih ringan.</li><li>Ubah file vektor <a href="/svg-ke-png">SVG ke PNG transparan</a> beresolusi tinggi atau konversi logo menjadi <code>favicon.ico</code> multi-ukuran.</li><li>Opsi kualitas <strong>Tinggi</strong>, <strong>Standar</strong>, dan <strong>Kompres Hemat</strong> membantu menyesuaikan keseimbangan antara ketajaman visual dan ukuran berkas.</li></ul>
<h2>3. Konversi Video &amp; Musik (MP4 &amp; MP3)</h2>
<ul><li>Pilih <strong>Audio MP3</strong> (128–320 kbps) untuk mengekstrak suara dari rekaman rapat, kuliah, atau video pribadi.</li><li>Pilih <strong>Video MP4</strong> (480p, 720p, hingga 1080p) dengan codec standar H.264/AAC agar lancar diputar di Android, iPhone, Smart TV, maupun editor video.</li></ul>
<h2>4. Keamanan, Privasi &amp; Etika Penggunaan</h2>
<p>Setiap pekerjaan konversi diisolasi menggunakan sesi browser milikmu sendiri sehingga tidak dapat dilihat pengunjung lain. Berkas sementara dihapus otomatis secara berkala. Pastikan selalu memproses dokumen, gambar, dan media yang kamu miliki atau berhak kamu gunakan.</p>"""),
    "panduan-dokumen-dan-gambar": ("Panduan Format Dokumen PDF/Word & Gambar WebP/PNG/SVG — zeConvert", "Pelajari perbedaan PDF vs DOCX serta perbandingan format gambar PNG, JPG, WebP, dan SVG untuk kerja dan web.", """
<h1>Panduan Memilih Format Dokumen &amp; Gambar yang Tepat</h1>
<p>Memilih ekstensi berkas yang tepat membantu menjaga kualitas tampilan dokumen sekaligus menghemat ruang penyimpanan dan kuota internet.</p>
<h2>Perbedaan PDF vs Word (.docx)</h2>
<ul><li><strong>PDF (Portable Document Format):</strong> Dirancang agar tampilan halaman tetap identik di semua layar dan printer. Gunakan PDF saat dokumen sudah final—seperti CV, invoice, kontrak, atau e-book.</li><li><strong>DOCX (Microsoft Word):</strong> Dirancang untuk penulisan dan revisi kolaboratif. Jika kamu perlu memperbaiki isi teks atau tabel dari berkas PDF milikmu, gunakan fitur <a href="/pdf-ke-word">PDF ke Word</a> terlebih dahulu, sunting isinya, lalu ekspor kembali lewat <a href="/word-ke-pdf">Word ke PDF</a>.</li></ul>
<h2>Perbandingan PNG, JPG, WebP, dan SVG</h2>
<ul><li><strong>PNG:</strong> Kompresi <em>lossless</em> (tanpa pengurangan detail) dan mendukung transparansi alfa. Tepat untuk logo, diagram, serta tangkapan layar antarmuka.</li><li><strong>JPG / JPEG:</strong> Kompresi <em>lossy</em> yang sangat efisien untuk foto pemandangan atau potret penuh warna, namun tidak mendukung latar transparan.</li><li><strong>WebP:</strong> Standar gambar modern yang mendukung foto maupun transparansi dengan ukuran jauh lebih ramping dibandingkan JPG dan PNG.</li><li><strong>SVG:</strong> Format berbasis XML matematika (vektor) yang tidak pernah pecah saat diperbesar ke ukuran spanduk sekalipun. Gunakan <a href="/svg-ke-png">SVG ke PNG</a> bila platform tujuan hanya menerima gambar piksel.</li></ul>"""),
    "panduan-bitrate-mp3": ("Panduan Memilih Bitrate MP3 & Resolusi Video MP4 — zeConvert", "Pahami perbedaan bitrate MP3 128, 192, 256, 320 kbps serta resolusi MP4 480p, 720p, dan 1080p.", """
<h1>Panduan Memilih Bitrate MP3 &amp; Resolusi Video MP4</h1>
<p>Memilih setelan kualitas yang tepat membuat hasil unduhan tetap nyaman didengar dan ditonton tanpa memboroskan ruang penyimpanan perangkat.</p>
<h2>Memahami Bitrate Audio MP3 (kbps)</h2>
<p><em>Bitrate</em> (kilobit per detik) menunjukkan seberapa banyak data audio yang disimpan setiap detik:</p>
<ul><li><strong>128 kbps (~0,9 MB per menit):</strong> Cukup jernih untuk suara manusia seperti podcast, diskusi, dan rekaman materi belajar.</li><li><strong>192 kbps (~1,4 MB per menit):</strong> Titik tengah terbaik untuk musik sehari-hari dengan ukuran file yang masih ringkas.</li><li><strong>256 kbps (~1,9 MB per menit):</strong> Kejernihan tinggi untuk pengguna earphone atau headphone berkualitas baik.</li><li><strong>320 kbps (~2,4 MB per menit):</strong> Standar tertinggi format MP3, menjaga detail instrumen dan dinamika suara mendekati sumber aslinya.</li></ul>
<h2>Memahami Resolusi Video MP4</h2>
<ul><li><strong>480p (Hemat):</strong> Ukuran paling kecil dan cepat diunduh, cocok saat kuota internet terbatas.</li><li><strong>720p (Standar HD):</strong> Gambar sudah tajam di layar smartphone dan laptop standar.</li><li><strong>1080p (Full HD):</strong> Memberikan ketajaman terbaik untuk layar besar, presentasi, dan dokumentasi jangka panjang.</li></ul>
<p>Siap mencoba? Kembali ke <a href="/">konverter utama zeConvert</a> atau baca <a href="/faq">FAQ lengkap</a>.</p>"""),
    "faq": ("Pertanyaan Umum (FAQ) — zeConvert", "Jawaban atas pertanyaan umum seputar konversi PDF, Word, Gambar, Video, dan privasi di zeConvert.", """
<h1>Pertanyaan yang Sering Diajukan (FAQ)</h1>
<p>Halaman ini merangkum pertanyaan yang paling sering diajukan pengguna mengenai layanan konversi dokumen, gambar, video, dan audio di zeConvert.</p>
<h2>Apakah semua alat konversi di zeConvert gratis?</h2>
<p>Ya, seluruh fitur konversi PDF ke Word, Word ke PDF, gambar (PNG, JPG, WebP, SVG, ICO), serta video dan audio (MP4 dan MP3) dapat dipakai gratis tanpa membuat akun.</p>
<h2>Format berkas apa saja yang didukung?</h2>
<ul><li><strong>Dokumen:</strong> Input <code>.pdf</code>, <code>.docx</code>, <code>.txt</code>, dan <code>.md</code> ke output DOCX, PDF, PNG, JPG, WebP, atau TXT.</li><li><strong>Gambar:</strong> Input PNG, JPG/JPEG, WebP, SVG, BMP, GIF, TIFF, dan ICO ke output PNG, JPG, WebP, SVG, ICO, BMP, atau PDF.</li><li><strong>Video &amp; Audio:</strong> Input MP4, MKV, MOV, WebM, AVI, MP3, M4A, WAV, OGG, FLAC, dan AAC ke output MP4 atau MP3.</li></ul>
<h2>Bagaimana jika saya mengubah PDF banyak halaman menjadi gambar PNG/JPG?</h2>
<p>Jika PDF terdiri dari 1 halaman, zeConvert langsung menghasilkan satu file gambar. Jika PDF memiliki lebih dari 1 halaman (hingga 60 halaman), seluruh halaman otomatis dikemas ke dalam satu file <code>.zip</code> yang rapi dan berurutan.</p>
<h2>Berapa batas ukuran berkas dan apakah privasi saya terjaga?</h2>
<p>Ukuran berkas unggahan didukung hingga <strong>2 GB</strong>. Tidak ada galeri atau riwayat publik—setiap hasil konversi hanya bisa diunduh oleh sesi browser pembuatnya dan otomatis dibersihkan dari server.</p>
<h2>Browser apa saja yang didukung?</h2>
<p>zeConvert mendukung browser modern di HP Android, iPhone, maupun komputer, termasuk Google Chrome, Mozilla Firefox, Microsoft Edge, dan Apple Safari.</p>"""),
    "tentang": ("Tentang zeConvert", "Tentang zeConvert, platform konversi dokumen, gambar, video, dan audio yang gratis, cepat, dan privat.", """
<h1>Tentang zeConvert</h1>
<p>zeConvert adalah platform konversi berkas online serbaguna yang memudahkan siapa saja mengubah format <strong>dokumen kerja (PDF &amp; Word)</strong>, <strong>gambar &amp; grafik vektor (PNG, JPG, WebP, SVG, ICO)</strong>, serta <strong>video &amp; audio (MP4 &amp; MP3)</strong> langsung dari satu tempat tanpa instalasi aplikasi.</p>
<h2>Prinsip kami</h2>
<ul><li><strong>Gratis dan praktis.</strong> Langsung digunakan dari browser ponsel maupun desktop tanpa registrasi akun.</li><li><strong>Privat sejak awal.</strong> Tidak ada riwayat publik; akses unduhan dikunci ke sesi browser pengguna dan berkas sementara dihapus secara otomatis.</li><li><strong>Panduan yang transparan.</strong> Kami menyediakan <a href="/panduan-konversi">panduan konversi lengkap</a>, <a href="/panduan-dokumen-dan-gambar">panduan format dokumen &amp; gambar</a>, serta <a href="/panduan-bitrate-mp3">panduan kualitas media</a> agar pengguna mendapatkan hasil optimal.</li><li><strong>Penggunaan bertanggung jawab.</strong> Gunakan layanan hanya untuk berkas dan materi yang kamu miliki atau miliki izin sah untuk memprosesnya.</li></ul>
<h2>Didukung iklan</h2>
<p>Biaya infrastruktur server zeConvert didukung oleh penayangan iklan yang relevan dari Google AdSense sehingga seluruh alat konversi tetap gratis bagi masyarakat.</p>"""),
    "kebijakan-privasi": ("Kebijakan Privasi — zeConvert", "Kebijakan privasi zeConvert: data apa yang diproses, cookie, iklan, dan penghapusan file.", """
<h1>Kebijakan Privasi</h1>
<p>Terakhir diperbarui: 20 November 2026. Kebijakan ini menjelaskan bagaimana zeConvert (zeconvert.cloud) menangani data saat kamu memakai layanan konversi dokumen, gambar, video, dan audio kami.</p>
<h2>Data yang kami proses</h2>
<ul><li><strong>Berkas yang kamu unggah atau tautan yang kamu masukkan</strong> diproses di server semata-mata untuk menghasilkan file keluaran sesuai format yang kamu minta. Berkas sumber dan hasil dihapus otomatis secara berkala, paling lama sekitar satu jam setelah pekerjaan dibuat.</li><li><strong>Alamat IP</strong> dipakai sementara untuk keamanan dan pembatasan laju permintaan agar server tetap stabil, serta tercatat pada log akses standar.</li><li>Kami tidak meminta nama, alamat email, nomor telepon, maupun kata sandi, dan tidak menyediakan pendaftaran akun.</li></ul>
<h2>Cookie</h2>
<ul><li><strong>Cookie fungsional <code>zc_owner</code></strong>: pengenal sesi acak berdurasi sekitar 24 jam agar hanya browser milikmu yang dapat melihat status dan mengunduh hasil konversimu sendiri.</li><li><strong>Cookie iklan</strong> dari Google AdSense dan mitranya pada halaman yang menayangkan iklan (dijelaskan di bawah).</li></ul>
<h2>Iklan Google AdSense</h2>
<p>Kami bekerja sama dengan Google AdSense untuk menayangkan iklan. Google dan mitra iklannya dapat menggunakan cookie untuk menampilkan iklan berdasarkan kunjunganmu ke situs ini maupun situs lain di internet. Kamu dapat mengatur atau menonaktifkan personalisasi iklan melalui <a href="https://adssettings.google.com" rel="noopener">Pengaturan Iklan Google</a> serta membaca penjelasan lengkap di <a href="https://policies.google.com/technologies/partner-sites" rel="noopener">policies.google.com/technologies/partner-sites</a>.</p>
<h2>Berbagi data &amp; keamanan</h2>
<p>Kami tidak memperjualbelikan data pengguna dan tidak pernah membagikan isi dokumen, gambar, atau media yang kamu konversi kepada pihak ketiga.</p>"""),
    "syarat-layanan": ("Syarat Layanan — zeConvert", "Syarat dan ketentuan penggunaan layanan konversi berkas zeConvert.", """
<h1>Syarat Layanan</h1>
<p>Terakhir diperbarui: 20 November 2026. Dengan mengakses dan menggunakan zeConvert, kamu menyetujui ketentuan berikut.</p>
<h2>Penggunaan yang diizinkan</h2>
<ul><li>Gunakan alat konversi dokumen, gambar, video, dan audio hanya untuk berkas milikmu sendiri, dokumen kerja/pendidikanmu, atau materi berlisensi yang mengizinkan pengubahan format.</li><li>Pengguna bertanggung jawab penuh atas isi berkas yang diunggah serta kepatuhannya terhadap peraturan perundang-undangan dan hak kekayaan intelektual.</li></ul>
<h2>Larangan</h2>
<ul><li>Dilarang mengunggah atau memproses materi ilegal, berbahaya, mengandung malware, atau melanggar hak cipta pihak lain.</li><li>Dilarang melakukan pengiriman permintaan otomatis berlebihan (<em>scraping/flooding</em>) atau mencoba mengganggu keamanan sistem.</li></ul>
<h2>Batas teknis layanan</h2>
<p>Ukuran berkas dibatasi hingga 2 GB per unggahan, dengan batas halaman dokumen dan durasi media untuk menjaga keandalan server bersama. Seluruh hasil konversi bersifat sementara dan dihapus otomatis, sehingga pengguna disarankan segera menyimpan hasil unduhannya.</p>
<h2>Penafian jaminan</h2>
<p>Layanan disediakan sebagaimana adanya (<em>as is</em>) tanpa jaminan ketersediaan tanpa henti. Simpan salinan asli dokumen pentingmu sebelum melakukan konversi.</p>
<h2>Privasi</h2>
<p>Ketentuan pengelolaan berkas dan cookie dapat dibaca pada halaman <a href="/kebijakan-privasi">Kebijakan Privasi</a>.</p>"""),
}

LEGAL_SLUGS = {"kebijakan-privasi", "syarat-layanan"}
ADSENSE_SCRIPT = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6898176272342462" crossorigin="anonymous"></script>'

TOP_NAV = (
    '<nav class="top-nav" aria-label="Navigasi utama">'
    '<a href="/panduan-konversi">Panduan</a>'
    '<a href="/faq">FAQ</a>'
    "</nav>"
)

FOOTER_NAV = (
    '<nav class="foot-nav" aria-label="Tautan situs">'
    '<a href="/">Beranda</a>'
    '<a href="/hapus-background">Hapus Background</a>'
    '<a href="/gambar-ke-pdf">Gambar ke PDF</a>'
    '<a href="/kompres-dokumen">Kompres Dokumen</a>'
    '<a href="/gabungkan-pdf">Gabungkan PDF</a>'
    '<a href="/pisah-pdf">Pisah PDF</a>'
    '<a href="/kunci-pdf">Kunci PDF</a>'
    '<a href="/resize-foto">Resize &amp; Pas Foto</a>'
    '<a href="/buat-qr">Buat QR Code</a>'
    '<a href="/kompres-video">Kompres Video</a>'
    '<a href="/tanda-tangan-pdf">Tanda Tangan PDF</a>'
    '<a href="/pdf-ke-word">PDF ke Word</a>'
    '<a href="/word-ke-pdf">Word ke PDF</a>'
    '<a href="/konverter-gambar">Konverter Gambar</a>'
    '<a href="/jpg-ke-png">JPG ke PNG</a>'
    '<a href="/svg-ke-png">SVG ke PNG</a>'
    '<a href="/mp4-ke-mp3">MP4 ke MP3</a>'
    '<a href="/video-ke-musik">Video ke Musik</a>'
    '<a href="/panduan-konversi">Panduan Konversi</a>'
    '<a href="/panduan-dokumen-dan-gambar">Panduan Dokumen &amp; Gambar</a>'
    '<a href="/panduan-bitrate-mp3">Panduan Bitrate</a>'
    '<a href="/faq">FAQ</a>'
    '<a href="/tentang">Tentang</a>'
    '<a href="/kebijakan-privasi">Kebijakan Privasi</a>'
    '<a href="/syarat-layanan">Syarat Layanan</a>'
    "</nav>"
)

LOGO = '<img class="brand-logo" src="/static/logo-zeconvert.png" alt="Logo zeConvert">'

STATIC_TEMPLATE = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><meta name="theme-color" content="#ffffff">
<title>{title}</title><meta name="description" content="{description}"><link rel="canonical" href="{canonical}">
<link rel="icon" type="image/png" href="/static/favicon.png"><link rel="apple-touch-icon" href="/static/favicon.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap">
<meta name="google-site-verification" content="o4V1oDVHP1ENSbv76zl0R63IEom_5_UqDFhKH93oFA4">
<meta name="google-adsense-account" content="ca-pub-6898176272342462">
{ad_script}
<link rel="stylesheet" href="/static/style.css?v=39"></head>
<body><div class="cv-root"><div class="cv-surface-wrap"><div class="cv-grid" aria-hidden="true"></div><div class="page"><header class="topbar"><a class="brand" href="/">{logo}<span>ze<b>Convert</b></span></a>{top_nav}</header>
<main class="card prose">{body}</main><footer>{nav}<div class="footer-studio"><span>Dibuat oleh</span><img class="footer-studio-logo" src="/static/logo-zeproduction.png" alt="zeProduction — Excellence in Creative Production"></div><p>Gunakan hanya untuk berkas dan konten yang kamu miliki atau berhak kamu proses.</p></footer></div></div></div></body></html>"""


def _mode_attrs(active: str, current: str) -> tuple[str, str]:
    is_sel = active == current
    radio_attr = "checked" if is_sel else ""
    panel_attr = "" if is_sel else 'hidden="until-found"'
    return radio_attr, panel_attr


def render_home(slug: str, host: str | None = None) -> str | None:
    meta = HOME_PAGES.get(slug)
    if meta is None:
        return None
    base = resolve_base_url(host)
    text = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    canonical = f"{base}/{slug}" if slug else f"{base}/"
    active_tab = meta.get("default_tab", "media")
    r_media, p_media = _mode_attrs(active_tab, "media")
    r_image, p_image = _mode_attrs(active_tab, "image")
    r_doc, p_doc = _mode_attrs(active_tab, "document")
    r_rmbg, p_rmbg = _mode_attrs(active_tab, "rmbg")
    values = {
        "TITLE": html.escape(meta["title"]),
        "DESC": html.escape(meta["description"], quote=True),
        "CANON": canonical,
        "H1": html.escape(meta["h1"]),
        "SUB": html.escape(meta["sub"]),
        "EXTRA": meta["extra"],
        "TOP_NAV": TOP_NAV,
        "NAV": FOOTER_NAV,
        "DEFAULT_TAB": html.escape(active_tab, quote=True),
        "DEFAULT_IMG_OUT": html.escape(meta.get("default_img_out", "png"), quote=True),
        "DEFAULT_DOC_OUT": html.escape(meta.get("default_doc_out", "docx"), quote=True),
        "DEFAULT_DOC_SUB": html.escape(meta.get("default_doc_sub", "convert"), quote=True),
        "DEFAULT_IMG_SUB": html.escape(meta.get("default_img_sub", "convert"), quote=True),
        "DEFAULT_MEDIA_SUB": html.escape(meta.get("default_media_sub", "link"), quote=True),
        "RADIO_MEDIA_ATTR": r_media,
        "RADIO_IMAGE_ATTR": r_image,
        "RADIO_DOC_ATTR": r_doc,
        "RADIO_RMBG_ATTR": r_rmbg,
        "PANEL_MEDIA_ATTR": p_media,
        "PANEL_IMAGE_ATTR": p_image,
        "PANEL_DOC_ATTR": p_doc,
        "PANEL_RMBG_ATTR": p_rmbg,
    }
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def render_static(slug: str, host: str | None = None) -> str | None:
    page = STATIC_PAGES.get(slug)
    if page is None:
        return None
    base = resolve_base_url(host)
    title, description, body = page
    ad_script = "" if slug in LEGAL_SLUGS else ADSENSE_SCRIPT
    return STATIC_TEMPLATE.format(
        title=html.escape(title),
        description=html.escape(description, quote=True),
        canonical=f"{base}/{slug}",
        logo=LOGO,
        top_nav=TOP_NAV,
        body=body,
        nav=FOOTER_NAV,
        ad_script=ad_script,
    )


def sitemap(host: str | None = None) -> str:
    base = resolve_base_url(host)
    slugs = [slug for slug in HOME_PAGES] + list(STATIC_PAGES)
    urls = "".join(f"<url><loc>{base}/{slug}</loc></url>" for slug in slugs)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'


def robots(host: str | None = None) -> str:
    base = resolve_base_url(host)
    return f"User-agent: *\nDisallow: /api/\nAllow: /\n\nSitemap: {base}/sitemap.xml\n"
