const $ = (id) => document.getElementById(id);
const state = { datasets: [], folders: [], categories: [], dataset: null, page: 1, pages: 1, chart: null };

window.addEventListener('DOMContentLoaded', async () => {
  document.querySelectorAll('.tab').forEach(btn => btn.addEventListener('click', () => showTab(btn.dataset.tab)));
  await refreshAll();
});

function showTab(tab) {
  document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === `view-${tab}`));
}

async function api(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

function toast(msg) {
  const el = $('toast'); el.textContent = msg; el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2600);
}

function fmtBytes(n) {
  if (!n) return '0 B';
  const u = ['B','KB','MB','GB']; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i ? 1 : 0)} ${u[i]}`;
}

function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

async function refreshAll() {
  await Promise.all([loadStatus(), loadStats(), loadDatasets(), refreshFolders(), refreshLogs()]);
}

async function loadStatus() {
  const data = await api('/api/status');
  state.categories = data.categories || [];
  if (data.config?.cli?.count_max) $('gen-count').max = data.config.cli.count_max;
  $('stat-cwd').textContent = data.cwd || 'unknown';
  const pill = document.querySelector('.status-pill');
  pill.classList.toggle('ok', !!data.sandbox_available); pill.classList.toggle('bad', !data.sandbox_available);
  $('docker-label').textContent = data.sandbox_available ? 'Docker ready' : 'Docker off';
  fillCategorySelects();
}

function fillCategorySelects() {
  const cats = state.categories.length ? state.categories : ['logic','math','coding','constraint','graph','chemistry','polymorph','computer_science','engineering','all'];
  const labels = c => c === 'all' ? 'all domains' : c.replace('_', ' ');
  $('gen-category').innerHTML = cats.map(c => `<option value="${c}" ${c==='engineering'?'selected':''}>${labels(c)}</option>`).join('');
  $('dataset-category').innerHTML = '<option value="">All categories</option>' + cats.filter(c=>c!=='all').map(c => `<option value="${c}">${labels(c)}</option>`).join('');
  $('folder-category').innerHTML = '<option value="">All categories</option>' + cats.filter(c=>c!=='all').map(c => `<option value="${c}">${labels(c)}</option>`).join('');
}

async function loadStats() {
  const data = await api('/api/stats');
  $('stat-datasets').textContent = data.total_datasets ?? 0;
  $('stat-tasks').textContent = data.total_tasks ?? 0;
  $('stat-folders').textContent = data.task_folders ?? 0;
  renderChart(data.category_distribution || {});
}

function renderChart(dist) {
  const ctx = $('category-chart'); if (!ctx || !window.Chart) return;
  const labels = Object.keys(dist); const values = Object.values(dist);
  if (state.chart) state.chart.destroy();
  state.chart = new Chart(ctx, { type:'doughnut', data:{ labels, datasets:[{ data:values, borderWidth:0, backgroundColor:['#8b5cf6','#06b6d4','#22c55e','#f59e0b','#ef4444','#ec4899','#14b8a6','#6366f1','#a3e635'] }] }, options:{ plugins:{ legend:{ labels:{ color:'#cbd5e1' } } } } });
}

async function loadDatasets() {
  state.datasets = await api('/api/datasets');
  const root = $('dataset-list');
  root.innerHTML = state.datasets.length ? '' : '<p class="muted">No datasets yet. Generate one first.</p>';
  state.datasets.forEach(d => {
    const div = document.createElement('div'); div.className='item';
    div.innerHTML = `<div class="item-title">${escapeHtml(d.name)}</div><div class="meta"><span class="badge">${d.format}</span><span>${d.category}</span><span>${d.task_count} tasks</span><span>${fmtBytes(d.size_bytes)}</span></div><div class="row"><button class="ghost">Inspect</button><a class="file-link" href="/api/dataset/${encodeURIComponent(d.name)}/download">Download</a></div>`;
    div.querySelector('button').onclick = () => selectDataset(d.name);
    root.appendChild(div);
  });
}

function selectDataset(name) { state.dataset = name; state.page = 1; $('dataset-title').textContent = name; showTab('datasets'); loadDatasetTasks(1); }
async function loadDatasetTasks(page = state.page) {
  if (!state.dataset) return;
  state.page = page;
  const q = new URLSearchParams({ page, limit: 10 });
  if ($('dataset-search').value) q.set('search', $('dataset-search').value);
  if ($('dataset-category').value) q.set('category', $('dataset-category').value);
  const data = await api(`/api/dataset/${encodeURIComponent(state.dataset)}/tasks?${q}`);
  state.pages = Math.max(1, data.total_pages || 1); $('dataset-page').textContent = `Page ${data.page} of ${state.pages} • ${data.total_count} tasks`;
  const root = $('dataset-tasks'); root.innerHTML = '';
  (data.tasks || []).forEach(t => {
    const answer = t.golden_response?.answer ?? '';
    const div = document.createElement('article'); div.className = 'task-card';
    div.innerHTML = `<div class="meta"><span class="badge">${t.category}</span><span>difficulty ${t.difficulty}</span><span>${escapeHtml(t.id)}</span></div><h3>Prompt</h3><pre>${escapeHtml(t.prompt)}</pre><h3>Golden answer</h3><pre>${escapeHtml(answer)}</pre>`;
    root.appendChild(div);
  });
}
function pageDataset(delta) { const next = Math.min(state.pages, Math.max(1, state.page + delta)); if (next !== state.page) loadDatasetTasks(next); }

async function refreshFolders() {
  const q = new URLSearchParams({ limit: 500 });
  if ($('folder-search')?.value) q.set('search', $('folder-search').value);
  if ($('folder-category')?.value) q.set('category', $('folder-category').value);
  state.folders = await api(`/api/task-folders?${q}`);
  renderFolderList('folder-list', state.folders);
  renderFolderList('recent-folders', state.folders.slice(0, 8), true);
}

function renderFolderList(id, folders, compact=false) {
  const root = $(id); if (!root) return; root.innerHTML = folders.length ? '' : '<p class="muted">No task folders found.</p>';
  folders.forEach(f => {
    const div = document.createElement('div'); div.className='item';
    div.innerHTML = `<div class="item-title">${escapeHtml(f.name)}</div><div class="meta"><span class="badge">${f.category}</span><span>difficulty ${f.difficulty ?? '?'}</span><span>${(f.files||[]).length} files</span></div>${compact?'':`<p class="muted">${escapeHtml(f.prompt_preview||'')}</p>`}`;
    div.onclick = () => openFolder(f.name);
    root.appendChild(div);
  });
}

async function openFolder(name) {
  showTab('folders');
  const data = await api(`/api/task-folders/${encodeURIComponent(name)}`);
  const files = (data.files || []).map(f => `<a class="file-link" href="/api/task-folders/${encodeURIComponent(name)}/file/${encodeURIComponent(f)}" target="_blank">${escapeHtml(f)}</a>`).join('');
  const golden = data.golden_response_json ? JSON.stringify(data.golden_response_json, null, 2) : (data.golden_response_txt || '');
  $('folder-detail').innerHTML = `<div class="row"><h2>${escapeHtml(name)}</h2><a class="file-link" href="/api/task-folders/${encodeURIComponent(name)}/file/resources.zip">resources.zip</a></div><h3>Prompt</h3><pre>${escapeHtml(data.prompt_txt || '')}</pre><div class="split"><div><h3>Golden response</h3><pre>${escapeHtml(golden)}</pre></div><div><h3>Details</h3><pre>${escapeHtml(data.details_txt || '')}</pre></div></div><h3>Files</h3><div class="file-grid">${files}</div><h3>Sources</h3><pre>${escapeHtml(data.sources_txt || '')}</pre>`;
}

async function refreshLogs() {
  const [files, events] = await Promise.all([api('/api/log_files'), api('/api/logs?limit=80')]);
  $('log-files').innerHTML = files.length ? files.map(f => `<div class="item"><div class="item-title">${escapeHtml(f.filename)}</div><div class="meta"><span>${f.entry_count} entries</span><span>${fmtBytes(f.size_bytes)}</span></div></div>`).join('') : '<p class="muted">No logs yet.</p>';
  $('log-events').textContent = events.map(e => `${e.iso_timestamp || ''} ${e.event || ''} ${e.category || ''} ${e.task_id || e.rejection_reason || ''}`).join('\n') || 'No events.';
}

function clearTerminal(){ $('terminal').textContent = 'Ready.'; }
function appendLine(obj){ const cls = `line-${obj.status || 'running'}`; $('terminal').innerHTML += `\n<span class="${cls}">${escapeHtml(JSON.stringify(obj))}</span>`; $('terminal').scrollTop = $('terminal').scrollHeight; }

async function startGeneration() {
  const btn = $('btn-generate'); btn.disabled = true; btn.textContent = 'Generating...'; clearTerminal();
  const q = new URLSearchParams({ category:$('gen-category').value, count:$('gen-count').value, min_diff:$('gen-min').value, max_diff:$('gen-max').value, fmt:$('gen-format').value });
  try {
    const res = await fetch(`/api/generate?${q}`);
    const reader = res.body.getReader(); const decoder = new TextDecoder(); let buffer = '';
    while (true) {
      const {value, done} = await reader.read(); if (done) break;
      buffer += decoder.decode(value, {stream:true});
      const lines = buffer.split('\n'); buffer = lines.pop();
      for (const line of lines) if (line.trim()) appendLine(JSON.parse(line));
    }
    toast('Generation finished'); await refreshAll();
  } catch (err) { appendLine({status:'error', message:String(err)}); }
  finally { btn.disabled = false; btn.textContent = 'Launch generation'; }
}