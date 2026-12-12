/* Results page: dynamic cards, filtering, sorting, polling, DOCX export. */
(function () {
  'use strict';

  const Q = window.Quaero;
  const state = {
    results: null,
    jobs: [],
    filtered: [],
    history: [],
    historyLoaded: false,
    currentRunId: null,
    latestRunId: null,
    pollTimer: null,
    running: false
  };

  const $ = function (id) { return document.getElementById(id); };

  function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
  }

  function setBanner(kind, message) {
    const banner = $('results-banner');
    const text = $('results-banner-text');
    if (!banner || !text) return;
    banner.hidden = !message;
    banner.classList.remove('alert-info', 'alert-danger', 'alert-success');
    banner.classList.add('alert-' + kind);
    text.textContent = message || '';
  }

  function setStartRunning(running) {
    state.running = running;
    const button = $('results-start');
    if (!button) return;
    if (running) Q.setLoading(button, true, 'Searching…');
    else Q.setLoading(button, false);
  }

  function updateActionButtons() {
    const hasJobs = state.jobs.length > 0;
    const hasRun = Boolean(state.results && state.results.run);
    const exportButton = $('results-export');
    const clearButton = $('results-clear');
    if (exportButton) exportButton.disabled = !hasJobs;
    if (clearButton) clearButton.disabled = !(hasJobs || hasRun);
  }

  function renderRunMeta() {
    const run = state.results ? state.results.run : null;
    if (!run) {
      setText('results-run-meta', 'No search yet');
      return;
    }
    const stats = state.results.stats || {};
    const prefix = state.latestRunId && run.id !== state.latestRunId ? 'Saved run ' : 'Last run ';
    setText(
      'results-run-meta',
      prefix + Q.formatRelative(run.finished_at) + ' · ' +
      (stats.raw_jobs || 0) + ' listings scanned · ' +
      Q.formatDuration(run.duration_seconds)
    );
  }

  function buildHistoryRow(run) {
    const row = document.createElement('div');
    row.className = 'history-row' + (run.id === state.currentRunId ? ' is-active' : '');

    const main = document.createElement('div');
    main.className = 'history-main';

    const title = document.createElement('strong');
    title.className = 'history-title';
    title.textContent = Q.formatRelative(run.finished_at) + ' · ' + (run.role_title || 'Search');
    title.title = run.finished_at || '';
    main.appendChild(title);

    const meta = document.createElement('span');
    meta.className = 'muted-copy';
    const matches = run.matched_jobs || 0;
    const parts = [
      matches + ' ' + Q.pluralize(matches, 'match', 'matches'),
      run.duration_seconds !== null && run.duration_seconds !== undefined
        ? Q.formatDuration(run.duration_seconds)
        : null,
      run.proficiency_level || null
    ].filter(Boolean);
    meta.textContent = parts.join(' · ');
    main.appendChild(meta);
    row.appendChild(main);

    const actions = document.createElement('div');
    actions.className = 'history-actions';

    if (run.id === state.currentRunId) {
      const viewing = document.createElement('span');
      viewing.className = 'source-badge history-current';
      viewing.textContent = 'Viewing';
      actions.appendChild(viewing);
    } else {
      const view = document.createElement('button');
      view.type = 'button';
      view.className = 'btn btn-secondary btn-sm';
      view.textContent = 'View';
      view.addEventListener('click', function () { loadResults(run.id); });
      actions.appendChild(view);
    }

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'btn btn-ghost-danger btn-sm';
    remove.title = 'Delete this saved search';
    remove.setAttribute('aria-label', 'Delete saved search from ' + (run.finished_at || 'history'));
    remove.appendChild(Q.svgIcon('trash', 15));
    remove.addEventListener('click', function () { deleteHistoryRun(run); });
    actions.appendChild(remove);

    row.appendChild(actions);
    return row;
  }

  function renderHistory(total) {
    const list = $('history-list');
    const empty = $('history-empty');
    if (!list || !empty) return;

    list.innerHTML = '';
    if (!state.history.length) {
      if (!state.historyLoaded) {
        list.hidden = true;
        empty.hidden = true;
        setText('history-summary', 'Loading…');
        return;
      }
      list.hidden = true;
      empty.hidden = false;
      setText('history-summary', 'No saved runs');
      return;
    }

    empty.hidden = true;
    list.hidden = false;
    const count = typeof total === 'number' ? total : state.history.length;
    setText('history-summary', count + ' ' + Q.pluralize(count, 'run') + ' saved');
    state.history.forEach(function (run) { list.appendChild(buildHistoryRow(run)); });
  }

  async function loadHistory() {
    try {
      const data = await Q.api('/api/history?limit=20');
      state.history = data.runs || [];
      state.historyLoaded = true;
      if (!state.latestRunId && state.history.length) {
        state.latestRunId = state.history[0].id;
      }
      renderHistory(data.total);
    } catch (error) {
      state.history = [];
      state.historyLoaded = true;
      renderHistory();
      const empty = $('history-empty');
      if (empty) {
        empty.hidden = false;
        empty.textContent = 'Search history is unavailable: ' + error.message;
      }
      setText('history-summary', 'Unavailable');
    }
  }

  async function deleteHistoryRun(run) {
    const matches = run.matched_jobs || 0;
    const confirmed = await Q.confirmDialog({
      title: 'Delete this saved search?',
      message: 'This removes the ' + Q.formatDate(run.finished_at) + ' run and its ' +
        matches + ' ' + Q.pluralize(matches, 'match', 'matches') + ' from SQLite. ' +
        'Other saved runs are kept.',
      confirmLabel: 'Delete run',
      danger: true
    });
    if (!confirmed) return;

    try {
      await Q.api('/api/history/' + encodeURIComponent(run.id), { method: 'DELETE' });
      Q.toast('Saved search deleted.', 'success');
      if (run.id === state.currentRunId) {
        state.currentRunId = null;
        state.latestRunId = null;
        await loadResults();
      }
      await loadHistory();
    } catch (error) {
      Q.toast(error.message, 'error');
    }
  }

  function populateFilters() {
    const sourceSelect = $('filter-source');
    const typeSelect = $('filter-type');
    if (!sourceSelect || !typeSelect) return;

    const previousSource = sourceSelect.value || 'all';
    const previousType = typeSelect.value || 'all';

    const sources = Array.from(new Set(state.jobs.map(function (job) {
      return job.source_group || job.source;
    }).filter(Boolean))).sort();

    const types = Array.from(new Set(state.jobs.map(function (job) {
      return job.job_type;
    }).filter(Boolean)));

    sourceSelect.innerHTML = '';
    const allSources = document.createElement('option');
    allSources.value = 'all';
    allSources.textContent = 'All sources';
    sourceSelect.appendChild(allSources);
    sources.forEach(function (source) {
      const option = document.createElement('option');
      option.value = source;
      option.textContent = source;
      sourceSelect.appendChild(option);
    });
    sourceSelect.value = sources.indexOf(previousSource) !== -1 ? previousSource : 'all';

    typeSelect.innerHTML = '';
    const allTypes = document.createElement('option');
    allTypes.value = 'all';
    allTypes.textContent = 'All types';
    typeSelect.appendChild(allTypes);
    types.sort().forEach(function (type) {
      const option = document.createElement('option');
      option.value = type;
      option.textContent = Q.formatJobType(type);
      typeSelect.appendChild(option);
    });
    typeSelect.value = types.indexOf(previousType) !== -1 ? previousType : 'all';
  }

  function currentFilters() {
    return {
      query: (($('filter-search') || {}).value || '').trim().toLowerCase(),
      score: Number((($('filter-score') || {}).value) || 0),
      source: (($('filter-source') || {}).value) || 'all',
      type: (($('filter-type') || {}).value) || 'all',
      level: (($('filter-level') || {}).value) || 'all',
      sort: (($('filter-sort') || {}).value) || 'score-desc'
    };
  }

  function filtersActive(filters) {
    return Boolean(
      filters.query ||
      filters.score > 0 ||
      filters.source !== 'all' ||
      filters.type !== 'all' ||
      filters.level !== 'all' ||
      filters.sort !== 'score-desc'
    );
  }

  function jobMatches(job, filters) {
    if ((job.match_score || 0) < filters.score) return false;
    if (filters.source !== 'all' && (job.source_group || job.source) !== filters.source) return false;
    if (filters.type !== 'all' && job.job_type !== filters.type) return false;
    if (filters.level !== 'all' && Q.careerLevel(job.title).key !== filters.level) return false;
    if (!filters.query) return true;
    const haystack = [
      job.title,
      job.company,
      job.location,
      job.work_mode,
      job.job_type,
      job.source,
      job.match_summary,
      (job.matched_skills || []).join(' ')
    ].join(' ').toLowerCase();
    return haystack.indexOf(filters.query) !== -1;
  }

  function compareJobs(sort) {
    return function (a, b) {
      if (sort === 'score-asc') return (a.match_score || 0) - (b.match_score || 0);
      if (sort === 'company-asc') return String(a.company).localeCompare(String(b.company));
      if (sort === 'title-asc') return String(a.title).localeCompare(String(b.title));
      if (sort === 'date-desc') {
        const aDate = Q.parseDate(a.posted_date);
        const bDate = Q.parseDate(b.posted_date);
        if (!aDate && !bDate) return (b.match_score || 0) - (a.match_score || 0);
        if (!aDate) return 1;
        if (!bDate) return -1;
        return bDate.getTime() - aDate.getTime();
      }
      return (b.match_score || 0) - (a.match_score || 0);
    };
  }

  function makeSkillChip(skill) {
    const chip = document.createElement('span');
    chip.className = 'skill-chip';
    chip.textContent = skill;
    return chip;
  }

  function makeApplyButton(job) {
    if (!job.url) {
      const disabled = document.createElement('span');
      disabled.className = 'btn btn-secondary btn-sm is-disabled';
      disabled.textContent = 'No link available';
      return disabled;
    }
    const link = document.createElement('a');
    link.className = 'btn btn-secondary btn-sm';
    link.href = job.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(Q.svgIcon('external-link', 15));
    const text = document.createElement('span');
    text.textContent = 'Apply';
    link.appendChild(text);
    return link;
  }

  function buildJobCard(job) {
    const article = document.createElement('article');
    article.className = 'job-card';

    const tone = Q.scoreTone(job.match_score);
    const ring = document.createElement('div');
    ring.className = 'score-ring score-ring--' + tone;
    ring.style.setProperty('--score', String(job.match_score || 0));
    ring.title = 'Match score ' + job.match_score + ' out of 100';
    const ringValue = document.createElement('span');
    ringValue.textContent = job.match_score;
    const ringLabel = document.createElement('small');
    ringLabel.textContent = 'match';
    ring.appendChild(ringValue);
    ring.appendChild(ringLabel);
    article.appendChild(ring);

    const body = document.createElement('div');
    body.className = 'job-body';

    const heading = document.createElement('div');
    heading.className = 'job-heading';
    const titleGroup = document.createElement('div');
    titleGroup.className = 'job-title-group';

    const title = document.createElement('h3');
    title.className = 'job-title';
    title.textContent = job.title;
    titleGroup.appendChild(title);

    const companyRow = document.createElement('div');
    companyRow.className = 'job-company-row';
    const avatar = document.createElement('span');
    avatar.className = 'company-avatar';
    avatar.textContent = Q.initials(job.company);
    companyRow.appendChild(avatar);
    const company = document.createElement('span');
    company.className = 'job-company';
    company.textContent = job.company;
    companyRow.appendChild(company);
    const source = document.createElement('span');
    source.className = 'source-badge';
    source.textContent = job.source_group || job.source;
    source.title = job.source;
    companyRow.appendChild(source);
    const level = Q.careerLevel(job.title);
    if (level.key !== 'unspecified') {
      const levelBadge = document.createElement('span');
      levelBadge.className = 'level-badge level-badge--' + level.key;
      levelBadge.textContent = level.label;
      companyRow.appendChild(levelBadge);
    }
    if (job.match_score >= 85) {
      const strong = document.createElement('span');
      strong.className = 'match-badge';
      strong.textContent = 'Strong match';
      companyRow.appendChild(strong);
    }
    titleGroup.appendChild(companyRow);
    heading.appendChild(titleGroup);
    heading.appendChild(makeApplyButton(job));
    body.appendChild(heading);

    const meta = document.createElement('div');
    meta.className = 'meta-row';
    meta.appendChild(Q.metaItem('map-pin', job.location));
    meta.appendChild(Q.metaItem('briefcase', Q.formatWorkMode(job.work_mode) + ' · ' + Q.formatJobType(job.job_type)));
    meta.appendChild(Q.metaItem('clock', 'Posted ' + Q.formatDate(job.posted_date)));
    meta.appendChild(Q.metaItem('source', job.source));
    body.appendChild(meta);

    if (job.matched_skills && job.matched_skills.length) {
      const skills = document.createElement('div');
      skills.className = 'skill-row';
      job.matched_skills.forEach(function (skill) { skills.appendChild(makeSkillChip(skill)); });
      body.appendChild(skills);
    }

    const footer = document.createElement('div');
    footer.className = 'job-footer';
    const summary = document.createElement('p');
    summary.className = 'match-summary';
    summary.textContent = job.match_summary || 'Match details are not available for this listing.';
    footer.appendChild(summary);

    const breakdown = job.score_breakdown || {};
    if (Object.keys(breakdown).length) {
      const scoreDetail = document.createElement('span');
      scoreDetail.className = 'score-breakdown';
      const skillsText = breakdown.skills_available === false
        ? 'Skills n/a'
        : 'Skills ' + (breakdown.skills_pct || 0) + '%';
      scoreDetail.textContent =
        skillsText + ' · ' +
        'Title ' + (breakdown.title_pct || 0) + '% · ' +
        'Type ' + (breakdown.job_type_pct || 0) + '%';
      if (breakdown.skills_available === false) {
        scoreDetail.title = 'This source does not publish a description, so the match uses title and employment type only.';
      }
      footer.appendChild(scoreDetail);
    }
    body.appendChild(footer);

    article.appendChild(body);
    return article;
  }

  function renderJobs() {
    const list = $('job-list');
    const loading = $('results-loading');
    const empty = $('results-empty');
    if (!list || !loading || !empty) return;
    loading.hidden = true;
    list.innerHTML = '';

    const filters = currentFilters();
    const filtered = state.jobs
      .filter(function (job) { return jobMatches(job, filters); })
      .sort(compareJobs(filters.sort));
    state.filtered = filtered;

    const active = filtersActive(filters);
    const countText = active
      ? filtered.length + ' of ' + state.jobs.length + ' ' + Q.pluralize(state.jobs.length, 'match', 'matches')
      : state.jobs.length + ' ' + Q.pluralize(state.jobs.length, 'match', 'matches');
    setText('results-count', countText);
    setText('results-filter-meta', active ? 'Filtered and sorted' : '');

    if (!filtered.length) {
      list.hidden = true;
      empty.hidden = false;
      const title = $('results-empty-title');
      const copy = $('results-empty-text');
      const reset = $('results-empty-reset');
      if (state.jobs.length && active) {
        if (title) title.textContent = 'No jobs match these filters';
        if (copy) copy.textContent = 'Try lowering the minimum score, choosing another source, or clearing the search.';
        if (reset) reset.hidden = false;
      } else if (state.jobs.length) {
        if (title) title.textContent = 'No jobs to show';
        if (copy) copy.textContent = 'The current result set is empty.';
        if (reset) reset.hidden = true;
      } else if (state.results && state.results.run) {
        if (title) title.textContent = 'No matches this run';
        if (copy) copy.textContent = 'The last search finished without matches. Add skills or lower the minimum score, then search again.';
        if (reset) reset.hidden = true;
      } else {
        if (title) title.textContent = 'No results yet';
        if (copy) copy.textContent = 'Run a search from the dashboard to start collecting matches.';
        if (reset) reset.hidden = true;
      }
      return;
    }

    empty.hidden = true;
    list.hidden = false;
    filtered.forEach(function (job) { list.appendChild(buildJobCard(job)); });
  }

  async function loadResults(runId) {
    try {
      const path = runId
        ? '/api/results?run_id=' + encodeURIComponent(runId)
        : '/api/results';
      const data = await Q.api(path);
      state.results = data;
      state.jobs = data.jobs || [];
      state.currentRunId = data.run ? data.run.id : null;
      if (!runId && data.run) state.latestRunId = data.run.id;
      populateFilters();
      updateActionButtons();
      renderRunMeta();
      renderJobs();
      renderHistory();

      const search = data.search || {};
      if (search.status === 'running') {
        setStartRunning(true);
        setBanner('info', 'Search in progress — ' + (search.phase || 'working') + ' (' + (search.progress || 0) + '%). Results below are from the last completed run.');
        startPolling();
      } else if (search.status === 'failed' && search.error) {
        setStartRunning(false);
        setBanner('danger', search.error);
      } else {
        setStartRunning(false);
        setBanner('info', '');
      }
    } catch (error) {
      Q.toast('Could not load results: ' + error.message, 'error');
      const loading = $('results-loading');
      if (loading) loading.hidden = true;
      const empty = $('results-empty');
      if (empty) {
        empty.hidden = false;
        const title = $('results-empty-title');
        const copy = $('results-empty-text');
        if (title) title.textContent = 'Could not load results';
        if (copy) copy.textContent = 'The dashboard could not read the saved results. Check the server log and try refreshing.';
        const reset = $('results-empty-reset');
        if (reset) reset.hidden = true;
      }
    }
  }

  function stopPolling() {
    if (state.pollTimer) {
      window.clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function startPolling() {
    if (state.pollTimer) return;
    pollStatus();
    state.pollTimer = window.setInterval(pollStatus, 1500);
  }

  async function pollStatus() {
    try {
      const status = await Q.api('/api/search/status');
      if (status.status === 'running') {
        setStartRunning(true);
        setBanner('info', 'Search in progress — ' + (status.phase || 'working') + ' (' + (status.progress || 0) + '%). Results below are from the last completed run.');
        return;
      }

      stopPolling();
      setStartRunning(false);
      if (status.status === 'completed') {
        const count = status.stats && status.stats.matched_jobs !== undefined ? status.stats.matched_jobs : 0;
        setBanner('success', 'Search complete — ' + count + ' ' + Q.pluralize(count, 'match', 'matches') + ' found.');
        Q.toast('Search complete — ' + count + ' ' + Q.pluralize(count, 'match', 'matches') + ' found.', 'success');
        await loadResults();
        await loadHistory();
      } else if (status.status === 'failed') {
        setBanner('danger', status.error || 'The search failed.');
        Q.toast(status.error || 'Search failed.', 'error');
        await loadResults();
      }
    } catch (error) {
      stopPolling();
      setStartRunning(false);
      setBanner('danger', 'Lost contact with the search: ' + error.message);
      Q.toast('Lost contact with the search: ' + error.message, 'error');
    }
  }

  async function startSearch() {
    const button = $('results-start');
    Q.setLoading(button, true, 'Starting…');
    try {
      const payload = await Q.api('/api/search/start', { method: 'POST' });
      setBanner('info', 'Search started — ' + (payload.status.phase || 'working') + '. Results will refresh automatically.');
      Q.toast('Search started. Contacting job sources…', 'info');
      setStartRunning(true);
      startPolling();
    } catch (error) {
      Q.setLoading(button, false);
      Q.toast(error.message, 'error');
    }
  }

  async function exportDocx() {
    const button = $('results-export');
    Q.setLoading(button, true, 'Preparing…');
    try {
      await Q.download('/api/export/docx', 'quaero-matched-jobs.docx');
      Q.toast('DOCX exported with your current matches.', 'success');
    } catch (error) {
      Q.toast(error.message, 'error');
    } finally {
      Q.setLoading(button, false);
      updateActionButtons();
    }
  }

  async function clearResults() {
    const confirmed = await Q.confirmDialog({
      title: 'Clear search history?',
      message: 'This removes every saved search run and its matches from the local SQLite database. Your settings are not affected.',
      confirmLabel: 'Clear history',
      danger: true
    });
    if (!confirmed) return;

    const button = $('results-clear');
    Q.setLoading(button, true, 'Clearing…');
    try {
      await Q.api('/api/results/clear', { method: 'POST' });
      Q.toast('Search history cleared.', 'success');
      stopPolling();
      state.results = null;
      state.jobs = [];
      state.currentRunId = null;
      state.latestRunId = null;
      state.history = [];
      await loadResults();
      await loadHistory();
    } catch (error) {
      Q.toast(error.message, 'error');
    } finally {
      Q.setLoading(button, false);
      updateActionButtons();
    }
  }

  function resetFilters() {
    const search = $('filter-search');
    const score = $('filter-score');
    const source = $('filter-source');
    const type = $('filter-type');
    const level = $('filter-level');
    const sort = $('filter-sort');
    if (search) search.value = '';
    if (score) score.value = '0';
    if (source) source.value = 'all';
    if (type) type.value = 'all';
    if (level) level.value = 'all';
    if (sort) sort.value = 'score-desc';
    const scoreLabel = $('filter-score-value');
    if (scoreLabel) scoreLabel.textContent = '0';
    renderJobs();
  }

  function wireEvents() {
    const start = $('results-start');
    if (start) start.addEventListener('click', startSearch);
    const exportButton = $('results-export');
    if (exportButton) exportButton.addEventListener('click', exportDocx);
    const clearButton = $('results-clear');
    if (clearButton) clearButton.addEventListener('click', clearResults);
    const reset = $('filter-reset');
    if (reset) reset.addEventListener('click', resetFilters);
    const emptyReset = $('results-empty-reset');
    if (emptyReset) emptyReset.addEventListener('click', resetFilters);

    const search = $('filter-search');
    if (search) search.addEventListener('input', Q.debounce(renderJobs, 120));
    const score = $('filter-score');
    if (score) {
      score.addEventListener('input', function () {
        const label = $('filter-score-value');
        if (label) label.textContent = score.value;
        renderJobs();
      });
    }
    ['filter-source', 'filter-type', 'filter-level', 'filter-sort'].forEach(function (id) {
      const element = $(id);
      if (element) element.addEventListener('change', renderJobs);
    });
  }

  async function init() {
    wireEvents();
    await Promise.all([loadResults(), loadHistory()]);
    renderHistory();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
