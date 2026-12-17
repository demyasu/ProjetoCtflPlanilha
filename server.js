const http = require('http');
const fs = require('fs');
const path = require('path');
const report = require('./lib/report');

const PORT = process.env.PORT || 3000;
const ROOT = __dirname;
const PUBLIC = path.join(ROOT, 'public');
const DATA_FILE = path.join(ROOT, 'data', 'ctfl-data.json');
const PROGRESS_FILE = path.join(ROOT, 'data', 'progress.json');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon'
};

function json(res, status, value) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(value));
}

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; }
}

function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(value, null, 2), 'utf8');
}

function serveStatic(req, res, pathname) {
  let rel = pathname === '/' ? '/index.html' : pathname;
  let full = path.join(PUBLIC, decodeURIComponent(rel).replace(/^\/+/, ''));
  if (!full.startsWith(PUBLIC)) { res.writeHead(403); return res.end('Forbidden'); }
  if (!fs.existsSync(full) || fs.statSync(full).isDirectory()) full = path.join(PUBLIC, 'index.html');
  const ext = path.extname(full).toLowerCase();
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  const stream = fs.createReadStream(full);
  stream.on('error', () => { if (!res.headersSent) res.writeHead(500); res.end('Erro interno'); });
  stream.pipe(res);
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  const p = url.pathname;

  if (p === '/api/data' && req.method === 'GET') {
    return json(res, 200, readJson(DATA_FILE, { exams: {}, flashcards: [], summaries: {} }));
  }

  if (p === '/api/progress' && req.method === 'GET') {
    return json(res, 200, readJson(PROGRESS_FILE, {}));
  }

  if (p === '/api/progress' && req.method === 'POST') {
    let body = '';
    req.on('data', c => body += c);
    req.on('end', () => {
      try {
        const payload = JSON.parse(body || '{}');
        const current = readJson(PROGRESS_FILE, {});
        const next = { ...current, ...payload, updatedAt: new Date().toISOString() };
        writeJson(PROGRESS_FILE, next);
        json(res, 200, next);
      } catch (e) {
        json(res, 400, { error: 'JSON inválido' });
      }
    });
    return;
  }

  if (p === '/api/reset' && req.method === 'POST') {
    writeJson(PROGRESS_FILE, {});
    return json(res, 200, { ok: true });
  }

  if (p === '/api/export/ods' && req.method === 'POST') {
    let body = '';
    req.on('data', c => body += c);
    req.on('end', () => {
      try {
        const payload = JSON.parse(body || '{}');
        const exam = payload.exam === 'B' ? 'B' : 'A';
        const data = readJson(DATA_FILE, { exams: {} });
        const progress = readJson(PROGRESS_FILE, {});
        const buf = report.buildOdsReport(exam, data, progress);
        res.writeHead(200, {
          'Content-Type': 'application/vnd.oasis.opendocument.spreadsheet',
          'Content-Disposition': `attachment; filename="Relatorio_Gabarito_${exam}.ods"`,
          'Content-Length': buf.length
        });
        res.end(buf);
      } catch (e) {
        json(res, 500, { error: 'Erro ao gerar ODS: ' + e.message });
      }
    });
    return;
  }

  if (p.startsWith('/api/export/') && req.method === 'GET') {
    const kind = p.split('/').pop();
    const exam = url.searchParams.get('exam') === 'B' ? 'B' : 'A';
    const data = readJson(DATA_FILE, { exams: {} });
    const progress = readJson(PROGRESS_FILE, {});
    if (kind === 'cobol') {
      const text = report.buildCobolReport(exam, data, progress);
      res.writeHead(200, {
        'Content-Type': 'text/plain; charset=utf-8',
        'Content-Disposition': `attachment; filename="Relatorio_Gabarito_${exam}.cob"`
      });
      return res.end(text);
    }
    if (kind === 'rpt') {
      const text = report.buildTxtReport(exam, data, progress);
      res.writeHead(200, {
        'Content-Type': 'text/plain; charset=utf-8',
        'Content-Disposition': `attachment; filename="Relatorio_Gabarito_${exam}.rpt"`
      });
      return res.end(text);
    }
    return json(res, 404, { error: 'Tipo de exportação inválido' });
  }

  serveStatic(req, res, p);
});

server.listen(PORT, () => {
  console.log(`CTFL Treino NodeJS rodando em http://localhost:${PORT}`);
});
