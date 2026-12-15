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
  const h1 = $('.hero-copy h1');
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
    { src: 'PDF', dst: 'Word (.docx)' },
    { src: 'Word', dst: 'PDF rapi' },
    { src: 'gambar', dst: 'PNG, WebP & SVG' },
    { src: 'tautan media', dst: 'MP4 HD' },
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

// --- Video & Music Sub-mode (Link vs Local File) ---
const mediaLinkPane = $('#media-link-Pane');
const mediaFilePane = $('#media-file-Pane');
const mediaSrcLinkBtn = $('#media-src-link');
const mediaSrcFileBtn = $('#media-src-file');

function setMediaSubmode(submode, { triggerPicker = false } = {}) {
  const isFile = submode === 'file';
  mediaLinkPane?.classList.toggle('hidden', isFile);
  mediaFilePane?.classList.toggle('hidden', !isFile);
  mediaSrcLinkBtn?.classList.toggle('is-active', !isFile);
  mediaSrcFileBtn?.classList.toggle('is-active', isFile);
  mediaSrcLinkBtn?.setAttribute('aria-pressed', String(!isFile));
  mediaSrcFileBtn?.setAttribute('aria-pressed', String(isFile));
  if (isFile && triggerPicker && fileInput) {
    window.setTimeout(() => fileInput.click(), 80);
  } else if (!isFile && input) {
    input.focus();
  }
}

mediaSrcLinkBtn?.addEventListener('click', () => setMediaSubmode('link'));
mediaSrcFileBtn?.addEventListener('click', () => setMediaSubmode('file'));
$('#omni-upload-btn')?.addEventListener('click', () => setMediaSubmode('file', { triggerPicker: true }));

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
  const validExts = ['png', 'jpg', 'jpeg', 'webp', 'svg', 'bmp', 'gif', 'tiff', 'tif', 'ico'];
  if (!validExts.includes(ext)) {
    showStatus('Format gambar tidak didukung. Gunakan PNG, JPG, WebP, SVG, BMP, GIF, TIFF, atau ICO.', 'error');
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
  uploadButton.disabled = true; setButtonLabel(uploadButton, 'Mengunggah…');
  try {
    const form = new FormData(); form.append('file', file); form.append('output', $('#upload-output').value); form.append('bitrate', $('#upload-bitrate').value); form.append('quality', $('#upload-quality').value);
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

/* Open Peeps live conversion showcase (vanilla port of Reachable crowd hero) */
(function initCrowdShowcase() {
  const root = document.getElementById('rch-showcase');
  if (!root) return;
  const q = (s) => root.querySelector(s);
  const fx = q('.rch-fx');
  const crowd = q('.rch-crowd');
  const btile = q('.rch-btile');
  const cbox = q('.rch-cbox');
  const clab = q('.rch-cbox .lab');
  const ctxt = q('.rch-cbox .txt');
  if (!fx || !crowd || !btile || !cbox) return;

  const ASSET = (id) => `https://wbarljqnwyapytycfglm.supabase.co/storage/v1/object/public/canvas_assets/c5b084d7-d978-4942-8775-19c92226e9c1/${id}.svg`;
  const PEEPS = [
    '381d6479-f5b5-49ca-82f3-474c87c62996', '9df39fca-20db-4273-bf7e-488d04a13321',
    '3c8ee64a-67b3-4a2c-84d5-c665c725e7c5', '3ccafa92-f479-4885-a6fb-0af92993b7f6',
    '735686b6-9bd5-4ab1-9fe6-59c50b5e2eb0', '3f775475-8920-4f55-b7c1-16bf192a0b1f',
    'b56ceaf5-7fb3-40a2-bb1a-d41c547c71ca', '4bd0452d-b321-4488-b57a-0c52dc73ceb1',
    '5d3553c5-a46f-4238-bcb5-02ff60b0f907', '6669baf9-e6d8-476b-abd4-e3d52517aee8',
    '2a2fffcb-9e4e-4610-a2ec-c2c334e29001', '742a5c0b-c77f-4ab3-96eb-dbca387f5ff8',
    'da0b3073-d6fd-46d2-a1f6-747fbfedf2b1', 'd9738cd5-9685-47c4-9eab-e004c4d83776',
    '706557e0-8408-4b07-bcab-2968cf4c493e', '45a054f3-181d-4746-983d-12be5078e2f0',
  ].map(ASSET);

  const DATA = [
    { tag: 'PDF → Word', tc: 'caution', signal: 'Laporan_Skripsi.pdf', lab: 'zeConvert', line: 'Mengubah halaman PDF ke DOCX…', rtag: 'Selesai', rc: 'route', reply: 'DOCX rapi, siap diedit' },
    { tag: 'Video → MP3', tc: 'route', signal: 'Podcast_Musik.mp4', lab: 'zeConvert', line: 'Mengekstrak audio 192 kbps…', rtag: 'Siap unduh', rc: 'route', reply: 'MP3 jernih langsung terunduh' },
    { tag: 'JPG → WebP', tc: 'plain', signal: 'Foto_Produk.jpg', lab: 'zeConvert', line: 'Mengompres gambar ke WebP…', rtag: 'Hemat 68%', rc: 'caution', reply: 'Ukuran jauh lebih ringan' },
    { tag: 'Word → PDF', tc: 'caution', signal: 'CV_Lamaran.docx', lab: 'zeConvert', line: 'Menyusun dokumen PDF A4…', rtag: 'Selesai', rc: 'route', reply: 'PDF rapi tanpa watermark' },
  ];

  const frozen = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let seed = frozen ? 11 : (Math.random() * 1e9) | 0;
  const rnd = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const ease = (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);

  const g = fx.getContext('2d');
  if (!g) return;
  const dpr = Math.min(devicePixelRatio || 1, 2);
  let W = root.clientWidth || 960;
  let H = root.clientHeight || 390;
  const size = () => {
    W = root.clientWidth || 960;
    H = root.clientHeight || 390;
    fx.width = W * dpr;
    fx.height = H * dpr;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  size();
  const ro = new ResizeObserver(size);
  ro.observe(root);

  const COL = 'rgb(46,125,91)';
  const al = (o) => `rgba(46,125,91,${o})`;
  const BY = 78;
  const TOP = 155;
  const BH = 245;

  const P = [];
  const count = W < 640 ? 18 : 28;
  const fade = (p) => `blur(${Math.max(0, (70 - p.t) * 0.04).toFixed(2)}px) contrast(${(0.38 + 0.3 * p.depth).toFixed(2)}) brightness(${(1 / (0.7 + 0.14 * p.depth)).toFixed(2)})`;
  function place(p, anywhere) {
    p.t = 34 + rnd() * 52;
    p.depth = (p.t - 34) / 52;
    p.w = 104 + (p.t - 34) * 1.9;
    p.h = p.w * 1.35;
    p.dir = rnd() < 0.5 ? 1 : -1;
    p.speed = 92 / (14 + rnd() * 24);
    p.x = anywhere ? -4 + rnd() * 108 : p.dir > 0 ? -10 : 110;
    p.v = 1;
    p.state = 'walk';
    p.reached = false;
    p.ph = rnd() * 6.283;
    p.f = 1.5 + p.speed * 0.2;
    p.bob = 0;
    p.px = (p.x / 100) * W;
    p.el.className = 'rch-pw';
    p.el.style.cssText = `top:${p.t.toFixed(2)}%;width:${p.w.toFixed(1)}px;height:${p.h.toFixed(1)}px;z-index:${p.t | 0}`;
    p.img.src = PEEPS[(rnd() * PEEPS.length) | 0];
    p.img.style.filter = fade(p);
    p.img.style.transform = `scaleX(${p.dir})`;
  }
  for (let i = 0; i < count; i++) {
    const el = document.createElement('div');
    el.innerHTML = '<div class="rch-pe"><div class="rch-hp"><img alt="" draggable="false" decoding="async" loading="lazy"><i class="rch-ok"><svg viewBox="0 0 24 24"><path fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.5l4.5 4.5L19 7.5"/></svg></i></div></div>';
    crowd.appendChild(el);
    const p = { el, pe: el.firstChild, hp: el.firstChild.firstChild, img: el.querySelector('img') };
    place(p, true);
    P.push(p);
  }
  const head = (p) => [p.px, TOP + (BH * p.t) / 100 - p.h / 2 + p.h * 0.3 + p.bob];

  const S = [0, 1].map(() => {
    const tip = document.createElement('div');
    tip.className = 'rch-tip';
    tip.innerHTML = '<div class="rch-cen"><div class="rch-tbox"></div></div>';
    root.appendChild(tip);
    return { tip, box: tip.querySelector('.rch-tbox'), p: null };
  });

  let comp = null;
  let side = 1;
  let di = 0;
  let nextAt = 0.5;
  const bump = (k) => {
    btile.style.transform = `scale(${k})`;
    setTimeout(() => { btile.style.transform = 'scale(1)'; }, 260);
  };
  const hop = (p) => {
    p.hp.style.transform = 'translateY(-18px) scale(1.05)';
    setTimeout(() => { p.hp.style.transform = ''; }, 340);
  };

  function pick() {
    const act = S.filter((s) => s.p).map((s) => s.p.px);
    const cx = W / 2;
    const ok = (p) => {
      if (p.state !== 'walk' || p.reached || p.t < 46) return false;
      const f = p.px + ((p.dir * p.speed) / 100) * W * 2.2;
      return p.px > W * 0.14 && p.px < W * 0.86 && f > W * 0.1 && f < W * 0.9 && Math.abs(p.px - cx) > 80 && act.every((a) => Math.abs(a - p.px) > 280);
    };
    let c = P.filter(ok);
    const pref = c.filter((p) => (p.px - cx) * side > 0);
    if (pref.length) c = pref;
    if (!c.length) return null;
    side = -side;
    return c[(rnd() * c.length) | 0];
  }

  function start(now) {
    const s = S.find((item) => !item.p);
    if (!s) { nextAt = now + 0.25; return; }
    const p = pick();
    if (!p) { nextAt = now + 0.35; return; }
    s.p = p;
    s.d = DATA[di++ % DATA.length];
    s.t0 = now;
    s.st = 0;
    s.ly = 0;
    nextAt = now + 2.8;
    p.state = 'locked';
    p.el.style.zIndex = 200;
    p.img.style.filter = 'none';
    p.img.style.transform = `scaleX(${p.dir}) scale(1.06)`;
  }

  const fileCard = (x, y, rot, sc) => {
    g.save();
    g.translate(x, y);
    g.rotate(rot);
    g.scale(sc, sc);
    g.globalAlpha = 1;
    g.setLineDash([]);
    g.shadowColor = al(0.5);
    g.shadowBlur = 14;
    g.fillStyle = '#fff';
    g.strokeStyle = COL;
    g.lineWidth = 2;
    g.lineJoin = 'round';
    g.beginPath();
    g.roundRect(-13, -10, 26, 20, 4);
    g.fill();
    g.shadowBlur = 0;
    g.stroke();
    g.beginPath();
    g.moveTo(-7, -2);
    g.lineTo(7, -2);
    g.moveTo(-7, 4);
    g.lineTo(3, 4);
    g.stroke();
    g.restore();
  };

  function drawReach(s, a, now, hx, hy) {
    const p = s.p;
    const P0 = [W / 2, BY];
    const P1 = [(P0[0] + hx) / 2, Math.min(BY, hy) - (20 + Math.abs(hx - P0[0]) * 0.06)];
    const B = (u) => {
      const v = 1 - u;
      return [v * v * P0[0] + 2 * v * u * P1[0] + u * u * hx, v * v * P0[1] + 2 * v * u * P1[1] + u * u * hy];
    };
    const seg = (u0, u1, n) => {
      g.beginPath();
      for (let i = 0; i <= n; i++) {
        const pt = B(u0 + ((u1 - u0) * i) / n);
        if (i) g.lineTo(pt[0], pt[1]);
        else g.moveTo(pt[0], pt[1]);
      }
      g.stroke();
    };
    g.strokeStyle = COL;
    g.lineCap = 'round';
    if (a < 3.6) {
      const R = p.w * 0.26;
      const k = Math.min(1, a / 0.5);
      const e = 1 - Math.pow(1 - k, 3);
      g.save();
      g.translate(hx, hy);
      g.rotate(now * 1.1);
      g.globalAlpha = 0.85 * k;
      g.lineWidth = 1.8;
      g.setLineDash([R * 0.5, R * 0.28]);
      g.beginPath();
      g.arc(0, 0, R * (2.1 - 1.1 * e), 0, 6.2832);
      g.stroke();
      g.restore();
    }
    if (a < 6.0) {
      g.save();
      g.lineWidth = 1.2;
      if (a < 3.6) {
        g.globalAlpha = 0.5;
        g.setLineDash([3, 6]);
        g.lineDashOffset = -now * 24;
        seg(0, Math.min(1, a / 0.6), 24);
      } else {
        g.globalAlpha = 0.32 * Math.min(1, (6.0 - a) / 0.4);
        seg(0, 1, 24);
      }
      g.restore();
    }
    if (a >= 2.75 && a < 3.6) {
      const u = ease((a - 2.75) / 0.85);
      g.save();
      g.shadowColor = al(0.7);
      g.shadowBlur = 12;
      for (let i = 0; i < 12; i++) {
        const u1 = u - (0.42 * i) / 12;
        const u0 = u - (0.42 * (i + 1)) / 12;
        if (u1 <= 0) break;
        const f = 1 - i / 12;
        g.globalAlpha = f * 0.2;
        g.lineWidth = 14 * f;
        seg(Math.max(0, u0), u1, 3);
        g.globalAlpha = f * 0.9;
        g.lineWidth = 5 * f + 1;
        seg(Math.max(0, u0), u1, 3);
      }
      g.restore();
      const pt = B(u);
      const pt2 = B(Math.min(1, u + 0.02));
      const dx = pt2[0] - pt[0];
      fileCard(pt[0], pt[1], Math.atan2(pt2[1] - pt[1], Math.abs(dx) || 1e-6) * (dx >= 0 ? 1 : -1) * 0.5, Math.min(1, (a - 2.75) / 0.15));
    }
    if (a >= 3.6 && a < 4.25) {
      const k = (a - 3.6) / 0.65;
      const e = 1 - Math.pow(1 - k, 3);
      g.save();
      g.globalAlpha = 1 - k;
      g.lineWidth = 2.2;
      g.beginPath();
      g.arc(hx, hy, p.w * 0.18 + e * p.w * 0.28, 0, 6.2832);
      g.stroke();
      g.restore();
    }
    if (a >= 5.1 && a < 5.8) {
      const u = 1 - ease((a - 5.1) / 0.7);
      g.save();
      const pt = B(u);
      g.globalAlpha = 1;
      g.shadowColor = al(0.75);
      g.shadowBlur = 10;
      g.fillStyle = COL;
      g.beginPath();
      g.arc(pt[0], pt[1], 5.5, 0, 6.2832);
      g.fill();
      g.shadowBlur = 0;
      g.fillStyle = '#fff';
      g.beginPath();
      g.arc(pt[0], pt[1], 2.2, 0, 6.2832);
      g.fill();
      g.restore();
    }
  }

  function tick(now, dt, draw) {
    for (const p of P) {
      const tv = p.state === 'walk' ? 1 : p.state === 'locked' ? 0.45 : 0;
      p.v += (tv - p.v) * Math.min(1, dt * 5);
      p.x += p.dir * p.speed * p.v * dt;
      if ((p.x > 111 || p.x < -11) && p.state === 'walk') place(p, false);
      const s = Math.sin(now * Math.PI * p.f + p.ph);
      p.bob = -Math.abs(s) * (1.2 + 2.0 * p.depth) * p.v;
      p.px = (p.x / 100) * W;
      if (draw) {
        p.pe.style.transform = `translate3d(${(p.px - p.w / 2).toFixed(1)}px,${(-p.h / 2 + p.bob).toFixed(1)}px,0) rotate(${(s * 0.65 * p.v).toFixed(2)}deg)`;
      }
    }
    if (now >= nextAt) start(now);
    if (draw) g.clearRect(0, 0, W, H);
    for (const s of S) {
      if (!s.p) continue;
      const a = now - s.t0;
      const p = s.p;
      const d = s.d;
      if (s.st < 1 && a >= 0.85) {
        s.st = 1;
        s.box.className = 'rch-tbox on';
        s.box.innerHTML = `<span class="rch-tg ${d.tc}">${d.tag}</span>${d.signal}`;
      }
      if (s.st < 2 && a >= 1.7) {
        s.st = 2;
        comp = { d, t0: now, n: -1 };
        clab.textContent = d.lab;
        ctxt.textContent = '';
        cbox.classList.add('on');
      }
      if (s.st < 3 && a >= 2.75) {
        s.st = 3;
        if (comp && comp.d === d) { cbox.classList.remove('on'); comp = null; }
        bump(1.14);
      }
      if (s.st < 4 && a >= 3.6) {
        s.st = 4;
        p.state = 'read';
        p.reached = true;
        p.img.style.filter = `drop-shadow(0 0 12px ${al(0.55)})`;
        hop(p);
      }
      if (s.st < 5 && a >= 4.25) {
        s.st = 5;
        s.box.className = 'rch-tbox reply on';
        s.box.innerHTML = `<span class="rch-tg ${d.rc}">${d.rtag}</span>${d.reply}`;
      }
      if (s.st < 6 && a >= 5.8) {
        s.st = 6;
        bump(1.08);
        p.el.classList.add('done');
      }
      if (s.st < 7 && a >= 6.5) {
        s.st = 7;
        s.box.classList.remove('on');
        p.state = 'walk';
        p.el.style.zIndex = p.t | 0;
        p.img.style.transform = `scaleX(${p.dir})`;
        p.img.style.filter = `drop-shadow(0 0 7px ${al(0.4)})`;
      }
      if (a >= 6.9) { s.p = null; continue; }
      if (draw) {
        const [hx, hy] = head(p);
        s.hx = hx;
        s.ty = hy - p.h * 0.2 - 12;
        let lift = 0;
        for (const o of S) {
          if (o !== s && o.p && o.t0 < s.t0 && Math.abs(o.hx - hx) < 300 && Math.abs(o.ty - s.ty) < 42) lift = -42;
        }
        s.ly += (lift - s.ly) * Math.min(1, dt * 8);
        s.tip.style.transform = `translate(${hx.toFixed(1)}px,${(s.ty + s.ly).toFixed(1)}px)`;
        drawReach(s, a, now, hx, hy);
      }
    }
    if (comp) {
      const L = comp.d.line;
      const n = Math.ceil(Math.min(1, (now - comp.t0) / 0.8) * L.length);
      if (n !== comp.n) { comp.n = n; ctxt.textContent = L.slice(0, n); }
    }
  }

  if (frozen) {
    let i = 0;
    for (; i < 900; i++) {
      tick(i / 60, 1 / 60, false);
      if (i > 300 && S.some((s) => s.p && i / 60 - s.t0 > 3.1 && i / 60 - s.t0 < 3.25)) break;
    }
    tick(i / 60, 0, true);
    return;
  }

  let visible = true;
  let raf = 0;
  let last = performance.now();
  let now = 0;
  const loop = (ms) => {
    if (!visible) { raf = 0; return; }
    const dt = Math.min(0.2, Math.max(0, (ms - last) / 1000));
    last = ms;
    now += dt;
    tick(now, dt, true);
    raf = requestAnimationFrame(loop);
  };
  const io = new IntersectionObserver((entries) => {
    visible = entries[0]?.isIntersecting ?? true;
    if (visible && !raf) { last = performance.now(); raf = requestAnimationFrame(loop); }
  }, { threshold: 0.05 });
  io.observe(root);
  raf = requestAnimationFrame(loop);
})();
