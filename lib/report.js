const zlib = require('zlib');

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;'
  }[c]));
}

// ---------- ZIP writer (no external dependency) ----------
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
    t[n] = c >>> 0;
  }
  return t;
})();

function crc32(buf) {
  let c = 0xFFFFFFFF;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

function dosDateTime(d) {
  const time = (d.getHours() << 11) | (d.getMinutes() << 5) | (Math.floor(d.getSeconds() / 2));
  const date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
  return { time, date };
}

function createZip(files) {
  const parts = [];
  const central = [];
  let offset = 0;
  const now = new Date();
  const { time, date } = dosDateTime(now);

  for (const file of files) {
    const name = Buffer.from(file.name, 'utf8');
    const raw = Buffer.isBuffer(file.data) ? file.data : Buffer.from(file.data, 'utf8');
    const comp = zlib.deflateRawSync(raw, { level: 6 });
    const crc = crc32(raw);
    const method = 8;

    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(0, 6);
    local.writeUInt16LE(method, 8);
    local.writeUInt16LE(time, 10);
    local.writeUInt16LE(date, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(comp.length, 18);
    local.writeUInt32LE(raw.length, 22);
    local.writeUInt16LE(name.length, 26);
    local.writeUInt16LE(0, 28);

    parts.push(local, name, comp);

    const cd = Buffer.alloc(46);
    cd.writeUInt32LE(0x02014b50, 0);
    cd.writeUInt16LE(20, 4);
    cd.writeUInt16LE(20, 6);
    cd.writeUInt16LE(0, 8);
    cd.writeUInt16LE(method, 10);
    cd.writeUInt16LE(time, 12);
    cd.writeUInt16LE(date, 14);
    cd.writeUInt32LE(crc, 16);
    cd.writeUInt32LE(comp.length, 20);
    cd.writeUInt32LE(raw.length, 24);
    cd.writeUInt16LE(name.length, 28);
    cd.writeUInt16LE(0, 30);
    cd.writeUInt16LE(0, 32);
    cd.writeUInt16LE(0, 34);
    cd.writeUInt16LE(0, 36);
    cd.writeUInt32LE(0, 38);
    cd.writeUInt32LE(offset, 42);
    central.push(cd, name);

    offset += local.length + name.length + comp.length;
  }

  const cdSize = central.reduce((a, b) => a + b.length, 0);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(files.length, 8);
  eocd.writeUInt16LE(files.length, 10);
  eocd.writeUInt32LE(cdSize, 12);
  eocd.writeUInt32LE(offset, 16);
  eocd.writeUInt16LE(0, 20);

  return Buffer.concat([...parts, ...central, eocd]);
}

// ---------- ODS builder ----------
function odsCell(value, style = 'Default') {
  if (typeof value === 'number' && isFinite(value)) {
    return `<table:table-cell table:style-name="${style}" office:value-type="float" office:value="${value}"><text:p>${value}</text:p></table:table-cell>`;
  }
  return `<table:table-cell table:style-name="${style}" office:value-type="string"><text:p>${esc(value)}</text:p></table:table-cell>`;
}

function odsSheet(name, rows, widths) {
  const cols = widths.map(w => `<table:table-column table:style-name="co1" table:column-width="${w}cm"/>`).join('');
  const body = rows.map(r => `<table:table-row>${r.map(c => odsCell(c)).join('')}</table:table-row>`).join('');
  return `<table:table table:name="${esc(name)}" table:style-name="ta1">${cols}${body}</table:table>`;
}

function createOds(sheets) {
  const styles = `
  <style:style style:name="co1" style:family="table-column"><style:table-column-properties fo:break-before="auto"/></style:style>
  <style:style style:name="ta1" style:family="table" style:master-page-name="Default"><style:table-properties table:display="true" style:writing-mode="lr-tb"/></style:style>`;
  const content = `<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 office:version="1.2">
 <office:automatic-styles>${styles}</office:automatic-styles>
 <office:body><office:spreadsheet>${sheets.map(s => odsSheet(s.name, s.rows, s.widths)).join('')}</office:spreadsheet></office:body>
</office:document-content>`;
  const stylesXml = `<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 office:version="1.2">
 <office:styles><style:default-style style:family="table-cell"><style:text-properties fo:font-size="10pt" style:font-name="Arial"/></style:default-style></office:styles>
 <office:automatic-styles><style:page-layout style:name="pm1"><style:page-layout-properties style:writing-mode="lr-tb"/></style:page-layout></office:automatic-styles>
 <office:master-styles><style:master-page style:name="Default" style:page-layout-name="pm1"/></office:master-styles>
</office:document-styles>`;
  const manifest = `<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
 <manifest:file-entry manifest:full-path="/" manifest:version="1.2" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
 <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>
</manifest:manifest>`;
  const meta = `<?xml version="1.0" encoding="UTF-8"?>
<office:document-meta xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" xmlns:dc="http://purl.org/dc/elements/1.1/" office:version="1.2">
 <office:meta><dc:title>Relatorio de Gabarito CTFL</dc:title></office:meta>
</office:document-meta>`;

  return createZip([
    { name: 'mimetype', data: 'application/vnd.oasis.opendocument.spreadsheet' },
    { name: 'content.xml', data: content },
    { name: 'styles.xml', data: stylesXml },
    { name: 'meta.xml', data: meta },
    { name: 'META-INF/manifest.xml', data: manifest }
  ]);
}

// ---------- Report data ----------
function normalize(s) { return String(s || '').toLowerCase().replace(/[\s,]/g, ''); }

function buildRows(examKey, data, progress) {
  const qs = data.exams[examKey] || [];
  const p = progress[examKey] || {};
  const answers = p.answers || {};
  const rows = [];
  rows.push(['RELATORIO DE GABARITO - SIMULADO ' + examKey]);
  rows.push(['Gerado em', new Date().toLocaleString('pt-BR')]);
  rows.push(['Acertos', p.correct ?? 0, 'de', qs.length]);
  rows.push(['Percentual', (p.pct ?? 0) + '%']);
  rows.push(['Status', p.passed ? 'APROVADO' : 'REPROVADO']);
  rows.push(['Tempo (min)', p.elapsedMin ?? 0]);
  rows.push([]);
  rows.push(['N', 'SUA RESP', 'CORRETA', 'RESULTADO', 'ENUNCIADO', 'OPCAO CORRETA']);
  for (const q of qs) {
    const yours = (answers[q.id] || '').toUpperCase() || '—';
    const correct = (q.answer || '').toUpperCase();
    const ok = normalize(answers[q.id]) === normalize(q.answer);
    rows.push([
      q.num, yours, correct, ok ? 'ACERTO' : 'ERRO',
      q.statement, (correct !== '—' && q.options[correct.toLowerCase()]) || ''
    ]);
  }
  return rows;
}

function buildOdsReport(examKey, data, progress) {
  const rows = buildRows(examKey, data, progress);
  return createOds([
    { name: 'Relatorio', rows, widths: [1.5, 2.5, 2.5, 2.8, 14, 12] }
  ]);
}

function wrap(text, width) {
  const words = String(text || '').split(/\s+/);
  const lines = [];
  let line = '';
  for (const w of words) {
    if ((line + ' ' + w).trim().length <= width) line = (line + ' ' + w).trim();
    else { if (line) lines.push(line); line = w; }
  }
  if (line) lines.push(line);
  return lines.length ? lines : [''];
}

function cobolString(s) {
  return String(s || '').replace(/"/g, '""');
}

function buildCobolReport(examKey, data, progress) {
  const rows = buildRows(examKey, data, progress);
  const lines = [];
  lines.push('IDENTIFICATION DIVISION.');
  lines.push('PROGRAM-ID. GABARITO-' + examKey + '.');
  lines.push('AUTHOR. CTFL UNIVERSE.');
  lines.push('ENVIRONMENT DIVISION.');
  lines.push('DATA DIVISION.');
  lines.push('WORKING-STORAGE SECTION.');
  lines.push('01 WS-LINHA        PIC X(80).');
  lines.push('PROCEDURE DIVISION.');
  for (let i = 0; i < rows.length; i++) {
    const cells = rows[i].map(c => String(c == null ? '' : c));
    let text;
    if (i === 0) text = cells.join(' ');
    else if (i === 6) text = 'N  SUA COR SIT  ENUNCIADO / OPCAO CORRETA';
    else text = cells.slice(0, 4).join('  ') + '  ' + (cells[4] || '');
    for (const part of wrap(text, 72)) {
      lines.push('    DISPLAY "' + cobolString(part) + '".');
    }
    if (i >= 7 && cells[5]) {
      for (const part of wrap('CORRETA: ' + cells[5], 72)) {
        lines.push('    DISPLAY "        ' + cobolString(part) + '".');
      }
    }
  }
  lines.push('    STOP RUN.');
  return lines.join('\r\n') + '\r\n';
}

function buildTxtReport(examKey, data, progress) {
  const rows = buildRows(examKey, data, progress);
  const lines = [];
  lines.push('RELATORIO DE GABARITO - SIMULADO ' + examKey);
  lines.push('GERADO EM: ' + new Date().toLocaleString('pt-BR'));
  lines.push('ACERTOS: ' + String(rows[2][1] || 0).padStart(2, '0') + '/40   PERCENTUAL: ' + rows[3][1] + '   STATUS: ' + rows[4][1]);
  lines.push('TEMPO: ' + (rows[5][1] || 0) + ' MIN');
  lines.push('-'.repeat(78));
  lines.push('Q    SUA  COR  SITUACAO  ENUNCIADO');
  lines.push('-'.repeat(78));
  for (let i = 7; i < rows.length; i++) {
    const r = rows[i].map(c => String(c == null ? '' : c));
    const prefix = r[0].padStart(2, '0') + '   ' + r[1].padEnd(3).slice(0,3) + '  ' + r[2].padEnd(3).slice(0,3) + '  ' + r[3].padEnd(8).slice(0,8) + '  ';
    for (const part of wrap(r[4], 78 - prefix.length)) lines.push(prefix + part);
    if (r[5]) for (const part of wrap('OPCAO CORRETA: ' + r[5], 74)) lines.push('      ' + part);
    lines.push('');
  }
  lines.push('-'.repeat(78));
  lines.push('FIM DO RELATORIO');
  return lines.join('\r\n') + '\r\n';
}

module.exports = { createOds, buildOdsReport, buildCobolReport, buildTxtReport };
