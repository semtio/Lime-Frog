(() => {
  const list = document.getElementById('seo-column-order');
  if (!list) return;
  const storageKey = 'seo-column-order-v1';
  const cards = () => [...list.querySelectorAll('[data-column-group]')];
  const defaults = cards().map(card => card.dataset.columnGroup);
  const status = document.getElementById('seo-sort-status');
  const settings = document.getElementById('settings');
  let dragged = null;
  let dropTarget = null;
  let pointerStart = null;

  const checked = key => Boolean(settings.querySelector(`input[data-option="${key}"]`)?.checked && (!key.startsWith('collect_h') || document.getElementById('seo-headings-enabled').checked));
  const order = () => {
    const keys = cards().map(card => card.dataset.columnGroup);
    // Heading collection remains in its separate settings block.
    keys.splice(keys.indexOf('check_h1') + 1, 0, 'headings');
    return keys;
  };
  // Used when starting a job; the job retains its own order snapshot.
  window.seoColumnOrder = order;

  function refresh() {
    cards().forEach((card, index) => {
      card.classList.toggle('is-disabled', !checked(card.dataset.columnGroup));
      card.querySelector('.seo-order-number').textContent = index + 1;
    });
    document.getElementById('seo-structure-disabled').hidden = checked('check_html_structure');
  }
  function save() {
    try { localStorage.setItem(storageKey, JSON.stringify(order())); }
    catch (error) { status.textContent = 'Порядок изменён. Браузер не разрешил сохранить его между посещениями.'; }
    refresh();
  }
  function restore(keys) {
    const byKey = new Map(cards().map(card => [card.dataset.columnGroup, card]));
    const tail = list.querySelector('.seo-behavior-option');
    const seen = new Set();
    [...keys, ...defaults].forEach(key => {
      if (byKey.has(key) && !seen.has(key)) { list.insertBefore(byKey.get(key), tail); seen.add(key); }
    });
    refresh();
  }
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
    if (Array.isArray(saved)) restore(saved);
  } catch (error) { /* Keep defaults when old storage is unavailable or invalid. */ }

  list.addEventListener('click', event => {
    const card = event.target.closest('[data-column-group]');
    // Native labels already toggle their input. The drag handle stays separate.
    if (!card || event.target.closest('button, input, label, a')) return;
    const checkbox = card.querySelector('input[type="checkbox"]');
    if (checkbox && !checkbox.disabled) checkbox.click();
  });

  list.addEventListener('dragstart', event => event.preventDefault());
  list.addEventListener('pointerdown', event => {
    const handle = event.target.closest('.seo-drag-handle');
    if (!handle || event.button !== 0) return;
    event.preventDefault();
    dragged = event.target.closest('[data-column-group]');
    pointerStart = { x: event.clientX, y: event.clientY };
    handle.setPointerCapture(event.pointerId);
    handle.focus();
  });
  list.addEventListener('pointermove', event => {
    if (!dragged || !pointerStart) return;
    if (Math.hypot(event.clientX - pointerStart.x, event.clientY - pointerStart.y) < 5) return;
    dragged.classList.add('is-dragging');
    const target = document.elementFromPoint(event.clientX, event.clientY)?.closest('[data-column-group]');
    cards().forEach(card => card.classList.remove('is-drop-target'));
    dropTarget = target && target !== dragged && list.contains(target) ? target : null;
    dropTarget?.classList.add('is-drop-target');
    if (event.clientY < 90) window.scrollBy(0, -18);
    if (event.clientY > window.innerHeight - 50) window.scrollBy(0, 18);
  });
  function finishDrag(event) {
    if (dragged && dropTarget && event.type !== 'pointercancel') {
      const current = cards();
      list.insertBefore(dragged, current.indexOf(dragged) < current.indexOf(dropTarget) ? dropTarget.nextElementSibling : dropTarget);
      save();
      status.textContent = 'Порядок сохранён';
    }
    cards().forEach(card => card.classList.remove('is-dragging', 'is-drop-target'));
    dragged = null;
    dropTarget = null;
    pointerStart = null;
  }
  list.addEventListener('pointerup', finishDrag);
  list.addEventListener('pointercancel', finishDrag);
  list.addEventListener('lostpointercapture', finishDrag);
  settings.addEventListener('change', refresh);
  // Existing select-all handlers update checkboxes without firing change events.
  settings.addEventListener('click', event => {
    if (event.target.closest('.toggle-all-btn')) refresh();
  });
  document.getElementById('seo-reset-column-order').addEventListener('click', () => {
    restore(defaults); save(); status.textContent = 'Порядок по умолчанию восстановлен';
  });
  document.addEventListener('seo-settings-cleared', () => {
    restore(defaults);
    localStorage.removeItem(storageKey);
  });
  refresh();
})();
