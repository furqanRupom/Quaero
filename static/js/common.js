/* Shared browser helpers for Quaero. No framework, no build step. */
(function () {
  'use strict';

  const ICONS = {
    'map-pin': '<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
    clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
    briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M3 12h18"/>',
    'external-link': '<path d="M14 3h7v7"/><path d="M21 3 11 13"/><path d="M10 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/>',
    source: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a15 15 0 0 1 0 18"/><path d="M12 3a15 15 0 0 0 0 18"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    'arrow-right': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    'alert-circle': '<circle cx="12" cy="12" r="9"/><path d="M12 8v5"/><path d="M12 16h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    sparkle: '<path d="m12 3 1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3Z"/>',
    target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>'
  };

  function svgIcon(name, size) {
    const value = ICONS[name];
    if (!value) return document.createTextNode('');
    const template = document.createElement('template');
    template.innerHTML =
      '<svg class="icon" width="' + (size || 14) + '" height="' + (size || 14) +
      '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + value + '</svg>';
    return template.content.firstElementChild;
  }

  async function api(path, options) {
    const opts = Object.assign({}, options || {});
    opts.headers = Object.assign({ Accept: 'application/json' }, opts.headers || {});
    if (opts.body !== undefined && typeof opts.body !== 'string') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.body);
    }
    const response = await fetch(path, opts);
    const type = response.headers.get('content-type') || '';
    let payload = null;
    if (type.indexOf('application/json') !== -1) {
      try { payload = await response.json(); } catch (error) { payload = null; }
    }
    if (!response.ok) {
      const error = new Error((payload && payload.error) || ('Request failed (' + response.status + ')'));
      error.status = response.status;
      error.payload = payload;
      throw error;
    }
    return payload;
  }

  async function download(path, filename) {
    const response = await fetch(path, { method: 'POST' });
    if (!response.ok) {
      let message = 'Download failed.';
      try {
        const payload = await response.json();
        if (payload && payload.error) message = payload.error;
      } catch (error) { /* the response was not JSON */ }
      throw new Error(message);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename || 'download';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }

  function toast(message, type, options) {
    const region = document.getElementById('toast-region');
    if (!region) return;
    const settings = options || {};
    const element = document.createElement('div');
    element.className = 'toast toast--' + (type || 'info');
    element.setAttribute('role', type === 'error' ? 'alert' : 'status');

    const icon = svgIcon(type === 'success' ? 'check' : type === 'error' ? 'alert-circle' : type === 'warning' ? 'alert-circle' : 'info', 17);
    const text = document.createElement('span');
    text.className = 'toast-text';
    text.textContent = message;
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'toast-close';
    close.setAttribute('aria-label', 'Dismiss notification');
    close.appendChild(svgIcon('x', 14));

    element.appendChild(icon);
    element.appendChild(text);
    element.appendChild(close);
    region.appendChild(element);
    window.requestAnimationFrame(function () { element.classList.add('is-visible'); });

    let timer = null;
    function remove() {
      if (timer) window.clearTimeout(timer);
      element.classList.remove('is-visible');
      window.setTimeout(function () { element.remove(); }, 180);
    }
    close.addEventListener('click', remove);
    timer = window.setTimeout(remove, settings.duration || (type === 'error' ? 7000 : 4500));
  }

  function confirmDialog(options) {
    const settings = options || {};
    const dialog = document.getElementById('confirm-dialog');
    if (!dialog || typeof dialog.showModal !== 'function') {
      return Promise.resolve(window.confirm(settings.message || 'Are you sure?'));
    }
    // A second click while the dialog is already open must not call
    // showModal() again: that throws InvalidStateError and leaves the
    // pending promise from the first open unresolved.
    if (dialog.open) return Promise.resolve(false);
    const title = dialog.querySelector('[data-confirm-title]');
    const message = dialog.querySelector('[data-confirm-message]');
    const ok = dialog.querySelector('[data-confirm-ok]');
    title.textContent = settings.title || 'Confirm action';
    message.textContent = settings.message || 'Are you sure you want to continue?';
    ok.textContent = settings.confirmLabel || 'Confirm';
    ok.classList.toggle('btn-danger', Boolean(settings.danger));
    ok.classList.toggle('btn-primary', !settings.danger);
    dialog.returnValue = 'cancel';

    return new Promise(function (resolve) {
      function onClose() {
        dialog.removeEventListener('close', onClose);
        resolve(dialog.returnValue === 'confirm');
      }
      dialog.addEventListener('close', onClose);
      dialog.showModal();
    });
  }

  // ------------------------------------------------------------------
  // Theme
  // ------------------------------------------------------------------

  function setTheme(theme) {
    const next = theme === 'light' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('quaero-theme', next); } catch (error) { /* ignore */ }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', next === 'dark' ? '#08090a' : '#f7f7f9');
    document.querySelectorAll('[data-theme-toggle]').forEach(function (button) {
      button.setAttribute('aria-pressed', next === 'light' ? 'true' : 'false');
    });
  }

  function initTheme() {
    let saved = null;
    try { saved = localStorage.getItem('quaero-theme'); } catch (error) { saved = null; }
    setTheme(saved === 'light' ? 'light' : 'dark');
    document.querySelectorAll('[data-theme-toggle]').forEach(function (button) {
      button.addEventListener('click', function () {
        setTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
      });
    });
  }

  // ------------------------------------------------------------------
  // Formatting
  // ------------------------------------------------------------------

  function titleCase(value) {
    return String(value || '')
      .replace(/[-_]+/g, ' ')
      .replace(/\b\w/g, function (letter) { return letter.toUpperCase(); });
  }

  function formatJobType(value) {
    if (!value) return 'Unknown';
    return titleCase(value);
  }

  function formatWorkMode(value) {
    if (!value) return 'Unknown';
    return value === 'on-site' ? 'On-site' : titleCase(value);
  }

  function parseDate(value) {
    if (!value) return null;
    const text = String(value).trim();
    if (!text) return null;
    const date = new Date(text);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatDate(value) {
    const date = parseDate(value);
    if (!date) return 'Date not listed';
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function formatRelative(value) {
    const date = parseDate(value);
    if (!date) return 'Unknown';
    const diff = Date.now() - date.getTime();
    if (diff < 0) return 'Just now';
    const minutes = Math.floor(diff / 60000);
    if (minutes < 1) return 'Just now';
    if (minutes < 60) return minutes + 'm ago';
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return hours + 'h ago';
    const days = Math.floor(hours / 24);
    if (days < 7) return days + 'd ago';
    return formatDate(value);
  }

  function formatDuration(seconds) {
    if (seconds === null || seconds === undefined) return '—';
    const value = Number(seconds);
    if (!Number.isFinite(value)) return '—';
    if (value < 60) return value.toFixed(value < 10 ? 1 : 0) + 's';
    const minutes = Math.floor(value / 60);
    const rest = Math.round(value % 60);
    return minutes + 'm ' + rest + 's';
  }

  function scoreTone(score) {
    if (score >= 80) return 'high';
    if (score >= 65) return 'mid';
    return 'low';
  }

  // Infer a career level from a job title so early-career roles can be
  // highlighted and filtered without storing another field per listing.
  function careerLevel(title) {
    const text = ' ' + String(title || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ') + ' ';
    const has = function (word) { return text.indexOf(' ' + word + ' ') !== -1; };

    if (has('intern') || has('internship') || has('coop') ||
        text.indexOf(' co op ') !== -1 ||
        has('trainee') || has('apprentice') || has('placement')) {
      return { key: 'internship', label: 'Internship' };
    }
    if (has('junior') || has('jr')) {
      return { key: 'junior', label: 'Junior' };
    }
    if (has('entry') || has('graduate') || has('grad') || has('associate') ||
        has('university')) {
      return { key: 'entry', label: 'Entry-level' };
    }
    if (has('senior') || has('sr') || has('staff') || has('principal') ||
        has('lead') || has('head') || has('director') || has('vp') ||
        has('chief') || has('manager')) {
      return { key: 'senior', label: 'Senior' };
    }
    if (has('mid') || has('intermediate') || has('ii')) {
      return { key: 'mid', label: 'Mid-level' };
    }
    return { key: 'unspecified', label: 'Unspecified' };
  }

  function initials(name) {
    const words = String(name || '').trim().split(/\s+/).filter(Boolean);
    if (!words.length) return '?';
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }

  function pluralize(count, singular, plural) {
    return count === 1 ? singular : (plural || singular + 's');
  }

  function debounce(fn, wait) {
    let timer = null;
    return function () {
      const args = arguments;
      const context = this;
      if (timer) window.clearTimeout(timer);
      timer = window.setTimeout(function () { fn.apply(context, args); }, wait || 150);
    };
  }

  function setLoading(button, loading, label) {
    if (!button) return;
    if (loading) {
      if (!button.dataset.originalHtml) button.dataset.originalHtml = button.innerHTML;
      button.disabled = true;
      button.classList.add('is-loading');
      button.innerHTML = '<span class="spinner"></span><span>' + (label || 'Working…') + '</span>';
    } else {
      button.classList.remove('is-loading');
      if (button.dataset.originalHtml) {
        button.innerHTML = button.dataset.originalHtml;
        delete button.dataset.originalHtml;
      }
      button.disabled = false;
    }
  }

  function metaItem(iconName, text, title) {
    const item = document.createElement('span');
    item.className = 'meta-chip';
    if (title) item.title = title;
    item.appendChild(svgIcon(iconName, 13));
    const label = document.createElement('span');
    label.textContent = text;
    item.appendChild(label);
    return item;
  }

  document.addEventListener('DOMContentLoaded', function () {
    initTheme();
  });

  window.Quaero = {
    api: api,
    download: download,
    toast: toast,
    confirmDialog: confirmDialog,
    svgIcon: svgIcon,
    setTheme: setTheme,
    titleCase: titleCase,
    formatJobType: formatJobType,
    formatWorkMode: formatWorkMode,
    parseDate: parseDate,
    formatDate: formatDate,
    formatRelative: formatRelative,
    formatDuration: formatDuration,
    scoreTone: scoreTone,
    careerLevel: careerLevel,
    initials: initials,
    pluralize: pluralize,
    debounce: debounce,
    setLoading: setLoading,
    metaItem: metaItem
  };
})();
