const state = {
  papers: [],
  selected: new Set(),
  compareSelected: new Set(),
  activeTab: 'chat',
  busy: false,
};

const els = {
  paperList: document.getElementById('paperList'),
  paperCount: document.getElementById('paperCount'),
  toggleAll: document.getElementById('toggleAll'),
  healthText: document.getElementById('healthText'),
  healthDot: document.querySelector('#healthPill .dot'),
  llmPill: document.getElementById('llmPill'),
  tabs: document.getElementById('tabs'),
  chatScroll: document.getElementById('chatScroll'),
  welcome: document.getElementById('welcome'),
  examples: document.getElementById('examples'),
  questionInput: document.getElementById('questionInput'),
  sendBtn: document.getElementById('sendBtn'),
  skimSelect: document.getElementById('skimSelect'),
  skimBtn: document.getElementById('skimBtn'),
  skimResult: document.getElementById('skimResult'),
  comparePicker: document.getElementById('comparePicker'),
  compareBtn: document.getElementById('compareBtn'),
  compareResult: document.getElementById('compareResult'),
  metaSelect: document.getElementById('metaSelect'),
  metaBtn: document.getElementById('metaBtn'),
  metaResult: document.getElementById('metaResult'),
  refreshTraces: document.getElementById('refreshTraces'),
  traceList: document.getElementById('traceList'),
  traceDetail: document.getElementById('traceDetail'),
  toast: document.getElementById('toast'),
};

const INTENT_LABEL = {
  qa: '概念问答',
  skim: '速读卡',
  compare: '对比表',
  metadata: '元数据',
  refuse: '拒答',
};

const STATUS_LABEL = {
  answered: '成功',
  refused: '拒答',
  error: '错误',
  running: '运行中',
};

const escapeHtml = (value) => String(value == null ? '' : value).replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[char]));

const shortTitle = (title) => {
  const text = String(title || '');
  return text.length > 42 ? `${text.slice(0, 42)}…` : text;
};

const shortAuthors = (authors) => {
  const list = authors || [];
  if (!list.length) return '作者未知';
  return list.length > 2 ? `${list[0]}, ${list[1]} 等 ${list.length} 人` : list.join(', ');
};

const api = async (path, options = {}) => {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
};

const toast = (message) => {
  els.toast.textContent = message;
  els.toast.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => els.toast.classList.remove('show'), 2400);
};

const resizeInput = () => {
  els.questionInput.style.height = 'auto';
  els.questionInput.style.height = `${Math.min(120, els.questionInput.scrollHeight)}px`;
};

const scrollChat = () => {
  els.chatScroll.scrollTop = els.chatScroll.scrollHeight;
};

const renderPapers = () => {
  els.paperList.innerHTML = state.papers.map((paper) => `
    <label class="paper-card">
      <input type="checkbox" data-id="${escapeHtml(paper.id)}"${state.selected.has(paper.id) ? ' checked' : ''}>
      <span class="check"></span>
      <div class="paper-body">
        <div class="paper-top">
          <span class="paper-id">${escapeHtml(paper.id)}</span>
          <span class="paper-year">${escapeHtml(paper.year || '')}</span>
        </div>
        <h3>${escapeHtml(paper.title)}</h3>
        <p class="paper-authors">${escapeHtml(shortAuthors(paper.authors))}</p>
        <div class="paper-meta">
          <span>${paper.page_count || 0} 页</span>
          <span>${paper.chunk_count || 0} 片段</span>
          <span>${escapeHtml((paper.category || 'arXiv').split(' ')[0])}</span>
        </div>
      </div>
    </label>
  `).join('');
  els.paperCount.textContent = `${state.selected.size}/${state.papers.length}`;
  els.toggleAll.textContent = state.selected.size === state.papers.length ? '清空' : '全选';
};

const renderSelects = () => {
  const options = state.papers.map((paper) =>
    `<option value="${escapeHtml(paper.id)}">${escapeHtml(shortTitle(paper.title))}</option>`
  ).join('');
  els.skimSelect.innerHTML = options;
  els.metaSelect.innerHTML = options;
  const preferred = state.papers.find((paper) => paper.id === 'layoutgpt');
  if (preferred) {
    els.skimSelect.value = preferred.id;
    els.metaSelect.value = preferred.id;
  }
};

const renderComparePicker = () => {
  els.comparePicker.innerHTML = state.papers.map((paper) => `
    <button class="pick-chip${state.compareSelected.has(paper.id) ? ' active' : ''}" data-pick="${escapeHtml(paper.id)}">
      ${escapeHtml(shortTitle(paper.title))}
    </button>
  `).join('');
};

const updateHealth = (health) => {
  els.healthText.textContent = `${health.papers} 篇论文 · ${health.index.n_chunks} 个片段`;
  els.healthDot.classList.remove('busy');
  els.llmPill.textContent = health.llm_enabled ? 'LLM 增强已启用' : '离线抽取式';
};

const switchTab = (tab) => {
  state.activeTab = tab;
  els.tabs.querySelectorAll('.tab').forEach((button) => {
    button.classList.toggle('active', button.dataset.tab === tab);
  });
  document.querySelectorAll('.panel').forEach((panel) => {
    panel.classList.toggle('active', panel.id === `panel-${tab}`);
  });
  if (tab === 'trace') loadTraces();
};

const appendMessage = (role, html) => {
  const node = document.createElement('div');
  node.className = `msg ${role}`;
  node.innerHTML = role === 'user'
    ? `<div class="bubble">${html}</div>`
    : `<div class="avatar">AI</div><div class="bot-main">${html}</div>`;
  els.chatScroll.appendChild(node);
  els.welcome.style.display = 'none';
  scrollChat();
  return node;
};

const citationCard = (citation) => `
  <button class="cite-card">
    <div class="cite-head">
      <span class="cite-paper">${escapeHtml(shortTitle(citation.paper_title))}</span>
      <span class="cite-page">p.${citation.page == null ? '—' : citation.page}</span>
      <span class="cite-sec">${escapeHtml(citation.section || '')}</span>
    </div>
    <p class="cite-quote">${escapeHtml(citation.quote || '')}</p>
  </button>
`;

const renderAnswer = (data) => {
  const citations = (data.citations || []).map(citationCard).join('');
  return `
    <div class="bubble">${escapeHtml(data.answer || '')}</div>
    ${citations ? `<div class="cite-list">${citations}</div>` : ''}
    <div class="msg-meta">
      <span>意图：${INTENT_LABEL[data.intent] || data.intent}</span>
      ${data.skill ? `<span>能力：${escapeHtml(data.skill)}</span>` : ''}
      <span>${data.duration_ms || 0} ms</span>
      ${data.mode ? `<span>${escapeHtml(data.mode)}</span>` : ''}
      ${data.trace_id ? `<span class="trace-link" data-trace="${escapeHtml(data.trace_id)}">查看 trace</span>` : ''}
    </div>
  `;
};

const ask = async (question) => {
  const text = String(question || '').trim();
  if (!text || state.busy) return;
  if (!state.selected.size) {
    toast('请先在左侧勾选至少一篇论文');
    return;
  }

  state.busy = true;
  els.sendBtn.disabled = true;
  appendMessage('user', escapeHtml(text));

  const loading = appendMessage('bot', `
    <div class="loading"><span class="spinner"></span>正在检索原文并整理引用…</div>
  `);

  try {
    const data = await api('/api/ask', {
      method: 'POST',
      body: JSON.stringify({ question: text, paper_ids: [...state.selected] }),
    });
    loading.remove();
    appendMessage('bot', renderAnswer(data));
    loadTraces();
  } catch (error) {
    loading.remove();
    appendMessage('bot', `<div class="bubble">请求失败：${escapeHtml(error.message)}</div>`);
  } finally {
    state.busy = false;
    els.sendBtn.disabled = false;
  }
};

const generateSkim = async () => {
  const paperId = els.skimSelect.value;
  if (!paperId) {
    toast('请选择一篇论文');
    return;
  }
  els.skimBtn.disabled = true;
  els.skimResult.innerHTML = `<div class="loading"><span class="spinner"></span>正在抽取速读卡…</div>`;
  try {
    const data = await api('/api/skim', {
      method: 'POST',
      body: JSON.stringify({ paper_id: paperId }),
    });
    const card = data.data || {};
    if (!card.fields) {
      els.skimResult.innerHTML = `<div class="empty-state"><p>${escapeHtml(data.answer || '生成失败')}</p></div>`;
      return;
    }
    const fields = card.fields.map((field) => `
      <div class="field-card${field.found ? '' : ' missing'}">
        <div class="field-head">
          <span class="field-label">${escapeHtml(field.label)}</span>
          ${field.page ? `<span class="field-page">第 ${field.page} 页 · ${escapeHtml(field.section || '')}</span>` : ''}
        </div>
        <div class="field-quote">${escapeHtml(field.quote)}</div>
        ${field.note ? `<div class="field-note">${escapeHtml(field.note)}</div>` : ''}
      </div>
    `).join('');
    els.skimResult.innerHTML = `
      <div class="skim-paper">
        <div>
          <h3>${escapeHtml(card.paper.title)}</h3>
          <p>${escapeHtml(shortAuthors(card.paper.authors))} · ${escapeHtml(card.paper.year || '')} · ${escapeHtml(card.paper.venue || '')}</p>
        </div>
        <button class="link-btn" data-trace="${escapeHtml(data.trace_id)}">查看 trace</button>
      </div>
      <div class="skim-grid">${fields}</div>
    `;
    loadTraces();
  } catch (error) {
    els.skimResult.innerHTML = `<div class="empty-state"><p>生成失败：${escapeHtml(error.message)}</p></div>`;
  } finally {
    els.skimBtn.disabled = false;
  }
};

const generateCompare = async () => {
  const ids = [...state.compareSelected];
  if (ids.length < 2 || ids.length > 5) {
    toast('请勾选 2–5 篇论文');
    return;
  }
  els.compareBtn.disabled = true;
  els.compareResult.innerHTML = `<div class="loading"><span class="spinner"></span>正在生成对比表…</div>`;
  try {
    const data = await api('/api/compare', {
      method: 'POST',
      body: JSON.stringify({ paper_ids: ids }),
    });
    const table = data.data || {};
    if (!table.rows || !table.rows.length) {
      els.compareResult.innerHTML = `<div class="empty-state"><p>${escapeHtml(data.answer || '生成失败')}</p></div>`;
      return;
    }
    const head = `
      <thead><tr>
        <th>论文</th><th>方法</th><th>数据集/数据</th><th>指标</th><th>主要结论</th>
      </tr></thead>
    `;
    const body = table.rows.map((row) => {
      const cell = (key) => {
        const item = row.cells[key] || {};
        if (!item.found) return `<div class="cell-missing">未在原文中明确给出</div>`;
        return `<div class="cell-text">${escapeHtml(item.quote || '')}</div>
                ${item.page ? `<span class="cell-page">第 ${item.page} 页</span>` : ''}`;
      };
      return `<tr>
        <td class="cell-paper"><b>${escapeHtml(shortTitle(row.title))}</b><span>${escapeHtml(row.year || '')}</span></td>
        <td>${cell('method')}</td>
        <td>${cell('data')}</td>
        <td>${cell('metrics')}</td>
        <td>${cell('findings')}</td>
      </tr>`;
    }).join('');
    els.compareResult.innerHTML = `
      <div class="skim-paper">
        <div><h3>${table.rows.length} 篇论文对比</h3><p>单元格为原文摘录，页码可回溯</p></div>
        <button class="link-btn" data-trace="${escapeHtml(data.trace_id)}">查看 trace</button>
      </div>
      <div class="compare-wrap"><table class="compare">${head}<tbody>${body}</tbody></table></div>
    `;
    loadTraces();
  } catch (error) {
    els.compareResult.innerHTML = `<div class="empty-state"><p>生成失败：${escapeHtml(error.message)}</p></div>`;
  } finally {
    els.compareBtn.disabled = false;
  }
};

const loadMetadata = async () => {
  const paperId = els.metaSelect.value;
  if (!paperId) return;
  els.metaBtn.disabled = true;
  els.metaResult.innerHTML = `<div class="loading"><span class="spinner"></span>正在查询元数据…</div>`;
  try {
    const data = await api(`/api/metadata?id=${encodeURIComponent(paperId)}`);
    const paper = data.paper;
    if (!paper) {
      els.metaResult.innerHTML = `<div class="empty-state"><p>未找到该论文的元数据</p></div>`;
      return;
    }
    const authors = (paper.authors || []).map((name) => `<span class="author-chip">${escapeHtml(name)}</span>`).join('');
    els.metaResult.innerHTML = `
      <div class="meta-card">
        <h3>${escapeHtml(paper.title)}</h3>
        <div class="meta-authors">${authors}</div>
        <div class="meta-grid">
          <div class="meta-item"><span>年份</span><b>${escapeHtml(paper.year || '—')}</b></div>
          <div class="meta-item"><span>发表</span><b>${escapeHtml(paper.venue || '—')}</b></div>
          <div class="meta-item"><span>论文 ID</span><b>${escapeHtml(paper.id)}</b></div>
          <div class="meta-item"><span>分类</span><b>${escapeHtml(paper.category || '—')}</b></div>
          <div class="meta-item"><span>页数</span><b>${paper.page_count || '—'}</b></div>
          <div class="meta-item"><span>片段数</span><b>${paper.chunk_count || '—'}</b></div>
        </div>
        <div class="meta-abstract">${escapeHtml(paper.abstract || '')}</div>
        ${paper.url ? `<a class="meta-link" href="${escapeHtml(paper.url)}" target="_blank" rel="noopener">查看原文 →</a>` : ''}
      </div>
    `;
  } catch (error) {
    els.metaResult.innerHTML = `<div class="empty-state"><p>查询失败：${escapeHtml(error.message)}</p></div>`;
  } finally {
    els.metaBtn.disabled = false;
  }
};

const loadTraces = async () => {
  try {
    const data = await api('/api/traces');
    const traces = data.traces || [];
    if (!traces.length) {
      els.traceList.innerHTML = `<div class="empty-state"><p>还没有 trace，先问一个问题</p></div>`;
      return;
    }
    els.traceList.innerHTML = traces.map((trace) => `
      <button class="trace-item" data-id="${escapeHtml(trace.trace_id)}">
        <b>${escapeHtml(shortTitle(trace.question))}</b>
        <div class="t-meta">
          <span>${INTENT_LABEL[trace.intent] || trace.intent}</span>
          <span class="${trace.termination === 'answer_found' ? '' : 'bad'}">${STATUS_LABEL[trace.termination] || trace.termination}</span>
          <span>${trace.duration_ms || 0} ms</span>
        </div>
      </button>
    `).join('');
  } catch (error) {
    toast(`加载 trace 失败：${error.message}`);
  }
};

const loadTrace = async (traceId) => {
  if (!traceId) return;
  els.traceDetail.innerHTML = `<div class="loading"><span class="spinner"></span>正在加载 trace…</div>`;
  try {
    const data = await api(`/api/trace?id=${encodeURIComponent(traceId)}`);
    const trace = data.trace;
    if (!trace) {
      els.traceDetail.innerHTML = `<div class="empty-state"><p>未找到该 trace</p></div>`;
      return;
    }
    els.traceList.querySelectorAll('.trace-item').forEach((item) => {
      item.classList.toggle('active', item.dataset.id === traceId);
    });
    const steps = (trace.steps || []).map((step) => `
      <div class="step${step.status === 'ok' ? '' : ' bad'}">
        <div class="step-dot">${step.status === 'ok' ? '✓' : '!'}</div>
        <div class="step-body">
          <b>${escapeHtml(step.name)}</b>
          <p>${escapeHtml(step.detail || '')}</p>
        </div>
      </div>
    `).join('');
    const hits = (trace.retrieved || []).slice(0, 6).map((hit) => `
      <div class="hit">
        <b>${escapeHtml(shortTitle(hit.paper_title))}</b><span>p.${hit.page} · ${escapeHtml(hit.section || '')} · ${hit.score}</span>
        <p>${escapeHtml(String(hit.text || '').slice(0, 220))}</p>
      </div>
    `).join('');
    const citations = (trace.citations || []).slice(0, 6).map((citation) => `
      <div class="hit">
        <b>${escapeHtml(shortTitle(citation.paper_title))}</b><span>p.${citation.page} · ${escapeHtml(citation.section || '')}</span>
        <p>${escapeHtml(String(citation.quote || '').slice(0, 220))}</p>
      </div>
    `).join('');
    els.traceDetail.innerHTML = `
      <h3>${escapeHtml(trace.question)}</h3>
      <div class="trace-summary">
        <span>${INTENT_LABEL[trace.intent] || trace.intent}</span>
        <span>${escapeHtml(trace.skill_triggered || '—')}</span>
        <span>${STATUS_LABEL[trace.termination] || trace.termination}</span>
        <span>${trace.duration_ms} ms</span>
        <span>${escapeHtml(trace.created_at)}</span>
      </div>
      <div class="timeline">${steps}</div>
      ${hits ? `<div class="trace-section"><h4>检索命中（Top ${Math.min(6, (trace.retrieved || []).length)}）</h4>${hits}</div>` : ''}
      ${citations ? `<div class="trace-section"><h4>引用</h4>${citations}</div>` : ''}
      <div class="trace-section">
        <h4>答案 / 拒答文本</h4>
        <div class="cell-text">${escapeHtml(trace.answer || '')}</div>
      </div>
      <div class="trace-section">
        <h4>原始 JSON</h4>
        <pre class="raw-json">${escapeHtml(JSON.stringify(trace, null, 2))}</pre>
      </div>
    `;
  } catch (error) {
    els.traceDetail.innerHTML = `<div class="empty-state"><p>加载失败：${escapeHtml(error.message)}</p></div>`;
  }
};

const bindEvents = () => {
  els.tabs.addEventListener('click', (event) => {
    const tab = event.target.closest('.tab');
    if (tab) switchTab(tab.dataset.tab);
  });

  els.paperList.addEventListener('change', (event) => {
    const input = event.target.closest('input[type="checkbox"]');
    if (!input) return;
    if (input.checked) state.selected.add(input.dataset.id);
    else state.selected.delete(input.dataset.id);
    renderPapers();
  });

  els.toggleAll.addEventListener('click', () => {
    state.selected = state.selected.size === state.papers.length
      ? new Set()
      : new Set(state.papers.map((paper) => paper.id));
    renderPapers();
  });

  els.examples.addEventListener('click', (event) => {
    const button = event.target.closest('.example');
    if (button) ask(button.dataset.q);
  });

  els.sendBtn.addEventListener('click', () => ask(els.questionInput.value));
  els.questionInput.addEventListener('input', resizeInput);
  els.questionInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      ask(els.questionInput.value);
      els.questionInput.value = '';
      resizeInput();
    }
  });

  els.chatScroll.addEventListener('click', (event) => {
    const cite = event.target.closest('.cite-card');
    if (cite) {
      cite.classList.toggle('expanded');
      return;
    }
    const traceLink = event.target.closest('[data-trace]');
    if (traceLink) {
      switchTab('trace');
      loadTrace(traceLink.dataset.trace);
    }
  });

  els.skimBtn.addEventListener('click', generateSkim);
  els.skimResult.addEventListener('click', (event) => {
    const link = event.target.closest('[data-trace]');
    if (link) {
      switchTab('trace');
      loadTrace(link.dataset.trace);
    }
  });

  els.comparePicker.addEventListener('click', (event) => {
    const chip = event.target.closest('[data-pick]');
    if (!chip) return;
    const id = chip.dataset.pick;
    if (state.compareSelected.has(id)) {
      state.compareSelected.delete(id);
    } else {
      if (state.compareSelected.size >= 5) {
        toast('最多对比 5 篇论文');
        return;
      }
      state.compareSelected.add(id);
    }
    renderComparePicker();
  });
  els.compareBtn.addEventListener('click', generateCompare);
  els.compareResult.addEventListener('click', (event) => {
    const link = event.target.closest('[data-trace]');
    if (link) {
      switchTab('trace');
      loadTrace(link.dataset.trace);
    }
  });

  els.metaBtn.addEventListener('click', loadMetadata);
  els.metaSelect.addEventListener('change', loadMetadata);

  els.refreshTraces.addEventListener('click', loadTraces);
  els.traceList.addEventListener('click', (event) => {
    const item = event.target.closest('.trace-item');
    if (item) loadTrace(item.dataset.id);
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') els.toast.classList.remove('show');
  });
};

const init = async () => {
  bindEvents();
  resizeInput();
  try {
    const [papersData, health] = await Promise.all([api('/api/papers'), api('/api/health')]);
    state.papers = papersData.papers || [];
    state.selected = new Set(state.papers.map((paper) => paper.id));
    const preferred = ['layoutgpt', 'layoutvlm'].filter((id) => state.papers.some((paper) => paper.id === id));
    state.compareSelected = new Set(preferred);
    renderPapers();
    renderSelects();
    renderComparePicker();
    updateHealth(health);
    loadTraces();
  } catch (error) {
    els.healthText.textContent = '后端未连接';
    els.healthDot.classList.add('busy');
    els.paperList.innerHTML = `<div class="empty-state"><p>无法连接后端<br>请先运行 <b>python run.py</b><br>${escapeHtml(error.message)}</p></div>`;
    toast('后端未连接，请先启动 python run.py');
  }
};

init();