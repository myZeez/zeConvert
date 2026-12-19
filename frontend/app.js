const $ = (selector) => document.querySelector(selector);
const input = $('#media-url');
const preview = $('#preview-section');
const player = $('#preview-player');
const fileInput = $('#media-file');
const fileLabel = $('#file-label');
const uploadButton = $('#process-upload');
const pasteButton = $('#paste-url');

const imageInput = $('#image-file');
const imageLabel = $('#image-file-label');
const imageOutput = $('#image-output');
const imageQuality = $('#image-quality');
const imageButton = $('#process-image');

const docInput = $('#doc-file');
const docLabel = $('#doc-file-label');
const docOutput = $('#doc-output');
const docQuality = $('#doc-quality');
const docButton = $('#process-doc');
const docDropHint = $('#doc-drop-hint');

let currentJobId = null;
let pollTimer = null;
let selectedFile = null;
let selectedImageFile = null;
let selectedDocFile = null;
let previewObjectUrl = null;
let currentPreviewId = null;
let previewSourceValue = null;

(function initHeroTypewriter() {
  const h1 = $('#pv-h1-main') || $('.hero-copy h1');
  if (!h1) return;
  const text = h1.textContent.trim();
  if (!/^Ubah\s+.+\s+jadi\s+musik$/i.test(text)) return;

  h1.setAttribute('aria-label', 'Ubah video jadi musik, PDF jadi Word, Word jadi PDF, dan gambar jadi PNG, WebP, atau SVG');

  const wrap = document.createElement('span');
  wrap.className = 'hero-typed-wrap';
  wrap.setAttribute('aria-hidden', 'true');

  const srcSpan = document.createElement('span');
  srcSpan.className = 'hero-src';
  srcSpan.textContent = 'video';

  const midSpan = document.createElement('span');
  midSpan.className = 'hero-mid';
  midSpan.textContent = ' jadi ';

  const dstSpan = document.createElement('span');
  dstSpan.id = 'hero-typed';
  dstSpan.className = 'hero-typed';
  dstSpan.textContent = 'musik';

  const caret = document.createElement('span');
  caret.className = 'hero-caret';

  wrap.append(srcSpan, midSpan, dstSpan, caret);
  h1.textContent = '';
  h1.append(document.createTextNode('Ubah '), wrap);

  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  const pairs = [
    { src: 'video', dst: 'musik' },
    { src: 'PDF', dst: 'Word' },
    { src: 'Word', dst: 'PDF' },
    { src: 'JPG', dst: 'PNG' },
    { src: 'foto', dst: 'WebP' },
    { src: 'link', dst: 'MP4' },
  ];

  let pairIndex = 0;
  let charIndex = `${pairs[0].src} jadi ${pairs[0].dst}`.length;
  let isDeleting = true;

  function renderPhrase(pair, count) {
    const mid = ' jadi ';
    const srcLen = pair.src.length;
    const midEnd = srcLen + mid.length;

    srcSpan.textContent = pair.src.slice(0, Math.min(count, srcLen));
    midSpan.textContent = count > srcLen ? mid.slice(0, Math.min(count - srcLen, mid.length)) : '';
    dstSpan.textContent = count > midEnd ? pair.dst.slice(0, count - midEnd) : '';
  }

  function step() {
    const pair = pairs[pairIndex];
    const fullLen = `${pair.src} jadi ${pair.dst}`.length;

    if (isDeleting) {
      charIndex -= 1;
      renderPhrase(pair, charIndex);
      caret.classList.add('is-typing');
      if (charIndex === 0) {
        isDeleting = false;
        pairIndex = (pairIndex + 1) % pairs.length;
        window.setTimeout(step, 260);
        return;
      }
      window.setTimeout(step, 40);
      return;
    }

    charIndex += 1;
    renderPhrase(pair, charIndex);
    if (charIndex === fullLen) {
      caret.classList.remove('is-typing');
      isDeleting = true;
      window.setTimeout(step, 1900);
      return;
    }
    caret.classList.add('is-typing');
    window.setTimeout(step, 74);
  }

  window.setTimeout(step, 1900);
}());

function setButtonLabel(button, text) {
  if (!button) return;
  const target = button.querySelector('.btn-text') || button;
  target.textContent = text;
}

// --- 3-Card Feature Switcher (Native Radio Choice Cards + hidden="until-found") ---
const converterHub = $('#converter-tabs');
const modeRadios = Array.from(document.querySelectorAll('input[name="converter-mode"]'));
const workspacePanels = new Map([
  ['media', $('#panel-media')],
  ['image', $('#panel-image')],
  ['document', $('#panel-doc')],
  ['rmbg', $('#panel-rmbg')],
]);

function selectConverterMode(modeName) {
  for (const radio of modeRadios) {
    const isSel = radio.value === modeName;
    radio.checked = isSel;
    const panel = workspacePanels.get(radio.value);
    if (panel) {
      if (isSel) panel.removeAttribute('hidden');
      else panel.setAttribute('hidden', 'until-found');
    }
  }
}

// --- Video & Music Sub-mode (Link vs Local File vs Compress) ---
const mediaLinkPane = $('#media-link-Pane');
const mediaFilePane = $('#media-file-Pane');
const mediaCompressPane = $('#media-compress-Pane');
const mediaSrcLinkBtn = $('#media-src-link');
const mediaSrcFileBtn = $('#media-src-file');
const mediaSrcCompressBtn = $('#media-src-compress');

function setMediaSubmode(submode, { triggerPicker = false } = {}) {
  const mode = ['link', 'file', 'compress'].includes(submode) ? submode : 'link';
  mediaLinkPane?.classList.toggle('hidden', mode !== 'link');
  mediaFilePane?.classList.toggle('hidden', mode !== 'file');
  mediaCompressPane?.classList.toggle('hidden', mode !== 'compress');
  mediaSrcLinkBtn?.classList.toggle('is-active', mode === 'link');
  mediaSrcFileBtn?.classList.toggle('is-active', mode === 'file');
  mediaSrcCompressBtn?.classList.toggle('is-active', mode === 'compress');
  mediaSrcLinkBtn?.setAttribute('aria-pressed', String(mode === 'link'));
  mediaSrcFileBtn?.setAttribute('aria-pressed', String(mode === 'file'));
  mediaSrcCompressBtn?.setAttribute('aria-pressed', String(mode === 'compress'));
  if (mode === 'file' && triggerPicker && fileInput) {
    window.setTimeout(() => fileInput.click(), 80);
  } else if (mode === 'link' && input) {
    input.focus();
  }
}

mediaSrcLinkBtn?.addEventListener('click', () => setMediaSubmode('link'));
mediaSrcFileBtn?.addEventListener('click', () => setMediaSubmode('file'));
mediaSrcCompressBtn?.addEventListener('click', () => setMediaSubmode('compress'));
$('#omni-upload-btn')?.addEventListener('click', () => setMediaSubmode('file', { triggerPicker: true }));
if (converterHub?.dataset.defaultMediaSub && converterHub.dataset.defaultMediaSub !== 'link') {
  setMediaSubmode(converterHub.dataset.defaultMediaSub);
}

// Allow dropping a local video/audio file directly onto the media omnibox even when in Link sub-mode
const mediaOmnibox = $('#omnibox');
mediaOmnibox?.addEventListener('dragover', (event) => {
  if (event.dataTransfer?.types?.includes('Files')) {
    event.preventDefault();
  }
});
mediaOmnibox?.addEventListener('drop', (event) => {
  const dropped = event.dataTransfer?.files?.[0];
  if (dropped) {
    event.preventDefault();
    setMediaSubmode('file');
    setSelectedFile(dropped);
  }
});

// --- Preset Pills Synchronization ---
const imgPresetBtns = Array.from(document.querySelectorAll('[data-img-preset]'));
const docPresetBtns = Array.from(document.querySelectorAll('[data-doc-preset]'));

const DOC_HINTS = {
  docx: 'Unggah berkas .pdf (hingga 200 halaman) untuk diubah menjadi Word (.docx)',
  pdf: 'Unggah berkas Word (.docx), .txt, atau .md untuk disimpan menjadi PDF A4',
  png: 'Unggah berkas .pdf untuk dirender menjadi gambar PNG tajam (atau .zip jika multi-halaman)',
  jpg: 'Unggah berkas .pdf untuk dirender menjadi gambar JPG ringkas (atau .zip jika multi-halaman)',
  webp: 'Unggah berkas .pdf untuk dirender menjadi gambar WebP hemat ukuran',
  txt: 'Unggah berkas .pdf atau .docx untuk mengekstrak seluruh isi teksnya (.txt)',
};

function syncImgPresetPills() {
  if (!imageOutput) return;
  const active = imageOutput.value;
  for (const btn of imgPresetBtns) {
    const match = btn.dataset.imgPreset === active;
    btn.classList.toggle('is-active', match);
    btn.setAttribute('aria-pressed', String(match));
  }
}

function syncDocPresetPills() {
  if (!docOutput) return;
  const active = docOutput.value;
  for (const btn of docPresetBtns) {
    const match = btn.dataset.docPreset === active;
    btn.classList.toggle('is-active', match);
    btn.setAttribute('aria-pressed', String(match));
  }
  if (docDropHint && !selectedDocFile && DOC_HINTS[active]) {
    docDropHint.textContent = DOC_HINTS[active];
  }
}

(function initConverterHub() {
  if (!converterHub) return;
  const defaultImgOut = converterHub.dataset.defaultImgOut;
  const defaultDocOut = converterHub.dataset.defaultDocOut;
  if (defaultImgOut && imageOutput && imageOutput.querySelector(`option[value="${defaultImgOut}"]`)) {
    imageOutput.value = defaultImgOut;
  }
  if (defaultDocOut && docOutput && docOutput.querySelector(`option[value="${defaultDocOut}"]`)) {
    docOutput.value = defaultDocOut;
  }

  for (const radio of modeRadios) {
    radio.addEventListener('change', () => {
      if (radio.checked) selectConverterMode(radio.value);
    });
  }

  for (const [name, panel] of workspacePanels.entries()) {
    panel?.addEventListener('beforematch', () => selectConverterMode(name));
  }

  for (const btn of imgPresetBtns) {
    btn.addEventListener('click', () => {
      if (!imageOutput) return;
      imageOutput.value = btn.dataset.imgPreset;
      updateImageButtonLabel();
    });
  }

  for (const btn of docPresetBtns) {
    btn.addEventListener('click', () => {
      if (!docOutput) return;
      const target = btn.dataset.docPreset;
      const opt = docOutput.querySelector(`option[value="${target}"]`);
      if (opt && opt.disabled) {
        // Reset current doc selection if user switches to an incompatible preset mode
        selectedDocFile = null;
        docButton.disabled = true;
        docLabel.textContent = 'Pilih atau jatuhkan file PDF, Word (.docx), atau TXT';
        Array.from(docOutput.options).forEach((o) => { o.disabled = false; o.hidden = false; });
      }
      docOutput.value = target;
      updateDocButtonLabel();
    });
  }
}());

function syncPasteButton() {
  if (!pasteButton || !input) return;
  const hasValue = Boolean(input.value.trim());
  setButtonLabel(pasteButton, hasValue ? 'Hapus' : 'Tempel');
  const label = hasValue ? 'Hapus URL' : 'Tempel dari clipboard';
  pasteButton.title = label;
  pasteButton.setAttribute('aria-label', label);
  const icon = pasteButton.querySelector('svg');
  if (icon) {
    icon.innerHTML = hasValue
      ? '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'
      : '<rect width="8" height="4" x="8" y="2" rx="1" ry="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>';
  }
}

input?.addEventListener('input', syncPasteButton);
input?.addEventListener('paste', () => {
  window.setTimeout(() => {
    syncPasteButton();
    const value = input.value.trim();
    if (value.startsWith('https://')) inspectUrl(value, { silent: true });
  }, 0);
});
input?.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {
    event.preventDefault();
    $('#process-url').click();
  }
});

if (pasteButton) {
  pasteButton.addEventListener('click', async () => {
    if (input.value.trim()) {
      input.value = '';
      currentPreviewId = null;
      previewSourceValue = null;
      $('#source-status').classList.add('hidden');
      preview.classList.add('hidden');
      syncPasteButton();
      input.focus();
      return;
    }
    try {
      const text = await navigator.clipboard.readText();
      if (text && text.trim()) {
        input.value = text.trim();
        syncPasteButton();
        input.focus();
        if (input.value.startsWith('https://')) inspectUrl(input.value, { silent: true });
      } else {
        showStatus('Clipboard kosong. Salin tautan terlebih dahulu.', 'error');
        input.focus();
      }
    } catch {
      showStatus('Akses clipboard diblokir browser. Tempel manual dengan Ctrl+V.', 'error');
      input.focus();
    }
  });
}

function showStatus(message, variant = 'error', stateLabel = null) {
  const status = $('#source-status');
  $('#source-state').textContent = stateLabel || (variant === 'success' ? 'Siap' : 'Perlu tindakan');
  $('#source-message').textContent = message;
  status.className = `source-status ${variant}`;
  status.classList.remove('hidden');
}

function sourceState(resolution) {
  if (resolution.can_process) return 'Sumber media terdeteksi · siap diproses';
  if (resolution.metadata_available) return 'Metadata tersedia · file sumber tidak tersedia';
  if (resolution.can_embed) return 'Embed tersedia · sumber media belum tersedia';
  if (resolution.status === 'invalid_url') return 'URL tidak valid';
  return 'Sumber media tidak dapat diproses';
}

function errorText(detail, fallback) {
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') return [detail.message, detail.next_step].filter(Boolean).join(' ');
  return fallback;
}

function getPlatformLink(value, resolution = null) {
  try {
    let url;
    try {
      url = new URL(resolution?.webpage_url || value);
    } catch {
      url = new URL(value);
    }
    const host = url.hostname.toLowerCase().replace(/^www\./, '');
    const isHost = (domain) => host === domain || host.endsWith(`.${domain}`);
    if (isHost('youtu.be') || isHost('youtube.com')) {
      const pathId = isHost('youtu.be')
        ? url.pathname.split('/').filter(Boolean)[0]
        : url.pathname.replace(/\/$/, '') === '/watch'
          ? url.searchParams.get('v')
          : url.pathname.match(/^\/(?:embed|shorts|live|v)\/([^/?]+)/)?.[1];
      const id = (pathId && /^[\w-]{11}$/.test(pathId) ? pathId : null)
        || (resolution?.video_id && /^[\w-]{11}$/.test(String(resolution.video_id)) ? String(resolution.video_id) : null);
      return id ? { platform: 'YouTube', embed: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}` } : { platform: 'YouTube', error: 'Tautan YouTube tidak dikenali. Gunakan link video, Shorts, atau Live yang valid.' };
    }
    if (isHost('instagram.com')) {
      const match = url.pathname.match(/^\/(?:[\w.-]+\/)?(p|reel|reels|tv)\/([^/]+)/);
      if (match) {
        const kind = match[1] === 'reels' ? 'reel' : match[1];
        return { platform: 'Instagram', embed: `https://www.instagram.com/${kind}/${encodeURIComponent(match[2])}/embed/` };
      }
      return { platform: 'Instagram', error: 'Instagram hanya bisa menampilkan postingan atau Reel publik yang menyediakan embed.' };
    }
    if (isHost('facebook.com') || isHost('fb.watch')) {
      const embed = new URL('https://www.facebook.com/plugins/video.php');
      embed.searchParams.set('href', url.href); embed.searchParams.set('show_text', 'false'); embed.searchParams.set('width', '720');
      return { platform: 'Facebook', embed: embed.href };
    }
    if (isHost('tiktok.com')) {
      const pathId = url.pathname.match(/^\/@[^/]+\/(?:video|photo)\/(\d+)/)?.[1] || url.pathname.match(/^\/(?:v|embed(?:\/v2)?)\/(\d+)/)?.[1];
      const id = pathId || (/^\d+$/.test(String(resolution?.video_id || '')) ? String(resolution.video_id) : null);
      return id ? { platform: 'TikTok', embed: `https://www.tiktok.com/embed/v2/${encodeURIComponent(id)}` } : { platform: 'TikTok' };
    }
    return null;
  } catch { return null; }
}

function setExpanded(on) {
  preview.classList.toggle('expanded', on);
  const button = $('#expand-preview');
  button.textContent = on ? 'Perkecil' : 'Perbesar'; button.setAttribute('aria-pressed', String(on));
}
$('#expand-preview')?.addEventListener('click', () => setExpanded(!preview.classList.contains('expanded')));

function showPreview({ title, details, element }) {
  const expandBtn = $('#expand-preview');
  if (element) {
    player.classList.remove('hidden');
    player.replaceChildren(element);
    expandBtn?.classList.remove('hidden');
  } else {
    player.replaceChildren();
    player.classList.add('hidden');
    expandBtn?.classList.add('hidden');
  }
  $('#preview-title').textContent = title;
  $('#preview-details').textContent = details;
  preview.classList.remove('hidden');
  setExpanded(false);
}

function formatDuration(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  if (!total) return '';
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}

function triggerBrowserDownload(url, filename) {
  const link = document.createElement('a');
  link.href = url;
  if (filename) link.download = filename;
  link.style.display = 'none';
  document.body.append(link);
  link.click();
  link.remove();
}

async function inspectUrl(value, { silent = false } = {}) {
  const button = $('#show-link');
  button.disabled = true;
  if (!silent) setButtonLabel(button, 'Memeriksa…');
  try {
    const classifyResponse = await fetch('/api/media/inspect', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: value }) });
    if (!classifyResponse.ok) {
      if (!silent) throw new Error('Tidak dapat memeriksa metadata saat ini.');
      return;
    }
    const resolution = await classifyResponse.json();
    if (resolution.can_embed) {
      const platform = getPlatformLink(value, resolution);
      let element = null;
      if (platform?.embed) {
        const frame = document.createElement('iframe'); frame.src = platform.embed; frame.title = `${platform.platform} video embed`;
        frame.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
        frame.referrerPolicy = 'strict-origin-when-cross-origin'; frame.allowFullscreen = true;
        element = frame;
      } else if (resolution.thumbnail) {
        const img = document.createElement('img');
        img.src = resolution.thumbnail;
        img.alt = resolution.title || 'Pratinjau';
        img.referrerPolicy = 'no-referrer';
        element = img;
      }
      if (!element && !resolution.can_process && !resolution.metadata_available) {
        if (!silent) showStatus(platform?.error || resolution.message, 'error');
        return;
      }
      if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; }
      currentPreviewId = null; previewSourceValue = value;
      const platformName = platform?.platform || resolution.provider || 'Platform';
      const metadata = [resolution.author, resolution.duration && formatDuration(resolution.duration)].filter(Boolean).join(' · ');
      showPreview({ title: resolution.title || `Video ${platformName}`, details: metadata || `Embed ${platformName}`, element });
      showStatus([resolution.message, resolution.next_step].filter(Boolean).join(' '), resolution.can_process || resolution.metadata_available ? 'success' : 'error', sourceState(resolution));
      return;
    }
    if (silent) return;
    if (!resolution.can_process) { showStatus(`${resolution.message} ${resolution.next_step}`, 'error', sourceState(resolution)); return; }
    const response = await fetch('/api/previews', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: value }) });
    const data = await response.json();
    if (!response.ok) throw new Error(errorText(data.detail, 'Media tidak dapat dipratinjau.'));
    currentPreviewId = data.id; previewSourceValue = value;
    if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; }
    const isVideo = data.mime_type.startsWith('video/');
    const media = document.createElement(isVideo ? 'video' : 'audio');
    media.controls = true; media.preload = 'metadata';
    const source = document.createElement('source'); source.src = data.player_url; source.type = data.mime_type;
    media.append(source);
    const details = [data.format || data.mime_type, data.resolution, data.video_codec && `Video ${data.video_codec}`, data.audio_codec && `Audio ${data.audio_codec}`, formatDuration(data.duration), `${(data.size / 1024 / 1024).toFixed(2)} MB`].filter(Boolean).join(' · ');
    showPreview({ title: data.title, details, element: media });
    showStatus('Media siap diputar atau langsung dikonversi ke MP4/MP3.', 'success', 'Sumber media tersedia');
  } catch (error) {
    if (!silent) showStatus(error.message, 'error');
  } finally {
    button.disabled = false;
    setButtonLabel(button, 'Cek dulu');
  }
}

$('#show-link')?.addEventListener('click', () => {
  const value = input.value.trim();
  if (!value) { input.focus(); return; }
  inspectUrl(value, { silent: false });
});

$('#url-output')?.addEventListener('change', () => {
  const mp3 = $('#url-output').value === 'mp3';
  $('#url-bitrate-field').classList.toggle('hidden', !mp3);
  $('#url-quality-field').classList.toggle('hidden', mp3);
});
$('#url-output')?.dispatchEvent(new Event('change'));

function updateUploadOutput() {
  if (!uploadButton) return;
  const output = $('#upload-output').value;
  $('#upload-bitrate-field').classList.toggle('hidden', output !== 'mp3');
  $('#upload-quality-field').classList.toggle('hidden', output !== 'mp4');
  setButtonLabel(uploadButton, `Ubah ke ${output.toUpperCase()}`);
}
$('#upload-output')?.addEventListener('change', updateUploadOutput);

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function setSelectedFile(file) {
  if (!file) return;
  if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; }
  selectedFile = null;
  uploadButton.disabled = true;
  if (file.size > 2048 * 1024 * 1024) { fileLabel.textContent = 'Pilih atau jatuhkan video/audio dari perangkatmu'; showStatus('Ukuran file maksimal 2 GB.', 'error'); return; }
  selectedFile = file;
  currentPreviewId = null; previewSourceValue = null;
  fileLabel.textContent = `${file.name} · ${formatSize(file.size)}`;
  uploadButton.disabled = false;
  if (file.type.startsWith('video/') || file.type.startsWith('audio/')) {
    previewObjectUrl = URL.createObjectURL(file);
    const media = document.createElement(file.type.startsWith('video/') ? 'video' : 'audio');
    media.controls = true; media.preload = 'metadata'; media.src = previewObjectUrl;
    const kind = file.type.startsWith('video/') ? 'Video lokal' : 'Audio lokal';
    showPreview({ title: file.name, details: `${kind} · ${formatSize(file.size)}`, element: media });
    media.addEventListener('loadedmetadata', () => {
      const duration = Number.isFinite(media.duration) ? ` · ${formatDuration(media.duration)}` : '';
      $('#preview-details').textContent = `${kind} · ${formatSize(file.size)}${duration}`;
    }, { once: true });
    showStatus(`Berkas siap dikonversi ke ${$('#upload-output').value.toUpperCase()}.`, 'success', 'Berkas siap');
  } else preview.classList.add('hidden');
}

function bindDropZone(zoneEl, inputEl, onFile) {
  if (!zoneEl || !inputEl) return;
  inputEl.addEventListener('change', () => onFile(inputEl.files[0]));
  zoneEl.addEventListener('dragover', (event) => { event.preventDefault(); zoneEl.classList.add('drag'); });
  zoneEl.addEventListener('dragleave', () => zoneEl.classList.remove('drag'));
  zoneEl.addEventListener('drop', (event) => {
    event.preventDefault();
    zoneEl.classList.remove('drag');
    if (event.dataTransfer.files[0]) onFile(event.dataTransfer.files[0]);
  });
}

bindDropZone($('#drop-zone'), fileInput, setSelectedFile);

// --- Image Converter Logic ---
function updateImageButtonLabel() {
  if (!imageButton || !imageOutput) return;
  setButtonLabel(imageButton, `Ubah ke ${imageOutput.value.toUpperCase()}`);
}
imageOutput?.addEventListener('change', updateImageButtonLabel);

function setSelectedImage(file) {
  if (!file) return;
  if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; }
  selectedImageFile = null;
  imageButton.disabled = true;
  if (file.size > 2048 * 1024 * 1024) {
    imageLabel.textContent = 'Pilih atau jatuhkan gambar di sini';
    showStatus('Ukuran gambar maksimal 2 GB.', 'error');
    return;
  }
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  const validExts = ['png', 'jpg', 'jpeg', 'webp', 'heic', 'heif', 'svg', 'bmp', 'gif', 'tiff', 'tif', 'ico'];
  if (!validExts.includes(ext)) {
    showStatus('Format gambar tidak didukung. Gunakan PNG, JPG, WebP, HEIC, SVG, BMP, GIF, TIFF, atau ICO.', 'error');
    return;
  }
  selectedImageFile = file;
  imageLabel.textContent = `${file.name} · ${formatSize(file.size)}`;
  if (imageOutput.value === ext || (ext === 'jpeg' && imageOutput.value === 'jpg')) {
    imageOutput.value = ext === 'png' ? 'webp' : 'png';
  }
  updateImageButtonLabel();
  imageButton.disabled = false;

  previewObjectUrl = URL.createObjectURL(file);
  const img = document.createElement('img');
  img.src = previewObjectUrl;
  img.alt = file.name;
  showPreview({ title: file.name, details: `Gambar ${ext.toUpperCase()} · ${formatSize(file.size)}`, element: img });
  showStatus(`Gambar siap dikonversi ke ${imageOutput.value.toUpperCase()}.`, 'success', 'Berkas siap');
}
bindDropZone($('#image-drop-zone'), imageInput, setSelectedImage);

// --- Document Converter Logic ---
const DOC_ALLOWED_TARGETS = {
  pdf: ['docx', 'png', 'jpg', 'webp', 'txt'],
  docx: ['pdf', 'txt'],
  txt: ['pdf', 'docx'],
  md: ['pdf', 'docx'],
  jpg: ['pdf'],
  jpeg: ['pdf'],
  png: ['pdf'],
  webp: ['pdf'],
  bmp: ['pdf'],
  gif: ['pdf'],
  tiff: ['pdf'],
  tif: ['pdf'],
  svg: ['pdf'],
};

function updateDocButtonLabel() {
  if (!docButton || !docOutput) return;
  setButtonLabel(docButton, `Ubah ke ${docOutput.value.toUpperCase()}`);
  syncDocPresetPills();
}
docOutput?.addEventListener('change', updateDocButtonLabel);

function syncDocOptionsForExt(ext) {
  if (!docOutput) return;
  const allowed = DOC_ALLOWED_TARGETS[ext] || ['docx', 'pdf', 'png', 'jpg', 'webp', 'txt'];
  Array.from(docOutput.options).forEach((opt) => {
    opt.disabled = !allowed.includes(opt.value);
    opt.hidden = !allowed.includes(opt.value);
  });
  for (const btn of docPresetBtns) {
    btn.disabled = !allowed.includes(btn.dataset.docPreset);
  }
  if (!allowed.includes(docOutput.value)) {
    docOutput.value = allowed[0];
  }
  updateDocButtonLabel();
}

function setSelectedDoc(file) {
  if (!file) return;
  if (previewObjectUrl) { URL.revokeObjectURL(previewObjectUrl); previewObjectUrl = null; }
  selectedDocFile = null;
  docButton.disabled = true;
  if (file.size > 2048 * 1024 * 1024) {
    docLabel.textContent = 'Pilih atau jatuhkan file PDF, Word (.docx), atau TXT';
    showStatus('Ukuran dokumen maksimal 2 GB.', 'error');
    return;
  }
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  if (!DOC_ALLOWED_TARGETS[ext]) {
    showStatus('Format dokumen belum didukung. Gunakan file .pdf, .docx, .txt, atau .md.', 'error');
    return;
  }
  selectedDocFile = file;
  docLabel.textContent = `${file.name} · ${formatSize(file.size)}`;
  if (docDropHint) {
    docDropHint.textContent = `Berkas ${ext.toUpperCase()} dipilih · pilih format tujuan di bawah lalu klik Konversi`;
  }
  syncDocOptionsForExt(ext);
  docButton.disabled = false;
  showPreview({ title: file.name, details: `Dokumen ${ext.toUpperCase()} · ${formatSize(file.size)}`, element: null });
  showStatus(`Dokumen siap dikonversi ke ${docOutput.value.toUpperCase()}.`, 'success', 'Dokumen siap');
}
bindDropZone($('#doc-drop-zone'), docInput, setSelectedDoc);

function showJob(job) {
  $('#job-section').classList.remove('hidden');
  $('#job-name').textContent = job.output_name || job.filename;
  $('#job-status').textContent = job.stage;
  $('#job-message').textContent = job.message || '';
  Loader.update(job);
  const badge = $('#job-badge'); badge.textContent = job.status === 'completed' ? 'Selesai' : job.status === 'failed' ? 'Gagal' : job.status === 'queued' ? 'Antrean' : 'Memproses';
  badge.className = `badge ${job.status === 'completed' ? 'done' : ['failed', 'canceled'].includes(job.status) ? 'failed' : ''}`;
  if (job.status === 'completed') showStatus(job.message || 'File siap diunduh.', 'success', 'Konversi selesai');
  else if (job.status === 'failed') showStatus(job.message || 'Pemrosesan gagal.', 'error', 'Proses gagal');
  else if (job.status === 'canceled') showStatus(job.message || 'Pekerjaan dibatalkan.', 'error', 'Dibatalkan');
  else {
    const processingState = job.status === 'queued' ? 'Menunggu pemrosesan'
      : job.stage === 'Mengunduh media' || job.stage === 'Mengambil media' ? 'Sedang mengunduh'
        : job.stage.startsWith('Memvalidasi') || job.stage.startsWith('Memeriksa') ? 'Sedang memeriksa'
          : job.stage.startsWith('Mengonversi') || job.stage === 'Menggabungkan bagian' ? 'Sedang mengonversi' : 'Sedang diproses';
    showStatus(job.message || job.stage, 'success', processingState);
  }
  $('#job-ad').classList.remove('hidden');
  $('#cancel-job').classList.toggle('hidden', !['queued', 'processing'].includes(job.status));
  const result = $('#job-result');
  if (job.status === 'completed') {
    result.classList.remove('hidden');
    $('#result-name').textContent = job.output_name;
    $('#result-size').textContent = job.output_size ? formatSize(job.output_size) : '';
    const dl = $('#download-result');
    dl.href = job.download_url || `/api/jobs/${encodeURIComponent(job.id)}/download`;
    if (job.output_name) dl.download = job.output_name;
  } else result.classList.add('hidden');
  $('#job-privacy').classList.toggle('hidden', job.status !== 'completed');
}

function showQuickReady(data) {
  clearInterval(pollTimer);
  currentJobId = null;
  if (data.title || data.thumbnail) {
    let element = null;
    if (data.thumbnail) {
      const img = document.createElement('img');
      img.src = data.thumbnail;
      img.alt = data.title || 'Pratinjau';
      img.referrerPolicy = 'no-referrer';
      element = img;
    }
    const details = [data.author, data.duration && formatDuration(data.duration), data.filesize && formatSize(data.filesize)].filter(Boolean).join(' · ') || 'Siap diunduh via browser';
    if (element || preview.classList.contains('hidden')) {
      showPreview({ title: data.title || data.output_name, details, element });
    }
  }
  const nowSec = Date.now() / 1000;
  showJob({
    id: data.token,
    filename: data.output_name,
    output_name: data.output_name,
    output_kind: data.output_kind,
    output_size: data.filesize || null,
    download_url: data.download_url,
    status: 'completed',
    stage: 'Siap diunduh via browser',
    progress: 100,
    message: 'Pengunduhan langsung dimulai di browser. Klik Download jika perlu mengunduh ulang.',
    created_at: nowSec,
    updated_at: nowSec,
  });
  showStatus('Link siap! Pengunduhan langsung dimulai di browser.', 'success', 'Langsung diunduh');
}

async function watchJob(job, { autoDownload = false } = {}) {
  currentJobId = job.id;
  showJob(job);
  clearInterval(pollTimer);
  if (job.status === 'completed') {
    if (autoDownload) {
      triggerBrowserDownload(`/api/jobs/${encodeURIComponent(job.id)}/download`, job.output_name);
    }
    return;
  }
  if (['failed', 'canceled'].includes(job.status)) return;

  let downloaded = false;
  pollTimer = setInterval(async () => {
    try {
      const response = await fetch(`/api/jobs/${encodeURIComponent(currentJobId)}`);
      if (!response.ok) throw new Error('Pekerjaan tidak tersedia.');
      const latest = await response.json();
      showJob(latest);
      if (['completed', 'failed', 'canceled'].includes(latest.status)) {
        clearInterval(pollTimer);
        if (latest.status === 'completed' && autoDownload && !downloaded) {
          downloaded = true;
          triggerBrowserDownload(`/api/jobs/${encodeURIComponent(latest.id)}/download`, latest.output_name);
        }
      }
    } catch (error) {
      clearInterval(pollTimer);
      $('#job-message').textContent = error.message;
    }
  }, 350);
}

$('#process-url')?.addEventListener('click', async () => {
  const value = input.value.trim();
  if (!value) { showStatus('Masukkan tautan media HTTPS terlebih dahulu.', 'error'); return; }
  const button = $('#process-url'); button.disabled = true; setButtonLabel(button, 'Membaca link…');
  try {
    const body = { output: $('#url-output').value, bitrate: Number($('#url-bitrate').value), quality: $('#url-quality').value };
    if (currentPreviewId && previewSourceValue === value) {
      body.preview_id = currentPreviewId;
    } else {
      body.url = value;
      const quickRes = await fetch('/api/media/quick', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const quickData = await quickRes.json().catch(() => ({}));
      if (quickRes.ok && quickData.download_url) {
        showQuickReady(quickData);
        triggerBrowserDownload(quickData.download_url, quickData.output_name);
        return;
      }
      const detail = quickData.detail;
      const shouldFallback = quickRes.status >= 500 || (detail && typeof detail === 'object' && detail.code === 'stream_unavailable' && String(detail.message || '').includes('Stream langsung tidak tersedia'));
      if (!shouldFallback) {
        if (detail && typeof detail === 'object') showStatus([detail.message, detail.next_step].filter(Boolean).join(' '), 'error', 'Sumber tidak dapat diproses');
        else throw new Error(errorText(detail, 'Tidak dapat memproses URL.'));
        return;
      }
      setButtonLabel(button, 'Memulai…');
    }

    const response = await fetch('/api/jobs/download', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const data = await response.json(); if (!response.ok) {
      const detail = data.detail;
      if (detail && typeof detail === 'object') showStatus([detail.message, detail.next_step].filter(Boolean).join(' '), 'error', 'Sumber tidak dapat diproses');
      else throw new Error(errorText(detail, 'Tidak dapat memproses URL.'));
      return;
    }
    currentPreviewId = null; previewSourceValue = null;
    showStatus('Permintaan diterima. Sedang menyiapkan media sebelum konversi.', 'success', 'Menunggu pemrosesan');
    await watchJob(data);
  } catch (error) { showStatus(error.message, 'error'); }
  finally { button.disabled = false; setButtonLabel(button, 'Unduh sekarang'); }
});

uploadButton?.addEventListener('click', async () => {
  const file = selectedFile; if (!file) return;
  const target = $('#upload-output').value;
  const startSec = ($('#upload-start')?.value || '').trim();
  const endSec = ($('#upload-end')?.value || '').trim();
  const useQuickTool = ['wav', 'm4a', 'ogg', 'gif'].includes(target) || Boolean(startSec || endSec);

  uploadButton.disabled = true; setButtonLabel(uploadButton, useQuickTool ? 'Memproses…' : 'Mengunggah…');
  try {
    if (useQuickTool) {
      const form = new FormData();
      form.append('file', file);
      form.append('target', target);
      if (startSec) form.append('start_sec', startSec);
      if (endSec) form.append('end_sec', endSec);
      showStatus(`Memproses file menjadi ${target.toUpperCase()}…`, 'info', 'Memproses');
      const response = await fetch('/api/media/tool', { method: 'POST', body: form });
      if (!response.ok) {
        let msg = 'Gagal memproses file media.';
        try { const err = await response.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const outName = decodeURIComponent(response.headers.get('X-Output-Name') || `hasil.${target}`);
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Berhasil diubah ke ${target.toUpperCase()} → ${outName}`, 'success', 'Selesai');
      return;
    }

    const form = new FormData(); form.append('file', file); form.append('output', target); form.append('bitrate', $('#upload-bitrate').value); form.append('quality', $('#upload-quality').value);
    const response = await fetch('/api/jobs/upload', { method: 'POST', body: form });
    const data = await response.json(); if (!response.ok) throw new Error(errorText(data.detail, 'Upload gagal.'));
    await watchJob(data, { autoDownload: true });
  } catch (error) { showStatus(error.message, 'error'); }
  finally { uploadButton.disabled = false; updateUploadOutput(); }
});

let resultBlobUrl = null;

async function submitFileConversion(file, outputVal, qualityVal, buttonEl, restoreLabelFn) {
  if (!file || !buttonEl) return;
  buttonEl.disabled = true;
  setButtonLabel(buttonEl, 'Mengonversi…');
  try {
    const form = new FormData();
    form.append('file', file);
    form.append('output', outputVal);
    form.append('quality', qualityVal);
    const response = await fetch('/api/convert/file', { method: 'POST', body: form });
    if (response.status === 413) {
      throw new Error('Ukuran file melebihi batas upload server (maksimal 4,5 MB pada paket gratis Vercel).');
    }
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(errorText(data.detail, 'Konversi berkas gagal.'));
    }
    const blob = await response.blob();
    const rawName = response.headers.get('X-Output-Name');
    const outputKind = response.headers.get('X-Output-Kind') || outputVal;
    const outputName = rawName ? decodeURIComponent(rawName) : `${file.name.replace(/\.[^.]+$/, '')}.${outputKind}`;
    if (resultBlobUrl) URL.revokeObjectURL(resultBlobUrl);
    resultBlobUrl = URL.createObjectURL(blob);
    const nowSec = Date.now() / 1000;
    showJob({
      id: `local-${Math.round(nowSec * 1000)}`,
      filename: file.name,
      output_name: outputName,
      output_kind: outputKind,
      output_size: blob.size,
      download_url: resultBlobUrl,
      status: 'completed',
      stage: 'Selesai',
      progress: 100,
      message: 'Konversi selesai dan langsung diunduh lewat browser.',
      created_at: nowSec,
      updated_at: nowSec,
    });
    triggerBrowserDownload(resultBlobUrl, outputName);
  } catch (error) {
    showStatus(error.message, 'error');
  } finally {
    buttonEl.disabled = false;
    restoreLabelFn();
  }
}

imageButton?.addEventListener('click', () => {
  submitFileConversion(selectedImageFile, imageOutput.value, imageQuality.value, imageButton, updateImageButtonLabel);
});

docButton?.addEventListener('click', () => {
  submitFileConversion(selectedDocFile, docOutput.value, docQuality.value, docButton, updateDocButtonLabel);
});

$('#cancel-job')?.addEventListener('click', async () => {
  if (!currentJobId) return;
  const button = $('#cancel-job'); button.disabled = true; setButtonLabel(button, 'Membatalkan…');
  try {
    const response = await fetch(`/api/jobs/${encodeURIComponent(currentJobId)}/cancel`, { method: 'POST' });
    const data = await response.json();
    if (!response.ok) throw new Error(errorText(data.detail, 'Pekerjaan tidak dapat dibatalkan.'));
    clearInterval(pollTimer); showJob(data);
  } catch (error) { $('#job-message').textContent = error.message; }
  finally { button.disabled = false; setButtonLabel(button, 'Batalkan'); }
});

syncPasteButton();
updateUploadOutput();
updateImageButtonLabel();
updateDocButtonLabel();

/* Provably hero: vertical grid pulses, color-wave verification switch, and card stack */
(function initProvablyHero() {
  const root = document.getElementById('cv-root');
  const toggleBtn = document.getElementById('pv-toggle');
  const hint = document.getElementById('pv-toggle-hint');
  const waveEl = document.getElementById('cv-wave');
  const statsState = document.getElementById('pv-stats-state');
  const pulsesEl = document.getElementById('cv-pulses');
  const stackEl = document.getElementById('pv-stack');
  if (!root || !toggleBtn || !waveEl) return;

  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1. Vertical grid-line light pulses */
  if (pulsesEl && !reduceMotion) {
    const tones = ['t-blue', 't-violet', 't-purple', 't-violet', 't-orchid'];
    const placePulses = () => {
      const step = 116;
      const w = window.innerWidth;
      const cx = w / 2;
      const reach = Math.floor(cx / step);
      pulsesEl.innerHTML = '';
      for (let i = -reach; i <= reach; i++) {
        const x = cx + i * step;
        if (x < 4 || x > w - 4) continue;
        const s = Math.abs(Math.sin((i + 50) * 127.1 + 311.7) * 43758.5453) % 1;
        const dur = (6 + s * 5).toFixed(2);
        const del = (1 + ((s * 7.3) % 1) * 6).toFixed(2);
        const span = document.createElement('span');
        span.className = 'cv-pulse ' + tones[Math.abs(i) % tones.length];
        span.style.left = x + 'px';
        span.style.setProperty('--dur', dur + 's');
        span.style.setProperty('--del', del + 's');
        pulsesEl.appendChild(span);
      }
    };
    placePulses();
    window.addEventListener('resize', placePulses);
  }

  /* 2. Verification switch + radial color wave */
  let verified = false;
  let interacted = false;
  let progress = 0;
  let waveRaf = 0;

  function paintWave(val) {
    const box = toggleBtn.getBoundingClientRect();
    const x = box.left + box.width / 2;
    const y = box.top + box.height / 2;
    const maxR = Math.max(
      Math.hypot(x, y),
      Math.hypot(window.innerWidth - x, y),
      Math.hypot(x, window.innerHeight - y),
      Math.hypot(window.innerWidth - x, window.innerHeight - y)
    ) + 120;
    const r = val * maxR;
    waveEl.style.setProperty('--cv-wx', x.toFixed(1) + 'px');
    waveEl.style.setProperty('--cv-wy', y.toFixed(1) + 'px');
    waveEl.style.setProperty('--cv-r0', Math.max(0, r - 110).toFixed(1) + 'px');
    waveEl.style.setProperty('--cv-r1', r.toFixed(1) + 'px');
    waveEl.style.setProperty('--cv-band-o', Math.sin(Math.min(1, val) * Math.PI).toFixed(3));
    if (val >= 1) {
      waveEl.dataset.state = 'clear';
      root.classList.remove('is-mono');
    } else if (val <= 0) {
      waveEl.dataset.state = 'mono';
      root.classList.add('is-mono');
    } else {
      waveEl.dataset.state = 'moving';
      root.classList.remove('is-mono');
    }
  }

  function setVerified(next) {
    verified = next;
    interacted = true;
    toggleBtn.setAttribute('aria-checked', String(next));
    if (hint) hint.classList.add('is-hidden');
    if (statsState) statsState.textContent = next ? 'Format aktif' : 'Format siap pakai';
    cancelAnimationFrame(waveRaf);
    if (reduceMotion) {
      progress = next ? 1 : 0;
      paintWave(progress);
      return;
    }
    const startVal = progress;
    const targetVal = next ? 1 : 0;
    const dur = (next ? 780 : 520) * Math.max(0.35, Math.abs(targetVal - startVal));
    const t0 = performance.now();
    const ease = (k) => (next ? 1 - Math.pow(1 - k, 3) : k * k * (3 - 2 * k));
    const step = (now) => {
      const k = Math.min(1, (now - t0) / dur);
      progress = startVal + (targetVal - startVal) * ease(k);
      paintWave(progress);
      if (k < 1) waveRaf = requestAnimationFrame(step);
    };
    waveRaf = requestAnimationFrame(step);
  }

  toggleBtn.addEventListener('click', () => setVerified(!verified));
  window.addEventListener('keydown', (e) => {
    if (e.key.toLowerCase() !== 'v' || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target && e.target.closest && e.target.closest('input, textarea, select, [contenteditable]')) return;
    setVerified(!verified);
  });

  if (reduceMotion) {
    setVerified(true);
  } else {
    setTimeout(() => { if (!interacted) setVerified(true); }, 1500);
  }

  /* 3. Interactive sample conversion card stack */
  if (stackEl) {
    const cards = Array.from(stackEl.querySelectorAll('.pv-sample-card'));
    let topIdx = 0;
    let stackHovered = false;
    const applyOrder = () => {
      cards.forEach((card, i) => {
        const place = (i - topIdx + cards.length) % cards.length;
        card.dataset.place = String(place);
        card.tabIndex = place === 0 ? 0 : -1;
      });
    };
    const cycle = (dir = 1) => {
      topIdx = (topIdx + dir + cards.length) % cards.length;
      applyOrder();
    };
    cards.forEach((card) => {
      card.addEventListener('click', () => cycle(1));
      card.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          cycle(e.key === 'ArrowRight' ? 1 : -1);
        }
      });
    });
    stackEl.addEventListener('pointerenter', () => { stackHovered = true; });
    stackEl.addEventListener('pointerleave', () => { stackHovered = false; });
    if (!reduceMotion) {
      setInterval(() => { if (!stackHovered && !document.hidden) cycle(1); }, 3200);
    }
  }
})();

/* Client-side AI Remove Background (@imgly/background-removal) with user consent & live progress */
(function initRemoveBg() {
  const dropZone = $('#rmbg-drop-zone');
  const fileInputEl = $('#rmbg-file');
  const fileLabelEl = $('#rmbg-file-label');
  const bgSelect = $('#rmbg-bg');
  const customField = $('#rmbg-custom-field');
  const customColor = $('#rmbg-custom-color');
  const runBtn = $('#process-rmbg');

  const consentBox = $('#rmbg-consent');
  const consentOk = $('#rmbg-consent-ok');
  const consentCancel = $('#rmbg-consent-cancel');

  const progressBox = $('#rmbg-progress');
  const stageEl = $('#rmbg-stage');
  const detailEl = $('#rmbg-detail');
  const pctEl = $('#rmbg-pct');
  const barEl = $('#rmbg-bar');

  const resultBox = $('#rmbg-result');
  const beforeImg = $('#rmbg-before-img');
  const afterBox = $('#rmbg-after-box');
  const afterImg = $('#rmbg-after-img');
  const downloadLink = $('#rmbg-download');
  const resetBtn = $('#rmbg-reset');

  if (!dropZone || !fileInputEl || !runBtn) return;

  const CONSENT_KEY = 'zc_rmbg_consent_v1';
  let rmbgFile = null;
  let beforeUrl = null;
  let cutoutImg = null;
  let cutoutBlob = null;
  let downloadUrl = null;
  let removeBgFn = null;
  let isRunning = false;

  const hasConsent = () => {
    try { return window.localStorage.getItem(CONSENT_KEY) === '1'; } catch { return false; }
  };
  const saveConsent = () => {
    try { window.localStorage.setItem(CONSENT_KEY, '1'); } catch {}
  };

  function selectedBgColor() {
    const val = bgSelect?.value || 'transparent';
    if (val === 'custom') return customColor?.value || '#ffffff';
    return val;
  }

  function setProgress(pct, stage, detail) {
    const clamped = Math.max(4, Math.min(100, Math.round(pct)));
    if (stageEl) stageEl.textContent = stage;
    if (detailEl) detailEl.textContent = detail;
    if (pctEl) pctEl.textContent = `${clamped}%`;
    if (barEl) barEl.style.width = `${clamped}%`;
  }

  async function renderFinalOutput() {
    if (!cutoutImg || !cutoutBlob) return;
    const bg = selectedBgColor();
    const baseName = (rmbgFile?.name || 'foto').replace(/\.[^.]+$/, '');
    const suffix = bg === 'transparent' ? 'tanpa-bg' : 'latar-baru';
    if (downloadUrl) { URL.revokeObjectURL(downloadUrl); downloadUrl = null; }

    if (bg === 'transparent') {
      afterBox?.classList.add('rmbg-checker');
      if (afterBox) afterBox.style.backgroundColor = '';
      downloadUrl = URL.createObjectURL(cutoutBlob);
      if (afterImg) afterImg.src = downloadUrl;
      if (downloadLink) {
        downloadLink.href = downloadUrl;
        downloadLink.download = `${baseName}-${suffix}.png`;
      }
      return;
    }

    const canvas = document.createElement('canvas');
    canvas.width = cutoutImg.naturalWidth || cutoutImg.width;
    canvas.height = cutoutImg.naturalHeight || cutoutImg.height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(cutoutImg, 0, 0);

    const composedBlob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
    if (!composedBlob) return;
    afterBox?.classList.remove('rmbg-checker');
    if (afterBox) afterBox.style.backgroundColor = bg;
    downloadUrl = URL.createObjectURL(composedBlob);
    if (afterImg) afterImg.src = downloadUrl;
    if (downloadLink) {
      downloadLink.href = downloadUrl;
      downloadLink.download = `${baseName}-${suffix}.png`;
    }
  }

  function resetSelection() {
    rmbgFile = null;
    cutoutImg = null;
    cutoutBlob = null;
    if (beforeUrl) { URL.revokeObjectURL(beforeUrl); beforeUrl = null; }
    if (downloadUrl) { URL.revokeObjectURL(downloadUrl); downloadUrl = null; }
    fileInputEl.value = '';
    dropZone.classList.remove('has-file');
    if (fileLabelEl) fileLabelEl.textContent = 'Pilih foto untuk dihapus latar belakangnya';
    runBtn.disabled = true;
    consentBox?.classList.add('hidden');
    progressBox?.classList.add('hidden');
    resultBox?.classList.add('hidden');
  }

  function pickFile(file) {
    if (!file) return;
    rmbgFile = file;
    cutoutImg = null;
    cutoutBlob = null;
    if (beforeUrl) URL.revokeObjectURL(beforeUrl);
    beforeUrl = URL.createObjectURL(file);
    dropZone.classList.add('has-file');
    if (fileLabelEl) fileLabelEl.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
    runBtn.disabled = false;
    consentBox?.classList.add('hidden');
    progressBox?.classList.add('hidden');
    resultBox?.classList.add('hidden');
    if (beforeImg) beforeImg.src = beforeUrl;
  }

  fileInputEl.addEventListener('change', () => pickFile(fileInputEl.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => dropZone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropZone.classList.add('drag');
  }));
  ['dragleave', 'drop'].forEach((ev) => dropZone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag');
    if (ev === 'drop') pickFile(e.dataTransfer?.files?.[0]);
  }));

  bgSelect?.addEventListener('change', () => {
    customField?.classList.toggle('hidden', bgSelect.value !== 'custom');
    if (cutoutImg) renderFinalOutput();
  });
  customColor?.addEventListener('input', () => {
    if (cutoutImg) renderFinalOutput();
  });
  resetBtn?.addEventListener('click', () => {
    resetSelection();
    fileInputEl.click();
  });

  async function loadRemoveBgModule() {
    if (removeBgFn) return removeBgFn;
    const urls = [
      'https://cdn.jsdelivr.net/npm/@imgly/background-removal@1.5.5/+esm',
      'https://esm.sh/@imgly/background-removal@1.5.5',
    ];
    let lastError = null;
    for (const url of urls) {
      try {
        const mod = await import(url);
        const fn = mod.removeBackground || mod.default;
        if (typeof fn === 'function') {
          removeBgFn = fn;
          return fn;
        }
      } catch (err) {
        lastError = err;
      }
    }
    throw lastError || new Error('Modul AI gagal dimuat dari CDN.');
  }

  async function executeRemoveBg() {
    if (!rmbgFile || isRunning) return;
    isRunning = true;
    runBtn.disabled = true;
    setButtonLabel(runBtn, 'Memproses…');
    consentBox?.classList.add('hidden');
    resultBox?.classList.add('hidden');
    progressBox?.classList.remove('hidden');
    setProgress(6, 'Memuat mesin AI ke browser…', 'Menyiapkan WebAssembly / model AI');

    try {
      const removeBackground = await loadRemoveBgModule();
      const fetchTotals = new Map();
      const fetchDone = new Map();

      const blob = await removeBackground(rmbgFile, {
        model: 'isnet_fp16',
        progress: (key, current, total) => {
          if (String(key).startsWith('fetch:')) {
            if (total > 0) {
              fetchTotals.set(key, total);
              fetchDone.set(key, Math.min(current, total));
            }
            let sumDone = 0;
            let sumTotal = 0;
            fetchDone.forEach((v) => { sumDone += v; });
            fetchTotals.forEach((v) => { sumTotal += v; });
            if (sumTotal > 0) {
              const ratio = sumDone / sumTotal;
              const mbDone = (sumDone / 1024 / 1024).toFixed(1);
              const mbTotal = (sumTotal / 1024 / 1024).toFixed(1);
              setProgress(10 + ratio * 72, 'Mengunduh model AI…', `${mbDone} MB / ${mbTotal} MB (tersimpan otomatis di cache)`);
            } else {
              setProgress(24, 'Mengunduh model AI…', 'Sedang mengambil data model ke browser');
            }
          } else {
            const pct = total > 0 ? 84 + (current / total) * 14 : 90;
            setProgress(pct, 'Memisahkan objek dari background…', 'Diproses langsung di perangkatmu');
          }
        },
      });

      setProgress(99, 'Menyiapkan hasil PNG…', 'Hampir selesai');
      cutoutBlob = blob;
      const tempUrl = URL.createObjectURL(blob);
      cutoutImg = await new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = () => reject(new Error('Gagal membaca gambar hasil.'));
        img.src = tempUrl;
      });
      URL.revokeObjectURL(tempUrl);

      await renderFinalOutput();
      setProgress(100, 'Selesai!', 'Background berhasil dihapus');
      progressBox?.classList.add('hidden');
      resultBox?.classList.remove('hidden');
      showStatus('Background berhasil dihapus langsung di browser. Foto tidak dikirim ke server.', 'success', 'Selesai');
    } catch (error) {
      progressBox?.classList.add('hidden');
      showStatus(`Gagal menghapus background: ${error?.message || 'Periksa koneksi internet saat mengunduh model AI.'}`, 'error', 'Gagal');
    } finally {
      isRunning = false;
      runBtn.disabled = !rmbgFile;
      setButtonLabel(runBtn, 'Hapus Background');
    }
  }

  runBtn.addEventListener('click', () => {
    if (!rmbgFile || isRunning) return;
    if (!hasConsent()) {
      consentBox?.classList.remove('hidden');
      consentBox?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      return;
    }
    executeRemoveBg();
  });

  consentCancel?.addEventListener('click', () => {
    consentBox?.classList.add('hidden');
  });

  consentOk?.addEventListener('click', () => {
    saveConsent();
    executeRemoveBg();
  });
})();

/* Reveal Step 2 converter form on scroll + smooth scroll when user picks a category */
(function initWorkspaceReveal() {
  const workspace = $('#converter-workspace');
  if (!workspace) return;
  const reveal = () => workspace.classList.add('is-visible');

  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) {
    reveal();
  } else {
    const io = new IntersectionObserver((entries) => {
      if (entries[0]?.isIntersecting) {
        reveal();
        io.disconnect();
      }
    }, { threshold: 0.08 });
    io.observe(workspace);
  }

  for (const radio of modeRadios) {
    radio.addEventListener('click', () => {
      reveal();
      window.setTimeout(() => {
        workspace.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
    });
  }

  $('#pv-try-rmbg')?.addEventListener('click', () => {
    selectConverterMode('rmbg');
    reveal();
    window.setTimeout(() => {
      workspace.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 60);
  });
})();

/* Document sub-tabs: Convert | Merge PDF | Digital Signature PDF */
(function initDocTools() {
  const subBtns = Array.from(document.querySelectorAll('[data-doc-sub]'));
  const panes = {
    convert: $('#doc-convert-pane'),
    img2pdf: $('#doc-img2pdf-pane'),
    compress: $('#doc-compress-pane'),
    merge: $('#doc-merge-pane'),
    sign: $('#doc-sign-pane'),
    security: $('#doc-security-pane'),
  };

  function setDocSub(name) {
    const key = panes[name] ? name : 'convert';
    for (const btn of subBtns) {
      const active = btn.dataset.docSub === key;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    }
    Object.entries(panes).forEach(([k, el]) => {
      el?.classList.toggle('hidden', k !== key);
    });
  }

  subBtns.forEach((btn) => btn.addEventListener('click', () => setDocSub(btn.dataset.docSub)));
  const defaultSub = converterHub?.dataset.defaultDocSub;
  if (defaultSub && panes[defaultSub]) setDocSub(defaultSub);

  /* --- 0A. Multi-Image (JPG/JPEG/PNG/WebP/SVG/etc) to PDF --- */
  const i2pDrop = $('#img2pdf-drop-zone');
  const i2pInput = $('#img2pdf-files');
  const i2pList = $('#img2pdf-list');
  const i2pLabel = $('#img2pdf-label');
  const i2pSize = $('#img2pdf-size');
  const i2pFilename = $('#img2pdf-filename');
  const i2pClear = $('#img2pdf-clear');
  const i2pBtn = $('#process-img2pdf');
  const validImgExts = new Set(['jpg', 'jpeg', 'png', 'webp', 'bmp', 'gif', 'tif', 'tiff', 'svg']);
  let i2pItems = [];

  function clearI2pItems() {
    i2pItems.forEach((it) => { if (it.url) URL.revokeObjectURL(it.url); });
    i2pItems = [];
  }

  function renderI2pList() {
    if (!i2pList || !i2pBtn) return;
    i2pList.innerHTML = '';
    i2pList.classList.toggle('hidden', i2pItems.length === 0);
    i2pClear?.classList.toggle('hidden', i2pItems.length === 0);
    i2pDrop?.classList.toggle('has-file', i2pItems.length > 0);
    i2pBtn.disabled = i2pItems.length === 0;
    if (i2pLabel) {
      i2pLabel.textContent = i2pItems.length === 0
        ? 'Pilih 1 atau banyak foto (JPG, JPEG, PNG, WebP, SVG, BMP, TIFF)'
        : `${i2pItems.length} gambar siap dijadikan PDF (klik untuk tambah lagi)`;
    }
    i2pItems.forEach((item, idx) => {
      const li = document.createElement('li');
      li.className = 'merge-item';
      const mb = (item.file.size / 1024 / 1024).toFixed(2);
      li.innerHTML = `
        <div class="merge-info">
          <span class="merge-idx">${idx + 1}</span>
          <img class="merge-thumb" src="${item.url}" alt="">
          <span class="merge-name" title="${item.file.name.replace(/"/g, '&quot;')}">${item.file.name}</span>
          <span class="merge-size">${mb} MB</span>
        </div>
        <div class="merge-actions">
          <button type="button" class="merge-act-btn up" ${idx === 0 ? 'disabled' : ''} title="Naikkan halaman" aria-label="Naikkan">↑</button>
          <button type="button" class="merge-act-btn down" ${idx === i2pItems.length - 1 ? 'disabled' : ''} title="Turunkan halaman" aria-label="Turunkan">↓</button>
          <button type="button" class="merge-act-btn del" title="Hapus gambar" aria-label="Hapus">×</button>
        </div>`;
      li.querySelector('.up')?.addEventListener('click', () => {
        if (idx > 0) { [i2pItems[idx - 1], i2pItems[idx]] = [i2pItems[idx], i2pItems[idx - 1]]; renderI2pList(); }
      });
      li.querySelector('.down')?.addEventListener('click', () => {
        if (idx < i2pItems.length - 1) { [i2pItems[idx + 1], i2pItems[idx]] = [i2pItems[idx], i2pItems[idx + 1]]; renderI2pList(); }
      });
      li.querySelector('.del')?.addEventListener('click', () => {
        const [removed] = i2pItems.splice(idx, 1);
        if (removed?.url) URL.revokeObjectURL(removed.url);
        renderI2pList();
      });
      i2pList.appendChild(li);
    });
  }

  function addI2pFiles(fileList) {
    const incoming = Array.from(fileList || []).filter((f) => {
      const ext = (f.name.split('.').pop() || '').toLowerCase();
      return validImgExts.has(ext);
    });
    if (!incoming.length) {
      showStatus('Gunakan file gambar JPG, JPEG, PNG, WebP, BMP, GIF, TIFF, atau SVG.', 'error', 'Format tidak cocok');
      return;
    }
    const room = Math.max(0, 50 - i2pItems.length);
    incoming.slice(0, room).forEach((file) => {
      i2pItems.push({ file, url: URL.createObjectURL(file) });
    });
    renderI2pList();
  }

  i2pInput?.addEventListener('change', () => { addI2pFiles(i2pInput.files); i2pInput.value = ''; });
  ['dragenter', 'dragover'].forEach((ev) => i2pDrop?.addEventListener(ev, (e) => { e.preventDefault(); i2pDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => i2pDrop?.addEventListener(ev, (e) => {
    e.preventDefault();
    i2pDrop.classList.remove('drag');
    if (ev === 'drop') addI2pFiles(e.dataTransfer?.files);
  }));
  i2pClear?.addEventListener('click', () => { clearI2pItems(); renderI2pList(); });

  i2pBtn?.addEventListener('click', async () => {
    if (!i2pItems.length) return;
    i2pBtn.disabled = true;
    setButtonLabel(i2pBtn, 'Membuat PDF…');
    showStatus(`Mengubah ${i2pItems.length} gambar menjadi PDF…`, 'info', 'Memproses');
    try {
      const form = new FormData();
      i2pItems.forEach((it) => form.append('files', it.file));
      form.append('page_size', i2pSize?.value || 'a4');
      form.append('filename', (i2pFilename?.value || 'gambar-ke-pdf.pdf').trim() || 'gambar-ke-pdf.pdf');
      const response = await fetch('/api/pdf/from-images', { method: 'POST', body: form });
      if (!response.ok) {
        let msg = 'Gagal mengubah gambar menjadi PDF.';
        try { const err = await response.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const outName = decodeURIComponent(response.headers.get('X-Output-Name') || 'gambar-ke-pdf.pdf');
      const totalPages = response.headers.get('X-Total-Pages');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Berhasil membuat PDF (${totalPages || i2pItems.length} halaman) → ${outName}`, 'success', 'Selesai');
    } catch (error) {
      showStatus(error.message || 'Gagal mengubah gambar menjadi PDF.', 'error', 'Gagal');
    } finally {
      i2pBtn.disabled = i2pItems.length === 0;
      setButtonLabel(i2pBtn, 'Ubah ke PDF');
    }
  });

  /* --- 0. Compress Any Document / Image --- */
  const cmpDrop = $('#compress-drop-zone');
  const cmpInput = $('#compress-file');
  const cmpLabel = $('#compress-file-label');
  const cmpLevel = $('#compress-level');
  const cmpBtn = $('#process-compress');
  const cmpResult = $('#compress-result');
  const cmpBefore = $('#compress-before');
  const cmpAfter = $('#compress-after');
  const cmpSaved = $('#compress-saved');
  const cmpDownload = $('#compress-download');
  let cmpFile = null;
  let cmpBlobUrl = null;

  function fmtSize(bytes) {
    const n = Number(bytes) || 0;
    if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(2)} MB`;
    if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${n} B`;
  }

  function pickCompressFile(file) {
    if (!file) return;
    cmpFile = file;
    cmpDrop?.classList.add('has-file');
    if (cmpLabel) cmpLabel.textContent = `${file.name} (${fmtSize(file.size)})`;
    if (cmpBtn) cmpBtn.disabled = false;
    cmpResult?.classList.add('hidden');
  }

  cmpInput?.addEventListener('change', () => pickCompressFile(cmpInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => cmpDrop?.addEventListener(ev, (e) => { e.preventDefault(); cmpDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => cmpDrop?.addEventListener(ev, (e) => {
    e.preventDefault();
    cmpDrop.classList.remove('drag');
    if (ev === 'drop') pickCompressFile(e.dataTransfer?.files?.[0]);
  }));

  cmpBtn?.addEventListener('click', async () => {
    if (!cmpFile) return;
    cmpBtn.disabled = true;
    setButtonLabel(cmpBtn, 'Mengompres…');
    cmpResult?.classList.add('hidden');
    showStatus(`Sedang mengompres ${cmpFile.name}…`, 'info', 'Memproses');
    try {
      const form = new FormData();
      form.append('file', cmpFile);
      form.append('level', cmpLevel?.value || 'balanced');
      form.append('target_kb', $('#compress-target-kb')?.value || '0');
      const response = await fetch('/api/compress', { method: 'POST', body: form });
      if (!response.ok) {
        let msg = 'Gagal mengompres file.';
        try { const err = await response.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const origSize = Number(response.headers.get('X-Original-Size') || cmpFile.size);
      const outSize = Number(response.headers.get('X-Output-Size') || blob.size);
      const savedPct = Number(response.headers.get('X-Saved-Percent') || 0);
      const outName = decodeURIComponent(response.headers.get('X-Output-Name') || `kompres-${cmpFile.name}`);

      if (cmpBlobUrl) URL.revokeObjectURL(cmpBlobUrl);
      cmpBlobUrl = URL.createObjectURL(blob);
      if (cmpBefore) cmpBefore.textContent = fmtSize(origSize);
      if (cmpAfter) cmpAfter.textContent = fmtSize(outSize);
      if (cmpSaved) cmpSaved.textContent = savedPct > 0 ? `Hemat ${savedPct}%` : 'Sudah optimal';
      if (cmpDownload) {
        cmpDownload.href = cmpBlobUrl;
        cmpDownload.download = outName;
      }
      cmpResult?.classList.remove('hidden');
      triggerBrowserDownload(cmpBlobUrl, outName);
      showStatus(`Kompresi selesai: ${fmtSize(origSize)} → ${fmtSize(outSize)} (${savedPct > 0 ? `hemat ${savedPct}%` : 'sudah optimal'}).`, 'success', 'Selesai');
    } catch (error) {
      showStatus(error.message || 'Gagal mengompres file.', 'error', 'Gagal');
    } finally {
      cmpBtn.disabled = !cmpFile;
      setButtonLabel(cmpBtn, 'Kompres Sekarang');
    }
  });

  /* --- 1. Merge PDF --- */
  const mergeDrop = $('#merge-drop-zone');
  const mergeInput = $('#merge-files');
  const mergeList = $('#merge-list');
  const mergeLabel = $('#merge-label');
  const mergeFilename = $('#merge-filename');
  const mergeClear = $('#merge-clear');
  const mergeBtn = $('#process-merge');
  let mergeFiles = [];

  function renderMergeList() {
    if (!mergeList || !mergeBtn) return;
    mergeList.innerHTML = '';
    mergeList.classList.toggle('hidden', mergeFiles.length === 0);
    mergeClear?.classList.toggle('hidden', mergeFiles.length === 0);
    mergeDrop?.classList.toggle('has-file', mergeFiles.length > 0);
    mergeBtn.disabled = mergeFiles.length < 2;
    if (mergeLabel) {
      mergeLabel.textContent = mergeFiles.length === 0
        ? 'Pilih 2 atau lebih file PDF untuk digabungkan'
        : `${mergeFiles.length} file PDF siap digabungkan (klik untuk tambah lagi)`;
    }
    mergeFiles.forEach((file, idx) => {
      const li = document.createElement('li');
      li.className = 'merge-item';
      const mb = (file.size / 1024 / 1024).toFixed(2);
      li.innerHTML = `
        <div class="merge-info">
          <span class="merge-idx">${idx + 1}</span>
          <span class="merge-name" title="${file.name.replace(/"/g, '&quot;')}">${file.name}</span>
          <span class="merge-size">${mb} MB</span>
        </div>
        <div class="merge-actions">
          <button type="button" class="merge-act-btn up" ${idx === 0 ? 'disabled' : ''} title="Naikkan urutan" aria-label="Naikkan">↑</button>
          <button type="button" class="merge-act-btn down" ${idx === mergeFiles.length - 1 ? 'disabled' : ''} title="Turunkan urutan" aria-label="Turunkan">↓</button>
          <button type="button" class="merge-act-btn del" title="Hapus file" aria-label="Hapus">×</button>
        </div>`;
      li.querySelector('.up')?.addEventListener('click', () => {
        if (idx > 0) { [mergeFiles[idx - 1], mergeFiles[idx]] = [mergeFiles[idx], mergeFiles[idx - 1]]; renderMergeList(); }
      });
      li.querySelector('.down')?.addEventListener('click', () => {
        if (idx < mergeFiles.length - 1) { [mergeFiles[idx + 1], mergeFiles[idx]] = [mergeFiles[idx], mergeFiles[idx + 1]]; renderMergeList(); }
      });
      li.querySelector('.del')?.addEventListener('click', () => {
        mergeFiles.splice(idx, 1);
        renderMergeList();
      });
      mergeList.appendChild(li);
    });
  }

  function addMergeFiles(fileList) {
    const incoming = Array.from(fileList || []).filter((f) => f.name.toLowerCase().endsWith('.pdf'));
    if (!incoming.length) {
      showStatus('Hanya file berformat .pdf yang bisa digabungkan.', 'error', 'Format tidak cocok');
      return;
    }
    mergeFiles = mergeFiles.concat(incoming).slice(0, 30);
    renderMergeList();
  }

  mergeInput?.addEventListener('change', () => { addMergeFiles(mergeInput.files); mergeInput.value = ''; });
  ['dragenter', 'dragover'].forEach((ev) => mergeDrop?.addEventListener(ev, (e) => { e.preventDefault(); mergeDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => mergeDrop?.addEventListener(ev, (e) => {
    e.preventDefault();
    mergeDrop.classList.remove('drag');
    if (ev === 'drop') addMergeFiles(e.dataTransfer?.files);
  }));
  mergeClear?.addEventListener('click', () => { mergeFiles = []; renderMergeList(); });

  mergeBtn?.addEventListener('click', async () => {
    if (mergeFiles.length < 2) return;
    mergeBtn.disabled = true;
    setButtonLabel(mergeBtn, 'Menggabungkan…');
    showStatus(`Menggabungkan ${mergeFiles.length} file PDF…`, 'info', 'Memproses');
    try {
      const form = new FormData();
      mergeFiles.forEach((f) => form.append('files', f));
      form.append('filename', (mergeFilename?.value || 'gabungan.pdf').trim() || 'gabungan.pdf');
      const response = await fetch('/api/pdf/merge', { method: 'POST', body: form });
      if (!response.ok) {
        let msg = 'Gagal menggabungkan PDF.';
        try { const err = await response.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const outName = decodeURIComponent(response.headers.get('X-Output-Name') || 'gabungan.pdf');
      const totalPages = response.headers.get('X-Total-Pages');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(
        `Berhasil menggabungkan ${mergeFiles.length} PDF${totalPages ? ` (${totalPages} halaman)` : ''} → ${outName}`,
        'success',
        'Selesai'
      );
    } catch (error) {
      showStatus(error.message || 'Gagal menggabungkan PDF.', 'error', 'Gagal');
    } finally {
      mergeBtn.disabled = mergeFiles.length < 2;
      setButtonLabel(mergeBtn, 'Gabungkan PDF');
    }
  });

  /* --- 2. Digital Signature PDF --- */
  const signDrop = $('#sign-drop-zone');
  const signPdfInput = $('#sign-pdf-file');
  const signPdfLabel = $('#sign-pdf-label');
  const modeDrawBtn = $('#sign-mode-draw');
  const modeQrBtn = $('#sign-mode-qr');
  const modeUploadBtn = $('#sign-mode-upload');
  const drawWrap = $('#sign-draw-wrap');
  const qrWrap = $('#sign-qr-wrap');
  const qrBox = $('#sign-qr-box');
  const qrStatus = $('#sign-qr-status');
  const qrCopyBtn = $('#sign-qr-copy');
  const qrRefreshBtn = $('#sign-qr-refresh');
  const uploadWrap = $('#sign-upload-wrap');
  const canvas = $('#sign-canvas');
  const clearBtn = $('#sign-clear');
  const inkDots = Array.from(document.querySelectorAll('.ink-dot'));
  const signImgInput = $('#sign-img-file');
  const signImgLabel = $('#sign-img-label');

  const previewWrap = $('#sign-preview-wrap');
  const prevPageBtn = $('#sign-prev-page');
  const nextPageBtn = $('#sign-next-page');
  const pageInfo = $('#sign-page-info');
  const sizeSlider = $('#sign-size');
  const stage = $('#sign-stage');
  const pageImg = $('#sign-page-img');
  const overlay = $('#sign-overlay');
  const overlayImg = $('#sign-overlay-img');
  const signBtn = $('#process-sign');

  let signPdfFile = null;
  let signPage = 1;
  let signTotalPages = 1;
  let signSourceMode = 'draw';
  let inkColor = '#14151f';
  let hasDrawn = false;
  let uploadedSigFile = null;
  let uploadedSigUrl = null;
  let qrSigDataUrl = null;
  let qrSessionId = null;
  let qrPeer = null;
  let qrPollTimer = null;
  let sigPos = { x: 0.60, y: 0.74, width: 0.26 };

  function hasValidSignature() {
    if (signSourceMode === 'draw') return hasDrawn;
    if (signSourceMode === 'qr') return Boolean(qrSigDataUrl);
    return Boolean(uploadedSigFile);
  }

  function syncSignButton() {
    if (signBtn) signBtn.disabled = !(signPdfFile && hasValidSignature());
  }

  function applyOverlayStyle() {
    if (!overlay) return;
    overlay.style.left = `${(sigPos.x * 100).toFixed(2)}%`;
    overlay.style.top = `${(sigPos.y * 100).toFixed(2)}%`;
    overlay.style.width = `${(sigPos.width * 100).toFixed(2)}%`;
  }

  function refreshOverlayImage() {
    if (!overlay || !overlayImg) return;
    if (!hasValidSignature()) {
      overlay.classList.add('hidden');
      syncSignButton();
      return;
    }
    if (signSourceMode === 'draw' && canvas) {
      overlayImg.src = canvas.toDataURL('image/png');
    } else if (signSourceMode === 'qr' && qrSigDataUrl) {
      overlayImg.src = qrSigDataUrl;
    } else if (uploadedSigUrl) {
      overlayImg.src = uploadedSigUrl;
    }
    overlay.classList.remove('hidden');
    applyOverlayStyle();
    syncSignButton();
  }

  /* Canvas drawing */
  const ctx = canvas?.getContext('2d');
  let drawing = false;
  function canvasPoint(e) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  }
  canvas?.addEventListener('pointerdown', (e) => {
    if (!ctx) return;
    drawing = true;
    canvas.setPointerCapture(e.pointerId);
    const pt = canvasPoint(e);
    ctx.beginPath();
    ctx.moveTo(pt.x, pt.y);
    ctx.strokeStyle = inkColor;
    ctx.lineWidth = 3.2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
  });
  canvas?.addEventListener('pointermove', (e) => {
    if (!drawing || !ctx) return;
    const pt = canvasPoint(e);
    ctx.lineTo(pt.x, pt.y);
    ctx.stroke();
    hasDrawn = true;
  });
  const endDraw = () => {
    if (!drawing) return;
    drawing = false;
    refreshOverlayImage();
  };
  canvas?.addEventListener('pointerup', endDraw);
  canvas?.addEventListener('pointercancel', endDraw);

  clearBtn?.addEventListener('click', () => {
    if (ctx && canvas) ctx.clearRect(0, 0, canvas.width, canvas.height);
    hasDrawn = false;
    refreshOverlayImage();
  });

  inkDots.forEach((dot) => dot.addEventListener('click', () => {
    inkColor = dot.dataset.ink || '#14151f';
    inkDots.forEach((d) => d.classList.toggle('is-active', d === dot));
  }));

  function loadExternalScript(src) {
    return new Promise((resolve, reject) => {
      if (document.querySelector(`script[src="${src}"]`)) { resolve(); return; }
      const s = document.createElement('script');
      s.src = src;
      s.onload = () => resolve();
      s.onerror = () => reject(new Error(`Gagal memuat ${src}`));
      document.head.appendChild(s);
    });
  }

  function stopQrSession() {
    if (qrPollTimer) { clearInterval(qrPollTimer); qrPollTimer = null; }
    if (qrPeer) { try { qrPeer.destroy(); } catch {} qrPeer = null; }
  }

  function onQrSignatureReceived(dataUrl) {
    if (!dataUrl || !dataUrl.startsWith('data:image/png;base64,')) return;
    qrSigDataUrl = dataUrl;
    if (qrStatus) {
      qrStatus.textContent = 'Tanda tangan dari HP diterima ✓';
      qrStatus.classList.add('is-ok');
    }
    refreshOverlayImage();
    showStatus('Tanda tangan dari HP berhasil diterima! Geser posisinya di atas halaman PDF.', 'success', 'TTD Diterima');
  }

  async function startQrSession() {
    stopQrSession();
    qrSigDataUrl = null;
    qrSessionId = Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
    const mobileUrl = `${window.location.origin}/ttd-hp?s=${qrSessionId}`;
    if (qrStatus) {
      qrStatus.textContent = 'Menyiapkan QR Code…';
      qrStatus.classList.remove('is-ok');
    }
    try {
      await loadExternalScript('https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js');
      if (typeof window.qrcode === 'function' && qrBox) {
        const qr = window.qrcode(0, 'M');
        qr.addData(mobileUrl);
        qr.make();
        qrBox.innerHTML = qr.createSvgTag({ scalable: true, margin: 2 });
      }
      if (qrStatus) qrStatus.textContent = 'Menunggu tanda tangan dari HP…';
    } catch {
      if (qrStatus) qrStatus.textContent = 'QR gagal dimuat, gunakan tombol Salin link HP.';
    }

    /* Listen via WebRTC PeerJS (instant P2P) */
    loadExternalScript('https://cdn.jsdelivr.net/npm/peerjs@1.5.4/dist/peerjs.min.js')
      .then(() => {
        if (typeof window.Peer !== 'function' || signSourceMode !== 'qr') return;
        const peer = new window.Peer('zc-sign-' + qrSessionId);
        qrPeer = peer;
        peer.on('connection', (conn) => {
          conn.on('data', (payload) => {
            if (payload && payload.type === 'signature' && payload.image) {
              onQrSignatureReceived(payload.image);
            }
          });
        });
      })
      .catch(() => {});

    /* Fallback poll to backend relay every 2s */
    qrPollTimer = window.setInterval(async () => {
      if (!qrSessionId || signSourceMode !== 'qr') return;
      try {
        const res = await fetch('/api/sign-session/' + encodeURIComponent(qrSessionId));
        if (!res.ok) return;
        const data = await res.json();
        if (data.ready && data.image && data.image !== qrSigDataUrl) {
          onQrSignatureReceived(data.image);
        }
      } catch {}
    }, 2000);
  }

  function setSignSource(mode) {
    signSourceMode = mode;
    modeDrawBtn?.classList.toggle('is-active', mode === 'draw');
    modeQrBtn?.classList.toggle('is-active', mode === 'qr');
    modeUploadBtn?.classList.toggle('is-active', mode === 'upload');
    drawWrap?.classList.toggle('hidden', mode !== 'draw');
    qrWrap?.classList.toggle('hidden', mode !== 'qr');
    uploadWrap?.classList.toggle('hidden', mode !== 'upload');
    if (mode === 'qr') {
      if (!qrSessionId) startQrSession();
    } else {
      stopQrSession();
      qrSessionId = null;
    }
    refreshOverlayImage();
  }

  modeDrawBtn?.addEventListener('click', () => setSignSource('draw'));
  modeQrBtn?.addEventListener('click', () => setSignSource('qr'));
  modeUploadBtn?.addEventListener('click', () => setSignSource('upload'));
  qrRefreshBtn?.addEventListener('click', () => startQrSession());
  qrCopyBtn?.addEventListener('click', async () => {
    if (!qrSessionId) return;
    const url = `${window.location.origin}/ttd-hp?s=${qrSessionId}`;
    try {
      await navigator.clipboard.writeText(url);
      showStatus('Link tanda tangan HP berhasil disalin. Buka link ini di HP kamu.', 'success', 'Disalin');
    } catch {
      showStatus(url, 'info', 'Link HP');
    }
  });

  signImgInput?.addEventListener('change', () => {
    const file = signImgInput.files?.[0];
    if (!file) return;
    uploadedSigFile = file;
    if (uploadedSigUrl) URL.revokeObjectURL(uploadedSigUrl);
    uploadedSigUrl = URL.createObjectURL(file);
    if (signImgLabel) signImgLabel.textContent = `${file.name} siap ditempel`;
    refreshOverlayImage();
  });

  /* Load PDF page preview from backend */
  async function loadPdfPreview(pageNum) {
    if (!signPdfFile) return;
    const form = new FormData();
    form.append('file', signPdfFile);
    form.append('page', String(pageNum));
    showStatus(`Memuat pratinjau halaman ${pageNum}…`, 'info', 'Pratinjau');
    try {
      const response = await fetch('/api/pdf/preview', { method: 'POST', body: form });
      const data = await response.json();
      if (!response.ok) throw new Error(errorText(data.detail, 'Gagal memuat pratinjau PDF.'));
      signPage = data.page;
      signTotalPages = data.total_pages;
      if (pageImg) pageImg.src = data.image;
      if (pageInfo) pageInfo.textContent = `Halaman ${signPage} / ${signTotalPages}`;
      if (prevPageBtn) prevPageBtn.disabled = signPage <= 1;
      if (nextPageBtn) nextPageBtn.disabled = signPage >= signTotalPages;
      previewWrap?.classList.remove('hidden');
      refreshOverlayImage();
      showStatus('Pratinjau PDF siap. Geser posisi tanda tangan langsung di atas halaman.', 'success', 'Siap');
    } catch (error) {
      showStatus(error.message || 'Gagal membaca file PDF.', 'error', 'Gagal');
    }
  }

  function pickSignPdf(file) {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
      showStatus('Pilih file dokumen berformat .pdf.', 'error', 'Format tidak cocok');
      return;
    }
    signPdfFile = file;
    signPage = 1;
    signDrop?.classList.add('has-file');
    if (signPdfLabel) signPdfLabel.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
    syncSignButton();
    loadPdfPreview(1);
  }

  signPdfInput?.addEventListener('change', () => pickSignPdf(signPdfInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => signDrop?.addEventListener(ev, (e) => { e.preventDefault(); signDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => signDrop?.addEventListener(ev, (e) => {
    e.preventDefault();
    signDrop.classList.remove('drag');
    if (ev === 'drop') pickSignPdf(e.dataTransfer?.files?.[0]);
  }));

  prevPageBtn?.addEventListener('click', () => { if (signPage > 1) loadPdfPreview(signPage - 1); });
  nextPageBtn?.addEventListener('click', () => { if (signPage < signTotalPages) loadPdfPreview(signPage + 1); });
  sizeSlider?.addEventListener('input', () => {
    sigPos.width = Number(sizeSlider.value) / 100;
    sigPos.x = Math.min(sigPos.x, Math.max(0, 1 - sigPos.width));
    applyOverlayStyle();
  });

  /* Drag signature overlay on PDF stage */
  let dragState = null;
  overlay?.addEventListener('pointerdown', (e) => {
    if (!stage) return;
    e.preventDefault();
    overlay.setPointerCapture(e.pointerId);
    const sRect = stage.getBoundingClientRect();
    const oRect = overlay.getBoundingClientRect();
    dragState = {
      startX: e.clientX,
      startY: e.clientY,
      origX: sigPos.x,
      origY: sigPos.y,
      stageW: sRect.width,
      stageH: sRect.height,
      ovW: oRect.width / sRect.width,
      ovH: oRect.height / sRect.height,
    };
  });
  overlay?.addEventListener('pointermove', (e) => {
    if (!dragState) return;
    const dx = (e.clientX - dragState.startX) / dragState.stageW;
    const dy = (e.clientY - dragState.startY) / dragState.stageH;
    sigPos.x = Math.max(0, Math.min(1 - dragState.ovW, dragState.origX + dx));
    sigPos.y = Math.max(0, Math.min(1 - dragState.ovH, dragState.origY + dy));
    applyOverlayStyle();
  });
  const stopDrag = () => { dragState = null; };
  overlay?.addEventListener('pointerup', stopDrag);
  overlay?.addEventListener('pointercancel', stopDrag);

  signBtn?.addEventListener('click', async () => {
    if (!signPdfFile || !hasValidSignature()) return;
    signBtn.disabled = true;
    setButtonLabel(signBtn, 'Menempelkan TTD…');
    showStatus('Menempelkan tanda tangan digital ke halaman PDF…', 'info', 'Memproses');
    try {
      let sigBlob = null;
      if (signSourceMode === 'draw' && canvas) {
        sigBlob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
      } else if (signSourceMode === 'qr' && qrSigDataUrl) {
        sigBlob = await (await fetch(qrSigDataUrl)).blob();
      } else {
        sigBlob = uploadedSigFile;
      }
      if (!sigBlob) throw new Error('Gambar tanda tangan belum siap.');

      const sRect = stage?.getBoundingClientRect();
      const oRect = overlay?.getBoundingClientRect();
      const normW = (sRect && oRect && sRect.width > 0) ? (oRect.width / sRect.width) : sigPos.width;
      const normH = (sRect && oRect && sRect.height > 0) ? (oRect.height / sRect.height) : 0.11;

      const form = new FormData();
      form.append('file', signPdfFile);
      form.append('signature', sigBlob, 'signature.png');
      form.append('page', String(signPage));
      form.append('x', sigPos.x.toFixed(4));
      form.append('y', sigPos.y.toFixed(4));
      form.append('width', normW.toFixed(4));
      form.append('height', normH.toFixed(4));

      const response = await fetch('/api/pdf/sign', { method: 'POST', body: form });
      if (!response.ok) {
        let msg = 'Gagal menempelkan tanda tangan.';
        try { const err = await response.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const outName = decodeURIComponent(response.headers.get('X-Output-Name') || 'dokumen-ttd.pdf');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Tanda tangan berhasil ditempel di halaman ${signPage} → ${outName}`, 'success', 'Selesai');
    } catch (error) {
      showStatus(error.message || 'Gagal menempelkan tanda tangan.', 'error', 'Gagal');
    } finally {
      syncSignButton();
      setButtonLabel(signBtn, 'Tempel TTD & Download PDF');
    }
  });

  /* --- 3. PDF Split / Delete / Rotate inside Gabung & Pisah --- */
  const tabMerge = $('#pdf-org-tab-merge');
  const tabSplit = $('#pdf-org-tab-split');
  const subMerge = $('#pdf-merge-subpane');
  const subSplit = $('#pdf-split-subpane');
  const setOrgTab = (which) => {
    tabMerge?.classList.toggle('is-active', which === 'merge');
    tabSplit?.classList.toggle('is-active', which === 'split');
    subMerge?.classList.toggle('hidden', which !== 'merge');
    subSplit?.classList.toggle('hidden', which !== 'split');
  };
  tabMerge?.addEventListener('click', () => setOrgTab('merge'));
  tabSplit?.addEventListener('click', () => setOrgTab('split'));
  if (window.location.pathname === '/pisah-pdf') setOrgTab('split');

  const orgDrop = $('#org-drop-zone');
  const orgInput = $('#org-file');
  const orgLabel = $('#org-label');
  const orgBtn = $('#process-org');
  let orgFile = null;
  const pickOrg = (file) => {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) { showStatus('Pilih file PDF (.pdf).', 'error'); return; }
    orgFile = file;
    orgDrop?.classList.add('has-file');
    if (orgLabel) orgLabel.textContent = `${file.name} (${fmtSize(file.size)})`;
    if (orgBtn) orgBtn.disabled = false;
  };
  orgInput?.addEventListener('change', () => pickOrg(orgInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => orgDrop?.addEventListener(ev, (e) => { e.preventDefault(); orgDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => orgDrop?.addEventListener(ev, (e) => { e.preventDefault(); orgDrop.classList.remove('drag'); if (ev === 'drop') pickOrg(e.dataTransfer?.files?.[0]); }));

  orgBtn?.addEventListener('click', async () => {
    if (!orgFile) return;
    orgBtn.disabled = true; setButtonLabel(orgBtn, 'Memproses…');
    try {
      const form = new FormData();
      form.append('file', orgFile);
      form.append('mode', $('#org-mode')?.value || 'extract');
      form.append('pages', ($('#org-pages')?.value || '').trim());
      form.append('rotate', $('#org-rotate')?.value || '0');
      const res = await fetch('/api/pdf/organize', { method: 'POST', body: form });
      if (!res.ok) {
        let msg = 'Gagal memproses halaman PDF.';
        try { const err = await res.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const outName = decodeURIComponent(res.headers.get('X-Output-Name') || 'hasil.pdf');
      const pages = res.headers.get('X-Total-Pages');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`PDF selesai diproses${pages ? ` (${pages} halaman)` : ''} → ${outName}`, 'success', 'Selesai');
    } catch (err) {
      showStatus(err.message || 'Gagal memproses PDF.', 'error', 'Gagal');
    } finally {
      orgBtn.disabled = !orgFile; setButtonLabel(orgBtn, 'Proses PDF');
    }
  });

  /* --- 4. PDF Password Lock/Unlock & Watermark / Page Numbers --- */
  const tabLock = $('#sec-tab-lock');
  const tabWm = $('#sec-tab-wm');
  const subLock = $('#sec-lock-subpane');
  const subWm = $('#sec-wm-subpane');
  tabLock?.addEventListener('click', () => {
    tabLock.classList.add('is-active'); tabWm?.classList.remove('is-active');
    subLock?.classList.remove('hidden'); subWm?.classList.add('hidden');
  });
  tabWm?.addEventListener('click', () => {
    tabWm.classList.add('is-active'); tabLock?.classList.remove('is-active');
    subWm?.classList.remove('hidden'); subLock?.classList.add('hidden');
  });

  const secDrop = $('#sec-drop-zone');
  const secInput = $('#sec-file');
  const secLabel = $('#sec-label');
  const secAction = $('#sec-action');
  const secBtn = $('#process-sec');
  let secFile = null;
  secAction?.addEventListener('change', () => setButtonLabel(secBtn, secAction.value === 'unlock' ? 'Buka Kunci PDF' : 'Kunci PDF'));
  const pickSec = (file) => {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) { showStatus('Pilih file PDF (.pdf).', 'error'); return; }
    secFile = file; secDrop?.classList.add('has-file');
    if (secLabel) secLabel.textContent = `${file.name} (${fmtSize(file.size)})`;
    if (secBtn) secBtn.disabled = false;
  };
  secInput?.addEventListener('change', () => pickSec(secInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => secDrop?.addEventListener(ev, (e) => { e.preventDefault(); secDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => secDrop?.addEventListener(ev, (e) => { e.preventDefault(); secDrop.classList.remove('drag'); if (ev === 'drop') pickSec(e.dataTransfer?.files?.[0]); }));

  secBtn?.addEventListener('click', async () => {
    if (!secFile) return;
    const pwd = ($('#sec-password')?.value || '').trim();
    if (!pwd) { showStatus('Masukkan kata sandi PDF terlebih dahulu.', 'error'); return; }
    secBtn.disabled = true; setButtonLabel(secBtn, 'Memproses…');
    try {
      const form = new FormData();
      form.append('file', secFile);
      form.append('action', secAction?.value || 'lock');
      form.append('password', pwd);
      const res = await fetch('/api/pdf/protect', { method: 'POST', body: form });
      if (!res.ok) {
        let msg = 'Gagal memproses keamanan PDF.';
        try { const err = await res.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const outName = decodeURIComponent(res.headers.get('X-Output-Name') || 'dokumen.pdf');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Berhasil → ${outName}`, 'success', 'Selesai');
    } catch (err) {
      showStatus(err.message || 'Gagal memproses keamanan PDF.', 'error', 'Gagal');
    } finally {
      secBtn.disabled = !secFile;
      setButtonLabel(secBtn, secAction?.value === 'unlock' ? 'Buka Kunci PDF' : 'Kunci PDF');
    }
  });

  const wmDrop = $('#wm-drop-zone');
  const wmInput = $('#wm-file');
  const wmLabel = $('#wm-label');
  const wmBtn = $('#process-wm');
  let wmFile = null;
  const pickWm = (file) => {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) { showStatus('Pilih file PDF (.pdf).', 'error'); return; }
    wmFile = file; wmDrop?.classList.add('has-file');
    if (wmLabel) wmLabel.textContent = `${file.name} (${fmtSize(file.size)})`;
    if (wmBtn) wmBtn.disabled = false;
  };
  wmInput?.addEventListener('change', () => pickWm(wmInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => wmDrop?.addEventListener(ev, (e) => { e.preventDefault(); wmDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => wmDrop?.addEventListener(ev, (e) => { e.preventDefault(); wmDrop.classList.remove('drag'); if (ev === 'drop') pickWm(e.dataTransfer?.files?.[0]); }));

  wmBtn?.addEventListener('click', async () => {
    if (!wmFile) return;
    wmBtn.disabled = true; setButtonLabel(wmBtn, 'Menerapkan…');
    try {
      const form = new FormData();
      form.append('file', wmFile);
      form.append('text', ($('#wm-text')?.value || '').trim());
      form.append('page_numbers', $('#wm-numbers')?.checked ? 'true' : 'false');
      const res = await fetch('/api/pdf/watermark', { method: 'POST', body: form });
      if (!res.ok) {
        let msg = 'Gagal menambahkan watermark.';
        try { const err = await res.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const outName = decodeURIComponent(res.headers.get('X-Output-Name') || 'watermark.pdf');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Watermark / nomor halaman diterapkan → ${outName}`, 'success', 'Selesai');
    } catch (err) {
      showStatus(err.message || 'Gagal menambahkan watermark.', 'error', 'Gagal');
    } finally {
      wmBtn.disabled = !wmFile; setButtonLabel(wmBtn, 'Terapkan ke PDF');
    }
  });
})();

/* Image Sub-tabs (Convert | Resize & Pas Foto | QR Generator) + Video Compressor */
(function initExtraImageAndMediaTools() {
  const imgSubBtns = Array.from(document.querySelectorAll('[data-img-sub]'));
  const imgPanes = {
    convert: $('#img-convert-pane'),
    resize: $('#img-resize-pane'),
    qr: $('#img-qr-pane'),
  };
  let qrGenReady = false;
  let lastQrSvg = '';

  async function renderQrGenerator() {
    const box = $('#qr-gen-preview');
    const txt = ($('#qr-gen-text')?.value || '').trim() || 'https://zeconvert.vercel.app/';
    if (!box) return;
    if (typeof window.qrcode !== 'function') {
      await new Promise((resolve, reject) => {
        const src = 'https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.min.js';
        if (document.querySelector(`script[src="${src}"]`)) { resolve(); return; }
        const s = document.createElement('script');
        s.src = src; s.onload = resolve; s.onerror = reject;
        document.head.appendChild(s);
      }).catch(() => {});
    }
    if (typeof window.qrcode !== 'function') return;
    const qr = window.qrcode(0, 'M');
    qr.addData(txt);
    qr.make();
    lastQrSvg = qr.createSvgTag({ scalable: true, margin: 3 });
    box.innerHTML = lastQrSvg;
    qrGenReady = true;
  }

  function setImgSub(name) {
    const key = imgPanes[name] ? name : 'convert';
    imgSubBtns.forEach((b) => {
      const act = b.dataset.imgSub === key;
      b.classList.toggle('is-active', act);
      b.setAttribute('aria-pressed', String(act));
    });
    Object.entries(imgPanes).forEach(([k, el]) => el?.classList.toggle('hidden', k !== key));
    if (key === 'qr' && !qrGenReady) renderQrGenerator();
  }
  imgSubBtns.forEach((b) => b.addEventListener('click', () => setImgSub(b.dataset.imgSub)));
  if (converterHub?.dataset.defaultImgSub) setImgSub(converterHub.dataset.defaultImgSub);

  $('#qr-gen-text')?.addEventListener('input', () => renderQrGenerator());
  $('#qr-dl-svg')?.addEventListener('click', () => {
    if (!lastQrSvg) return;
    const url = URL.createObjectURL(new Blob([lastQrSvg], { type: 'image/svg+xml' }));
    triggerBrowserDownload(url, 'qrcode-zeconvert.svg');
    window.setTimeout(() => URL.revokeObjectURL(url), 10000);
  });
  $('#qr-dl-png')?.addEventListener('click', () => {
    if (!lastQrSvg) return;
    const img = new Image();
    const svgUrl = URL.createObjectURL(new Blob([lastQrSvg], { type: 'image/svg+xml' }));
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = 640; c.height = 640;
      const g = c.getContext('2d');
      if (g) {
        g.fillStyle = '#ffffff'; g.fillRect(0, 0, 640, 640);
        g.drawImage(img, 0, 0, 640, 640);
        c.toBlob((blob) => {
          if (!blob) return;
          const u = URL.createObjectURL(blob);
          triggerBrowserDownload(u, 'qrcode-zeconvert.png');
          window.setTimeout(() => URL.revokeObjectURL(u), 10000);
        }, 'image/png');
      }
      URL.revokeObjectURL(svgUrl);
    };
    img.src = svgUrl;
  });

  /* Resize & Pas Foto */
  const rszDrop = $('#rsz-drop-zone');
  const rszInput = $('#rsz-file');
  const rszLabel = $('#rsz-label');
  const rszPreset = $('#rsz-preset');
  const rszBtn = $('#process-rsz');
  let rszFile = null;

  rszPreset?.addEventListener('change', () => {
    const isCustom = rszPreset.value === 'custom';
    $('#rsz-custom-w-field')?.classList.toggle('hidden', !isCustom);
    $('#rsz-custom-h-field')?.classList.toggle('hidden', !isCustom);
  });
  const pickRsz = (file) => {
    if (!file) return;
    rszFile = file; rszDrop?.classList.add('has-file');
    if (rszLabel) rszLabel.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
    if (rszBtn) rszBtn.disabled = false;
  };
  rszInput?.addEventListener('change', () => pickRsz(rszInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => rszDrop?.addEventListener(ev, (e) => { e.preventDefault(); rszDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => rszDrop?.addEventListener(ev, (e) => { e.preventDefault(); rszDrop.classList.remove('drag'); if (ev === 'drop') pickRsz(e.dataTransfer?.files?.[0]); }));

  rszBtn?.addEventListener('click', async () => {
    if (!rszFile) return;
    rszBtn.disabled = true; setButtonLabel(rszBtn, 'Mengubah ukuran…');
    try {
      const form = new FormData();
      form.append('file', rszFile);
      form.append('preset', rszPreset?.value || '3x4');
      form.append('width', $('#rsz-width')?.value || '1080');
      form.append('height', $('#rsz-height')?.value || '1080');
      form.append('output', $('#rsz-output')?.value || 'jpg');
      const res = await fetch('/api/image/resize', { method: 'POST', body: form });
      if (!res.ok) {
        let msg = 'Gagal mengubah ukuran gambar.';
        try { const err = await res.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const outName = decodeURIComponent(res.headers.get('X-Output-Name') || 'foto-resize.jpg');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Ukuran foto berhasil diubah → ${outName}`, 'success', 'Selesai');
    } catch (err) {
      showStatus(err.message || 'Gagal mengubah ukuran gambar.', 'error', 'Gagal');
    } finally {
      rszBtn.disabled = !rszFile; setButtonLabel(rszBtn, 'Ubah Ukuran');
    }
  });

  /* Video Compressor */
  const vcmpDrop = $('#vcmp-drop-zone');
  const vcmpInput = $('#vcmp-file');
  const vcmpLabel = $('#vcmp-label');
  const vcmpBtn = $('#process-vcmp');
  let vcmpFile = null;
  const pickVcmp = (file) => {
    if (!file) return;
    vcmpFile = file; vcmpDrop?.classList.add('has-file');
    if (vcmpLabel) vcmpLabel.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
    if (vcmpBtn) vcmpBtn.disabled = false;
  };
  vcmpInput?.addEventListener('change', () => pickVcmp(vcmpInput.files?.[0]));
  ['dragenter', 'dragover'].forEach((ev) => vcmpDrop?.addEventListener(ev, (e) => { e.preventDefault(); vcmpDrop.classList.add('drag'); }));
  ['dragleave', 'drop'].forEach((ev) => vcmpDrop?.addEventListener(ev, (e) => { e.preventDefault(); vcmpDrop.classList.remove('drag'); if (ev === 'drop') pickVcmp(e.dataTransfer?.files?.[0]); }));

  vcmpBtn?.addEventListener('click', async () => {
    if (!vcmpFile) return;
    vcmpBtn.disabled = true; setButtonLabel(vcmpBtn, 'Mengompres video…');
    showStatus('Sedang mengompres video… mohon tunggu sebentar.', 'info', 'Memproses');
    try {
      const form = new FormData();
      form.append('file', vcmpFile);
      form.append('target', 'compress_mp4');
      form.append('preset', $('#vcmp-preset')?.value || 'whatsapp');
      const res = await fetch('/api/media/tool', { method: 'POST', body: form });
      if (!res.ok) {
        let msg = 'Gagal mengompres video.';
        try { const err = await res.json(); msg = errorText(err.detail, msg); } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const outName = decodeURIComponent(res.headers.get('X-Output-Name') || 'video-kompres.mp4');
      const saved = res.headers.get('X-Saved-Percent');
      const url = URL.createObjectURL(blob);
      triggerBrowserDownload(url, outName);
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      showStatus(`Video berhasil dikompres${saved ? ` (hemat ${saved}%)` : ''} → ${outName}`, 'success', 'Selesai');
    } catch (err) {
      showStatus(err.message || 'Gagal mengompres video.', 'error', 'Gagal');
    } finally {
      vcmpBtn.disabled = !vcmpFile; setButtonLabel(vcmpBtn, 'Kompres Video');
    }
  });
})();
