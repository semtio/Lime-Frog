(function () {
  const prefix = 'seo-psi-';
  const input = suffix => document.getElementById(prefix + suffix);
  if (!input('api-key')) return;
  const strategyNames = ['desktop', 'mobile'];
  const categoryNames = ['performance', 'accessibility', 'best-practices', 'seo'];
  const storageKey = 'seo-pagespeed-settings';
  const keyStorage = 'seo-pagespeed-api-key';
  function storedOptions() {
    return {
      api_key: input('api-key').value.trim(),
      concurrency: Number(input('concurrency').value || 5),
      strategies: strategyNames.filter(name => input('strategy-' + name).checked),
      categories: categoryNames.filter(name => input('category-' + name).checked),
    };
  }
  function save() {
    const { api_key, ...settings } = storedOptions();
    settings.enabled = input('enabled').checked;
    localStorage.setItem(storageKey, JSON.stringify(settings));
    sessionStorage.setItem(keyStorage, api_key);
  }
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
    if (saved) {
      input('enabled').checked = saved.enabled !== false;
      if (saved.concurrency) input('concurrency').value = saved.concurrency;
      if (Array.isArray(saved.strategies)) strategyNames.forEach(name => { input('strategy-' + name).checked = saved.strategies.includes(name); });
      if (Array.isArray(saved.categories)) categoryNames.forEach(name => { input('category-' + name).checked = saved.categories.includes(name); });
    }
  } catch { /* Keep form defaults if old settings are invalid. */ }
  function readOptions() {
    const options = storedOptions();
    if (!input('enabled').checked) { options.strategies = []; options.categories = []; }
    return options;
  }
  function updateEnabled() {
    input('controls').disabled = !input('enabled').checked;
  }
  input('enabled').addEventListener('change', updateEnabled);
  updateEnabled();
  input('api-key').value = sessionStorage.getItem(keyStorage) || localStorage.getItem('google-speed-api-key') || '';
  document.querySelectorAll('#seo-pagespeed-settings input').forEach(element => element.addEventListener('change', save));
  input('validate-key-btn').addEventListener('click', async () => {
    const status = input('api-key-status');
    const button = input('validate-key-btn');
    const api_key = input('api-key').value.trim();
    if (!api_key) { status.textContent = 'Введите API-ключ'; return; }
    button.disabled = true;
    status.textContent = 'Проверка...';
    try {
      const response = await fetch('/api/google-speed/validate-key', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ api_key }) });
      const result = await response.json();
      status.textContent = result.message || (result.valid ? 'API-ключ валиден' : 'Ключ не прошёл проверку');
    } catch { status.textContent = 'Ошибка проверки API-ключа'; }
    finally { button.disabled = false; }
  });
  window.SeoPageSpeed = { readOptions, save, reset() {
    localStorage.removeItem(storageKey);
    sessionStorage.removeItem(keyStorage);
    input('enabled').checked = true;
    updateEnabled();
    input('api-key').value = '';
    input('concurrency').value = '5';
    strategyNames.forEach(name => { input('strategy-' + name).checked = true; });
    categoryNames.forEach(name => { input('category-' + name).checked = true; });
  } };
})();
