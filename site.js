'use strict';

const root = document.documentElement;
const $ = selector => document.querySelector(selector);
const $$ = selector => Array.from(document.querySelectorAll(selector));
const pages = $$('.page');
const menu = $('#menu');
const more = $('#more-button');
const theme = $('#theme');
const search = $('#search-dialog');
const indexDialog = $('#index-dialog');

root.classList.add('enhanced');

function updateTheme() {
  const label = root.dataset.theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme';
  theme.setAttribute('aria-label', label);
  theme.title = label;
}
theme.addEventListener('click', () => {
  root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light';
  try { localStorage.setItem('silicon-theme', root.dataset.theme); } catch {}
  updateTheme();
});
updateTheme();

function closeMenus() {
  for (const control of [more, menu]) control.setAttribute('aria-expanded', 'false');
}
for (const control of [more, menu]) {
  control.addEventListener('click', () => {
    const open = control.getAttribute('aria-expanded') === 'true';
    control.setAttribute('aria-expanded', String(!open));
    if (control === menu && !open) $('nav a').focus();
  });
}
document.addEventListener('click', e => {
  if (e.target.closest('a') || !e.target.closest('.more, #menu')) closeMenus();
  const link = e.target.closest('a[href^="#review-"], a[href^="#compare-"]');
  if (link && link.hash === location.hash) navigate();
});
document.addEventListener('focusin', e => {
  if (!e.target.closest('nav, #menu')) closeMenus();
  if (!e.target.closest('.more')) more.setAttribute('aria-expanded', 'false');
});

// Keep the section links in sync with the report being read.
let sectionLinks = [];
function markSection() {
  if (!sectionLinks.length) return;
  const top = sectionLinks[0].link.parentElement.getBoundingClientRect().bottom + 30;
  const active = sectionLinks.filter(item => item.section.getBoundingClientRect().top < top).at(-1) || sectionLinks[0];
  for (const item of sectionLinks) {
    if (item === active) item.link.setAttribute('aria-current', 'location');
    else item.link.removeAttribute('aria-current');
  }
}
window.addEventListener('scroll', markSection, {passive: true});
window.addEventListener('resize', markSection);

// The links and all of the research remain usable as a single document without JS.
function navigate() {
  if (!pages.length) return;
  let target = document.getElementById(location.hash.slice(1)) || $('#top');
  if (target.matches('.score-view')) {
    showComparison(scoreControls.find(button => button.getAttribute('aria-controls') === target.id));
    target = $('#scores');
  }
  if (target.id === 'content') return;
  const current = target.closest('.page') || $('#top');
  pages.forEach(page => { page.hidden = current !== page; });
  for (const link of $$('nav a')) {
    if (link.hash === '#' + current.id) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  document.title = (current.id === 'top' ? 'Semiconductor Market Intelligence' : current.dataset.label) + ' · SiliconScope';
  closeMenus();
  sectionLinks = Array.from(current.querySelectorAll('.jump a'), link => ({link, section: $(link.hash)}));
  if (target.matches('details')) target.open = true;
  if (target === current) window.scrollTo(0, 0);
  else target.scrollIntoView({block: 'start'});
  if (location.hash) {
    target.tabIndex = -1;
    target.focus({preventScroll: true});
  }
  markSection();
}

// Leave all four comparisons readable when JavaScript is unavailable.
const scoreFilter = $('#score-filter');
const scoreViews = $$('.score-view');
const scoreControls = $$('.view-switch button');
function showComparison(selected) {
  const viewId = selected.getAttribute('aria-controls');
  for (const button of scoreControls) button.setAttribute('aria-pressed', String(button === selected));
  for (const view of scoreViews) {
    view.hidden = view.id !== viewId;
    if (view.hidden) continue;
    let count = 0;
    for (const row of view.querySelectorAll('tr[data-symbol]')) {
      row.hidden = (scoreFilter.value === 'high' && Number(row.dataset.score) < 82)
        || (scoreFilter.value === 'moved' && Number(row.dataset.change) === 0)
        || (scoreFilter.value === 'evidence' && row.dataset.evidence !== 'yes');
      if (!row.hidden) count++;
    }
    $('.score-status').textContent = selected.textContent + ' for ' + count + ' stocks';
  }
}
for (const button of scoreControls) button.addEventListener('click', () => showComparison(button));
if (scoreFilter) {
  scoreFilter.addEventListener('change', () => showComparison($('.view-switch [aria-pressed=true]')));
  showComparison(scoreControls[0]);
  $('.score-tools').hidden = false;
}

// Report search uses the same text and tickers as the visible report.
const catalog = [...(window.researchCatalog || [])];
const companies = new Map(catalog.filter(item => item.group === 'Company')
  .map(item => [item.title.split(' · ')[0], item]));
function symbols(term) {
  const words = term.trim().toUpperCase().split(/(?:\s+VS\.?\s+|[,+/\s]+)/).filter(Boolean);
  return words.every(t => companies.has(t)) ? [...new Set(words)] : [];
}
function entry(el, title, group, extra = '') {
  if (!el.id) el.id = 'item-' + catalog.length;
  catalog.push({title, group, hash: '#' + el.id,
    terms: (title + ' ' + group + ' ' + extra).toLowerCase()});
}
for (const page of pages) entry(page, page.dataset.label, 'Section');
for (const story of $$('.story')) {
  entry(story, story.querySelector('.headline').textContent, 'Latest updates', story.textContent);
}
for (const row of $$('#today tr[id]')) {
  const symbol = row.querySelector('strong').textContent;
  entry(row, symbol + ' · ' + row.querySelector('small').textContent, 'Stock screen', row.textContent);
}
for (const heading of $$('.jump ~ h3')) entry(heading, heading.textContent, heading.closest('.page').dataset.label);
for (const card of $$('.quote-card')) entry(card, card.querySelector('a').textContent, 'Market prices', card.textContent);
for (const card of $$('.news-card')) entry(card, card.querySelector('h3').textContent, 'News & research', card.textContent);
for (const row of $$('#chain tbody tr, #capital tbody tr, #longterm tbody tr, .index-table tbody tr')) {
  entry(row, row.cells[0].textContent, row.closest('.page').dataset.label, row.textContent);
}
for (const card of $$('#longterm .card')) entry(card, card.querySelector('.ticker').textContent, '10x research', card.textContent);
for (const review of $$('.stock-review')) {
  const ticker = review.querySelector('summary strong').textContent;
  entry(review, ticker + ' · ' + review.querySelector('.review-title').textContent, 'Conviction scores', review.textContent);
}

window.addEventListener('hashchange', navigate);
navigate();

const query = $('#query');
const results = $('.results');
function showResults() {
  const term = query.value.trim().toLowerCase();
  const relevance = item => {
    const title = item.title.toLowerCase();
    const labels = title.split(' · ');
    if (labels.includes(term)) return 3;
    if (labels.some(label => label.startsWith(term))) return 2;
    return Number(title.includes(term));
  };
  const tokens = term.split(/\s+/);
  const matching = term ? catalog.filter(item => tokens.every(word => item.terms.includes(word)))
    .sort((a,b) => relevance(b) - relevance(a)) : catalog.filter(item =>
      ['Earnings', 'Documentation','Directory', 'Sectors', 'Research', 'Section'].includes(item.group));
  const compare = symbols(term);
  if (compare.length > 1) matching.unshift({title: compare.join(' vs '), group: 'Compare',
    hash: '/stocks?compare=' + compare.join(',')});
  results.replaceChildren();
  for (const item of matching) {
    const link = document.createElement('a');
    link.href = item.hash;
    const label = document.createElement('span');
    label.className = 'result-category';
    label.textContent = item.group;
    link.append(item.title, label);
    link.addEventListener('click', e => {
      search.close();
      if (!item.hash.startsWith('#')) return;
      e.preventDefault();
      if (location.hash === item.hash) navigate();
      else location.hash = item.hash;
    });
    results.append(link);
  }
  if (!matching.length) results.textContent = 'No matches. Try a company name, ticker or sector.';
  results.scrollTop = 0;
}
function openSearch() {
  closeMenus();
  query.value = '';
  showResults();
  search.showModal();
  query.focus();
}
$('.search-open').addEventListener('click', openSearch);
if (!navigator.platform.includes('Mac')) $('kbd').textContent = 'Ctrl K';
query.addEventListener('input', showResults);
search.addEventListener('keydown', e => {
  if (e.key === 'Enter' && e.target === query) results.firstElementChild?.click();
  if (!['ArrowUp', 'ArrowDown'].includes(e.key)) return;
  e.preventDefault();
  const next = e.key === 'ArrowDown' ? (e.target === query ? results.firstElementChild : e.target.nextElementSibling) : e.target.previousElementSibling;
  if (next?.matches('a')) next.focus();
  else query.focus();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('dialog[open]')) {
    if (more.getAttribute('aria-expanded') === 'true') more.focus();
    else if (menu.getAttribute('aria-expanded') === 'true') menu.focus();
    closeMenus();
  }
  if (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey)) {
    e.preventDefault();
    if (!$('dialog[open]')) openSearch();
  }
});
for (const dialog of $$('dialog')) {
  dialog.querySelector('.close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => {
    if (e.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) dialog.close();
  });
}

// One point per completed trading session. Change colors indicate the final day.
const decimal = new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const dateLabel = date => new Date(date+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric'});
function plot(values, dates, id, large = false) {
  const low = Math.min(...values), high = Math.max(...values);
  const [w,h,pad] = large ? [480,165,10] : [112,52,4];
  const pts = values.map((v,i) => [
    (pad + i * (w - pad*2) / (values.length-1)).toFixed(1),
    (pad + (high - v) / (high-low || 1) * (h - pad*2 - 4)).toFixed(1)
  ]);
  const line = 'M' + pts.map(p => p.join(' ')).join(' L');
  const markers = pts.map(([x,y],i) => {
    if (!large && i < pts.length-1) return '';
    return '<circle cx="'+x+'" cy="'+y+'" r="'+(large?4:2.6)+'" fill="currentColor"><title>'+dateLabel(dates[i])+' · '+decimal.format(values[i])+'</title></circle>';
  }).join('');
  return '<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true"><defs><linearGradient id="'+id+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".23"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'+
    '<path d="'+line+' V'+h+' H'+pad+'Z" fill="url(#'+id+')"/>'+
    '<path d="'+line+'" fill="none" stroke="currentColor" stroke-width="'+(large?2.5:1.9)+'"/>'+markers+'</svg>';
}
for (const [i, card] of $$('.index-card').entries()) {
  const values = card.dataset.closes.split(' ').map(Number);
  const dates = card.dataset.dates.split(' ');
  const color = card.querySelector('.change').classList.contains('gain') ? 'gain' : 'loss';
  const name = card.querySelector('.index-title').textContent;
  const range = dateLabel(dates[0])+' – '+dateLabel(dates.at(-1))+', '+dates.at(-1).slice(0,4);
  const spark = card.querySelector('.spark');
  spark.classList.add(color);
  spark.innerHTML = plot(values, dates, 'mini-'+i);
  card.title = 'Daily closes · '+range;
  card.setAttribute('aria-haspopup','dialog');
  card.addEventListener('click', e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    $('#index-heading').textContent = name;
    const change = (values.at(-1)/values[0] - 1) * 100;
    $('.index-stats').replaceChildren(card.querySelector('.index-number').cloneNode(true),card.querySelector('.change').cloneNode(true),'1 day');
    $('.chart').className = 'chart '+color;
    $('.chart').innerHTML = plot(values, dates, 'full', true)+'<p>'+range+' · '+(change>0?'+':'')+change.toFixed(2)+'%</p>';
    const body = indexDialog.querySelector('tbody');
    body.replaceChildren();
    dates.forEach((date,j) => {
      const row = body.insertRow();
      row.insertCell().textContent = dateLabel(date);
      row.insertCell().textContent = decimal.format(values[j]);
    });
    indexDialog.querySelector('details').open = false;
    indexDialog.querySelector('a').href = card.href;
    indexDialog.showModal();
    indexDialog.scrollTop = 0;
  });
}

// Ten-year scenarios are independent of the fixed comparison and trading screen.
function setupTenYearModel(form) {
  const company = form.elements.company;
  const controls = Array.from(form.querySelectorAll('input[type=range]'));
  const presets = Array.from(form.querySelectorAll('[data-assumptions]'));
  const chart = $('#ten-chart');
  const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
  const salesLabel = m => m >= 1000 ? '$' + (m / 1000).toFixed(2) + 'B' : '$' + m.toFixed(m < 10 ? 2 : 1) + 'M';

  // Both paths start at the reported four-quarter sales total, in USD millions.
  function plotSales(start, scenario, required) {
    const width = Math.max(240, chart.clientWidth);
    const left = 69, top = 12, bottom = 152;
    const ceiling = Math.max(start, scenario, required);
    const x = i => left + i * (width - left - 17) / 10;
    const y = n => bottom - (bottom - top) * n / ceiling;
    const path = end => Array.from({length:11}, (_, i) =>
      (i ? 'L' : 'M') + x(i) + ' ' + y(start * (end / start) ** (i / 10))
    ).join(' ');
    const levels = [0, 0.5, 1].map(f => {
      const v = ceiling * f;
      return '<line x1="'+left+'" x2="'+x(10)+'" y1="'+y(v)+'" y2="'+y(v)+'" stroke="var(--line)"/>' +
        '<text x="0" y="'+(y(v)+4)+'">'+(f ? salesLabel(v) : '$0')+'</text>';
    });
    const years = (width < 420 ? [0, 5, 10] : [0, 2, 4, 6, 8, 10]).map(i =>
      '<text x="'+x(i)+'" y="176" text-anchor="middle">'+(2026+i)+'</text>');
    chart.setAttribute('viewBox', '0 0 '+width+' 184');
    chart.innerHTML = levels.join('') + years.join('') +
      '<path d="'+path(scenario)+'" fill="none" stroke="var(--accent)" stroke-width="2.7"/>' +
      '<path d="'+path(required)+'" fill="none" stroke="var(--mute)" stroke-width="2" stroke-dasharray="5 5"/>' +
      '<circle cx="'+x(10)+'" cy="'+y(scenario)+'" r="4" fill="var(--accent)"/>';
  }

  function calculate() {
    const stock = company.selectedOptions[0];
    const price = Number(stock.dataset.price);
    const start = Number(stock.dataset.sales);
    const {growth, dilution, margin, pe} = form.elements;
    const shares = Number(stock.dataset.shares) * (1 + dilution.valueAsNumber / 100) ** 10;
    const endSales = start * (1 + growth.valueAsNumber / 100) ** 10;
    const priceToSales = margin.valueAsNumber / 100 * pe.valueAsNumber;
    const endPrice = endSales * priceToSales / shares;
    const required = 10 * price * shares / priceToSales;
    const hurdle = ((required / start) ** 0.1 - 1) * 100;
    for (const input of controls) {
      const value = input.value + input.dataset.unit;
      form.querySelector('[data-readout="'+input.name+'"]').textContent = value;
      input.setAttribute('aria-valuetext', value);
    }
    const current = controls.map(input => input.value).join(',');
    for (const button of presets) {
      button.setAttribute('aria-pressed', String(button.dataset.assumptions === current));
    }
    $('#ten-name').textContent = company.value + ' · 2036 scenario';
    $('#ten-close').textContent = form.dataset.closeLabel + ' close ' + dollars.format(price);
    $('#ten-price').textContent = dollars.format(endPrice);
    const multiple = endPrice / price;
    $('#ten-return').textContent = multiple < 0.01 ? '<0.01×' : multiple.toFixed(2)+'×';
    $('#ten-needed').textContent = hurdle.toFixed(1)+'% / yr';
    $('#ten-note').textContent = 'Sales move from ' + salesLabel(start) + ' to ' + salesLabel(endSales) +
      ' in this scenario. A 10× price of ' + dollars.format(10 * price) + ' requires ' +
      salesLabel(required) + ' in annual sales with ' + shares.toFixed(1) + 'M shares.';
    plotSales(start, endSales, required);
  }
  form.addEventListener('input', calculate);
  for (const button of presets) {
    button.addEventListener('click', () => {
      const values = button.dataset.assumptions.split(',');
      controls.forEach((input, i) => { input.value = values[i]; });
      calculate();
    });
  }
  form.addEventListener('submit', e => e.preventDefault());
  form.addEventListener('reset', e => {
    e.preventDefault();
    controls.forEach(input => { input.value = input.defaultValue; });
    calculate();
  });
  for (const link of $$('.model-link')) {
    link.addEventListener('click', e => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      company.value = link.dataset.model;
      calculate();
    });
  }
  form.hidden = false;
  calculate();
  new ResizeObserver(calculate).observe(chart);
}
if ($('#longterm .ten-model')) setupTenYearModel($('#longterm .ten-model'));

// A personal list stays on this device. Only explicit filters appear in shared URLs.
const saved = new Set();
try {
  for (const ticker of JSON.parse(localStorage.getItem('scope-saved') || '[]')) {
    if (companies.has(ticker)) saved.add(ticker);
  }
} catch {}
const filters = $('#filters');
function directory() {
  if (!filters) return;
  const term = $('#lookup').value.trim().toLowerCase();
  const selected = symbols(term);
  const industry = $('#industry').value;
  const level = $('#level').value;
  const onlySaved = $('#saved-only').getAttribute('aria-pressed') === 'true';
  let count = 0;
  for (const row of $$('#peers tr[data-ticker]')) {
    const t = row.dataset.ticker;
    const match = selected.length ? selected.includes(t) :
      term.split(/\s+/).every(word => companies.get(t).terms.includes(word));
    row.hidden = !match || (industry && row.dataset.industry !== industry)
      || (level && (level === 'ten_year' ? !row.hasAttribute('data-ten') : row.dataset.level !== level))
      || (onlySaved && !saved.has(t));
    if (!row.hidden) count++;
  }
  $('#result-count').textContent = count ? count + (count === 1 ? ' company' : ' companies') +
    (onlySaved ? ' · Saved in this browser' : '') : onlySaved && !saved.size ?
    'Your list is empty. Turn off Saved and use + Save to add a company.' : 'No matching companies. Reset the filters to see all stocks.';
  const params = new URLSearchParams();
  if (term && !onlySaved) params.set(selected.length ? 'compare' : 'q', selected.length ? selected.join(',') : term);
  if (industry) params.set('sector', industry);
  if (level) params.set('coverage', level);
  history.replaceState(null, '', location.pathname + (params.size ? '?' + params : ''));
}
for (const button of $$('[data-save]')) {
  const t = button.dataset.save;
  const reflect = () => {
    button.textContent = saved.has(t) ? '✓ Saved' : '+ Save';
    button.setAttribute('aria-pressed', String(saved.has(t)));
    button.setAttribute('aria-label', (saved.has(t) ? 'Remove ' : 'Save ') + t);
  };
  reflect();
  button.hidden = false;
  button.addEventListener('click', () => {
    if (saved.has(t)) saved.delete(t);
    else saved.add(t);
    try { localStorage.setItem('scope-saved', JSON.stringify([...saved])); } catch {
      button.title = 'Browser storage unavailable. Changes last until this page closes.';
    }
    reflect();
    directory();
  });
}
if (filters) {
  const params = new URLSearchParams(location.search);
  $('#lookup').value = params.get('compare')?.split(',').join(' vs ') || params.get('q') || '';
  $('#industry').value = params.get('sector') || '';
  $('#level').value = params.get('coverage') || '';
  filters.addEventListener('input', directory);
  $('#saved-only').addEventListener('click', e => {
    e.currentTarget.setAttribute('aria-pressed', String(e.currentTarget.getAttribute('aria-pressed') !== 'true'));
    directory();
  });
  $('#clear-filters').addEventListener('click', () => {
    $('#lookup').value = $('#industry').value = $('#level').value = '';
    $('#saved-only').setAttribute('aria-pressed', 'false');
    directory();
  });
  filters.hidden = false;
  directory();
}

for (const section of $$('[data-filings]')) {
  const button = section.querySelector('button');
  const box = section.querySelector('[aria-live]');
  button.hidden = false;
  button.addEventListener('click', async () => {
    button.disabled = true;
    box.textContent = 'Checking SEC submissions…';
    try {
      const response = await fetch('/api/filings?ticker=' + encodeURIComponent(section.dataset.filings),
        {signal: AbortSignal.timeout(20000)});
      if (!response.ok) throw new Error();
      const {as_of, filings} = await response.json();
      const list = document.createElement('ul');
      for (const item of filings) {
        if (new URL(item.url).origin !== 'https://www.sec.gov') continue;
        const li = document.createElement('li');
        const a = document.createElement('a');
        a.href = item.url;
        a.textContent = item.date + ' · ' + item.form + ' · ' + item.accession;
        li.append(a);
        if (Date.parse(item.accepted_at) > Date.parse(section.dataset.cutoff)) li.append(' · New since review');
        list.append(li);
      }
      if (!list.childElementCount) throw new Error();
      box.replaceChildren('SEC results as of ' + new Date(as_of).toLocaleString(), list);
    } catch {
      box.textContent = 'Filing check unavailable. Open EDGAR above for the latest documents.';
    } finally { button.disabled = false; }
  });
}
