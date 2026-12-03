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
let api;
const appMain = document.querySelector('#app-main');
const workspace = document.querySelector('#workspace');
const dropZone = document.querySelector('#drop-zone');
const fileCount = document.querySelector('#filename');
const queue = document.querySelector('#queue');
const format = document.querySelector('#format');
const formatField = document.querySelector('#format-field');
const metalField = document.querySelector('#metal-field');
const metal = document.querySelector('#metal');
const device = document.querySelector('#device');
const diarize = document.querySelector('#diarize');
const diarizeSidebar = document.querySelector('#diarize-sidebar');
const sidebarTabs = document.querySelector('#sidebar-tabs');
const tabConfig = document.querySelector('#tab-config');
const tabDetected = document.querySelector('#tab-detected');
const diarizeConfigView = document.querySelector('#diarize-config-view');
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
const speakersEditor = document.querySelector('#speakers-editor');
const speakersList = document.querySelector('#speakers-list');

const SOURCE_LABELS = {
  hint: 'Pista',
  intro: 'Presentación',
  custom: 'Personalizado',
  edited: 'Editado',
  preset: 'Automático',
};

const ROW_PLACEHOLDERS = [
  ['Ej. Laura', '01:20'],
  ['Ej. Daniel', '03:45'],
  ['Ej. Carlos', '05:10'],
];

let files = [];
let renderedResults = -1;
let renderedSpeakerSignature = '';
let detectedSpeakersCount = 0;
let sidebarMode = 'config';
let lastSidebarOpen = false;
let phase = 'idle';
let busy = false;
let speakerSyncTimer = null;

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
  if (count === 0) customCountBadge.textContent = 'Automático';
  else customCountBadge.textContent = count === 1 ? '1 persona' : `${count} personas`;
}

function addCustomSpeakerRow(nameValue = '', timeValue = '', focus = false) {
  const rowIndex = customSpeakersList.children.length;
  const [namePlaceholder, timePlaceholder] = ROW_PLACEHOLDERS[rowIndex] || ['Nombre', 'Opcional'];

  const row = document.createElement('div');
  row.className = 'hint-row';

  const nameInput = document.createElement('input');
  nameInput.type = 'text';
  nameInput.className = 'hint-name';
  nameInput.placeholder = namePlaceholder;
  nameInput.ariaLabel = 'Nombre del interlocutor';
  nameInput.value = nameValue;
  nameInput.addEventListener('input', updateCustomCountBadge);

  const timeInput = document.createElement('input');
  timeInput.type = 'text';
  timeInput.className = 'hint-time';
  timeInput.placeholder = timePlaceholder;
  timeInput.ariaLabel = 'Minuto o rango de tiempo (opcional)';
  timeInput.value = timeValue;

  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'hint-remove';
  remove.innerHTML = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>';
  remove.title = 'Quitar persona';
  remove.ariaLabel = 'Quitar persona';
  remove.addEventListener('click', () => {
    if (customSpeakersList.children.length > 1) {
      row.remove();
    } else {
      nameInput.value = '';
      timeInput.value = '';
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
    })).filter((item) => item.name || item.time);
    return {
      enabled: true,
      style: 'custom',
      speakers,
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
  sidebarMode = 'detected';
  tabDetected.textContent = `Detectados (${speakers.length})`;

  speakersList.replaceChildren(...speakers.map((speaker) => {
    const row = document.createElement('div');
    row.className = 'speaker-row';

    const top = document.createElement('div');
    top.className = 'speaker-top';

    const input = document.createElement('input');
    input.type = 'text';
    input.value = speaker.name;
    input.dataset.speakerId = speaker.id;
    input.placeholder = 'Nombre del interlocutor';
    input.ariaLabel = `Nombre para ${speaker.name}`;
    input.addEventListener('input', scheduleSpeakerSync);

    const badge = document.createElement('span');
    badge.className = 'speaker-badge';
    badge.textContent = SOURCE_LABELS[speaker.source] || 'Automático';
    top.append(input, badge);

    const tags = document.createElement('div');
    tags.className = 'speaker-tags';
    const unit = speaker.count === 1 ? 'segmento' : 'segmentos';
    tags.textContent = `${formatClock(speaker.first_time)} · ${speaker.count} ${unit}`;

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
  const enabled = diarize.checked;
  const hasDetected = detectedSpeakersCount > 0;
  const showSidebar = enabled || hasDetected;
  const isCustom = speakerStyle.value === 'custom';
  const showingDetected = hasDetected && sidebarMode === 'detected';

  diarize.disabled = locked;
  diarizeSidebar.hidden = !showSidebar;
  appMain.classList.toggle('has-sidebar', showSidebar);
  workspace.classList.toggle('has-sidebar', showSidebar);
  if (api && typeof api.set_sidebar === 'function' && showSidebar !== lastSidebarOpen) {
    lastSidebarOpen = showSidebar;
    api.set_sidebar(showSidebar).catch(() => {});
  }

  sidebarTabs.hidden = !hasDetected;
  tabConfig.classList.toggle('active', !showingDetected);
  tabDetected.classList.toggle('active', showingDetected);
  tabConfig.setAttribute('aria-selected', String(!showingDetected));
  tabDetected.setAttribute('aria-selected', String(showingDetected));
  tabConfig.disabled = locked;
  tabDetected.disabled = locked;

  diarizeConfigView.hidden = showingDetected;
  speakersEditor.hidden = !showingDetected;
  customCountBadge.hidden = showingDetected || !isCustom;

  speakerCountField.hidden = isCustom;
  autoNamesField.hidden = isCustom;
  autoNamesHelp.hidden = isCustom;
  customSpeakersSection.hidden = !isCustom;

  speakerStyle.disabled = locked || !enabled;
  speakerCount.disabled = locked || !enabled || isCustom;
  autoNames.disabled = locked || !enabled || isCustom;
  addSpeaker.disabled = locked || !enabled || !isCustom;
  for (const control of customSpeakersList.querySelectorAll('input, button')) {
    control.disabled = locked || !enabled || !isCustom;
  }
  for (const input of speakersList.querySelectorAll('input')) {
    input.disabled = locked;
  }
}

function updateButtons() {
  const locked = busy || phase === 'running';
  choose.disabled = locked;
  const batch = files.length > 1;
  start.disabled = locked || !files.length;
  start.textContent = batch ? 'Transcribir lote…' : 'Transcribir';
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
  fileCount.textContent = files.length > 1 ? files.length + ' archivos seleccionados' : files[0];
  fileCount.title = files.length === 1 ? files[0] : '';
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
  if (state.metal_available !== undefined) metalField.hidden = !state.metal_available;
  device.hidden = !state.device;
  device.textContent = state.device === 'mps' ? 'Dispositivo: GPU (Metal)' : 'Dispositivo: CPU';
  if (state.version && appVersion.hidden) {
    appVersion.textContent = "v" + state.version;
    appVersion.hidden = false;
  }
  if (state.update && state.update.version) {
    updateBtn.innerHTML = `<svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5v8M4.75 7.5 8 10.75l3.25-3.25M3 13.5h10"/></svg><span>Actualizar v${state.update.version}</span>`;
    updateBtn.title = `Nueva versión v${state.update.version} disponible. Descarga el archivo y reemplaza el actual; tus modelos descargados se conservan.`;
    updateBtn.hidden = false;
  } else {
    updateBtn.hidden = true;
  }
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
    showMessage('Se perdió la comunicación con la aplicación. Reintentando…', true);
  }
  if (phase === 'running') setTimeout(poll, 500);
}

window.addEventListener('pywebviewready', () => {
  api = window.pywebview.api;
  if (!customSpeakersList.children.length) {
    addCustomSpeakerRow();
    addCustomSpeakerRow();
  }
  diarize.addEventListener('change', updateDiarizeControls);
  speakerStyle.addEventListener('change', updateDiarizeControls);
  addSpeaker.addEventListener('click', () => addCustomSpeakerRow('', '', true));
  tabConfig.addEventListener('click', () => {
    sidebarMode = 'config';
    updateDiarizeControls();
  });
  tabDetected.addEventListener('click', () => {
    sidebarMode = 'detected';
    updateDiarizeControls();
  });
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
    if (!choose.disabled) showMessage('No se pudo leer el archivo arrastrado. Usa Elegir archivos.', true);
  });
  choose.addEventListener('click', () => run(async () => {
    const selected = await api.choose_files();
    if (selected) {
      setSelection(selected);
      render(await api.status());
    }
  }));
  start.addEventListener('click', () => run(async () => {
    const useMetal = !metalField.hidden && metal.checked;
    const diarization = collectDiarizationOptions();
    if (await api.start(model.value, language.value, format.value, useMetal, diarization)) {
      render({phase: 'running', message: 'Cargando modelo de Whisper…', progress: null, device: useMetal ? 'mps' : 'cpu', speakers: []});
      await poll();
    }
  }));
  save.addEventListener('click', () => run(async () => {
    if (speakerSyncTimer) {
      clearTimeout(speakerSyncTimer);
      speakerSyncTimer = null;
    }
    if (detectedSpeakersCount > 0) {
      await api.update_speakers(collectSpeakerEdits());
    }
    const result = await api.save();
    if (result?.error) showMessage(result.error, true);
    else if (result) showMessage(`Guardado como ${result.name}.`);
  }));
}, {once: true});
