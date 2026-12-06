/* Settings page: load, edit, validate, and save the local configuration. */
(function () {
  'use strict';

  const Q = window.Quaero;
  const state = {
    config: null,
    dirty: false,
    saving: false
  };

  const $ = function (id) { return document.getElementById(id); };
  const $$ = function (selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  };

  function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
  }

  // ------------------------------------------------------------------
  // Tag inputs
  // ------------------------------------------------------------------

  function createTagInput(container, initial, options) {
    const settings = options || {};
    const itemWrap = container.querySelector('[data-tag-items]');
    const field = container.querySelector('[data-tag-field]');
    let values = [];

    function normalise(value) {
      return String(value || '').replace(/\s+/g, ' ').trim();
    }

    function markDirty() {
      if (settings.onChange) settings.onChange(values.slice());
      setDirty(true);
      updateHint();
    }

    function updateHint() {
      container.classList.toggle('has-value', values.length > 0);
    }

    function add(rawValue) {
      const value = normalise(rawValue);
      if (!value) return;
      if (settings.maxLength && value.length > settings.maxLength) return;
      const exists = values.some(function (item) {
        return item.toLowerCase() === value.toLowerCase();
      });
      if (exists) {
        if (field) field.value = '';
        return;
      }
      values.push(value);
      render();
      if (field) field.value = '';
      markDirty();
    }

    function remove(index) {
      values.splice(index, 1);
      render();
      markDirty();
      if (field) field.focus();
    }

    function render() {
      if (!itemWrap) return;
      itemWrap.innerHTML = '';
      values.forEach(function (value, index) {
        const tag = document.createElement('span');
        tag.className = 'tag';
        const label = document.createElement('span');
        label.textContent = value;
        tag.appendChild(label);
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'tag-remove';
        button.setAttribute('aria-label', 'Remove ' + value);
        button.appendChild(Q.svgIcon('x', 12));
        button.addEventListener('click', function () { remove(index); });
        tag.appendChild(button);
        itemWrap.appendChild(tag);
      });
      updateHint();
    }

    function commitField() {
      if (!field) return;
      const raw = field.value;
      if (!raw) return;
      // Allow multiple entries at once when pasting comma-separated values.
      if (settings.splitCommas && raw.indexOf(',') !== -1) {
        raw.split(',').forEach(add);
      } else {
        add(raw);
      }
    }

    if (field) {
      field.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ',') {
          event.preventDefault();
          commitField();
        } else if (event.key === 'Backspace' && !field.value && values.length) {
          remove(values.length - 1);
        }
      });
      field.addEventListener('blur', commitField);
    }

    container.addEventListener('click', function (event) {
      if (event.target === container || event.target === itemWrap) {
        if (field) field.focus();
      }
    });

    values = (initial || []).map(normalise).filter(Boolean);
    render();

    return {
      set: function (next) {
        values = (next || []).map(normalise).filter(Boolean);
        render();
      },
      get: function () { return values.slice(); },
      isEmpty: function () { return values.length === 0; }
    };
  }

  // ------------------------------------------------------------------
  // Field helpers
  // ------------------------------------------------------------------

  function setValue(id, value) {
    const element = $(id);
    if (element) element.value = value;
  }

  function setChecked(name, values) {
    const selected = values || [];
    $$('input[name="' + name + '"]').forEach(function (input) {
      input.checked = selected.indexOf(input.value) !== -1;
    });
  }

  function getChecked(name) {
    return $$('input[name="' + name + '"]:checked').map(function (input) {
      return input.value;
    });
  }

  function setDirty(dirty) {
    state.dirty = Boolean(dirty);
    const dot = $('save-dot');
    const text = $('save-state-text');
    if (dot) {
      dot.classList.toggle('is-dirty', state.dirty);
      dot.classList.toggle('is-saved', !state.dirty);
    }
    if (text) text.textContent = state.dirty ? 'Unsaved changes' : 'All changes saved';
  }

  function bindDirtyListeners(form) {
    form.addEventListener('input', function (event) {
      if (event.target.closest('[data-tag-input]')) return;
      setDirty(true);
    });
    form.addEventListener('change', function (event) {
      if (event.target.closest('[data-tag-input]')) return;
      setDirty(true);
    });
  }

  // ------------------------------------------------------------------
  // Sliders
  // ------------------------------------------------------------------

  function bindSlider(id, labelId, suffix) {
    const slider = $(id);
    const label = $(labelId);
    if (!slider) return;
    const update = function () {
      if (label) label.textContent = slider.value + (suffix || '');
    };
    slider.addEventListener('input', update);
    update();
  }

  function updateWeightSum() {
    const ids = ['weight-skills', 'weight-title', 'weight-type'];
    const total = ids.reduce(function (sum, id) {
      const value = parseFloat(($(id) || {}).value);
      return sum + (Number.isFinite(value) ? value : 0);
    }, 0);
    const target = $('weight-sum');
    if (target) {
      target.textContent = total.toFixed(2);
      target.classList.toggle('is-invalid', Math.abs(total - 1) > 0.005);
    }
    return total;
  }

  // ------------------------------------------------------------------
  // Form population
  // ------------------------------------------------------------------

  const tagInputs = {};

  function populate(config) {
    state.config = config;
    const profile = config.profile || {};
    const sources = config.sources || {};
    const guardrails = config.guardrails || {};
    const scoring = config.scoring || {};

    setValue('role-title', profile.role_title || '');
    setChecked('proficiency-level', [profile.proficiency_level]);
    setChecked('work-mode', profile.work_preferences || []);
    setChecked('job-type', profile.target_job_types || []);

    tagInputs.titles.set(profile.target_titles || []);
    tagInputs.skills.set(profile.target_skills || []);
    tagInputs.locations.set(profile.locations || []);
    tagInputs.exclusions.set(guardrails.senior_exclusion_phrases || []);

    // Sources
    $$('[data-source]').forEach(function (row) {
      const key = row.getAttribute('data-source');
      const source = sources[key] || {};
      const toggle = row.querySelector('[data-source-enabled]');
      const limit = row.querySelector('[data-source-limit]');
      if (toggle) toggle.checked = Boolean(source.enabled);
      if (limit) limit.value = source.limit || 30;
      row.classList.toggle('is-enabled', Boolean(source.enabled));
    });

    const adzuna = sources.adzuna || {};
    setValue('adzuna-country', adzuna.country_code || 'us');
    setValue('adzuna-app-id', '');
    setValue('adzuna-app-key', '');
    updateAdzunaStatus(Boolean(adzuna.credentials_set), Boolean(adzuna.enabled));

    const companyLists = config.company_lists || {};
    setValue('companies-greenhouse', (companyLists.greenhouse || []).join(', '));
    setValue('companies-lever', (companyLists.lever || []).join(', '));
    setValue('companies-ashby', (companyLists.ashby || []).join(', '));

    // Guardrails
    const years = guardrails.max_years_by_level || {};
    $$('[data-years-level]').forEach(function (input) {
      const level = input.getAttribute('data-years-level');
      input.value = years[level] !== undefined ? years[level] : 2;
    });
    setValue('max-posting-age', guardrails.max_posting_age_days !== undefined ? guardrails.max_posting_age_days : 30);

    // Scoring
    setValue('min-score', scoring.min_match_score);
    setValue('min-skills', scoring.min_skills_pct);
    setValue('min-title', scoring.min_title_pct);
    setValue('skill-target', scoring.skill_match_target);
    const weights = scoring.weights || {};
    setValue('weight-skills', weights.skills !== undefined ? weights.skills : 0.5);
    setValue('weight-title', weights.title_relevance !== undefined ? weights.title_relevance : 0.35);
    setValue('weight-type', weights.job_type_match !== undefined ? weights.job_type_match : 0.15);

    // Refresh slider labels after values are set.
    ['min-score', 'min-skills', 'min-title'].forEach(function (id) {
      const slider = $(id);
      if (slider) slider.dispatchEvent(new Event('input'));
    });
    updateWeightSum();
    setDirty(false);
  }

  function updateAdzunaStatus(configured, enabled) {
    const badge = $('adzuna-credential-status');
    const clear = $('clear-adzuna');
    if (badge) {
      badge.textContent = configured ? 'Credentials saved' : 'Not configured';
      badge.classList.toggle('is-set', configured);
    }
    if (clear) clear.hidden = !configured;
    const panel = $('adzuna-panel');
    if (panel) panel.classList.toggle('is-enabled', Boolean(enabled));
  }

  function syncSourceRow(row) {
    const toggle = row.querySelector('[data-source-enabled]');
    if (!toggle) return;
    row.classList.toggle('is-enabled', toggle.checked);
    if (row.getAttribute('data-source') === 'adzuna') {
      updateAdzunaStatus(
        Boolean(state.config && state.config.sources.adzuna.credentials_set),
        toggle.checked
      );
    }
  }

  // ------------------------------------------------------------------
  // Collect + save
  // ------------------------------------------------------------------

  function parseCompanyList(id) {
    const element = $(id);
    if (!element) return null;
    const raw = element.value.trim();
    if (!raw) return null;
    const values = raw.split(',').map(function (item) { return item.trim(); }).filter(Boolean);
    return values.length ? values : null;
  }

  function numberValue(id, fallback) {
    const element = $(id);
    if (!element) return fallback;
    const value = parseFloat(element.value);
    return Number.isFinite(value) ? value : fallback;
  }

  function collect() {
    const sources = {};
    $$('[data-source]').forEach(function (row) {
      const key = row.getAttribute('data-source');
      const toggle = row.querySelector('[data-source-enabled]');
      const limit = row.querySelector('[data-source-limit]');
      sources[key] = {
        enabled: Boolean(toggle && toggle.checked),
        limit: parseInt(limit ? limit.value : 30, 10) || 30
      };
    });

    if (sources.adzuna) {
      sources.adzuna.country_code = (($('adzuna-country') || {}).value || 'us').trim().toLowerCase();
      const appId = (($('adzuna-app-id') || {}).value || '').trim();
      const appKey = (($('adzuna-app-key') || {}).value || '').trim();
      if (appId) sources.adzuna.app_id = appId;
      if (appKey) sources.adzuna.app_key = appKey;
    }

    const years = {};
    $$('[data-years-level]').forEach(function (input) {
      years[input.getAttribute('data-years-level')] = parseInt(input.value, 10) || 0;
    });

    return {
      profile: {
        role_title: (($('role-title') || {}).value || '').trim(),
        target_titles: tagInputs.titles.get(),
        proficiency_level: (getChecked('proficiency-level')[0]) || 'Junior',
        work_preferences: getChecked('work-mode'),
        target_job_types: getChecked('job-type'),
        target_skills: tagInputs.skills.get(),
        locations: tagInputs.locations.get()
      },
      sources: sources,
      guardrails: {
        max_years_by_level: years,
        senior_exclusion_phrases: tagInputs.exclusions.get(),
        max_posting_age_days: parseInt(($('max-posting-age') || {}).value, 10) || 0
      },
      scoring: {
        min_match_score: parseInt(($('min-score') || {}).value, 10) || 0,
        min_skills_pct: parseInt(($('min-skills') || {}).value, 10) || 0,
        min_title_pct: parseInt(($('min-title') || {}).value, 10) || 0,
        skill_match_target: parseInt(($('skill-target') || {}).value, 10) || 4,
        weights: {
          skills: numberValue('weight-skills', 0.5),
          title_relevance: numberValue('weight-title', 0.35),
          job_type_match: numberValue('weight-type', 0.15)
        }
      },
      company_lists: {
        greenhouse: parseCompanyList('companies-greenhouse'),
        lever: parseCompanyList('companies-lever'),
        ashby: parseCompanyList('companies-ashby')
      }
    };
  }

  function clientValidate(payload) {
    const errors = [];
    if (!payload.profile.role_title) errors.push('A primary role title is required.');
    if (!payload.profile.target_titles.length) errors.push('Add at least one target job title.');
    if (!payload.profile.target_skills.length) errors.push('Add at least one technical skill.');
    if (!payload.profile.work_preferences.length) errors.push('Select at least one work mode.');
    if (!payload.profile.target_job_types.length) errors.push('Select at least one employment type.');
    if (!payload.profile.locations.length) errors.push('Add at least one preferred location.');

    const weights = payload.scoring.weights;
    const total = weights.skills + weights.title_relevance + weights.job_type_match;
    if (Math.abs(total - 1) > 0.005) {
      errors.push('Score weights must add up to 1.0 (currently ' + total.toFixed(2) + ').');
    }

    const enabled = Object.keys(payload.sources).filter(function (key) {
      return payload.sources[key].enabled;
    });
    if (!enabled.length) errors.push('Enable at least one job source.');
    return errors;
  }

  function showErrors(errors) {
    const box = $('settings-errors');
    const list = $('settings-error-list');
    if (!box || !list) return;
    list.innerHTML = '';
    (errors || []).forEach(function (error) {
      const item = document.createElement('li');
      item.textContent = error;
      list.appendChild(item);
    });
    box.hidden = !(errors && errors.length);
  }

  async function save(event) {
    if (event) event.preventDefault();
    if (state.saving) return;
    showErrors([]);

    const payload = collect();
    const errors = clientValidate(payload);
    if (errors.length) {
      showErrors(errors);
      const box = $('settings-errors');
      if (box) box.scrollIntoView({ behavior: 'smooth', block: 'center' });
      Q.toast('Fix the highlighted issues before saving.', 'error');
      return;
    }

    state.saving = true;
    const button = $('save-settings');
    Q.setLoading(button, true, 'Saving…');
    try {
      const response = await Q.api('/api/config', { method: 'POST', body: payload });
      Q.toast(response.message || 'Settings saved.', 'success');
      populate(response.config);
    } catch (error) {
      const details = error.payload && error.payload.errors ? error.payload.errors : [error.message];
      showErrors(details);
      Q.toast(error.message, 'error');
    } finally {
      state.saving = false;
      Q.setLoading(button, false);
    }
  }

  async function resetDefaults() {
    const confirmed = await Q.confirmDialog({
      title: 'Restore default settings?',
      message: 'This removes your saved overrides so config.py becomes authoritative again. Any Adzuna credentials saved in the local file will be removed.',
      confirmLabel: 'Restore defaults',
      danger: true
    });
    if (!confirmed) return;

    const button = $('reset-settings');
    Q.setLoading(button, true, 'Restoring…');
    try {
      const response = await Q.api('/api/config/reset', { method: 'POST' });
      Q.toast(response.message || 'Default settings restored.', 'success');
      populate(response.config);
    } catch (error) {
      Q.toast(error.message, 'error');
    } finally {
      Q.setLoading(button, false);
    }
  }

  async function clearAdzuna() {
    const confirmed = await Q.confirmDialog({
      title: 'Remove Adzuna credentials?',
      message: 'The saved App ID and App key will be deleted from the local configuration file.',
      confirmLabel: 'Remove credentials',
      danger: true
    });
    if (!confirmed) return;

    try {
      const response = await Q.api('/api/config/adzuna/clear', { method: 'POST' });
      Q.toast(response.message || 'Adzuna credentials removed.', 'success');
      populate(response.config);
    } catch (error) {
      Q.toast(error.message, 'error');
    }
  }

  // ------------------------------------------------------------------
  // Init
  // ------------------------------------------------------------------

  function setupTagInputs() {
    tagInputs.titles = createTagInput($('tag-titles'), [], { maxLength: 120 });
    tagInputs.skills = createTagInput($('tag-skills'), [], { maxLength: 80, splitCommas: true });
    tagInputs.locations = createTagInput($('tag-locations'), [], { maxLength: 120, splitCommas: true });
    tagInputs.exclusions = createTagInput($('tag-exclusions'), [], { maxLength: 160, splitCommas: true });
  }

  function wireEvents(form) {
    bindDirtyListeners(form);
    form.addEventListener('submit', save);

    const reset = $('reset-settings');
    if (reset) reset.addEventListener('click', resetDefaults);
    const clear = $('clear-adzuna');
    if (clear) clear.addEventListener('click', clearAdzuna);
    const retry = $('settings-retry');
    if (retry) retry.addEventListener('click', load);

    $$('[data-source]').forEach(function (row) {
      const toggle = row.querySelector('[data-source-enabled]');
      if (toggle) toggle.addEventListener('change', function () { syncSourceRow(row); });
    });

    ['weight-skills', 'weight-title', 'weight-type'].forEach(function (id) {
      const input = $(id);
      if (input) input.addEventListener('input', updateWeightSum);
    });

    window.addEventListener('beforeunload', function (event) {
      if (!state.dirty) return;
      event.preventDefault();
      event.returnValue = '';
    });
  }

  async function load() {
    const loading = $('settings-loading');
    const errorBox = $('settings-load-error');
    const form = $('settings-form');
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    if (form) form.hidden = true;

    try {
      const config = await Q.api('/api/config');
      populate(config);
      if (loading) loading.hidden = true;
      if (form) form.hidden = false;
    } catch (error) {
      if (loading) loading.hidden = true;
      if (errorBox) {
        errorBox.hidden = false;
        setText('settings-load-error-text', error.message);
      }
      Q.toast('Could not load settings: ' + error.message, 'error');
    }
  }

  function init() {
    setupTagInputs();
    bindSlider('min-score', 'min-score-value', '');
    bindSlider('min-skills', 'min-skills-value', '%');
    bindSlider('min-title', 'min-title-value', '%');
    const form = $('settings-form');
    if (form) wireEvents(form);
    load();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
