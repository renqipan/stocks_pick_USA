'use strict';

// The example and direct links stay available without client-side data loading.
(() => {
  const byId = id => document.getElementById(id);
  const company = byId('review-company');
  const buttons = document.querySelectorAll('[data-topic]');
  const copyPrompt = document.querySelector('[data-copy="review-prompt"]');
  const reviewStatus = byId('review-copy-status');
  const params = new URLSearchParams(location.search);
  let topic = params.get('check') || 'margin';
  let prompt = '';

  function copyButton(button, getText, output, confirmation) {
    button.hidden = false;
    button.addEventListener('click', async () => {
      const text = getText();
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        output.textContent = confirmation;
      } catch {
        // HTTP previews and some browsers disable clipboard access.
        const field = document.createElement('textarea');
        field.readOnly = true;
        field.className = 'manual-copy';
        field.setAttribute('aria-label', 'Text to copy');
        field.value = text;
        output.textContent = 'Select and copy the text below.';
        output.append(field);
        field.focus();
        field.select();
      }
    });
  }
  copyButton(document.querySelector('[data-copy="mcp-url"]'), () => byId('mcp-url').textContent,
    byId('mcp-copy-status'), 'Endpoint copied.');

  async function loadReviews() {
    const response = await fetch('/data/v1/reviews.json');
    if (!response.ok) throw new Error('Unavailable review data');
    const data = await response.json();
    const ticker = (params.get('ticker') || '').toUpperCase();
    if (Object.hasOwn(data.companies, ticker)) company.value = ticker;
    if (!Object.hasOwn(data.topics, topic)) topic = 'margin';

    function render(updateUrl) {
      const symbol = company.value;
      const row = data.companies[symbol];
      const check = row.checks[topic];
      const task = data.topics[topic];
      const question = 'Check this SiliconScope claim for ' + row.company + ' (' + symbol + ') as of ' +
        data.cutoff_label + '. ' + check.claim;
      for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.topic === topic));
      byId('review-kind').textContent = check.period + ' · ' + check.kind;
      byId('review-label').textContent = symbol + ' ' + task.label.toLowerCase();
      byId('review-value').textContent = check.value;
      byId('review-question').textContent = question;
      byId('review-method').textContent = task.instruction;
      const page = new URL(check.url);
      byId('review-page').href = page.pathname + page.hash;
      byId('review-brief').href = new URL(row.markdown).pathname;
      byId('review-json').href = new URL(row.json).pathname;
      byId('review-source').href = check.source;
      byId('review-sec').href = row.filings;
      const feedback = new URL(data.feedback);
      feedback.searchParams.set('title', '[' + symbol + '] ' + check.period + ' ' + task.label.toLowerCase());
      feedback.searchParams.set('page', check.url);
      feedback.searchParams.set('claim', check.claim + ' Reviewed ' + data.as_of + '.');
      byId('review-feedback').href = feedback.href;
      prompt = [question, task.instruction, data.response, '', 'SiliconScope ' + check.url,
        'Markdown brief ' + row.markdown, 'Company data ' + row.json, 'Source ' + check.source,
        'SEC filings ' + row.filings, ...Object.entries(row.reports).map(([label,url]) => label + ' ' + url)].join('\n');
      reviewStatus.textContent = '';
      if (updateUrl) {
        const url = new URL(location.href);
        url.searchParams.set('ticker', symbol);
        url.searchParams.set('check', topic);
        history.replaceState(null, '', url);
      }
    }
    render(false);
    byId('review-controls').hidden = false;
    byId('sample-note').hidden = true;
    byId('review-desk').classList.add('ready');
    copyButton(copyPrompt, () => prompt, reviewStatus, 'Prompt and links copied.');
    company.addEventListener('change', () => render(true));
    for (const button of buttons) button.addEventListener('click', () => {
      topic = button.dataset.topic;
      render(true);
    });
  }
  loadReviews().catch(() => {
    reviewStatus.textContent = 'Showing the Micron example. The interactive selector is unavailable.';
  });
})();
