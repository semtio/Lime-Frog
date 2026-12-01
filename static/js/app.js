const startBtn = document.getElementById('start-btn');
const stopBtn = document.getElementById('stop-btn');
const downloadBtn = document.getElementById('download-btn');
const downloadXlsxBtn = document.getElementById('download-xlsx-btn');
const downloadJsonBtn = document.getElementById('download-json-btn');
const headingDownloadBtn = document.getElementById('heading-download-btn');
const clearBtn = document.getElementById('clear-btn');
const statusEl = document.getElementById('status');
const progressFill = document.getElementById('progress-fill');
const resourceEl = document.getElementById('resource');
const badge = document.getElementById('job-badge');
const settingsBlock = document.getElementById('settings');
const toggleSettings = document.getElementById('toggle-settings');
const statsDisplay = document.getElementById('stats-display');
const activeUsersEl = document.getElementById('active-users');
const queueCountEl = document.getElementById('queue-count');
const toolSelect = document.getElementById('tool-select');
const toolViews = document.querySelectorAll('[data-tool-view]');
const themePicker = document.getElementById('theme-picker');
const themeToggle = document.getElementById('theme-toggle');
const themeOptions = document.querySelectorAll('.theme-option[data-theme-choice]');

const TOOL_STORAGE_KEY = 'active-tool';
const THEME_STORAGE_KEY = 'ui-theme-mode';

let pollTimer = null;
let jobId = localStorage.getItem('seo-job-id');

// Генерация уникального ID сессии для данной вкладки
let sessionId = sessionStorage.getItem('seo-session-id');
if (!sessionId) {
  sessionId = 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
  sessionStorage.setItem('seo-session-id', sessionId);
}

// Отправка heartbeat для регистрации активной вкладки
async function sendHeartbeat() {
  try {
    await fetch('/api/heartbeat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId })
    });
  } catch (e) {
    /* ignore */
  }
}

function setActiveTool(toolName, updateUrl = true) {
  if (!toolSelect) return;
  const option = toolSelect.querySelector(`option[value="${toolName}"]`) || toolSelect.options[0];
  if (!option) return;

  const selectedName = option.value;
  toolSelect.value = selectedName;
  toolViews.forEach(view => {
    view.classList.toggle('active', view.dataset.toolView === selectedName);
  });

  if (option.dataset.title) document.title = option.dataset.title;

  localStorage.setItem(TOOL_STORAGE_KEY, selectedName);

  if (updateUrl) {
    const url = new URL(window.location.href);
    url.searchParams.set('module', selectedName);
    history.replaceState({}, '', url.toString());
  }
}

function getSystemTheme() {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function applyTheme(mode) {
  const normalizedMode = ['light', 'dark', 'auto'].includes(mode) ? mode : 'auto';
  const activeTheme = normalizedMode === 'auto' ? getSystemTheme() : normalizedMode;
  document.body.dataset.themeMode = normalizedMode;
  document.body.dataset.themeActive = activeTheme;

  themeOptions.forEach((option) => {
    option.classList.toggle('active', option.dataset.themeChoice === normalizedMode);
  });
}

function initThemePicker() {
  if (!themePicker || !themeToggle || !themeOptions.length) return;

  const savedMode = localStorage.getItem(THEME_STORAGE_KEY) || 'auto';
  applyTheme(savedMode);

  themeOptions.forEach((option) => {
    option.addEventListener('click', () => {
      const mode = option.dataset.themeChoice || 'auto';
      localStorage.setItem(THEME_STORAGE_KEY, mode);
      applyTheme(mode);
      themePicker.classList.remove('open');
    });
  });

  themeToggle.addEventListener('click', (event) => {
    event.stopPropagation();
    themePicker.classList.toggle('open');
  });

  document.addEventListener('click', (event) => {
    if (!themePicker.contains(event.target)) {
      themePicker.classList.remove('open');
    }
  });

  const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
  const updateAutoTheme = () => {
    if ((localStorage.getItem(THEME_STORAGE_KEY) || 'auto') === 'auto') {
      applyTheme('auto');
    }
  };
  if (typeof mediaQuery.addEventListener === 'function') {
    mediaQuery.addEventListener('change', updateAutoTheme);
  } else if (typeof mediaQuery.addListener === 'function') {
    mediaQuery.addListener(updateAutoTheme);
  }
}

// ========== Функции для работы с localStorage ==========
const STORAGE_KEYS = {
  URLS: 'seo-urls-list',
  SETTINGS: 'seo-settings',
  RUNTIME: 'seo-runtime'
};

// Сохранить все данные
function saveAllData() {
  // Сохранить домены
  const urls = document.getElementById('urls').value;
  localStorage.setItem(STORAGE_KEYS.URLS, urls);

  // Сохранить настройки проверок
  const settings = {};
  document.querySelectorAll('input[type="checkbox"][data-option]').forEach(cb => {
    settings[cb.dataset.option] = cb.checked;
  });
  localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(settings));

  // Сохранить параметры запуска
  const runtime = {
    concurrency: document.getElementById('concurrency').value,
    timeout: document.getElementById('timeout').value,
    retries: document.getElementById('retries').value,
    filename: document.getElementById('filename').value
  };
  localStorage.setItem(STORAGE_KEYS.RUNTIME, JSON.stringify(runtime));
}

// Загрузить все данные
function loadAllData() {
  // Загрузить домены
  const savedUrls = localStorage.getItem(STORAGE_KEYS.URLS);
  if (savedUrls) {
    document.getElementById('urls').value = savedUrls;
  }

  // Загрузить настройки проверок
  const savedSettings = localStorage.getItem(STORAGE_KEYS.SETTINGS);
  if (savedSettings) {
    try {
      const settings = JSON.parse(savedSettings);
      document.querySelectorAll('input[type="checkbox"][data-option]').forEach(cb => {
        if (cb.dataset.option in settings) {
          cb.checked = settings[cb.dataset.option];
        }
      });
    } catch (e) {
      console.error('Ошибка загрузки настроек:', e);
    }
  }

  // Загрузить параметры запуска
  const savedRuntime = localStorage.getItem(STORAGE_KEYS.RUNTIME);
  if (savedRuntime) {
    try {
      const runtime = JSON.parse(savedRuntime);
      if (runtime.concurrency) document.getElementById('concurrency').value = runtime.concurrency;
      if (runtime.timeout) document.getElementById('timeout').value = runtime.timeout;
      if (runtime.retries) document.getElementById('retries').value = runtime.retries;
      if (runtime.filename) document.getElementById('filename').value = runtime.filename;
    } catch (e) {
      console.error('Ошибка загрузки параметров:', e);
    }
  }
}

// Очистить все сохранённые данные
function clearAllData() {
  if (confirm('Вы уверены? Будут очищены все сохранённые домены и настройки.')) {
    localStorage.removeItem(STORAGE_KEYS.URLS);
    localStorage.removeItem(STORAGE_KEYS.SETTINGS);
    localStorage.removeItem(STORAGE_KEYS.RUNTIME);
    localStorage.removeItem("seo-column-order-v1");
    document.dispatchEvent(new Event("seo-settings-cleared"));
    // Очистить форму
    document.getElementById('urls').value = '';
    window.SeoPageSpeed?.reset();
    setStatus('Данные очищены');
  }
}

function initHeadingToggle() {
  const toggle = document.getElementById('seo-headings-enabled');
  const controls = document.getElementById('seo-heading-controls');
  const all = document.querySelector('#seo-heading-settings .toggle-all-btn');
  const key = 'seo-headings-enabled';
  toggle.checked = localStorage.getItem(key) !== 'false';
  function update() { controls.disabled = !toggle.checked; all.disabled = !toggle.checked; }
  toggle.addEventListener('change', () => { update(); localStorage.setItem(key, String(toggle.checked)); });
  document.addEventListener('seo-settings-cleared', () => {
    toggle.checked = true; update(); localStorage.removeItem(key);
    settingsBlock.dispatchEvent(new Event('change', { bubbles: true }));
  });
  update();
}
function readCheckOptions() {
  const options = {}, headingsEnabled = document.getElementById('seo-headings-enabled').checked;
  document.querySelectorAll('input[type="checkbox"][data-option]').forEach(cb => {
    options[cb.dataset.option] = cb.checked && (headingsEnabled || !cb.dataset.option.startsWith('collect_h'));
  });
  return options;
}

// ========== Инициализация ==========
initThemePicker();
loadAllData();
initHeadingToggle();
updateToggleButtons();

if (toolSelect) {
  const defaultTool = document.body.dataset.defaultTool;
  const savedTool = localStorage.getItem(TOOL_STORAGE_KEY);
  const params = new URLSearchParams(window.location.search);
  const queryTool = params.get('module');
  const initialTool = queryTool || savedTool || defaultTool || toolSelect.value;
  setActiveTool(initialTool, false);

  toolSelect.addEventListener('change', (event) => {
    setActiveTool(event.target.value, true);
  });
}

const setStatus = (text) => statusEl.textContent = text;
const setProgress = (completed, total) => {
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;
  progressFill.style.width = pct + '%';
  statusEl.textContent = total ? `Обработано ${completed} из ${total} (${pct}%)` : 'Готово';
};

toggleSettings.addEventListener('click', () => {
  settingsBlock.classList.toggle('open');
});

// ========== Функция для обновления состояния кнопок переключения ==========
function updateToggleButtons() {
  document.querySelectorAll('.toggle-all-btn').forEach(btn => {
    const groupClass = btn.dataset.group;
    const section = btn.closest('.checks-section').querySelector(`.${groupClass}`);
    const checkboxes = section.querySelectorAll('input[type="checkbox"]');
    const checkedCount = Array.from(checkboxes).filter(cb => cb.checked).length;
    const totalCount = checkboxes.length;

    // Если все выбраны - показываем "Убрать всё"
    if (checkedCount === totalCount) {
      btn.textContent = 'Убрать всё';
      btn.classList.add('all-checked');
    } else {
      btn.textContent = 'Выбрать всё';
      btn.classList.remove('all-checked');
    }
  });
}

// ========== Обработчики для переключающейся кнопки ==========
document.querySelectorAll('.toggle-all-btn').forEach(btn => {
  btn.addEventListener('click', (e) => {
    e.preventDefault();
    const groupClass = btn.dataset.group;
    const section = btn.closest('.checks-section').querySelector(`.${groupClass}`);
    const checkboxes = section.querySelectorAll('input[type="checkbox"]');
    const checkedCount = Array.from(checkboxes).filter(cb => cb.checked).length;
    const totalCount = checkboxes.length;

    // Если все выбраны - убираем все, иначе выбираем все
    const shouldCheck = checkedCount !== totalCount;
    checkboxes.forEach(cb => {
      cb.checked = shouldCheck;
    });

    saveAllData();
    updateToggleButtons();
  });
});

// Расподчик на изменение чекбоксов для обновления кнопок
document.querySelectorAll('input[type="checkbox"]').forEach(checkbox => {
  checkbox.addEventListener('change', () => {
    updateToggleButtons();
  });
});

async function startJob() {
  const urls = document.getElementById('urls').value.trim();
  if (!urls) { setStatus('Добавьте хотя бы один домен'); return; }
  // Сохранить данные перед запуском
  saveAllData();
  const options = readCheckOptions();
  const pagespeed = window.SeoPageSpeed?.readOptions();
  if (pagespeed?.strategies.length && !pagespeed.categories.length) { setStatus('Выберите хотя бы одну категорию PageSpeed'); return; }
  if (pagespeed?.strategies.length && !pagespeed.api_key) { setStatus('Укажите API-ключ PageSpeed или снимите обе стратегии'); return; }
  window.SeoPageSpeed?.save();
  const payload = {
    pagespeed,
    session_id: sessionId,
    urls,
    options,
    column_order: window.seoColumnOrder ? window.seoColumnOrder() : [],
    runtime: {
      concurrency: Number(document.getElementById('concurrency').value || 3),
      timeout_seconds: Number(document.getElementById('timeout').value || 15),
      retries: Number(document.getElementById('retries').value || 2),
    }
  };
  startBtn.disabled = true;
  stopBtn.disabled = false;
  downloadBtn.disabled = true;
  downloadXlsxBtn.disabled = true;
  downloadJsonBtn.disabled = true;
  setStatus('Запуск...');
  try {
    const res = await fetch('/api/job', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Ошибка запуска');
    jobId = data.job_id;
    localStorage.setItem('seo-job-id', jobId);
    badge.style.display = 'inline-flex';
    pollStatus();
  } catch (err) {
    setStatus(err.message);
    startBtn.disabled = false;
    stopBtn.disabled = true;
  }
}

async function pollStatus() {
  if (!jobId) return;
  clearInterval(pollTimer);
  const fetchStatus = async () => {
    const res = await fetch(`/api/job/${jobId}`);
    if (res.status === 404) {
      clearInterval(pollTimer);
      localStorage.removeItem('seo-job-id');
      jobId = null;
      badge.style.display = 'none';
      setStatus('Задача не найдена');
      startBtn.disabled = false;
      stopBtn.disabled = true;
      downloadBtn.disabled = true;
      downloadXlsxBtn.disabled = true;
      downloadJsonBtn.disabled = true;
      return;
    }
    const data = await res.json();
    const { status, completed, total, error, queue_position } = data;
    const pct = total ? Math.round((completed / total) * 100) : 0;
    progressFill.style.width = pct + '%';

    // Отобразить позицию в очереди
    let statusText = '';
    if (status === 'queued' && queue_position > 0) {
      statusText = `В очереди: позиция ${queue_position}`;
      badge.style.display = 'inline-flex';
      badge.textContent = `В очереди #${queue_position}`;
    } else if (status === 'running') {
      statusText = `Статус: выполняется. ${completed}/${total}`;
      badge.style.display = 'inline-flex';
      badge.textContent = 'Задача активна';
    } else {
      statusText = `Статус: ${status}. Выполнено ${completed}/${total}`;
      badge.style.display = 'none';
    }

    if (data.pagespeed_total) statusText += ` · SEO: ${data.seo_completed}/${data.url_total} · PageSpeed: ${data.pagespeed_completed}/${data.pagespeed_total}`;
    if (data.pagespeed_errors) statusText += ` · Ошибок PageSpeed: ${data.pagespeed_errors}`;
    if (error) statusText += `, ошибка: ${error}`;
    setStatus(statusText);

    stopBtn.disabled = status !== 'running' && status !== 'queued';
    if (status === 'completed' || status === 'stopped' || status === 'error') {
      clearInterval(pollTimer);
      startBtn.disabled = false;
      downloadBtn.disabled = !data.has_results;
      downloadXlsxBtn.disabled = !data.has_results;
      downloadJsonBtn.disabled = !data.has_results;
      if (headingDownloadBtn) headingDownloadBtn.disabled = !data.has_results;
      if (!data.has_results) localStorage.removeItem('seo-job-id');
    }
  };
  await fetchStatus();
  pollTimer = setInterval(fetchStatus, 2000);
}

async function stopJob() {
  if (!jobId) return;
  await fetch(`/api/job/${jobId}/stop`, { method: 'POST' });
  setStatus('Остановка...');
}

async function downloadCsv() {
  if (!jobId) return;
  const customName = document.getElementById('filename').value.trim();
  const url = customName
    ? `/api/job/${jobId}/download?filename=${encodeURIComponent(customName)}`
    : `/api/job/${jobId}/download`;
  window.location.href = url;
}

async function downloadXlsx() {
  if (!jobId) return;
  const customName = document.getElementById('filename').value.trim();
  const url = customName
    ? `/api/job/${jobId}/download-xlsx?filename=${encodeURIComponent(customName)}`
    : `/api/job/${jobId}/download-xlsx`;
  window.location.href = url;
}

async function downloadHeadingsXlsx() {
  if (!jobId) return;
  const customName = document.getElementById('filename').value.trim();

  // Получить выбранные заголовки
  const headingCheckboxes = document.querySelectorAll('input[data-option^="collect_h"]');
  const enabledHeadings = [];
  headingCheckboxes.forEach(cb => {
    if (cb.checked) {
      const hTag = cb.dataset.option.replace('collect_', '').toUpperCase();
      enabledHeadings.push(hTag);
    }
  });

  let url = `/api/job/${jobId}/download-headings-xlsx`;
  const params = new URLSearchParams();
  if (customName) params.append('filename', customName);
  if (enabledHeadings.length > 0) params.append('headings', enabledHeadings.join(','));

  if (params.toString()) {
    url += '?' + params.toString();
  }
  window.location.href = url;
}

async function fetchResource() {
  try {
    const res = await fetch('/api/resource');
    const data = await res.json();
    if (data.available) {
      resourceEl.style.display = 'block';
      resourceEl.textContent = `CPU: ${data.cpu}% | RAM: ${data.memory_percent}%`;
    }
  } catch (e) {
    /* ignore */
  }
}

async function fetchStats() {
  try {
    const res = await fetch('/api/stats');
    const data = await res.json();
    // Всегда показывать статистику
    activeUsersEl.textContent = data.active_users || 0;
    queueCountEl.textContent = data.queued || 0;
  } catch (e) {
    /* ignore */
  }
}

startBtn.addEventListener('click', startJob);
stopBtn.addEventListener('click', stopJob);
downloadBtn.addEventListener('click', downloadCsv);
downloadXlsxBtn.addEventListener('click', downloadXlsx);
downloadJsonBtn.addEventListener('click', () => {
  if (!jobId) return;
  const name = document.getElementById('filename').value.trim();
  window.location.href = `/api/job/${jobId}/download-json?filename=${encodeURIComponent(name)}`;
});
if (headingDownloadBtn) headingDownloadBtn.addEventListener('click', downloadHeadingsXlsx);
clearBtn.addEventListener('click', clearAllData);

// Сохранять данные при изменении
document.getElementById('urls').addEventListener('change', saveAllData);
document.getElementById('concurrency').addEventListener('change', saveAllData);
document.getElementById('timeout').addEventListener('change', saveAllData);
document.getElementById('retries').addEventListener('change', saveAllData);
document.getElementById('filename').addEventListener('change', saveAllData);
document.querySelectorAll('input[type="checkbox"][data-option]').forEach(cb => {
  cb.addEventListener('change', saveAllData);
});

if (jobId) { pollStatus(); }
setInterval(fetchResource, 5000);
setInterval(fetchStats, 3000);
setInterval(sendHeartbeat, 5000); // Отправлять heartbeat каждые 5 секунд
fetchStats(); // Загрузить сразу
sendHeartbeat(); // Отправить сразу при загрузке
