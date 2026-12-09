/* Dashboard behaviour: dynamic results, progress, export, profile summary. */
(function () {
  'use strict';

  const Q = window.Quaero;
  const state = {
    config: null,
    results: null,
    pollTimer: null,
    elapsedTimer: null,
    startedAt: null,
    running: false
  };

  const $ = function (id) { return document.getElementById(id); };

  function fmtNumber(value) {
    const number = Number(value || 0);
    return Number.isFinite(number) ? number.toLocaleString() : '0';
  }

  function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
  }

  function enabledSources(config) {
    if (!config || !config.sources) return [];
    return (config.options && config.options.sources ? config.options.sources : [])
      .filter(function (source) { return config.sources[source.key] && config.sources[source.key].enabled; })
      .map(function (source) { return source.label; });
  }

  function applySummary(config) {
    if (!config) return;
    const profile = config.profile;
    const labels = enabledSources(config);
    const modes = profile.work_preferences.map(Q.formatWorkMode).join(' · ');

    setText('summary-role', profile.role_title);
    setText('summary-level', profile.proficiency_level);
    setText('summary-modes', modes);
    setText('summary-sources', labels.length + ' active');

    const skillContainer = $('summary-skills');
    if (skillContainer) {
      skillContainer.innerHTML = '';
      const skills = profile.target_skills || [];
      skills.slice(0, 8).forEach(function (skill) {
        const chip = document.createElement('span');
        chip.className = 'mini-tag';
        chip.textContent = skill;
        skillContainer.appendChild(chip);
      });
      if (skills.length > 8) {
        const more = document.createElement('span');
        more.className = 'mini-tag mini-tag-more';
        more.textContent = '+' + (skills.length - 8) + ' more';
        skillContainer.appendChild(more);
      }
    }

    const container = $('profile-summary');
    if (container) {
      container.innerHTML = '';
      [
        profile.proficiency_level,
        modes,
        labels.length + ' ' + Q.pluralize(labels.length, 'source'),
        (profile.target_skills || []).length + ' skills'
      ].forEach(function (text) {
        const chip = document.createElement('span');
        chip.className = 'summary-chip';
        chip.textContent = text;
        container.appendChild(chip);
      });
    }
  }

  function setExportEnabled(enabled) {
    const button = $('export-docx');
    if (button) button.disabled = !enabled;
  }

  function showError(message) {
    const box = $('search-error');
    const text = $('search-error-text');
    if (!box || !text) return;
    text.textContent = message;
    box.hidden = false;
  }

  function hideError() {
    const box = $('search-error');
    if (box) box.hidden = true;
  }

  function renderStats(data) {
    const stats = data.stats || {};
    const jobs = data.jobs || [];
    const run = data.run;
    const matched = stats.matched_jobs !== undefined ? stats.matched_jobs : jobs.length;

    setText('stat-matched', fmtNumber(matched));
    let matchedMeta = 'Waiting for a search';
    if (run) {
      if (matched === 0) {
        matchedMeta = 'No matches this run';
      } else if (stats.near_misses) {
        matchedMeta = stats.near_misses + ' ' + Q.pluralize(stats.near_misses, 'near miss', 'near misses') + ' below threshold';
      } else {
        matchedMeta = 'Passed filters and scoring';
      }
    }
    setText('stat-matched-meta', matchedMeta);

    setText('stat-unique', fmtNumber(stats.unique_jobs));
    const duplicates = Math.max(0, (stats.raw_jobs || 0) - (stats.unique_jobs || 0));
    setText('stat-unique-meta', duplicates ? fmtNumber(duplicates) + ' duplicates removed' : 'After removing duplicates');

    setText('stat-raw', fmtNumber(stats.raw_jobs));
    setText(
      'stat-raw-meta',
      stats.sources_enabled
        ? (stats.sources_succeeded || 0) + ' of ' + stats.sources_enabled + ' sources responded'
        : 'Across all enabled sources'
    );

    setText('stat-last', run ? Q.formatRelative(run.finished_at) : 'Never');
    setText(
      'stat-last-meta',
      run
        ? 'Finished in ' + Q.formatDuration(run.duration_seconds)
        : 'Run your first search'
    );
  }

  function makeSkillChip(skill) {
    const chip = document.createElement('span');
    chip.className = 'skill-chip';
    chip.textContent = skill;
    return chip;
  }

  function makeApplyLink(job, compact) {
    if (!job.url) {
      const disabled = document.createElement('span');
      disabled.className = 'link-disabled';
      disabled.textContent = 'No link';
      return disabled;
    }
    const link = document.createElement('a');
    link.className = compact ? 'recent-apply' : 'btn btn-secondary btn-sm';
    link.href = job.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.title = 'Open the original job posting';
    if (compact) {
      link.appendChild(Q.svgIcon('external-link', 15));
      link.setAttribute('aria-label', 'Open application for ' + job.title);
    } else {
      link.appendChild(Q.svgIcon('external-link', 15));
      const span = document.createElement('span');
      span.textContent = 'Apply';
      link.appendChild(span);
    }
    return link;
  }

  function buildRecentJob(job) {
    const article = document.createElement('article');
    article.className = 'recent-job';

    const score = document.createElement('span');
    score.className = 'score-chip score--' + Q.scoreTone(job.match_score);
    score.textContent = job.match_score;
    article.appendChild(score);

    const main = document.createElement('div');
    main.className = 'recent-main';

    const titleRow = document.createElement('div');
    titleRow.className = 'recent-title-row';
    const title = document.createElement('h3');
    title.className = 'recent-title';
    title.textContent = job.title;
    titleRow.appendChild(title);
    const source = document.createElement('span');
    source.className = 'source-badge';
    source.textContent = job.source_group || job.source;
    titleRow.appendChild(source);
    const level = Q.careerLevel(job.title);
    if (level.key !== 'unspecified') {
      const levelBadge = document.createElement('span');
      levelBadge.className = 'level-badge level-badge--' + level.key;
      levelBadge.textContent = level.label;
      titleRow.appendChild(levelBadge);
    }
    main.appendChild(titleRow);

    const company = document.createElement('div');
    company.className = 'recent-company';
    company.textContent = job.company;
    main.appendChild(company);

    const meta = document.createElement('div');
    meta.className = 'meta-row';
    meta.appendChild(Q.metaItem('map-pin', job.location));
    meta.appendChild(Q.metaItem('briefcase', Q.formatWorkMode(job.work_mode) + ' · ' + Q.formatJobType(job.job_type)));
    if (job.posted_date) meta.appendChild(Q.metaItem('clock', Q.formatDate(job.posted_date)));
    main.appendChild(meta);

    if (job.matched_skills && job.matched_skills.length) {
      const skills = document.createElement('div');
      skills.className = 'skill-row';
      job.matched_skills.slice(0, 5).forEach(function (skill) {
        skills.appendChild(makeSkillChip(skill));
      });
      if (job.matched_skills.length > 5) {
        const more = document.createElement('span');
        more.className = 'skill-chip skill-chip-more';
        more.textContent = '+' + (job.matched_skills.length - 5);
        skills.appendChild(more);
      }
      main.appendChild(skills);
    }

    article.appendChild(main);
    article.appendChild(makeApplyLink(job, true));
    return article;
  }

  function renderRecent(data) {
    const loading = $('recent-loading');
    const list = $('recent-jobs');
    const empty = $('recent-empty');
    if (!loading || !list || !empty) return;
    loading.hidden = true;
    list.innerHTML = '';

    const jobs = (data.jobs || []).slice().sort(function (a, b) {
      return (b.match_score || 0) - (a.match_score || 0);
    });

    if (!jobs.length) {
      list.hidden = true;
      empty.hidden = false;
      const title = empty.querySelector('h3');
      const copy = empty.querySelector('p');
      if (data.run) {
        if (title) title.textContent = 'No matches this run';
        if (copy) copy.textContent = 'The search finished without matches. Try adding skills or lowering the minimum score.';
      } else {
        if (title) title.textContent = 'No matches yet';
        if (copy) copy.textContent = 'Run your first search or adjust your target titles and skills in settings.';
      }
      return;
    }

    empty.hidden = true;
    list.hidden = false;
    jobs.slice(0, 5).forEach(function (job) {
      list.appendChild(buildRecentJob(job));
    });
  }

  function renderInsights(data) {
    const card = $('insights-card');
    if (!card) return;
    if (!data.run) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    const stats = data.stats || {};
    setText(
      'insights-summary',
      Q.formatRelative(data.run.finished_at) + ' · ' + Q.formatDuration(data.run.duration_seconds)
    );

    const sourceContainer = $('source-summary');
    if (sourceContainer) {
      sourceContainer.innerHTML = '';
      const sources = data.sources || {};
      const entries = Object.keys(sources)
        .map(function (key) { return Object.assign({ key: key }, sources[key]); })
        .filter(function (source) { return source.status !== 'disabled'; });

      if (!entries.length) {
        const note = document.createElement('span');
        note.className = 'muted-copy';
        note.textContent = 'No source data was recorded for this run.';
        sourceContainer.appendChild(note);
      }
      entries.forEach(function (source) {
        const chip = document.createElement('span');
        chip.className = 'source-chip source-chip--' + source.status;
        const dot = document.createElement('span');
        dot.className = 'status-dot';
        chip.appendChild(dot);
        const label = document.createElement('strong');
        label.textContent = source.label || source.key;
        chip.appendChild(label);
        const detail = document.createElement('span');
        detail.textContent = source.status === 'ok'
          ? fmtNumber(source.count) + ' ' + Q.pluralize(source.count || 0, 'listing')
          : source.status === 'error' ? 'failed'
            : source.status === 'skipped' ? 'skipped'
              : source.status === 'running' ? 'running' : 'pending';
        chip.appendChild(detail);
        if (source.error) chip.title = source.error;
        sourceContainer.appendChild(chip);
      });
    }

    const list = $('rejection-list');
    if (list) {
      list.innerHTML = '';
      const entries = Object.entries(data.rejection_log || {}).sort(function (a, b) { return b[1] - a[1]; });
      if (!entries.length) {
        const item = document.createElement('li');
        item.className = 'rejection-empty';
        item.textContent = stats.unique_jobs
          ? 'Every unique listing passed the filters and score thresholds.'
          : 'No listings were available to filter in this run.';
        list.appendChild(item);
      } else {
        entries.slice(0, 8).forEach(function (entry) {
          const item = document.createElement('li');
          const count = document.createElement('strong');
          count.textContent = fmtNumber(entry[1]);
          const reason = document.createElement('span');
          reason.textContent = entry[0];
          item.appendChild(count);
          item.appendChild(reason);
          list.appendChild(item);
        });
      }
    }
  }

  function sourceStatusChip(source) {
    const chip = document.createElement('span');
    chip.className = 'source-chip source-chip--' + source.status;
    const dot = document.createElement('span');
    dot.className = 'status-dot';
    chip.appendChild(dot);
    const label = document.createElement('strong');
    label.textContent = source.label;
    chip.appendChild(label);
    if (source.status === 'ok') {
      const count = document.createElement('span');
      count.textContent = fmtNumber(source.count);
      chip.appendChild(count);
    } else if (source.status === 'error') {
      const stateText = document.createElement('span');
      stateText.textContent = 'failed';
      chip.appendChild(stateText);
    } else if (source.status === 'skipped') {
      const stateText = document.createElement('span');
      stateText.textContent = 'skipped';
      chip.appendChild(stateText);
    }
    return chip;
  }

  function updateElapsed() {
    const target = $('progress-elapsed');
    if (!target) return;
    if (!state.startedAt) {
      target.textContent = 'Just started';
      return;
    }
    const seconds = Math.max(0, Math.floor((Date.now() - state.startedAt.getTime()) / 1000));
    const minutes = Math.floor(seconds / 60);
    const rest = seconds % 60;
    if (minutes >= 60) {
      const hours = Math.floor(minutes / 60);
      target.textContent = 'Running for ' + hours + 'h ' + (minutes % 60) + 'm';
    } else {
      target.textContent = 'Running for ' + (minutes ? minutes + 'm ' : '') + rest + 's';
    }
  }

  function renderProgress(status) {
    const panel = $('search-panel');
    if (!panel) return;
    panel.hidden = false;

    const progress = Math.max(0, Math.min(100, Number(status.progress || 0)));
    setText('progress-phase', status.phase || 'Working');
    setText('progress-percent', progress + '%');
    const bar = $('progress-bar');
    if (bar) bar.style.width = progress + '%';
    const track = $('progress-track');
    if (track) track.setAttribute('aria-valuenow', String(progress));

    const sources = status.sources || {};
    const entries = Object.keys(sources).map(function (key) {
      return Object.assign({ key: key }, sources[key]);
    });
    const enabled = entries.filter(function (source) { return source.status !== 'disabled'; });
    const complete = enabled.filter(function (source) {
      return source.status === 'ok' || source.status === 'error' || source.status === 'skipped';
    }).length;
    setText('progress-sources', complete + ' of ' + enabled.length + ' sources finished');

    const container = $('source-progress');
    if (container) {
      container.innerHTML = '';
      enabled.forEach(function (source) { container.appendChild(sourceStatusChip(source)); });
    }

    if (status.started_at) {
      const started = Q.parseDate(status.started_at);
      if (started) state.startedAt = started;
    }
    updateElapsed();
  }

  function hideProgress() {
    const panel = $('search-panel');
    if (panel) panel.hidden = true;
    state.startedAt = null;
  }

  function setRunning(running) {
    state.running = running;
    const button = $('start-search');
    if (!button) return;
    if (running) {
      Q.setLoading(button, true, 'Searching…');
    } else {
      Q.setLoading(button, false);
    }
  }

  function stopPolling() {
    if (state.pollTimer) {
      window.clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
    if (state.elapsedTimer) {
      window.clearInterval(state.elapsedTimer);
      state.elapsedTimer = null;
    }
  }

  async function handleStatus(status, options) {
    const settings = options || {};
    if (!status) return;

    if (status.status === 'running') {
      setRunning(true);
      renderProgress(status);
      if (!settings.fromPoll) startPolling();
      return;
    }

    stopPolling();
    hideProgress();
    setRunning(false);

    if (status.status === 'failed') {
      showError(status.error || status.phase || 'The search could not be completed.');
      if (!settings.silent) Q.toast(status.error || 'Search failed.', 'error');
      await loadResults();
      return;
    }

    if (status.status === 'completed') {
      hideError();
      await loadResults();
      if (!settings.silent) {
        const count = status.stats && status.stats.matched_jobs !== undefined
          ? status.stats.matched_jobs
          : 0;
        Q.toast(
          'Search complete — ' + count + ' ' + Q.pluralize(count, 'match', 'matches') + ' found.',
          'success'
        );
      }
    }
  }

  async function pollStatus() {
    try {
      const status = await Q.api('/api/search/status');
      await handleStatus(status, { fromPoll: true, silent: false });
    } catch (error) {
      stopPolling();
      setRunning(false);
      hideProgress();
      showError(error.message);
      Q.toast('Lost contact with the search: ' + error.message, 'error');
    }
  }

  function startPolling() {
    if (state.pollTimer) return;
    pollStatus();
    state.pollTimer = window.setInterval(pollStatus, 1200);
    state.elapsedTimer = window.setInterval(updateElapsed, 1000);
  }

  async function startSearch() {
    hideError();
    const button = $('start-search');
    Q.setLoading(button, true, 'Starting…');
    try {
      const payload = await Q.api('/api/search/start', { method: 'POST' });
      Q.toast('Search started. Contacting job sources…', 'info');
      await handleStatus(payload.status, { silent: true });
      startPolling();
    } catch (error) {
      Q.setLoading(button, false);
      showError(error.message);
      Q.toast(error.message, 'error');
    }
  }

  async function loadConfig() {
    try {
      state.config = await Q.api('/api/config');
      applySummary(state.config);
    } catch (error) {
      Q.toast('Could not load your profile: ' + error.message, 'error');
    }
  }

  async function loadResults() {
    try {
      const data = await Q.api('/api/results');
      state.results = data;
      renderStats(data);
      renderRecent(data);
      renderInsights(data);
      setExportEnabled((data.jobs || []).length > 0);
      const search = data.search || {};
      if (search.status === 'running') {
        setRunning(true);
        renderProgress(search);
        startPolling();
      } else if (search.status === 'failed') {
        showError(search.error || 'The last search failed.');
      }
    } catch (error) {
      Q.toast('Could not load saved results: ' + error.message, 'error');
      const loading = $('recent-loading');
      if (loading) loading.hidden = true;
      const empty = $('recent-empty');
      if (empty) {
        empty.hidden = false;
        const title = empty.querySelector('h3');
        const copy = empty.querySelector('p');
        if (title) title.textContent = 'Could not load results';
        if (copy) copy.textContent = 'The dashboard could not read the saved results. Check the server log and try refreshing.';
      }
    }
  }

  async function exportDocx() {
    const button = $('export-docx');
    Q.setLoading(button, true, 'Preparing…');
    try {
      await Q.download('/api/export/docx', 'quaero-matched-jobs.docx');
      Q.toast('DOCX exported with your current matches.', 'success');
    } catch (error) {
      Q.toast(error.message, 'error');
    } finally {
      Q.setLoading(button, false);
      setExportEnabled((state.results && (state.results.jobs || []).length) > 0);
    }
  }

  function wireEvents() {
    const start = $('start-search');
    if (start) start.addEventListener('click', startSearch);
    const emptyStart = $('empty-start');
    if (emptyStart) emptyStart.addEventListener('click', startSearch);
    const exportButton = $('export-docx');
    if (exportButton) exportButton.addEventListener('click', exportDocx);
    const closeError = $('search-error-close');
    if (closeError) closeError.addEventListener('click', hideError);
  }

  async function init() {
    wireEvents();
    await Promise.allSettled([loadConfig(), loadResults()]);
    if (state.results && state.results.search && state.results.search.status === 'running') {
      setRunning(true);
      startPolling();
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
