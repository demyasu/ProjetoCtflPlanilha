const state = {
  data: null,
  progress: {},
  view: 'dashboard',
  exam: 'A',
  answers: {},
  startedAt: null,
  timerId: null,
  finished: false,
  fcIndex: 0,
  fcAnswerVisible: false,
  summary: 'syllabus'
};

const $ = sel => document.querySelector(sel);
const $$ = sel => [...document.querySelectorAll(sel)];

function toast(msg) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(toast.t);
  toast.t = setTimeout(() => el.classList.add('hidden'), 2600);
}

async function api(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) throw new Error('Erro ' + r.status);
  return r.json();
}

function setView(view) {
  state.view = view;
  $$('.nav button').forEach(b => b.classList.toggle('active', b.dataset.view === view));
  $$('section[id^="view-"]').forEach(s => s.classList.add('hidden'));
  $('#view-' + view).classList.remove('hidden');
  $('#pageTitle').textContent = { dashboard:'Dashboard', simulado:'Simulados', flashcards:'Flashcards', resumos:'Resumos' }[view];
  if (view === 'dashboard') renderDashboard();
  if (view === 'flashcards') renderFlashcard();
  if (view === 'resumos') renderSummary();
}

function normAnswers(s) {
  return String(s || '').toLowerCase().replace(/[\s,]/g, '');
}

function currentQuestions() { return state.data.exams[state.exam] || []; }

function isMulti(q) {
  return /duas|two/i.test(q.select || '') || ((q.answer || '').replace(/\s/g,'').length > 1 && (q.answer || '').includes(','));
}

function escapeHtml(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

function answeredCount() {
  return currentQuestions().filter(q => {
    const a = state.answers[q.id];
    return a != null && String(a).trim() !== '';
  }).length;
}

function updateProgressLabel() {
  const total = currentQuestions().length;
  const el = $('#progressLabel');
  if (el) el.textContent = `${answeredCount()}/${total} respondidas`;
}

function startExam() {
  if (state.finished) {
    state.answers = {};
    state.finished = false;
    renderExam();
  }
  clearInterval(state.timerId);
  state.startedAt = Date.now();
  state.finished = false;
  $$('#questions select, #questions input[type="checkbox"]').forEach(el => { el.disabled = false; });
  $('#resultCard').style.display = 'none';
  $('#reviewCard').classList.add('hidden');
  $('#btnStart').classList.add('hidden');
  $('#btnFinish').classList.remove('hidden');
  updateTimer();
  state.timerId = setInterval(updateTimer, 1000);
  updateProgressLabel();
  toast('Prova iniciada! Bom treino.');
}

function renderExam() {
  $$('.exam-tabs [data-exam]').forEach(b => b.classList.toggle('active', b.dataset.exam === state.exam));
  const box = $('#questions');
  box.innerHTML = currentQuestions().map(q => {
    const multi = isMulti(q);
    const selected = (state.answers[q.id] || '').split(',').map(s=>s.trim()).filter(Boolean);
    const opts = Object.entries(q.options || {}).map(([letter, text]) =>
      `<div class="opt"><b>${letter.toUpperCase()})</b> ${escapeHtml(text)}</div>`).join('');
    const control = multi
      ? `<div class="multi-ctrl" data-q="${q.id}">
          ${['a','b','c','d','e'].map(l => `
            <label class="chk"><input type="checkbox" value="${l}" ${selected.includes(l) ? 'checked' : ''}> ${l.toUpperCase()}</label>
          `).join('')}
          <div class="muted" style="font-size:11px;margin-top:6px">Selecione 2</div>
        </div>`
      : `<select data-q="${q.id}" aria-label="Resposta da questão ${q.num}">
          <option value="">—</option>
          ${['a','b','c','d','e'].map(l => `<option value="${l}" ${state.answers[q.id] === l ? 'selected' : ''}>${l.toUpperCase()}</option>`).join('')}
        </select>`;
    return `<div class="question">
      <div class="qhead">
        <div class="qnum">${q.num}</div>
        <div class="qtext">${escapeHtml(q.statement)}${q.select ? `<span class="tag">${escapeHtml(q.select)}</span>` : ''}
          <div class="options">${opts}</div>
        </div>
        ${control}
      </div>
    </div>`;
  }).join('');

  box.querySelectorAll('select').forEach(sel => sel.addEventListener('change', e => {
    if (state.finished) { toast('Finalize/limpe para responder novamente.'); return; }
    state.answers[e.target.dataset.q] = e.target.value;
    updateProgressLabel();
  }));
  box.querySelectorAll('.multi-ctrl').forEach(group => {
    group.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.addEventListener('change', () => {
      if (state.finished) { toast('Finalize/limpe para responder novamente.'); return; }
      const vals = [...group.querySelectorAll('input[type="checkbox"]:checked')].map(i => i.value);
      if (vals.length > 2) { cb.checked = false; toast('Esta questão permite no máximo 2 alternativas.'); return; }
      state.answers[group.dataset.q] = vals.sort().join(',');
      updateProgressLabel();
    }));
  });

  updateProgressLabel();
  $('#resultCard').style.display = 'none';
  $('#reviewCard').classList.add('hidden');
  $('#btnFinish').classList.add('hidden');
  $('#btnStart').classList.remove('hidden');
  state.startedAt = null;
  state.finished = false;
  $('#timer').textContent = '60:00';
  $('#timer').classList.remove('warning');
}

function renderExamKeepStart() {
  const box = $('#questions');
  box.querySelectorAll('select').forEach(s => { s.value = ''; });
  updateProgressLabel();
}

function updateTimer() {
  if (!state.startedAt || state.finished) return;
  const elapsed = (Date.now() - state.startedAt) / 60000;
  const remaining = Math.max(0, 60 - elapsed);
  const mm = Math.floor(remaining);
  const ss = Math.floor((remaining - mm) * 60);
  $('#timer').textContent = `${String(mm).padStart(2,'0')}:${String(ss).padStart(2,'0')}`;
  $('#timer').classList.toggle('warning', remaining <= 10);
  if (remaining <= 0) {
    clearInterval(state.timerId);
    toast('Tempo esgotado! Finalize a prova.');
  }
}

function finishExam() {
  if (!state.startedAt) { toast('Inicie a prova primeiro.'); return; }
  clearInterval(state.timerId);
  state.finished = true;
  document.querySelectorAll('#questions select,#questions input[type=\"checkbox\"]').forEach(el=>el.disabled=true);
  const qs = currentQuestions();
  const correct = qs.filter(q => normAnswers(state.answers[q.id]) === normAnswers(q.answer)).length;
  const pct = Math.round((correct / qs.length) * 1000) / 10;
  const passed = correct >= 26;
  const mistakes = qs.filter(q => normAnswers(state.answers[q.id]) !== normAnswers(q.answer)).map(q => ({
    num: q.num,
    questionId: q.id,
    statement: q.statement,
    options: q.options,
    yours: (state.answers[q.id] || '').toUpperCase() || '—',
    correct: (q.answer || '').toUpperCase()
  }));
  state.progress[state.exam] = {
    correct, total: qs.length, pct, passed,
    answered: answeredCount(),
    finishedAt: new Date().toISOString(),
    elapsedMin: Math.round((Date.now() - state.startedAt) / 60000 * 10) / 10,
    answers: { ...state.answers },
    mistakes
  };
  renderReview(mistakes);
  saveProgress().then(renderDashboard);
  $('#resultCard').style.display = 'block';
  $('#finalResult').textContent = passed ? `APROVADO — ${pct}%` : `REPROVADO — ${pct}%`;
  $('#finalResult').className = 'big-result ' + (passed ? 'pass' : 'fail');
  $('#finalDetails').textContent = `${correct}/40 acertos • Respondidas: ${answeredCount()} • Tempo: ${state.progress[state.exam].elapsedMin} min • Corte: 26/40 (65%)`;
  $('#btnFinish').classList.add('hidden');
  toast(passed ? 'Parabéns! Você passou.' : 'Continue estudando: revise flashcards e resumos.');
}

function clearExam() {
  clearInterval(state.timerId);
  state.answers = {};
  state.startedAt = null;
  state.finished = false;
  renderExam();
  toast('Respostas limpas.');
}

function renderReview(mistakes) {
  const list = $('#reviewList');
  const card = $('#reviewCard');
  if (!mistakes || !mistakes.length) {
    list.innerHTML = '<div class="muted">Você não errou nenhuma questão neste simulado. Excelente!</div>';
  } else {
    list.innerHTML = mistakes.map(m => {
      const split = v => String(v || '').toUpperCase().split(',').map(x => x.trim()).filter(Boolean);
      const yoursSet = split(m.yours);
      const correctSet = split(m.correct);
      const opts = Object.entries(m.options || {}).map(([l, text]) => {
        const L = l.toUpperCase();
        const cls = correctSet.includes(L) ? 'right' : (yoursSet.includes(L) ? 'wrong' : '');
        return `<div class="opt ${cls}"><b class="${cls}">${L})</b> ${escapeHtml(text)}</div>`;
      }).join('');
      return `<div class="review-item">
        <div class="rq">${m.num}. ${escapeHtml(m.statement)}</div>
        <div class="meta">
          <span class="wrong">Sua resposta: ${escapeHtml(m.yours)}</span>
          <span class="right">Correta: ${escapeHtml(m.correct)}</span>
        </div>
        <div class="options">${opts}</div>
      </div>`;
    }).join('');
  }
  card.classList.add('hidden');
}

function renderDashboard() {
  const p = state.progress || {};
  const done = ['A','B'].filter(k => p[k]);
  const pcts = done.map(k => p[k].pct);
  const avg = pcts.length ? pcts.reduce((a,b)=>a+b,0)/pcts.length : 0;
  const best = pcts.length ? Math.max(...pcts) : 0;
  $('#statMedia').innerHTML = `${avg.toFixed(1)}<small>%</small>`;
  $('#statBest').innerHTML = `${best.toFixed(1)}<small>%</small>`;
  $('#statCount').textContent = done.length;
  $('#barMedia').style.width = avg + '%';
  $('#barBest').style.width = best + '%';
  let chance = '—', label = 'Faça um simulado';
  if (done.length) {
    if (avg >= 80) { chance = 'ALTA'; label = 'Publique-se: mantenha o ritmo'; }
    else if (avg >= 70) { chance = 'BOA'; label = 'Revise os pontos fracos'; }
    else if (avg >= 65) { chance = 'MÉDIA'; label = 'Margem estreita: reforce'; }
    else { chance = 'BAIXA'; label = 'Estude mais antes da prova'; }
  }
  $('#statChance').textContent = chance;
  $('#statChanceLabel').textContent = label;
  $('#dashRows').innerHTML = ['A','B'].map(k => {
    const x = p[k];
    if (!x) return `<tr><td style="padding:8px">Simulado ${k}</td><td style="text-align:center">—</td><td style="text-align:center">—</td><td style="text-align:center" class="muted">Não feito</td></tr>`;
    return `<tr><td style="padding:8px">Simulado ${k}</td><td style="text-align:center">${x.correct}/40</td><td style="text-align:center">${x.pct}%</td><td style="text-align:center" class="${x.passed?'pass':'fail'}">${x.passed?'APROVADO':'REPROVADO'}</td></tr>`;
  }).join('');
}

function renderFlashcard() {
  const cards = state.data.flashcards || [];
  if (!cards.length) return;
  state.fcIndex = Math.max(0, Math.min(state.fcIndex, cards.length - 1));
  const c = cards[state.fcIndex];
  $('#fcCategory').textContent = c.category;
  $('#fcFront').textContent = c.front;
  $('#fcBack').textContent = state.fcAnswerVisible ? c.back : 'Clique em “Mostrar resposta” para revelar.';
  const status = state.progress.flashcards || {};
  const seen = Object.keys(status).length;
  $('#fcStats').innerHTML = `${seen}<small>/ ${cards.length} vistos</small>`;
  $('#fcBar').style.width = (seen / cards.length * 100) + '%';
}

function renderSummary() {
  $$('.exam-tabs [data-sum]').forEach(b => b.classList.toggle('active', b.dataset.sum === state.summary));
  const txt = state.data.summaries?.[state.summary] || 'Texto não disponível.';
  $('#summaryText').textContent = txt.slice(0, 50000);
}

const STATIC = !window.location.protocol.startsWith('http') || location.hostname.endsWith('github.io');
const LS_KEY = 'ctfl-progress';

async function loadData() {
  if (!STATIC) {
    try { return await api('/api/data'); } catch (e) { /* fallback below */ }
  }
  const r = await fetch('data/ctfl-data.json');
  if (!r.ok) throw new Error(' Não foi possível carregar a base de questões.');
  return r.json();
}

async function loadProgress() {
  if (!STATIC) {
    try { return await api('/api/progress'); } catch (e) { /* fallback below */ }
  }
  try { return JSON.parse(localStorage.getItem(LS_KEY) || '{}'); }
  catch (e) { return {}; }
}

async function saveProgress(progress = state.progress) {
  if (!STATIC) return api('/api/progress', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(progress)
  });
  localStorage.setItem(LS_KEY, JSON.stringify(progress));
}

async function resetProgress() {
  if (!STATIC) return api('/api/reset', { method: 'POST' });
  localStorage.removeItem(LS_KEY);
}

async function init() {
  [state.data, state.progress] = await Promise.all([loadData(), loadProgress()]);
  $$('.nav button').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
  $$('.exam-tabs [data-exam]').forEach(b => b.addEventListener('click', () => {
    state.exam = b.dataset.exam;
    const saved = state.progress[state.exam];
    state.answers = {};
    renderExam();
    if (saved) toast(`Último resultado: ${saved.pct}%`);
  }));
  $$('.exam-tabs [data-sum]').forEach(b => b.addEventListener('click', () => { state.summary = b.dataset.sum; renderSummary(); }));

  $('#btnStart').addEventListener('click', startExam);
  $('#btnFinish').addEventListener('click', finishExam);
  $('#btnClear').addEventListener('click', clearExam);
  $('#btnReview').addEventListener('click', () => {
    const card = $('#reviewCard');
    card.classList.toggle('hidden');
    if (!card.classList.contains('hidden')) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  $('#btnExportOds').addEventListener('click', async () => {
    try {
      let blob;
      if (STATIC) {
        const payload = await import('./report-browser.js');
        blob = payload.buildOdsBlob(state.exam, state.data, state.progress[state.exam] || {});
      } else {
        const r = await fetch('/api/export/ods', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ exam: state.exam })
        });
        if (!r.ok) throw new Error('Falha ao exportar');
        blob = await r.blob();
      }
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `Relatorio_Gabarito_${state.exam}.ods`;
      a.click();
      URL.revokeObjectURL(a.href);
      toast('Relatório ODS exportado.');
    } catch (e) { toast('Erro ao exportar ODS.'); }
  });
  $('#btnExportCobol').addEventListener('click', () => {
    if (STATIC) {
      import('./report-browser.js').then(m => m.downloadText(m.buildCobol(state.exam, state.data, state.progress[state.exam] || {}), `Relatorio_Gabarito_${state.exam}.cob`));
    } else {
      window.location.href = `/api/export/cobol?exam=${state.exam}`;
    }
    toast('Relatório COBOL gerado.');
  });
  $('#btnExportRpt').addEventListener('click', () => {
    if (STATIC) {
      import('./report-browser.js').then(m => m.downloadText(m.buildTxt(state.exam, state.data, state.progress[state.exam] || {}), `Relatorio_Gabarito_${state.exam}.rpt`));
    } else {
      window.location.href = `/api/export/rpt?exam=${state.exam}`;
    }
    toast('Listagem COBOL gerada.');
  });
  $('#btnReset').addEventListener('click', async () => { await resetProgress(); state.progress = {}; state.answers = {}; renderExam(); renderDashboard(); renderFlashcard(); $('#reviewCard').classList.add('hidden'); toast('Progresso zerado.'); });

  $('#fcToggle').addEventListener('click', () => { state.fcAnswerVisible = !state.fcAnswerVisible; renderFlashcard(); });
  $('#fcKnow').addEventListener('click', async () => { state.progress.flashcards = state.progress.flashcards || {}; state.progress.flashcards[state.data.flashcards[state.fcIndex].id] = 'sei'; await saveProgress(); renderFlashcard(); nextCard(); toast('Marcado como SEI.'); });
  $('#fcReview').addEventListener('click', async () => { state.progress.flashcards = state.progress.flashcards || {}; state.progress.flashcards[state.data.flashcards[state.fcIndex].id] = 'rever'; await saveProgress(); renderFlashcard(); nextCard(); toast('Marcado para REVER.'); });
  $('#fcNext').addEventListener('click', () => nextCard());
  $('#fcPrev').addEventListener('click', () => { state.fcIndex = (state.fcIndex - 1 + state.data.flashcards.length) % state.data.flashcards.length; state.fcAnswerVisible = false; renderFlashcard(); });
  $('#fcRandom').addEventListener('click', () => { state.fcIndex = Math.floor(Math.random() * state.data.flashcards.length); state.fcAnswerVisible = false; renderFlashcard(); });

  renderExam();
  renderDashboard();
  setView('dashboard');
}

function nextCard() {
  state.fcIndex = (state.fcIndex + 1) % state.data.flashcards.length;
  state.fcAnswerVisible = false;
  renderFlashcard();
}

init().catch(e => { console.error(e); toast('Erro ao carregar dados. Rode: npm run export'); });
