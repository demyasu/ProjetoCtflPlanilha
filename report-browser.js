function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;'
  }[c]));
}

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
function u16(n){ const b=new Uint8Array(2); new DataView(b.buffer).setUint16(0,n,true); return b; }
function u32(n){ const b=new Uint8Array(4); new DataView(b.buffer).setUint32(0,n>>>0,true); return b; }
function cat(arrs){ const len=arrs.reduce((a,b)=>a+b.length,0); const out=new Uint8Array(len); let o=0; for(const a of arrs){ out.set(a,o); o+=a.length; } return out; }
function str(s){ return new TextEncoder().encode(s); }

function makeZip(files) {
  const parts = []; const central = []; let offset = 0;
  const now = new Date();
  const time = (now.getHours()<<11)|(now.getMinutes()<<5)|Math.floor(now.getSeconds()/2);
  const date = ((now.getFullYear()-1980)<<9)|((now.getMonth()+1)<<5)|now.getDate();
  for (const f of files) {
    const name = str(f.name);
    const data = str(f.data);
    const crc = crc32(data);
    const local = cat([u32(0x04034b50),u16(20),u16(0),u16(0),u16(time),u16(date),u32(crc),u32(data.length),u32(data.length),u16(name.length),u16(0),name,data]);
    parts.push(local);
    const cd = cat([u32(0x02014b50),u16(20),u16(20),u16(0),u16(0),u16(time),u16(date),u32(crc),u32(data.length),u32(data.length),u16(name.length),u16(0),u16(0),u16(0),u16(0),u32(0),u32(offset),name]);
    central.push(cd);
    offset += local.length;
  }
  const cdBlob = cat(central);
  const eocd = cat([u32(0x06054b50),u16(0),u16(0),u16(files.length),u16(files.length),u32(cdBlob.length),u32(offset),u16(0)]);
  return cat([...parts, cdBlob, eocd]);
}

function cell(v) {
  if (typeof v === 'number' && isFinite(v)) return `<table:table-cell office:value-type="float" office:value="${v}"><text:p>${v}</text:p></table:table-cell>`;
  return `<table:table-cell office:value-type="string"><text:p>${esc(v)}</text:p></table:table-cell>`;
}
function sheet(name, rows, widths) {
  const cols = widths.map(w => `<table:table-column table:style-name="co1" table:column-width="${w}cm"/>`).join('');
  const body = rows.map(r => `<table:table-row>${r.map(cell).join('')}</table:table-row>`).join('');
  return `<table:table table:name="${esc(name)}" table:style-name="ta1">${cols}${body}</table:table>`;
}

function buildRows(examKey, data, p) {
  const qs = (data.exams && data.exams[examKey]) || [];
  const answers = (p && p.answers) || {};
  const rows = [];
  rows.push(['RELATORIO DE GABARITO - SIMULADO ' + examKey]);
  rows.push(['Gerado em', new Date().toLocaleString('pt-BR')]);
  rows.push(['Acertos', (p && p.correct) ?? 0, 'de', qs.length]);
  rows.push(['Percentual', ((p && p.pct) ?? 0) + '%']);
  rows.push(['Status', (p && p.passed) ? 'APROVADO' : 'REPROVADO']);
  rows.push(['Tempo (min)', (p && p.elapsedMin) ?? 0]);
  rows.push([]);
  rows.push(['N','SUA RESP','CORRETA','RESULTADO','ENUNCIADO','OPCAO CORRETA']);
  for (const q of qs) {
    const yours = (answers[q.id] || '').toUpperCase() || '—';
    const correct = (q.answer || '').toUpperCase();
    const norm = s => String(s||'').toLowerCase().replace(/[\s,]/g,'');
    const ok = norm(answers[q.id]) === norm(q.answer);
    rows.push([q.num, yours, correct, ok ? 'ACERTO' : 'ERRO', q.statement, (correct !== '—' && q.options[correct.toLowerCase().split(',')[0]]) || '']);
  }
  return rows;
}

export function buildOdsBlob(examKey, data, progress) {
  const rows = buildRows(examKey, data, progress);
  const content = `<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2">
 <office:automatic-styles>
  <style:style style:name="co1" style:family="table-column"><style:table-column-properties fo:break-before="auto"/></style:style>
  <style:style style:name="ta1" style:family="table" style:master-page-name="Default"><style:table-properties table:display="true" style:writing-mode="lr-tb"/></style:style>
 </office:automatic-styles>
 <office:body><office:spreadsheet>${sheet('Relatorio', rows, [1.5,2.5,2.5,2.8,14,12])}</office:spreadsheet></office:body>
</office:document-content>`;
  const styles = `<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2">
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
  const zip = makeZip([
    { name: 'mimetype', data: 'application/vnd.oasis.opendocument.spreadsheet' },
    { name: 'content.xml', data: content },
    { name: 'styles.xml', data: styles },
    { name: 'meta.xml', data: meta },
    { name: 'META-INF/manifest.xml', data: manifest }
  ]);
  return new Blob([zip], { type: 'application/vnd.oasis.opendocument.spreadsheet' });
}

function wrap(text, width) {
  const words = String(text || '').split(/\s+/);
  const lines = []; let line = '';
  for (const w of words) {
    if ((line + ' ' + w).trim().length <= width) line = (line + ' ' + w).trim();
    else { if (line) lines.push(line); line = w; }
  }
  if (line) lines.push(line);
  return lines.length ? lines : [''];
}
function cobolString(s){ return String(s||'').replace(/"/g,'""'); }

export function buildCobol(examKey, data, progress) {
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
    else text = cells.slice(0,4).join('  ') + '  ' + (cells[4] || '');
    for (const part of wrap(text, 72)) lines.push('    DISPLAY "' + cobolString(part) + '".');
    if (i >= 7 && cells[5]) for (const part of wrap('CORRETA: ' + cells[5], 72)) lines.push('        DISPLAY "' + cobolString(part) + '".');
  }
  lines.push('    STOP RUN.');
  return lines.join('\r\n') + '\r\n';
}

export function buildTxt(examKey, data, progress) {
  const rows = buildRows(examKey, data, progress);
  const lines = [];
  lines.push('RELATORIO DE GABARITO - SIMULADO ' + examKey);
  lines.push('GERADO EM: ' + new Date().toLocaleString('pt-BR'));
  lines.push('ACERTOS: ' + String(rows[2][1] || 0).padStart(2,'0') + '/40   PERCENTUAL: ' + rows[3][1] + '   STATUS: ' + rows[4][1]);
  lines.push('TEMPO: ' + (rows[5][1] || 0) + ' MIN');
  lines.push('-'.repeat(78));
  lines.push('Q    SUA  COR  SITUACAO  ENUNCIADO');
  lines.push('-'.repeat(78));
  for (let i = 7; i < rows.length; i++) {
    const r = rows[i].map(c => String(c == null ? '' : c));
    const prefix = r[0].padStart(2,'0') + '   ' + r[1].padEnd(3).slice(0,3) + '  ' + r[2].padEnd(3).slice(0,3) + '  ' + r[3].padEnd(8).slice(0,8) + '  ';
    for (const part of wrap(r[4], 78 - prefix.length)) lines.push(prefix + part);
    if (r[5]) for (const part of wrap('OPCAO CORRETA: ' + r[5], 74)) lines.push('      ' + part);
    lines.push('');
  }
  lines.push('-'.repeat(78));
  lines.push('FIM DO RELATORIO');
  return lines.join('\r\n') + '\r\n';
}

export function downloadText(text, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
}
