const choose = document.querySelector('#choose');
const start = document.querySelector('#start');
const save = document.querySelector('#save');
const model = document.querySelector('#model');
const language = document.querySelector('#language');
const statusText = document.querySelector('#status');
const statusDot = document.querySelector('#status-dot');
const progressWrap = document.querySelector('#progress-wrap');
const progress = document.querySelector('#progress');
const progressPct = document.querySelector('#progress-pct');
const appVersion = document.querySelector('#app-version');
const updateBtn = document.querySelector('#update-btn');
const langSwitch = document.querySelector('#lang-switch');
const langButtons = Array.from(document.querySelectorAll('#lang-switch button[data-ui-lang]'));
let api;
const appMain = document.querySelector('#app-main');
const mainPanel = document.querySelector('#main-panel');
const workspace = document.querySelector('#workspace');
const dropZone = document.querySelector('#drop-zone');
const fileCount = document.querySelector('#filename');
const queue = document.querySelector('#queue');
const format = document.querySelector('#format');
const formatField = document.querySelector('#format-field');
const metalField = document.querySelector('#metal-field');
const metal = document.querySelector('#metal');
const device = document.querySelector('#device');
const inspectorBtn = document.querySelector('#inspector-btn');
const badgeVoicesOn = document.querySelector('#badge-voices-on');
const badgeVocabCount = document.querySelector('#badge-vocab-count');
const closeSidebarBtn = document.querySelector('#close-sidebar');
const diarizeSidebar = document.querySelector('#diarize-sidebar');
const dotVoices = document.querySelector('#dot-voices');
const dotVocab = document.querySelector('#dot-vocab');
const tabConfig = document.querySelector('#tab-config');
const tabDetected = document.querySelector('#tab-detected');
const tabVocab = document.querySelector('#tab-vocab');
const diarize = document.querySelector('#diarize');
const diarizeConfigView = document.querySelector('#diarize-config-view');
const diarizeOptions = document.querySelector('#diarize-options');
const diarizeOffHelp = document.querySelector('#diarize-off-help');
const speakerStyle = document.querySelector('#speaker-style');
const speakerCountField = document.querySelector('#speaker-count-field');
const speakerCount = document.querySelector('#speaker-count');
const autoNamesField = document.querySelector('#auto-names-field');
const autoNamesHelp = document.querySelector('#auto-names-help');
const autoNames = document.querySelector('#auto-names');
const customSpeakersSection = document.querySelector('#custom-speakers-section');
const customCountBadge = document.querySelector('#custom-count-badge');
const addSpeaker = document.querySelector('#add-speaker');
const customSpeakersList = document.querySelector('#custom-speakers-list');
const allowMoreField = document.querySelector('#allow-more-field');
const allowMoreSpeakers = document.querySelector('#allow-more-speakers');
const speakersEditor = document.querySelector('#speakers-editor');
const speakersList = document.querySelector('#speakers-list');
const vocabView = document.querySelector('#vocab-view');
const vocabText = document.querySelector('#vocab-text');
const loadVocabFileBtn = document.querySelector('#load-vocab-file');
const clearVocabBtn = document.querySelector('#clear-vocab');
const vocabFileName = document.querySelector('#vocab-file-name');

const UI_STRINGS = {
  es: {
    app_title: 'Whisper · Subtítulos',
    app_subtitle: 'Transcribe audio y video localmente en SRT o JSON.',
    lang_aria: 'Idioma de la interfaz',
    panel_aria: 'Transcripción',
    queue_aria: 'Archivos del lote',
    progress_aria: 'Progreso de transcripción',
    sidebar_aria: 'Interlocutores',
    files_label: 'Archivos',
    no_files: 'Ningún archivo seleccionado',
    files_selected: (n) => `${n} archivos seleccionados`,
    drop_hint: 'Arrastra y suelta videos o audios aquí.',
    choose_files: 'Elegir archivos',
    audio_lang_label: 'Idioma del audio',
    lang_auto: 'Detectar automáticamente',
    lang_es: 'Español',
    lang_en: 'Inglés',
    lang_pt: 'Portugués',
    lang_fr: 'Francés',
    model_label: 'Modelo de Whisper',
    model_tiny: 'Tiny · rápido',
    model_base: 'Base · equilibrado',
    model_small: 'Small · más preciso',
    batch_format_label: 'Formato del lote',
    format_both: 'SRT y JSON',
    metal_label: 'Usar GPU del Mac (Metal)',
    metal_note: 'Experimental',
    diarize_label: 'Identificar voces',
    diarize_off_help: 'Activa esta opción para etiquetar cada línea del SRT con quién está hablando.',
    inspector_btn: 'Voces y vocabulario',
    close_sidebar_aria: 'Cerrar panel',
    vocab_pill: (n) => `${n} térm.`,
    start_single: 'Transcribir',
    start_batch: 'Transcribir lote…',
    cancel_btn: 'Cancelar',
    canceling_btn: 'Cancelando…',
    export_srt: 'Exportar SRT',
    connecting: 'Conectando con la aplicación…',
    speakers_title: 'Interlocutores',
    vocab_title: 'Vocabulario',
    tab_speakers: 'Voces',
    tab_vocab: 'Vocabulario',
    tab_detected: (n) => `Detectados (${n})`,
    allow_more_label: 'Puede haber más personas (detectar auto)',
    badge_one_auto: '1 conocida · + auto',
    badge_many_auto: (n) => `${n} conocidas · + auto`,
    load_vocab_btn: 'Cargar .txt',
    clear_vocab_btn: 'Limpiar',
    close_vocab_aria: 'Cerrar vocabulario',
    vocab_area_aria: 'Vocabulario y correcciones',
    vocab_placeholder: '# Palabras clave (Enter o coma)\nGitHub Actions, PyAV\n\n# Correcciones (=, -> o Tab)\nrilis = release process\nyitjab -> GitHub',
    vocab_format_help: 'Enter o coma para términos. Usa =, -> o Tab (.txt/.tsv de AWS Transcribe) para corregir texto. Se guarda automáticamente.',
    vocab_badge_one: '1 entrada',
    vocab_badge_many: (n) => `${n} entradas`,
    labels_field: 'Etiquetas',
    style_names: 'Nombres genéricos (Pedro, Andrea…)',
    style_custom: 'Nombres personalizados',
    speaker_count_label: 'Número de interlocutores',
    count_auto: 'Detectar automáticamente',
    count_2: '2 personas',
    count_3: '3 personas',
    count_4: '4 personas',
    count_5: '5 personas',
    count_6: '6 personas',
    count_7: '7 personas',
    count_8: '8 personas',
    auto_names_label: 'Detectar nombres en presentaciones',
    auto_names_help: 'En modo genérico se estima el tono de voz para elegir nombres masculinos o femeninos.',
    custom_help: 'Escribe cada persona y, opcionalmente, un minuto en el que habla.',
    add_btn: 'Añadir',
    col_name: 'Nombre',
    col_time: 'Minuto (opc.)',
    detected_help: 'Edita cualquier nombre antes de pulsar Exportar SRT.',
    footer_note: 'Procesamiento local · El primer uso descarga el modelo.',
    footer_project: 'Proyecto',
    badge_auto: 'Automático',
    badge_one: '1 persona',
    badge_many: (n) => `${n} personas`,
    row_placeholders: [['Ej. Laura', '0:00'], ['Ej. Daniel', '01:20'], ['Ej. Carlos', '03:45']],
    row_fallback: ['Nombre', 'Opcional'],
    name_aria: 'Nombre del interlocutor',
    time_aria: 'Minuto o rango de tiempo (opcional)',
    remove_aria: 'Quitar persona',
    edit_speaker_aria: (name) => `Nombre para ${name}`,
    segments_count: (n) => n === 1 ? '1 segmento' : `${n} segmentos`,
    sources: {
      hint: 'Pista',
      intro: 'Presentación',
      custom: 'Personalizado',
      edited: 'Editado',
      preset: 'Automático',
    },
    device_mps: 'Dispositivo: GPU (Metal)',
    device_cpu: 'Dispositivo: CPU',
    update_label: (v) => `Actualizar v${v}`,
    update_title: (v) => `Nueva versión v${v} disponible. Descarga el archivo y reemplaza el actual; tus modelos descargados se conservan.`,
    loading_whisper: 'Cargando modelo de Whisper…',
    drop_error: 'No se pudo leer el archivo arrastrado. Usa Elegir archivos.',
    lost_conn: 'Se perdió la comunicación con la aplicación. Reintentando…',
    saved_as: (name) => `Guardado como ${name}.`,
  },
  en: {
    app_title: 'Whisper · Subtitles',
    app_subtitle: 'Transcribe audio and video locally to SRT or JSON.',
    lang_aria: 'Interface language',
    panel_aria: 'Transcription',
    queue_aria: 'Batch files',
    progress_aria: 'Transcription progress',
    sidebar_aria: 'Speakers',
    files_label: 'Files',
    no_files: 'No file selected',
    files_selected: (n) => `${n} files selected`,
    drop_hint: 'Drag and drop video or audio files here.',
    choose_files: 'Choose files',
    audio_lang_label: 'Audio language',
    lang_auto: 'Auto-detect',
    lang_es: 'Spanish',
    lang_en: 'English',
    lang_pt: 'Portuguese',
    lang_fr: 'French',
    model_label: 'Whisper model',
    model_tiny: 'Tiny · fast',
    model_base: 'Base · balanced',
    model_small: 'Small · more accurate',
    batch_format_label: 'Batch format',
    format_both: 'SRT and JSON',
    metal_label: 'Use Mac GPU (Metal)',
    metal_note: 'Experimental',
    diarize_label: 'Identify speakers',
    diarize_off_help: 'Enable this to label each SRT line with who is speaking.',
    inspector_btn: 'Voices & vocabulary',
    close_sidebar_aria: 'Close panel',
    vocab_pill: (n) => `${n} terms`,
    start_single: 'Transcribe',
    start_batch: 'Transcribe batch…',
    cancel_btn: 'Cancel',
    canceling_btn: 'Canceling…',
    export_srt: 'Export SRT',
    connecting: 'Connecting to the app…',
    speakers_title: 'Speakers',
    vocab_title: 'Vocabulary',
    tab_speakers: 'Voices',
    tab_vocab: 'Vocab',
    tab_detected: (n) => `Detected (${n})`,
    allow_more_label: 'More people may speak (auto-detect)',
    badge_one_auto: '1 known · + auto',
    badge_many_auto: (n) => `${n} known · + auto`,
    load_vocab_btn: 'Load .txt',
    clear_vocab_btn: 'Clear',
    close_vocab_aria: 'Close vocabulary',
    vocab_area_aria: 'Vocabulary and corrections',
    vocab_placeholder: '# Keywords (one per line or commas)\nGitHub Actions, PyAV\n\n# Corrections (=, -> or Tab)\nrilis = release process\ngithab -> GitHub',
    vocab_format_help: 'Newline or comma for terms. Use =, -> or Tab (AWS Transcribe .txt/.tsv) for replacements. Auto-saved.',
    vocab_badge_one: '1 entry',
    vocab_badge_many: (n) => `${n} entries`,
    labels_field: 'Labels',
    style_names: 'Generic names (Pedro, Andrea…)',
    style_custom: 'Custom names',
    speaker_count_label: 'Number of speakers',
    count_auto: 'Auto-detect',
    count_2: '2 speakers',
    count_3: '3 speakers',
    count_4: '4 speakers',
    count_5: '5 speakers',
    count_6: '6 speakers',
    count_7: '7 speakers',
    count_8: '8 speakers',
    auto_names_label: 'Detect names from introductions',
    auto_names_help: 'In generic mode, voice pitch is estimated to pick masculine or feminine names.',
    custom_help: 'Enter each person and an optional timestamp when they speak.',
    add_btn: 'Add',
    col_name: 'Name',
    col_time: 'Time (opt.)',
    detected_help: 'Rename any speaker before clicking Export SRT.',
    footer_note: 'Local processing · First use downloads the model.',
    footer_project: 'Website',
    badge_auto: 'Auto',
    badge_one: '1 speaker',
    badge_many: (n) => `${n} speakers`,
    row_placeholders: [['e.g. Laura', '0:00'], ['e.g. Daniel', '01:20'], ['e.g. Alex', '03:45']],
    row_fallback: ['Name', 'Optional'],
    name_aria: 'Speaker name',
    time_aria: 'Timestamp or range (optional)',
    remove_aria: 'Remove speaker',
    edit_speaker_aria: (name) => `Name for ${name}`,
    segments_count: (n) => n === 1 ? '1 segment' : `${n} segments`,
    sources: {
      hint: 'Hint',
      intro: 'Intro',
      custom: 'Custom',
      edited: 'Edited',
      preset: 'Auto',
    },
    device_mps: 'Device: GPU (Metal)',
    device_cpu: 'Device: CPU',
    update_label: (v) => `Update v${v}`,
    update_title: (v) => `New version v${v} available. Download and replace the current app; your downloaded models are kept.`,
    loading_whisper: 'Loading Whisper model…',
    drop_error: 'Could not read the dropped file. Use Choose files.',
    lost_conn: 'Lost connection to the app. Retrying…',
    saved_as: (name) => `Saved as ${name}.`,
  },
};

let uiLang = 'es';
let files = [];
let renderedResults = -1;
let renderedSpeakerSignature = '';
let lastSpeakers = [];
let lastDevice = null;
let lastUpdate = null;
let detectedSpeakersCount = 0;
let sidebarMode = 'config';
let sidebarOpen = false;
let lastSidebarOpen = false;
let phase = 'idle';
let busy = false;
let canceling = false;
let speakerSyncTimer = null;
let vocabSyncTimer = null;

const VOCAB_STORAGE_KEY = 'whisper-vocab-text-v2';

function tr(key) {
  return UI_STRINGS[uiLang][key];
}

function detectInitialLang() {
  const param = new URLSearchParams(window.location.search).get('lang');
  if (param && UI_STRINGS[param]) return param;
  try {
    const saved = localStorage.getItem('whisper-app-lang');
    if (saved && UI_STRINGS[saved]) return saved;
  } catch {}
  return (navigator.language || '').toLowerCase().startsWith('en') ? 'en' : 'es';
}

function formatClock(totalSeconds) {
  const rounded = Math.max(0, Math.floor(totalSeconds || 0));
  const hours = Math.floor(rounded / 3600);
  const minutes = Math.floor((rounded % 3600) / 60);
  const seconds = rounded % 60;
  const mm = String(minutes).padStart(2, '0');
  const ss = String(seconds).padStart(2, '0');
  return hours > 0 ? `${hours}:${mm}:${ss}` : `${mm}:${ss}`;
}

function updateCustomCountBadge() {
  const uniqueNames = new Set(
    Array.from(customSpeakersList.querySelectorAll('.hint-name'))
      .map((input) => input.value.trim().toLowerCase())
      .filter(Boolean),
  );
  const count = uniqueNames.size;
  allowMoreField.hidden = count < 2;
  if (count === 0) customCountBadge.textContent = tr('badge_auto');
  else if (count === 1) customCountBadge.textContent = tr('badge_one_auto');
  else customCountBadge.textContent = allowMoreSpeakers.checked ? tr('badge_many_auto')(count) : tr('badge_many')(count);
}

function countVocabEntries(text) {
  let count = 0;
  for (const rawLine of String(text || '').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    if (/^phrase\t/i.test(line)) continue;
    if (line.includes('\t') || line.includes('->') || line.includes('=>') || line.includes('=')) {
      count += 1;
    } else {
      count += line.split(/[,;]+/).map((part) => part.trim()).filter(Boolean).length;
    }
  }
  return count;
}

function updateRowLabels() {
  const placeholders = tr('row_placeholders');
  const fallback = tr('row_fallback');
  Array.from(customSpeakersList.querySelectorAll('.hint-row')).forEach((row, index) => {
    const [namePh, timePh] = placeholders[index] || fallback;
    const nameInput = row.querySelector('.hint-name');
    const timeInput = row.querySelector('.hint-time');
    const remove = row.querySelector('.hint-remove');
    nameInput.placeholder = namePh;
    nameInput.ariaLabel = tr('name_aria');
    timeInput.placeholder = timePh;
    timeInput.ariaLabel = tr('time_aria');
    remove.title = tr('remove_aria');
    remove.ariaLabel = tr('remove_aria');
  });

  vocabText.placeholder = tr('vocab_placeholder');
  vocabText.setAttribute('aria-label', tr('vocab_area_aria'));
  closeSidebarBtn.title = tr('close_sidebar_aria');
  closeSidebarBtn.setAttribute('aria-label', tr('close_sidebar_aria'));
}

function saveVocabStorage() {
  try {
    localStorage.setItem(VOCAB_STORAGE_KEY, vocabText.value);
  } catch {}
}

function loadVocabStorage() {
  try {
    const saved = localStorage.getItem(VOCAB_STORAGE_KEY);
    if (saved !== null) return saved;
  } catch {}
  return '';
}

function collectVocabularyOptions() {
  const text = vocabText.value.trim();
  if (!text) return {enabled: false};
  return {enabled: true, text};
}

function scheduleVocabSync() {
  saveVocabStorage();
  updateDiarizeControls();
  if (vocabSyncTimer) clearTimeout(vocabSyncTimer);
  vocabSyncTimer = setTimeout(async () => {
    vocabSyncTimer = null;
    if (!api || phase !== 'done' || typeof api.update_vocabulary !== 'function') return;
    try {
      await api.update_vocabulary(vocabText.value);
      const state = await api.status();
      if (state?.speakers) {
        renderedSpeakerSignature = '';
        renderSpeakers(state.speakers);
      }
    } catch {}
  }, 260);
}

function refreshFileCountText() {
  if (!files.length) {
    fileCount.textContent = tr('no_files');
    fileCount.title = '';
  } else if (files.length > 1) {
    fileCount.textContent = tr('files_selected')(files.length);
    fileCount.title = '';
  } else {
    fileCount.textContent = files[0];
    fileCount.title = files[0];
  }
}

function refreshDeviceText() {
  device.hidden = !lastDevice;
  if (lastDevice) {
    device.textContent = lastDevice === 'mps' ? tr('device_mps') : tr('device_cpu');
  }
}

function refreshUpdateButton() {
  if (lastUpdate && lastUpdate.version) {
    updateBtn.innerHTML = `<svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5v8M4.75 7.5 8 10.75l3.25-3.25M3 13.5h10"/></svg><span>${tr('update_label')(lastUpdate.version)}</span>`;
    updateBtn.title = tr('update_title')(lastUpdate.version);
    updateBtn.hidden = false;
  } else {
    updateBtn.hidden = true;
  }
}

function refreshSpeakerLabelsInPlace() {
  if (!detectedSpeakersCount) return;
  tabDetected.textContent = tr('tab_detected')(detectedSpeakersCount);
  const sources = tr('sources');
  const rows = speakersList.querySelectorAll('.speaker-row');
  rows.forEach((row, index) => {
    const speaker = lastSpeakers[index];
    if (!speaker) return;
    const input = row.querySelector('input');
    const badge = row.querySelector('.speaker-badge');
    const tags = row.querySelector('.speaker-tags');
    if (input) {
      input.placeholder = tr('name_aria');
      input.ariaLabel = tr('edit_speaker_aria')(input.value || speaker.name);
    }
    if (badge) badge.textContent = sources[speaker.source] || sources.preset;
    if (tags) tags.textContent = `${formatClock(speaker.first_time)} · ${tr('segments_count')(speaker.count)}`;
  });
}

function applyUiLanguage(lang, persist = false) {
  uiLang = UI_STRINGS[lang] ? lang : 'es';
  document.documentElement.lang = uiLang;
  document.title = tr('app_title');
  langSwitch.setAttribute('aria-label', tr('lang_aria'));
  mainPanel.setAttribute('aria-label', tr('panel_aria'));
  queue.setAttribute('aria-label', tr('queue_aria'));
  progress.setAttribute('aria-label', tr('progress_aria'));
  diarizeSidebar.setAttribute('aria-label', tr('sidebar_aria'));

  for (const el of document.querySelectorAll('[data-i18n]')) {
    const value = tr(el.dataset.i18n);
    if (typeof value === 'string') el.textContent = value;
  }
  for (const btn of langButtons) {
    btn.setAttribute('aria-pressed', String(btn.dataset.uiLang === uiLang));
  }
  if (!api) statusText.textContent = tr('connecting');
  refreshFileCountText();
  refreshDeviceText();
  refreshUpdateButton();
  updateCustomCountBadge();
  updateRowLabels();
  refreshSpeakerLabelsInPlace();
  updateButtons();

  if (persist) {
    try { localStorage.setItem('whisper-app-lang', uiLang); } catch {}
  }
  if (api && typeof api.set_ui_language === 'function') {
    api.set_ui_language(uiLang).then((state) => {
      if (state) render(state);
    }).catch(() => {});
  }
}

function addCustomSpeakerRow(nameValue = '', timeValue = '', focus = false, defaultTime = false) {
  const rowIndex = customSpeakersList.children.length;
  const [namePlaceholder, timePlaceholder] = tr('row_placeholders')[rowIndex] || tr('row_fallback');

  const row = document.createElement('div');
  row.className = 'hint-row';
  if (defaultTime) row.dataset.defaultTime = 'true';

  const nameInput = document.createElement('input');
  nameInput.type = 'text';
  nameInput.className = 'hint-name';
  nameInput.placeholder = namePlaceholder;
  nameInput.ariaLabel = tr('name_aria');
  nameInput.value = nameValue;
  nameInput.addEventListener('input', updateCustomCountBadge);

  const timeInput = document.createElement('input');
  timeInput.type = 'text';
  timeInput.className = 'hint-time';
  timeInput.placeholder = timePlaceholder;
  timeInput.ariaLabel = tr('time_aria');
  timeInput.value = timeValue;
  timeInput.addEventListener('input', () => {
    delete row.dataset.defaultTime;
  });

  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'hint-remove';
  remove.innerHTML = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>';
  remove.title = tr('remove_aria');
  remove.ariaLabel = tr('remove_aria');
  remove.addEventListener('click', () => {
    if (customSpeakersList.children.length > 1) {
      row.remove();
    } else {
      nameInput.value = '';
      timeInput.value = '0:00';
      row.dataset.defaultTime = 'true';
    }
    updateCustomCountBadge();
  });

  row.append(nameInput, timeInput, remove);
  customSpeakersList.append(row);
  updateCustomCountBadge();
  updateDiarizeControls();
  if (focus) {
    row.scrollIntoView({block: 'nearest'});
    nameInput.focus();
  }
}

function collectDiarizationOptions() {
  if (!diarize.checked) return {enabled: false};
  const style = speakerStyle.value;
  if (style === 'custom') {
    const speakers = Array.from(customSpeakersList.querySelectorAll('.hint-row')).map((row) => ({
      name: row.querySelector('.hint-name').value.trim(),
      time: row.querySelector('.hint-time').value.trim(),
      isDefaultTime: row.dataset.defaultTime === 'true',
    })).filter((item) => item.name || (item.time && !item.isDefaultTime))
      .map(({name, time}) => ({name, time}));
    return {
      enabled: true,
      style: 'custom',
      speakers,
      allow_more: allowMoreSpeakers.checked,
      auto_detect_names: false,
    };
  }
  return {
    enabled: true,
    style,
    num_speakers: speakerCount.value === 'auto' ? null : Number(speakerCount.value),
    auto_detect_names: autoNames.checked,
  };
}

function collectSpeakerEdits() {
  const mapping = {};
  for (const input of speakersList.querySelectorAll('input[data-speaker-id]')) {
    mapping[input.dataset.speakerId] = input.value;
  }
  return mapping;
}

function scheduleSpeakerSync() {
  if (speakerSyncTimer) clearTimeout(speakerSyncTimer);
  speakerSyncTimer = setTimeout(async () => {
    speakerSyncTimer = null;
    if (!api || phase !== 'done') return;
    try {
      await api.update_speakers(collectSpeakerEdits());
    } catch (error) {
      showMessage(error.message || String(error), true);
    }
  }, 200);
}

function renderSpeakers(speakers) {
  const hasDetected = phase === 'done' && files.length <= 1 && speakers.length > 0;
  lastSpeakers = hasDetected ? speakers : [];
  detectedSpeakersCount = hasDetected ? speakers.length : 0;
  if (!hasDetected) {
    renderedSpeakerSignature = '';
    sidebarMode = 'config';
    speakersList.replaceChildren();
    return;
  }
  const signature = speakers.map((item) => `${item.id}:${item.count}:${item.first_time}`).join('|');
  if (signature === renderedSpeakerSignature) return;
  renderedSpeakerSignature = signature;
  sidebarOpen = true;
  sidebarMode = 'detected';
  tabDetected.textContent = tr('tab_detected')(speakers.length);
  const sources = tr('sources');

  speakersList.replaceChildren(...speakers.map((speaker) => {
    const row = document.createElement('div');
    row.className = 'speaker-row';

    const top = document.createElement('div');
    top.className = 'speaker-top';

    const input = document.createElement('input');
    input.type = 'text';
    input.value = speaker.name;
    input.dataset.speakerId = speaker.id;
    input.placeholder = tr('name_aria');
    input.ariaLabel = tr('edit_speaker_aria')(speaker.name);
    input.addEventListener('input', scheduleSpeakerSync);

    const badge = document.createElement('span');
    badge.className = 'speaker-badge';
    badge.textContent = sources[speaker.source] || sources.preset;
    top.append(input, badge);

    const tags = document.createElement('div');
    tags.className = 'speaker-tags';
    tags.textContent = `${formatClock(speaker.first_time)} · ${tr('segments_count')(speaker.count)}`;

    const sample = document.createElement('div');
    sample.className = 'speaker-sample';
    sample.textContent = `«${speaker.sample}»`;
    sample.title = speaker.sample;

    row.append(top, tags, sample);
    return row;
  }));
}

function updateDiarizeControls() {
  const locked = busy || phase === 'running';
  const speakersEnabled = diarize.checked;
  const hasDetected = detectedSpeakersCount > 0;
  const vocabCount = countVocabEntries(vocabText.value);
  const showSidebar = sidebarOpen;
  const isCustom = speakerStyle.value === 'custom';

  if (sidebarMode === 'detected' && !hasDetected) {
    sidebarMode = 'config';
  }

  inspectorBtn.disabled = locked;
  inspectorBtn.setAttribute('aria-expanded', String(showSidebar));
  inspectorBtn.dataset.active = String(speakersEnabled || vocabCount > 0);
  badgeVoicesOn.hidden = !speakersEnabled;
  badgeVocabCount.hidden = vocabCount === 0;
  if (vocabCount > 0) badgeVocabCount.textContent = tr('vocab_pill')(vocabCount);

  diarizeSidebar.hidden = !showSidebar;
  appMain.classList.toggle('has-sidebar', showSidebar);
  workspace.classList.toggle('has-sidebar', showSidebar);
  if (api && typeof api.set_sidebar === 'function' && showSidebar !== lastSidebarOpen) {
    lastSidebarOpen = showSidebar;
    api.set_sidebar(showSidebar).catch(() => {});
  }

  tabDetected.hidden = !hasDetected;
  dotVoices.hidden = !speakersEnabled;
  dotVocab.hidden = vocabCount === 0;

  tabConfig.classList.toggle('active', sidebarMode === 'config');
  tabDetected.classList.toggle('active', sidebarMode === 'detected');
  tabVocab.classList.toggle('active', sidebarMode === 'vocab');
  tabConfig.setAttribute('aria-selected', String(sidebarMode === 'config'));
  tabDetected.setAttribute('aria-selected', String(sidebarMode === 'detected'));
  tabVocab.setAttribute('aria-selected', String(sidebarMode === 'vocab'));
  tabConfig.disabled = locked;
  tabDetected.disabled = locked;
  tabVocab.disabled = locked;
  closeSidebarBtn.disabled = locked;

  diarizeConfigView.hidden = sidebarMode !== 'config';
  speakersEditor.hidden = sidebarMode !== 'detected';
  vocabView.hidden = sidebarMode !== 'vocab';

  diarize.disabled = locked;
  diarizeOptions.hidden = !speakersEnabled;
  diarizeOffHelp.hidden = speakersEnabled;

  if (speakersEnabled && isCustom) {
    customCountBadge.hidden = false;
    updateCustomCountBadge();
  } else {
    customCountBadge.hidden = true;
  }

  speakerCountField.hidden = isCustom;
  autoNamesField.hidden = isCustom;
  autoNamesHelp.hidden = isCustom;
  customSpeakersSection.hidden = !isCustom;

  speakerStyle.disabled = locked || !speakersEnabled;
  speakerCount.disabled = locked || !speakersEnabled || isCustom;
  autoNames.disabled = locked || !speakersEnabled || isCustom;
  addSpeaker.disabled = locked || !speakersEnabled || !isCustom;
  allowMoreSpeakers.disabled = locked || !speakersEnabled || !isCustom;
  for (const control of customSpeakersList.querySelectorAll('input, button')) {
    control.disabled = locked || !speakersEnabled || !isCustom;
  }
  vocabText.disabled = locked;
  loadVocabFileBtn.disabled = locked;
  clearVocabBtn.disabled = locked || !vocabText.value.trim();
  for (const input of speakersList.querySelectorAll('input')) {
    input.disabled = locked;
  }
}

function updateButtons() {
  const running = phase === 'running';
  const locked = busy || running;
  choose.disabled = locked;
  const batch = files.length > 1;
  start.classList.toggle('primary', !running);
  start.classList.toggle('danger', running);
  if (running) {
    start.disabled = canceling;
    start.textContent = canceling ? tr('canceling_btn') : tr('cancel_btn');
  } else {
    start.disabled = busy || !files.length;
    start.textContent = batch ? tr('start_batch') : tr('start_single');
  }
  save.hidden = batch;
  formatField.hidden = !batch;
  formatField.parentElement.classList.toggle('has-batch', batch);
  format.disabled = locked;
  metal.disabled = locked || metalField.hidden;
  save.disabled = locked || phase !== 'done';
  model.disabled = locked;
  language.disabled = locked;
  updateDiarizeControls();
}

function showMessage(message, error = false) {
  if (statusText.textContent !== message) statusText.textContent = message;
  statusText.dataset.error = error;
  if (error) statusDot.dataset.state = 'error';
}

function renderQueue(results) {
  if (renderedResults === results.length) return;
  renderedResults = results.length;
  queue.hidden = files.length < 2;
  queue.replaceChildren(...files.map((name, index) => {
    const item = document.createElement('li');
    const result = results[index];
    item.textContent = result ? name + ' · ' + result.message : name;
    if (result?.error) item.dataset.error = 'true';
    return item;
  }));
}

function setSelection(selected) {
  files = selected;
  renderedResults = -1;
  refreshFileCountText();
}

function refreshSelection() {
  return run(async () => {
    const state = await api.status();
    if (state.files.length) setSelection(state.files);
    render(state);
  });
}

document.addEventListener('dragover', (event) => {
  event.preventDefault();
  const acceptsFiles = !choose.disabled && dropZone.contains(event.target) &&
    Array.from(event.dataTransfer.types).includes('Files');
  event.dataTransfer.dropEffect = acceptsFiles ? 'copy' : 'none';
  dropZone.classList.toggle('is-dragging', acceptsFiles);
});
dropZone.addEventListener('dragleave', (event) => {
  if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('is-dragging');
});
document.addEventListener('drop', (event) => {
  event.preventDefault();
  dropZone.classList.remove('is-dragging');
});

function render(state) {
  renderQueue(state.results ?? []);
  phase = state.phase;
  if (phase !== 'running') canceling = false;
  if (state.metal_available !== undefined) metalField.hidden = !state.metal_available;
  lastDevice = state.device || null;
  refreshDeviceText();
  if (state.version && appVersion.hidden) {
    appVersion.textContent = 'v' + state.version;
    appVersion.hidden = false;
  }
  lastUpdate = state.update || null;
  refreshUpdateButton();
  showMessage(state.message, phase === 'error');
  const dotState = phase === 'running' ? 'running'
    : (phase === 'done' || phase === 'batch_done') ? 'done'
    : phase === 'error' ? 'error'
    : 'idle';
  statusDot.dataset.state = dotState;
  progressWrap.hidden = phase !== 'running';
  if (state.progress === null) {
    progress.removeAttribute('value');
    progressPct.textContent = '…';
  } else {
    progress.value = state.progress;
    progressPct.textContent = `${Math.round(state.progress)}%`;
  }
  renderSpeakers(state.speakers ?? []);
  updateButtons();
}

async function run(action) {
  busy = true;
  updateButtons();
  try {
    await action();
  } catch (error) {
    showMessage(error.message || String(error), true);
  } finally {
    busy = false;
    updateButtons();
  }
}

async function poll() {
  try {
    render(await api.status());
  } catch {
    showMessage(tr('lost_conn'), true);
  }
  if (phase === 'running') setTimeout(poll, 500);
}

for (const btn of langButtons) {
  btn.addEventListener('click', () => applyUiLanguage(btn.dataset.uiLang, true));
}
applyUiLanguage(detectInitialLang(), false);

window.addEventListener('pywebviewready', () => {
  api = window.pywebview.api;
  if (!customSpeakersList.children.length) {
    addCustomSpeakerRow('', '0:00', false, true);
    addCustomSpeakerRow();
  }
  const savedVocabText = loadVocabStorage();
  if (savedVocabText) vocabText.value = savedVocabText;

  diarize.addEventListener('change', updateDiarizeControls);
  inspectorBtn.addEventListener('click', () => {
    sidebarOpen = !sidebarOpen;
    if (sidebarOpen && detectedSpeakersCount > 0 && sidebarMode === 'config') {
      sidebarMode = 'detected';
    }
    updateDiarizeControls();
  });
  closeSidebarBtn.addEventListener('click', () => {
    sidebarOpen = false;
    updateDiarizeControls();
  });
  vocabText.addEventListener('input', () => {
    vocabFileName.textContent = '';
    scheduleVocabSync();
  });
  loadVocabFileBtn.addEventListener('click', () => run(async () => {
    if (typeof api.load_vocabulary_file !== 'function') return;
    const loaded = await api.load_vocabulary_file();
    if (!loaded) return;
    if (loaded.error) {
      showMessage(loaded.error, true);
      return;
    }
    vocabText.value = loaded.text || '';
    vocabFileName.textContent = loaded.name || '';
    scheduleVocabSync();
  }));
  clearVocabBtn.addEventListener('click', () => {
    vocabText.value = '';
    vocabFileName.textContent = '';
    scheduleVocabSync();
  });
  speakerStyle.addEventListener('change', updateDiarizeControls);
  addSpeaker.addEventListener('click', () => addCustomSpeakerRow('', '', true));
  allowMoreSpeakers.addEventListener('change', updateCustomCountBadge);
  tabConfig.addEventListener('click', () => {
    sidebarMode = 'config';
    updateDiarizeControls();
  });
  tabDetected.addEventListener('click', () => {
    sidebarMode = 'detected';
    updateDiarizeControls();
  });
  tabVocab.addEventListener('click', () => {
    sidebarMode = 'vocab';
    updateDiarizeControls();
  });
  applyUiLanguage(uiLang, false);
  refreshSelection();
  if (typeof api.check_updates === 'function') api.check_updates().catch(() => {});
  window.addEventListener('whisper-update-available', () => {
    api.status().then(render).catch(() => {});
  });
  updateBtn.addEventListener('click', () => {
    if (typeof api.open_update === 'function') api.open_update().catch(() => {});
  });
  window.addEventListener('whisper-files-selected', refreshSelection);
  window.addEventListener('whisper-files-unavailable', () => {
    if (!choose.disabled) showMessage(tr('drop_error'), true);
  });
  choose.addEventListener('click', () => run(async () => {
    const selected = await api.choose_files();
    if (selected) {
      setSelection(selected);
      render(await api.status());
    }
  }));
  start.addEventListener('click', async () => {
    if (phase === 'running') {
      if (canceling || typeof api.cancel !== 'function') return;
      canceling = true;
      updateButtons();
      try {
        const confirmed = await api.cancel(true);
        if (!confirmed) {
          canceling = false;
          updateButtons();
        }
      } catch (error) {
        canceling = false;
        showMessage(error.message || String(error), true);
        updateButtons();
      }
      return;
    }
    run(async () => {
      const useMetal = !metalField.hidden && metal.checked;
      const diarization = collectDiarizationOptions();
      const vocabulary = collectVocabularyOptions();
      if (await api.start(model.value, language.value, format.value, useMetal, diarization, vocabulary)) {
        render({phase: 'running', message: tr('loading_whisper'), progress: null, device: useMetal ? 'mps' : 'cpu', speakers: []});
        await poll();
      }
    });
  });
  save.addEventListener('click', () => run(async () => {
    if (speakerSyncTimer) {
      clearTimeout(speakerSyncTimer);
      speakerSyncTimer = null;
    }
    if (vocabSyncTimer) {
      clearTimeout(vocabSyncTimer);
      vocabSyncTimer = null;
    }
    if (detectedSpeakersCount > 0) {
      await api.update_speakers(collectSpeakerEdits());
    }
    if (typeof api.update_vocabulary === 'function') {
      await api.update_vocabulary(vocabText.value);
    }
    const result = await api.save();
    if (result?.error) showMessage(result.error, true);
    else if (result) showMessage(tr('saved_as')(result.name));
  }));
}, {once: true});
