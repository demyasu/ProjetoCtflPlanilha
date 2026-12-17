const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const BASE = __dirname;
const TMP = path.join(BASE, 'data', 'raw');
const PDFTOTEXT = 'C:\\Program Files\\Git\\mingw64\\bin\\pdftotext.exe';

fs.mkdirSync(TMP, { recursive: true });

function extract(pdf, out, mode) {
  const src = path.join(BASE, pdf);
  const dst = path.join(TMP, out);
  if (!fs.existsSync(src)) throw new Error('PDF não encontrado: ' + src);
  execFileSync(PDFTOTEXT, [mode, src, dst]);
  return fs.readFileSync(dst, 'latin1');
}

const norm = s => s.replace(/\s+/g, ' ').trim();

function parseAnswers(txt) {
  const out = {};
  for (const line of txt.split(/\r?\n/)) {
    const re = /(?<!\d)(\d{1,2})\s+([a-e](?:\s*,\s*[a-e])?|um)\s+FL-/gi;
    let m;
    while ((m = re.exec(line))) {
      const q = parseInt(m[1], 10);
      let a = m[2].replace(/\s/g, '').toLowerCase();
      if (a === 'um') a = 'a';
      if (q >= 1 && q <= 60 && !out[q]) out[q] = a;
    }
  }
  return out;
}

function parseQuestions(txt) {
  txt = txt.split(/\r?\n/).filter(line => {
    if (/Versão\s+1\.7/i.test(line) && /Página\s+\d+\s+de\s+\d+/i.test(line)) return false;
    if (/Conselho Internacional de Qualifica/i.test(line)) return false;
    if (/^Software\s*$/.test(line.trim())) return false;
    if (/^Certified Tester,? Foundation Level\s*$/i.test(line.trim())) return false;
    if (/^Set [AB]\s*$/i.test(line.trim())) return false;
    if (/^Exemplo de Exame . Questões\s*$/i.test(line.trim())) return false;
    return true;
  }).join('\n');

  const parts = txt.split(/\n(?=Questão\s+\d+\s+\()/i);
  const out = {};
  for (const part of parts) {
    const m = part.match(/Questão\s+(\d+)\s+\((\d+)\s+pontos?\)/i);
    if (!m) continue;
    const num = parseInt(m[1], 10);
    const points = parseInt(m[2], 10);
    let body = part.slice(m.index + m[0].length).trim();
    const sel = body.match(/(Selecione\s+(?:UMA|DUAS|TRÊS)\s+opção[^.]*\.|Select\s+(?:ONE|TWO)[^.]*\.?)/i);
    const select = sel ? sel[1].trim() : '';
    if (sel) body = body.slice(0, sel.index).trim();
    const optRe = /(?:^|\n)\s*([a-e])\)\s+/gi;
    const matches = [...body.matchAll(optRe)];
    if (!matches.length) {
      out[num] = { num, points, statement: norm(body), options: {}, select };
      continue;
    }
    const statement = norm(body.slice(0, matches[0].index));
    const options = {};
    matches.forEach((mm, i) => {
      const letter = mm[1].toLowerCase();
      const start = mm.index + mm[0].length;
      const end = i + 1 < matches.length ? matches[i + 1].index : body.length;
      options[letter] = norm(body.slice(start, end));
    });
    out[num] = { num, points, statement, options, select };
  }
  return out;
}

function buildExam(set) {
  const qtxt = extract(`exame_sample_ctfl_${set}_1.7br_questions.pdf`, `${set}_q.txt`, '-layout');
  const atxt = extract(`exame_sample_ctfl_${set}_1.7br_answers.pdf`, `${set}_a.txt`, '-raw');
  const questions = parseQuestions(qtxt);
  const answers = parseAnswers(atxt);
  return Array.from({ length: 40 }, (_, i) => {
    const n = i + 1;
    const q = questions[n] || { num: n, points: 1, statement: 'Questão não extraída corretamente.', options: {}, select: '' };
    return { id: `${set}-${n}`, set, num: n, points: q.points, statement: q.statement, options: q.options, select: q.select, answer: answers[n] || '' };
  });
}

const flashcardsRaw = [
  ['Fundamentos','O que é teste de software?','Conjunto de atividades para descobrir defeitos e avaliar a qualidade de objetos de teste, reduzindo riscos e aumentando confiança.'],
  ['Fundamentos','Erro, defeito e falha','Erro: engano humano. Defeito: imperfeição no produto de trabalho. Falha: comportamento incorreto observado em execução.'],
  ['Fundamentos','7 princípios (1-3)','1) Teste mostra presença, não ausência de defeitos. 2) Teste exaustivo é impossível. 3) Teste antecipado economiza tempo/custo.'],
  ['Fundamentos','7 princípios (4-7)','4) Defeitos se agrupam. 5) Testes se desgastam. 6) Teste depende do contexto. 7) Falácia da ausência de defeitos.'],
  ['SDLC','Níveis de teste','Componente, integração de componentes, sistema, integração de sistemas e aceite.'],
  ['SDLC','TDD, ATDD e BDD','TDD: teste antes do código. ATDD: critérios de aceite antes do desenvolvimento. BDD: cenários Given/When/Then.'],
  ['Estático','Teste estático','Avaliação de produtos de trabalho sem executar o código: revisões e análise estática.'],
  ['Estático','Tipos de revisão','Informal, walkthrough, revisão técnica e inspeção.'],
  ['Projeto','Particionamento de equivalência','Divide dados em partições válidas/inválidas com comportamento equivalente; testa cada partição ao menos uma vez.'],
  ['Projeto','Análise de valor limite','Testa limites das partições ordenadas: mínimo, mínimo±1, máximo, máximo±1.'],
  ['Projeto','Tabela de decisão','Modela combinações de condições e ações; útil para regras de negócio complexas.'],
  ['Projeto','Transição de estado','Modela estados e transições válidas e inválidas.'],
  ['Branca','Cobertura de instrução','Percentual de instruções executadas. 100% de instrução não garante 100% de decisão.'],
  ['Branca','Cobertura de decisão','Percentual de resultados verdadeiro/falso das decisões exercitados.'],
  ['Gestão','Risco de produto x projeto','Produto: falha em atender necessidades. Projeto: atraso, recursos, habilidades, problemas de execução.'],
  ['Gestão','Critérios de entrada e saída','Entrada = condições para iniciar; Saída = condições para concluir (DoR e DoD).'],
  ['Gestão','Pirâmide de testes','Muitos testes de unidade, menos de integração, poucos de interface/E2E.'],
  ['Gestão','Quadrantes de teste','Q1/Q2 suportam o time; Q3/Q4 criticam o produto; eixo negócio x tecnologia.'],
  ['Defeitos','Relatório de defeito','ID, título, passos, esperado x atual, severidade, prioridade, ambiente e evidências.'],
  ['Ferramentas','Benefícios da automação','Repetição consistente, execução rápida, melhor regressão e feedback em CI.'],
  ['Prova','Regra de aprovação CTFL','40 questões, 60 minutos (75 não nativo), aprovação com 65% = 26 acertos.'],
  ['Prova','Estratégia de prova','Leia com calma, elimine opções erradas, atenção em “duas opções”, gerencie ~1,5 min por questão.']
];

const data = {
  generatedAt: new Date().toISOString(),
  exams: { A: buildExam('A'), B: buildExam('B') },
  flashcards: flashcardsRaw.map(([category, front, back], i) => ({ id: i + 1, category, front, back })),
  summaries: {
    syllabus: extract('syllabus_ctfl_4.0br.pdf', 'syllabus.txt', '-layout').slice(0, 120000),
    resumao: extract('Resumão CTFL - Thiago Andrade.pdf', 'resumao.txt', '-layout').slice(0, 120000)
  }
};

const dir = path.join(BASE, 'data');
fs.mkdirSync(dir, { recursive: true });
fs.writeFileSync(path.join(dir, 'ctfl-data.json'), JSON.stringify(data, null, 2), 'utf8');
console.log('Dados exportados:', path.join(dir, 'ctfl-data.json'));
console.log('Questões:', data.exams.A.length, data.exams.B.length, 'Flashcards:', data.flashcards.length);
