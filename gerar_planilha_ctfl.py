import os, re, zipfile, html, subprocess
from datetime import datetime

BASE = r'D:\ProjetoCtflPlanilha'
OUT_TXT = r'C:\Users\pcyas\AppData\Local\Temp\opencode\ctfl'
PDFTOTEXT = r'C:\Program Files\Git\mingw64\bin\pdftotext.exe'

def extract():
    os.makedirs(OUT_TXT, exist_ok=True)
    files = [
        ('exame_sample_ctfl_A_1.7br_questions.pdf','A_q_layout.txt','-layout'),
        ('exame_sample_ctfl_A_1.7br_answers.pdf','A_a_raw.txt','-raw'),
        ('exame_sample_ctfl_B_1.7br_questions.pdf','B_q_layout.txt','-layout'),
        ('exame_sample_ctfl_B_1.7br_answers.pdf','B_a_raw.txt','-raw'),
        ('syllabus_ctfl_4.0br.pdf','syllabus.txt','-layout'),
        ('Resumão CTFL - Thiago Andrade.pdf','resumao.txt','-layout'),
    ]
    for pdf, out, mode in files:
        src = os.path.join(BASE, pdf)
        dst = os.path.join(OUT_TXT, out)
        if not os.path.exists(src):
            print('MISSING', src)
            continue
        subprocess.run([PDFTOTEXT, mode, src, dst], check=True)

def read_txt(name):
    p = os.path.join(OUT_TXT, name)
    with open(p, 'rb') as f:
        b = f.read()
    try:
        return b.decode('utf-8')
    except:
        return b.decode('latin-1', errors='replace')

def norm_space(s):
    return re.sub(r'\s+', ' ', s).strip()

def parse_answer_key(raw_txt):
    answers = {}
    for line in raw_txt.splitlines():
        line = line.strip()
        for m in re.finditer(r'(?<!\d)(\d{1,2})\s+([a-e](?:\s*,\s*[a-e])?|um)\s+FL-', line):
            q = int(m.group(1))
            a = m.group(2).replace(' ','')
            if a == 'um':
                a = 'a'
            if 1 <= q <= 60 and q not in answers:
                answers[q] = a.lower()
    return answers

def clean_layout_text(t):
    lines = []
    for line in t.splitlines():
        s = line.rstrip().replace('\f','')
        if re.search(r'Vers.o\s+1\.7', s) and re.search(r'P.gina\s+\d+\s+de\s+\d+', s):
            continue
        if re.search(r'Conselho Internacional de Qualifica..es', s, re.I):
            continue
        if s.strip() in ('Software',): continue
        if re.search(r'^\s*Certified Tester,? Foundation Level\s*$', s): continue
        if re.search(r'^\s*Set [AB]\s*$', s): continue
        if re.search(r'^\s*Exemplo de Exame . Quest.es\s*$', s): continue
        if re.search(r'^\s*Sample Exam .+$', s): continue
        lines.append(s)
    return '\n'.join(lines)

def parse_questions(layout_txt):
    t = clean_layout_text(layout_txt)
    parts = re.split(r'\n(?=Quest.o\s+\d+\s+\()', t)
    questions = {}
    for part in parts:
        m = re.match(r'Quest.o\s+(\d+)\s+\((\d+)\s+pontos?\)', part.strip(), re.I)
        if not m: continue
        qnum = int(m.group(1)); points = int(m.group(2))
        body = part[m.end():].strip()
        sel_m = re.search(r'(Selecione\s+(?:UMA|DUAS|TR.S)\s+op.+?\.|Select\s+(?:ONE|TWO).+?\.?)', body, re.I)
        sel = sel_m.group(1).strip() if sel_m else ''
        if sel_m: body = body[:sel_m.start()].strip()
        opt_pattern = re.compile(r'(?:^|\n)\s*([a-e])\)\s+', re.I)
        matches = list(opt_pattern.finditer(body))
        if not matches:
            questions[qnum] = {'num':qnum,'points':points,'enunciado':norm_space(body),'options':{},'select':sel}
            continue
        enunciado = norm_space(body[:matches[0].start()])
        options = {}
        for i, om in enumerate(matches):
            letter = om.group(1).lower()
            start = om.end()
            end = matches[i+1].start() if i+1 < len(matches) else len(body)
            options[letter] = norm_space(body[start:end])
        questions[qnum] = {'num':qnum,'points':points,'enunciado':enunciado,'options':options,'select':sel}
    return questions

def cell_dropdown(value='', style='Input', items=('a','b','c','d','e')):
    base = cell(value, style)
    dv = '<table:content-validation table:name="dvResp" table:condition="of:CELL_CONTENT_SOURCE=list" table:allow-empty-cell="true" table:display-list="unsorted">'
    dv += '<table:help-message table:title="Resposta" table:display="true">Escolha a, b, c, d ou e</table:help-message>'
    dv += ''.join(['<table:validation-value>' + esc(i) + '</table:validation-value>' for i in items])
    dv += '</table:content-validation>'
    return base.replace('<table:table-cell ', '<table:table-cell table:content-validation-name="dvResp" ', 1) + dv

def esc(s):
    return html.escape(str(s) if s is not None else '', quote=True)

def cell(value=None, style=None, formula=None, vtype=None, num=None):
    attrs = []
    if style: attrs.append(f'table:style-name="{style}"')
    if formula: attrs.append(f'table:formula="{esc(formula)}"')
    if vtype == 'float':
        attrs.append('office:value-type="float"')
        v = num if num is not None else value
        try: attrs.append(f'office:value="{float(v)}"')
        except: attrs.append('office:value="0"')
        a=' '.join(attrs)
        return f'<table:table-cell {a}><text:p>{esc(value)}</text:p></table:table-cell>'
    if vtype == 'string' or (value is not None and formula is None and vtype != 'float'):
        attrs.append('office:value-type="string"')
        a=' '.join(attrs)
        return f'<table:table-cell {a}><text:p>{esc(value)}</text:p></table:table-cell>'
    if formula:
        # formula cell, let calc store result
        a=' '.join(attrs)
        return f'<table:table-cell {a}/>' if value is None else f'<table:table-cell {a}><text:p>{esc(value)}</text:p></table:table-cell>'
    a=(' ' + ' '.join(attrs)) if attrs else ''
    return f'<table:table-cell{a}/>'

def cell_empty(style=None, n=1):
    if n<=0: return ''
    s=f' table:style-name="{style}"' if style else ''
    if n==1: return f'<table:table-cell{s}/>'
    return f'<table:table-cell{s} table:number-columns-repeated="{n}"/>'

def row(cells, style=None):
    st=f' table:style-name="{style}"' if style else ''
    return f'<table:table-row{st}>{"".join(cells)}</table:table-row>'

def sheet(name, rows_xml, col_widths, hidden=False):
    cols=''.join([f'<table:table-column table:style-name="co1" table:default-cell-style-name="Default" table:column-width="{w}cm"/>' for w in col_widths])
    # hidden sheets: use style? easier not hide via style complexity; keep visible but named Gabarito
    return f'<table:table table:name="{esc(name)}" table:style-name="ta1">{cols}{rows_xml}</table:table>'



def build_simulado_sheet(exam_name, questions, answers):
    # Blind mode: no gabarito/ponto shown. Macro fills result on finalize.
    widths = [1.2, 13.5, 5.2, 5.2, 5.2, 5.2, 4.0, 2.2, 4.8]
    rows = []
    rows.append(row([cell(f'Simulado {exam_name} - CTFL (baseado nos PDFs)', 'Header'), cell_empty(None,8)], 'ro1'))
    rows.append(row([cell('MODO PROVA: escolha a resposta na coluna "Sua Resp." pelo menu suspenso (a,b,c,d,e). O gabarito fica oculto. O tempo restante é atualizado pela macro. Ao finalizar, você vê APENAS se PASSOU ou NÃO PASSOU.', 'Note'), cell_empty(None,8)], 'ro1'))
    rows.append(row([cell('Hora início:'), cell('', 'Input'), cell('Hora fim:'), cell('', 'Input'), cell('Tempo gasto (min):'), cell('', 'Input'), cell('Tempo restante:'), cell('60:00','Result'), cell_empty(None,1)], 'ro1'))
    rows.append(row([cell('Limite (min):'), cell(60,None,None,'float'), cell('Respondidas:'), cell('', None, 'of:=COUNTA([.H7:.H46])', None), cell('RESULTADO FINAL:','Hdr'), cell('Aguardando finalizar a prova...','Result'), cell('Acertos:','Hdr'), cell('-', 'Result')], 'ro1'))
    rows.append(row([cell_empty(None,9)], 'ro1'))
    rows.append(row([
        cell('Nº','Hdr'), cell('Questão / Enunciado','Hdr'), cell('A','Hdr'), cell('B','Hdr'), cell('C','Hdr'), cell('D','Hdr'), cell('E','Hdr'),
        cell('Sua Resp.','Hdr'), cell('Tipo','Hdr')
    ], 'ro1'))

    qnums = sorted(questions.keys())
    for qn in qnums:
        q = questions[qn]
        opts = q['options']
        tipo = q.get('select','')
        rows.append(row([
            cell(qn, None, None, 'float'),
            cell(q['enunciado'],'QText'),
            cell(opts.get('a','')),
            cell(opts.get('b','')),
            cell(opts.get('c','')),
            cell(opts.get('d','')),
            cell(opts.get('e','')),
            cell_dropdown(''),
            cell(tipo)
        ], 'roQ'))

    rows.append(row([cell_empty(None,9)], 'ro1'))
    rows.append(row([cell(f'Total: {len(qnums)} questões | Nota de corte: 65% (26/40) | Tempo: 60 min','Note'), cell_empty(None,8)], 'ro1'))
    return sheet(exam_name, ''.join(rows), widths)

def build_gabarito_sheet(name, questions, answers):
    widths = [1.5, 2.0, 2.0]
    rows = []
    rows.append(row([cell('Nº','Hdr'), cell('Gabarito','Hdr'), cell('Pontos','Hdr')], 'ro1'))
    for qn in sorted(questions.keys()):
        rows.append(row([cell(qn,None,None,'float'), cell(answers.get(qn,'').upper(),'Answer'), cell(1,None,None,'float')], 'ro1'))
    return sheet(name, ''.join(rows), widths)

def build_dashboard(a_count, b_count):
    widths = [5,4,4,4,6]
    rows = []
    rows.append(row([cell('Dashboard / Resultado Geral - Treino CTFL ISTQB/BSTQB','Header'), cell_empty(None,4)], 'ro1'))
    rows.append(row([cell('O resultado detalhado aparece apenas após clicar "FinalizarProva" na aba do simulado.','Note'), cell_empty(None,4)], 'ro1'))
    rows.append(row([cell_empty(None,5)], 'ro1'))
    rows.append(row([cell('Simulado','Hdr'), cell('Respondidas','Hdr'), cell('Acertos','Hdr'), cell('%','Hdr'), cell('Situação','Hdr')], 'ro1'))
    rows.append(row([cell('Simulado_A'), cell('0','Input'), cell('-','Result'), cell('-','Result'), cell('Aguardando finalizar','Result')], 'ro1'))
    rows.append(row([cell('Simulado_B'), cell('0','Input'), cell('-','Result'), cell('-','Result'), cell('Aguardando finalizar','Result')], 'ro1'))
    rows.append(row([cell_empty(None,5)], 'ro1'))
    rows.append(row([cell('Configurações','Hdr'), cell('Valor','Hdr'), cell_empty(None,3)], 'ro1'))
    rows.append(row([cell('Nota de corte (%)'), cell(65,None,None,'float'), cell('Acertos mínimos (40 questões)'), cell(26,None,None,'float'), cell_empty(None,1)], 'ro1'))
    rows.append(row([cell('Tempo prova (min)'), cell(60,None,None,'float'), cell('Tempo extra não-nativos (min)'), cell(75,None,None,'float'), cell_empty(None,1)], 'ro1'))
    rows.append(row([cell_empty(None,5)], 'ro1'))
    rows.append(row([cell('Interpretação do percentual (após finalizar):','Hdr'), cell_empty(None,4)], 'ro1'))
    for t in [
        '>= 80% com tempo dentro do limite: alta chance de aprovação na prova real.',
        '70% a 79%: boa chance, mas revise os temas em que teve dúvida.',
        '65% a 69%: margem apertada (risco). Reforce os tópicos fracos.',
        '< 65%: ainda não está pronto. Estude mais e refaça os simulados.',
        'Regra oficial CTFL v4.0 (BSTQB/ISTQB): 40 questões, 60 min (75 min não-nativo), mínimo 65% (26 acertos).'
    ]:
        rows.append(row([cell(t,'Note'), cell_empty(None,4)], 'ro1'))
    return sheet('Dashboard', ''.join(rows), widths)

def build_instrucoes():
    widths = [20]
    lines = [
        'PLANILHA DE TREINO - CTFL (ISTQB/BSTQB) - MODO PROVA (SEM COLA)',
        '',
        'O que mudou:',
        '- O gabarito NÃO fica visível durante o simulado.',
        '- Você só recebe o retorno no final: PASSOU ou NÃO PASSOU, com % e acertos.',
        '- Isso simula melhor a prova real.',
        '',
        'Como usar:',
        '1) Vá na aba Simulado_A ou Simulado_B.',
        '2) Execute a macro IniciarProva (Ferramentas > Macros > Executar Macro > Standard > Module1 > IniciarProva).',
        '3) Responda na coluna "Sua Resp." com a letra: a, b, c, d ou e. (se pedir duas, ex: a,c)',
        '4) Ao terminar, execute FinalizarProva. O resultado (PASSOU/NÃO PASSOU) será mostrado.',
        '5) Use LimparRespostas para tentar de novo.',
        '',
        'Se macros estiverem bloqueadas: habilite em Ferramentas > Opções > Segurança > Segurança de Macro (permitir).',
        'Sem macro você ainda pode responder, mas o resultado só será calculado ao rodar FinalizarProva.',
        '',
        'Critério oficial CTFL v4.0 / BSTQB:',
        '- 40 questões, 60 minutos (75 min para não nativos quando aplicável)',
        '- Aprovação: >= 65% (26/40)',
        '',
        'Materiais base incluídos no projeto:',
        '- exame_sample_ctfl_A_1.7br_questions.pdf / _answers.pdf',
        '- exame_sample_ctfl_B_1.7br_questions.pdf / _answers.pdf',
        '- syllabus_ctfl_4.0br.pdf (base para flashcards)',
        '- Resumão CTFL - Thiago Andrade.pdf (base para flashcards)',
        '',
        'Gerado em: ' + datetime.now().strftime('%Y-%m-%d %H:%M'),
    ]
    rows = []
    for i, line in enumerate(lines):
        style = 'Header' if i == 0 else ('Hdr' if line.endswith(':') else 'Note')
        rows.append(row([cell(line, style)], 'ro1'))
    return sheet('Instrucoes', ''.join(rows), widths)




def build_ods(output_path, sheets_xml_list, answer_keys, sheet_names=None):
    if sheet_names is None:
        sheet_names = ['Instrucoes','Dashboard','Simulado_A','Simulado_B','Flashcards','Resumo_Syllabus','Resumo_Resumao']
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/vnd.oasis.opendocument.spreadsheet', compress_type=zipfile.ZIP_STORED)
        z.writestr('content.xml', content_xml(''.join(sheets_xml_list)))
        z.writestr('styles.xml', styles_xml())
        z.writestr('meta.xml', meta_xml())
        z.writestr('settings.xml', settings_xml(sheet_names))
        z.writestr('META-INF/manifest.xml', manifest_xml(True, True))
        z.writestr('Basic/script.xlc', script_xlc_xml())
        z.writestr('Basic/Standard/script.xlb', script_xlb_xml())
        z.writestr('Basic/Standard/Module1.xba', module1_xml(answer_keys))

def content_xml(sheets_xml):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 office:version="1.2">
 <office:automatic-styles>
  <style:style style:name="co1" style:family="table-column"><style:table-column-properties fo:break-before="auto"/></style:style>
  <style:style style:name="ro1" style:family="table-row"><style:table-row-properties style:row-height="0.45cm" fo:break-before="auto" style:use-optimal-row-height="true"/></style:style>
  <style:style style:name="roQ" style:family="table-row"><style:table-row-properties style:row-height="1.0cm" fo:break-before="auto" style:use-optimal-row-height="true"/></style:style>
  <style:style style:name="ta1" style:family="table" style:master-page-name="Default"><style:table-properties table:display="true" style:writing-mode="lr-tb"/></style:style>
  <style:style style:name="Header" style:family="table-cell"><style:text-properties fo:font-weight="bold" fo:font-size="14pt"/><style:table-cell-properties fo:background-color="#D6E4F0" fo:padding="0.1cm"/></style:style>
  <style:style style:name="Hdr" style:family="table-cell"><style:text-properties fo:font-weight="bold" fo:font-size="10pt"/><style:table-cell-properties fo:background-color="#BDD7EE" fo:padding="0.1cm"/></style:style>
  <style:style style:name="QText" style:family="table-cell"><style:text-properties fo:font-size="9pt"/><style:table-cell-properties fo:wrap-option="wrap" fo:padding="0.1cm" style:vertical-align="top"/></style:style>
  <style:style style:name="Input" style:family="table-cell"><style:text-properties fo:font-size="10pt" fo:color="#1F4E79" fo:font-weight="bold"/><style:table-cell-properties fo:background-color="#FFF2CC" fo:padding="0.1cm"/></style:style>
  <style:style style:name="Answer" style:family="table-cell"><style:text-properties fo:font-size="10pt" fo:font-weight="bold" fo:color="#385723"/><style:table-cell-properties fo:background-color="#E2EFDA" fo:padding="0.1cm"/></style:style>
  <style:style style:name="Result" style:family="table-cell"><style:text-properties fo:font-size="11pt" fo:font-weight="bold"/><style:table-cell-properties fo:background-color="#FCE4D6" fo:padding="0.1cm"/></style:style>
  <style:style style:name="Note" style:family="table-cell"><style:text-properties fo:font-size="9pt" fo:color="#444444"/><style:table-cell-properties fo:wrap-option="wrap" fo:padding="0.1cm"/></style:style>
 </office:automatic-styles>
 <office:body>
  <office:spreadsheet>
   {sheets_xml}
  </office:spreadsheet>
 </office:body>
</office:document-content>'''

def styles_xml():
    return '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 office:version="1.2">
 <office:styles>
  <style:default-style style:family="table-cell">
   <style:table-cell-properties fo:padding="0.1cm"/>
   <style:text-properties fo:font-size="10pt" style:font-name="Arial"/>
  </style:default-style>
 </office:styles>
 <office:automatic-styles>
  <style:page-layout style:name="pm1"><style:page-layout-properties style:writing-mode="lr-tb"/></style:page-layout>
 </office:automatic-styles>
 <office:master-styles><style:master-page style:name="Default" style:page-layout-name="pm1"/></office:master-styles>
</office:document-styles>'''

def settings_xml(sheet_names):
    # Hide grid lines and freeze header rows per sheet for better UX
    def sheet_cfg(name):
        if name.startswith('Simulado_'):
            vpos = 6
        elif name == 'Flashcards':
            vpos = 4
        elif name == 'Dashboard':
            vpos = 4
        else:
            vpos = 1
        return f'''      <config:config-item-map-entry config:name="{esc(name)}">
        <config:config-item config:name="VerticalSplitMode" config:type="short">2</config:config-item>
        <config:config-item config:name="VerticalSplitPosition" config:type="int">{vpos}</config:config-item>
        <config:config-item config:name="HorizontalSplitMode" config:type="short">0</config:config-item>
        <config:config-item config:name="HorizontalSplitPosition" config:type="int">0</config:config-item>
        <config:config-item config:name="PositionLeft" config:type="int">0</config:config-item>
        <config:config-item config:name="PositionRight" config:type="int">0</config:config-item>
        <config:config-item config:name="PositionTop" config:type="int">0</config:config-item>
        <config:config-item config:name="PositionBottom" config:type="int">{vpos}</config:config-item>
        <config:config-item config:name="ActiveSplitRange" config:type="short">2</config:config-item>
        <config:config-item config:name="ZoomType" config:type="short">0</config:config-item>
        <config:config-item config:name="ZoomValue" config:type="int">100</config:config-item>
        <config:config-item config:name="PageViewZoomValue" config:type="int">60</config:config-item>
        <config:config-item config:name="ShowGrid" config:type="boolean">false</config:config-item>
      </config:config-item-map-entry>'''
    maps = ''.join([sheet_cfg(n) for n in sheet_names])
    first = esc(sheet_names[0]) if sheet_names else 'Simulado_A'
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document-settings xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 office:version="1.2">
 <office:settings>
  <config:config-item-set config:name="ooo:view-settings">
   <config:config-item config:name="VisibleAreaTop" config:type="int">0</config:config-item>
   <config:config-item config:name="VisibleAreaLeft" config:type="int">0</config:config-item>
   <config:config-item config:name="ActiveTable" config:type="string">{first}</config:config-item>
   <config:config-item-map-indexed config:name="Views">
    <config:config-item-map-entry>
     <config:config-item config:name="ViewId" config:type="string">view1</config:config-item>
     <config:config-item config:name="ShowGrid" config:type="boolean">false</config:config-item>
     <config:config-item config:name="HasColumnRowHeaders" config:type="boolean">true</config:config-item>
     <config:config-item config:name="HasSheetTabs" config:type="boolean">true</config:config-item>
     <config:config-item config:name="ZoomType" config:type="short">0</config:config-item>
     <config:config-item config:name="ZoomValue" config:type="int">100</config:config-item>
     <config:config-item-map-named config:name="Tables">
{maps}
     </config:config-item-map-named>
    </config:config-item-map-entry>
   </config:config-item-map-indexed>
  </config:config-item-set>
  <config:config-item-set config:name="ooo:configuration-settings">
   <config:config-item config:name="ShowGrid" config:type="boolean">false</config:config-item>
   <config:config-item config:name="HasSheetTabs" config:type="boolean">true</config:config-item>
   <config:config-item config:name="ShowZeroValues" config:type="boolean">true</config:config-item>
   <config:config-item config:name="ShowNotes" config:type="boolean">true</config:config-item>
  </config:config-item-set>
 </office:settings>
</office:document-settings>'''

def manifest_xml(has_basic=True, has_settings=True):
    extra = ''
    if has_basic:
        extra = '''
 <manifest:file-entry manifest:full-path="Basic/" manifest:media-type="application/binary"/>
 <manifest:file-entry manifest:full-path="Basic/Standard/" manifest:media-type="application/binary"/>
 <manifest:file-entry manifest:full-path="Basic/Standard/Module1.xba" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="Basic/Standard/script.xlb" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="Basic/script.xlc" manifest:media-type="text/xml"/>'''
    settings = '\n <manifest:file-entry manifest:full-path="settings.xml" manifest:media-type="text/xml"/>' if has_settings else ''
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
 <manifest:file-entry manifest:full-path="/" manifest:version="1.2" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
 <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>{settings}{extra}
</manifest:manifest>'''

def meta_xml():
    now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document-meta xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:dc="http://purl.org/dc/elements/1.1/" office:version="1.2">
 <office:meta><dc:title>Simulado CTFL ISTQB/BSTQB - Treino</dc:title><meta:creation-date>{now}</meta:creation-date></office:meta>
</office:document-meta>'''

def script_xlc_xml():
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE library:libraries PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "libraries.dtd">
<library:libraries xmlns:library="http://openoffice.org/2000/library" xmlns:xlink="http://www.w3.org/1999/xlink">
 <library:library library:name="Standard" library:link="false" xlink:href="./Standard/script.xlb"/>
</library:libraries>'''

def script_xlb_xml():
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE library:library PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "library.dtd">
<library:library xmlns:library="http://openoffice.org/2000/library" xmlns:xlink="http://www.w3.org/1999/xlink">
 <library:element library:name="Module1"/>
</library:library>'''




def module1_xml(answer_keys):
    # answer_keys: dict like {'Simulado_A': {1:'c',...}, 'Simulado_B': {...}}
    def key_array(name):
        m = answer_keys.get(name, {})
        parts = []
        for i in range(1,41):
            parts.append('"' + m.get(i,'') + '"')
        return 'Array(' + ','.join(parts) + ')'
    a_arr = key_array('Simulado_A')
    b_arr = key_array('Simulado_B')
    code = f'''
Dim gTimerDoc As Object
Dim gTimerSheet As Object

Sub IniciarProva
    Dim oDoc As Object, oSheet As Object
    oDoc = ThisComponent
    oSheet = oDoc.CurrentController.ActiveSheet
    If Left(oSheet.Name, 8) <> "Simulado" Then
        MsgBox "Selecione a aba Simulado_A ou Simulado_B antes de iniciar."
        Exit Sub
    End If
    Call LimparRespostasSilent(oSheet)
    oSheet.getCellRangeByName("B3").String = Format(Now(), "HH:MM:SS")
    oSheet.getCellRangeByName("D3").String = ""
    oSheet.getCellRangeByName("F3").String = ""
    oSheet.getCellRangeByName("H3").String = "60:00"
    oSheet.getCellRangeByName("B4").String = "Prova em andamento... boa sorte!"
    oSheet.getCellRangeByName("F4").String = "-"
    oSheet.getCellRangeByName("H4").String = "-"
    gTimerDoc = oDoc
    gTimerSheet = oSheet
    Call AtualizarTimer
    MsgBox "Prova iniciada! Cronômetro regressivo de 60 minutos. O resultado só aparecerá ao finalizar."
End Sub

Sub AtualizarTimer
    On Error GoTo SafeExit
    If IsNull(gTimerDoc) Or IsNull(gTimerSheet) Then Exit Sub
    Dim ini As String, limiteMin As Double, decorrido As Double, restante As Double
    Dim t1 As Date
    ini = gTimerSheet.getCellRangeByName("B3").String
    If ini = "" Then Exit Sub
    t1 = TimeValue(ini)
    decorrido = (TimeValue(Format(Now(), "HH:MM:SS")) - t1) * 24 * 60
    If decorrido < 0 Then decorrido = decorrido + 24 * 60
    limiteMin = gTimerSheet.getCellRangeByName("A4").Value
    If limiteMin <= 0 Then limiteMin = 60
    restante = limiteMin - decorrido
    If restante < 0 Then restante = 0
    Dim mm As Integer, ss As Integer
    mm = Int(restante)
    ss = Int((restante - mm) * 60)
    gTimerSheet.getCellRangeByName("H3").String = Format(mm, "00") & ":" & Format(ss, "00")
    If restante <= 0 Then
        gTimerSheet.getCellRangeByName("B4").String = "TEMPO ESGOTADO - finalize a prova!"
        Exit Sub
    End If
    OnTime Now + TimeValue("00:00:01"), "AtualizarTimer"
    Exit Sub
SafeExit:
End Sub

Sub FinalizarProva
    Dim oDoc As Object, oSheet As Object
    oDoc = ThisComponent
    oSheet = oDoc.CurrentController.ActiveSheet
    If Left(oSheet.Name, 8) <> "Simulado" Then
        MsgBox "Selecione a aba Simulado_A ou Simulado_B antes de finalizar."
        Exit Sub
    End If
    Dim inicio As String, fim As String
    inicio = oSheet.getCellRangeByName("B3").String
    fim = Format(Now(), "HH:MM:SS")
    oSheet.getCellRangeByName("D3").String = fim
    Set gTimerDoc = Nothing
    Set gTimerSheet = Nothing
    If inicio <> "" Then
        On Error Resume Next
        Dim t1 As Date, t2 As Date, mins As Double
        t1 = TimeValue(inicio)
        t2 = TimeValue(fim)
        mins = (t2 - t1) * 24 * 60
        If mins < 0 Then mins = mins + 24 * 60
        oSheet.getCellRangeByName("F3").Value = mins
        oSheet.getCellRangeByName("F3").String = CStr(Round(mins, 1))
        On Error GoTo 0
    End If

    Dim keysA As Variant, keysB As Variant, keys As Variant
    keysA = {a_arr}
    keysB = {b_arr}
    If oSheet.Name = "Simulado_A" Then
        keys = keysA
    Else
        keys = keysB
    End If

    Dim i As Integer, acertos As Integer, respondidas As Integer
    Dim resp As String, gab As String
    acertos = 0
    respondidas = 0
    For i = 0 To 39
        resp = LCase(Trim(oSheet.getCellByPosition(7, 6 + i).String)) ' col H, row 7 onward (0-based 6+i)
        resp = Replace(resp, " ", "")
        resp = Replace(resp, ",", "")
        gab = LCase(Replace(Replace(keys(i), " ", ""), ",", ""))
        If resp <> "" Then
            respondidas = respondidas + 1
            If resp = gab Then acertos = acertos + 1
        End If
    Next i

    Dim pct As Double
    pct = (acertos / 40) * 100
    oSheet.getCellRangeByName("H3").String = CStr(respondidas)
    oSheet.getCellRangeByName("F4").String = CStr(acertos) & " / 40"
    oSheet.getCellRangeByName("H4").String = CStr(Round(pct, 1)) & "%"

    Dim status As String
    If acertos >= 26 Then
        status = "APROVADO (" & CStr(Round(pct,1)) & "%) - Parabéns!"
        oSheet.getCellRangeByName("B4").String = status
        MsgBox "Resultado: APROVADO!" & Chr(10) & "Acertos: " & acertos & "/40 (" & Round(pct,1) & "%)" & Chr(10) & "Nota de corte: 65% (26/40)."
    Else
        status = "REPROVADO (" & CStr(Round(pct,1)) & "%) - Continue estudando!"
        oSheet.getCellRangeByName("B4").String = status
        MsgBox "Resultado: REPROVADO." & Chr(10) & "Acertos: " & acertos & "/40 (" & Round(pct,1) & "%)" & Chr(10) & "Faltaram " & (26 - acertos) & " acerto(s) para atingir 65%."
    End If

    ' Update dashboard
    Dim dash As Object
    dash = oDoc.Sheets.getByName("Dashboard")
    Dim rowIdx As Integer
    If oSheet.Name = "Simulado_A" Then rowIdx = 4 Else rowIdx = 5  ' 0-based: row 5 = index 4
    dash.getCellByPosition(1, rowIdx).String = CStr(respondidas)
    dash.getCellByPosition(2, rowIdx).String = CStr(acertos) & "/40"
    dash.getCellByPosition(3, rowIdx).String = CStr(Round(pct,1)) & "%"
    If acertos >= 26 Then
        dash.getCellByPosition(4, rowIdx).String = "APROVADO"
    Else
        dash.getCellByPosition(4, rowIdx).String = "REPROVADO"
    End If
End Sub

Sub LimparRespostas
    Dim oDoc As Object, oSheet As Object
    oDoc = ThisComponent
    oSheet = oDoc.CurrentController.ActiveSheet
    If Left(oSheet.Name, 8) <> "Simulado" Then
        MsgBox "Selecione a aba Simulado_A ou Simulado_B antes de limpar."
        Exit Sub
    End If
    Call LimparRespostasSilent(oSheet)
    oSheet.getCellRangeByName("B3").String = ""
    oSheet.getCellRangeByName("D3").String = ""
    oSheet.getCellRangeByName("F3").String = ""
    oSheet.getCellRangeByName("H3").String = "60:00"
    oSheet.getCellRangeByName("B4").String = "Aguardando finalizar a prova..."
    oSheet.getCellRangeByName("F4").String = "-"
    oSheet.getCellRangeByName("H4").String = "-"
    Set gTimerDoc = Nothing
    Set gTimerSheet = Nothing
    MsgBox "Respostas limpas. Pronto para novo treino."
End Sub

Sub LimparRespostasSilent(oSheet As Object)
    Dim i As Integer
    For i = 6 To 200
        On Error Resume Next
        oSheet.getCellByPosition(7, i).String = ""
        On Error GoTo 0
    Next i
End Sub
'''
    esc_code = html.escape(code)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic" script:moduleType="normal">{esc_code}</script:module>'''




# ---------------- FLASHCARDS ----------------

FLASHCARDS = [
    # Cap 1
    ("Cap1 - Fundamentos","O que é teste de software?","Um conjunto de atividades para descobrir defeitos e avaliar a qualidade de artefatos de software (objetos de teste). Reduz risco de falhas em operação."),
    ("Cap1 - Fundamentos","Teste vs Depuração (Debugging)","Teste: dispara falhas ou encontra defeitos (estático/dinâmico). Depuração: localiza a causa raiz, analisa e corrige o defeito (atividade de desenvolvimento)."),
    ("Cap1 - Fundamentos","Por que testar é necessário?","Ajuda a atingir objetivos dentro do custo/tempo/qualidade; detecta defeitos; reduz risco de falhas; aumenta confiança na qualidade; cumpre requisitos contratuais/regulatórios."),
    ("Cap1 - Fundamentos","QA (Garantia da Qualidade) vs QC (Controle da Qualidade)","QA: foco em PROCESSOS (preventivo, melhoria contínua). QC: foco em PRODUTOS (atividades como testes para verificar qualidade). Teste é parte do QC."),
    ("Cap1 - Fundamentos","Erro, Defeito (Bug), Falha","Erro (engano): ação humana que produz defeito. Defeito: imperfeição no produto de trabalho. Falha: comportamento incorreto em execução quando o defeito é exercitado."),
    ("Cap1 - Fundamentos","Causa raiz (Root Cause)","Razão fundamental que originou o problema. Análise de causa raiz ajuda a prevenir defeitos semelhantes no futuro."),
    ("Cap1 - Fundamentos","Os 7 Princípios de Teste (1-3)","1) Teste mostra presença de defeitos, não ausência. 2) Teste exaustivo é impossível. 3) Teste antecipado (early testing) economiza tempo/dinheiro."),
    ("Cap1 - Fundamentos","Os 7 Princípios de Teste (4-7)","4) Defeitos se agrupam (cluster). 5) Testes se desgastam (pesticide paradox). 6) Teste depende do contexto. 7) Falácia da ausência de defeitos."),
    ("Cap1 - Fundamentos","Atividades principais do processo de teste","Planejamento, Monitoramento e Controle, Análise, Modelagem (Design), Implementação, Execução, Conclusão."),
    ("Cap1 - Fundamentos","Teste de confirmação vs Teste de regressão","Confirmação: verifica se o defeito foi corrigido. Regressão: verifica se mudanças não causaram efeitos colaterais em partes que funcionavam."),
    ("Cap1 - Fundamentos","Teste shift-left","Abordagem de realizar testes mais cedo no SDLC (ex.: revisar requisitos, testar componentes cedo). Reduz custo de correção."),
    ("Cap1 - Fundamentos","Psicologia do teste","Testers e devs podem ter perspectivas diferentes. Comunicação construtiva é essencial. Independência do teste pode aumentar eficácia na detecção de defeitos."),
    ("Cap1 - Fundamentos","Níveis de independência de teste","Baixa: autor testa. Média: colegas/time. Alta: equipe de teste separada. Muito alta: testadores externos/independentes."),
    # Cap 2
    ("Cap2 - SDLC","Teste no SDLC","Testes devem ser adaptados ao SDLC (sequencial, iterativo, ágil). O modelo de SDLC impacta escopo, tempo, documentação e automação."),
    ("Cap2 - SDLC","Boas práticas de teste no SDLC","Cada atividade de desenvolvimento tem atividade de teste correspondente; níveis diferentes têm objetivos distintos; análise/modelagem começa cedo; revisão de artefatos assim que disponíveis."),
    ("Cap2 - SDLC","TDD, ATDD, BDD","TDD: testes antes do código (unit). ATDD: critérios de aceite definidos antes do desenvolvimento (colaboração negócio/dev/teste). BDD: cenários em linguagem natural (Given/When/Then)."),
    ("Cap2 - SDLC","DevOps e testes","DevOps integra Dev e Ops com automação (CI/CD). Benefícios: feedback rápido, CI favorece shift-left, automação estável. Riscos: pipeline frágil, foco excessivo em testes automatizados."),
    ("Cap2 - SDLC","Shift-left (práticas)","Revisar especificações cedo; escrever testes antes do código; usar CI/CD com feedback rápido; análise estática antes de testes dinâmicos."),
    ("Cap2 - SDLC","Retrospectivas e melhoria de processo","Reuniões para avaliar o que deu certo/errado e melhorar. Em testes: eficácia dos casos, qualidade de defeitos reportados, colaboração, automação."),
    ("Cap2 - SDLC","Níveis de teste","Teste de componente (unit), Teste de integração de componentes, Teste de sistema, Teste de integração de sistemas, Teste de aceite."),
    ("Cap2 - SDLC","Teste de componente (unidade)","Foco em componentes isolados. Geralmente pelo desenvolvedor. Base: código, design detalhado. Objetivo: encontrar defeitos cedo, construir confiança no componente."),
    ("Cap2 - SDLC","Teste de integração de componentes/sistemas","Integração de componentes: interfaces entre componentes. Integração de sistemas: interfaces entre sistemas/serviços. Foco em comunicação e interface."),
    ("Cap2 - SDLC","Teste de sistema","Valida o sistema completo contra requisitos funcionais e não funcionais. Ambiente próximo ao de produção. Frequentemente por equipe de teste independente."),
    ("Cap2 - SDLC","Teste de aceite (UAT, operacional, contratual, alfa/beta)","Valida prontidão para uso/implantação. UAT: pelo usuário/negócio. Operacional: por ops (backup, restore). Alfa: no local do fornecedor; Beta: no local do cliente."),
    ("Cap2 - SDLC","Tipos de teste","Funcional, Não funcional, Caixa-preta, Caixa-branca. Um mesmo teste pode ser de mais de um tipo."),
    ("Cap2 - SDLC","Teste funcional vs não funcional","Funcional: o que o sistema faz (funções). Não funcional: quão bem o sistema se comporta (desempenho, usabilidade, segurança, confiabilidade etc.)."),
    ("Cap2 - SDLC","Teste caixa-preta vs caixa-branca","Caixa-preta: baseado em especificações, sem olhar estrutura interna. Caixa-branca: baseado na estrutura interna (código, arquitetura, fluxos)."),
    ("Cap2 - SDLC","Teste de manutenção","Após mudanças em sistema em produção (correção, melhoria, migração, descontinuação). Inclui teste de impacto/análise de impacto + regressão."),
    # Cap 3
    ("Cap3 - Teste Estático","O que é teste estático?","Avalia produtos de trabalho (requisitos, código, testes) sem executar o código. Inclui revisões e análise estática."),
    ("Cap3 - Teste Estático","Benefícios do teste estático","Detecta defeitos cedo (antes da execução), encontra defeitos difíceis de achar dinamicamente, melhora comunicação, reduz custo/tempo."),
    ("Cap3 - Teste Estático","Produtos de trabalho examináveis por estático","Requisitos, histórias de usuário, arquitetura, design, código, planos de teste, casos de teste, scripts, contratos, modelos."),
    ("Cap3 - Teste Estático","Diferença: estático vs dinâmico","Estático: encontra defeitos diretamente no artefato (sem executar). Dinâmico: executa o software e observa falhas; defeito é achado pela análise da falha."),
    ("Cap3 - Teste Estático","Processo de revisão (atividades)","Planejamento, Iniciação da revisão, Revisão individual, Comunicação e análise, Correção e relatório."),
    ("Cap3 - Teste Estático","Papéis em uma revisão formal","Autor, Líder da revisão (moderador), Facilitador, Revisor, Relator/Registrador, Gerente (decide execução da revisão)."),
    ("Cap3 - Teste Estático","Tipos de revisão","Informal, Walkthrough (passo a passo), Revisão técnica, Inspeção (mais formal, com métricas e checklist)."),
    ("Cap3 - Teste Estático","Fatores de sucesso em revisões","Objetivos claros, tipo adequado, checklist/regras, tempo suficiente, feedback construtivo, cultura de confiança, treinamento, apoio da gestão."),
    # Cap 4
    ("Cap4 - Análise/Modelagem","Técnicas caixa-preta (principais)","Particionamento de Equivalência (EP), Análise de Valor Limite (BVA), Tabela de Decisão, Transição de Estado, Teste de Caso de Uso."),
    ("Cap4 - Análise/Modelagem","Particionamento de Equivalência (EP)","Divide dados em partições válidas/inválidas onde itens devem ser tratados de forma equivalente. Cobre cada partição ao menos uma vez."),
    ("Cap4 - Análise/Modelagem","Análise de Valor Limite (BVA)","Testa nos limites das partições ordenadas (min, min+/-1, max, max+/-1). Complementa EP. 2-value e 3-value BVA."),
    ("Cap4 - Análise/Modelagem","Tabela de Decisão","Modela combinações de condições e ações. Útil para regras de negócio complexas. Cobertura: cada coluna/regra testada."),
    ("Cap4 - Análise/Modelagem","Teste de Transição de Estado","Modela estados e transições válidas/inválidas. Cobertura: estados, transições válidas, todas as transições (incl. inválidas)."),
    ("Cap4 - Análise/Modelagem","Teste de Caso de Uso","Deriva testes a partir de casos de uso (fluxo básico, alternativo, exceções). Bom para testes de sistema/aceite."),
    ("Cap4 - Análise/Modelagem","Técnicas caixa-branca (principais)","Teste de instrução (statement coverage) e Teste de ramificação/decisão (branch/decision coverage)."),
    ("Cap4 - Análise/Modelagem","Cobertura de instrução (Statement)","% de instruções executáveis exercitadas pelos testes. 100% de instrução não garante 100% de ramificação."),
    ("Cap4 - Análise/Modelagem","Cobertura de ramificação/decisão (Branch/Decision)","% de resultados de decisão (verdadeiro/falso) exercitados. 100% de decisão implica 100% de instrução (mas não o contrário)."),
    ("Cap4 - Análise/Modelagem","Valor da cobertura de código","Mede o quanto o código foi exercitado; ajuda a achar áreas não testadas. Não garante ausência de defeitos nem qualidade dos testes."),
    ("Cap4 - Análise/Modelagem","Teste exploratório","Testes simultaneamente modelados, executados e aprendidos. Guiado por charter. Útil quando há pouco tempo ou documentação limitada."),
    ("Cap4 - Análise/Modelagem","Teste baseado em checklist","Testador usa uma lista de itens/condições a verificar. Checklist pode ser baseada em experiência, padrões ou riscos."),
    ("Cap4 - Análise/Modelagem","Adivinhação de erro (Error Guessing)","Técnica baseada na experiência para antecipar erros, defeitos e falhas comuns (ex.: divisão por zero, entrada vazia)."),
    ("Cap4 - Análise/Modelagem","Critérios de aceite (formatos)","Podem ser orientados a regras (checklist) ou orientados a cenários (Given/When/Then - BDD). Devem ser claros, testáveis e acordados."),
    ("Cap4 - Análise/Modelagem","ATDD - Critérios de aceite","No ATDD, critérios de aceite são definidos colaborativamente antes da implementação e servem como base para testes de aceite."),
    # Cap 5
    ("Cap5 - Gerenciamento","Planejamento de teste","Define objetivos, abordagem, recursos, cronograma, critérios de entrada/saída, riscos. Produz plano de teste."),
    ("Cap5 - Gerenciamento","Critérios de entrada e saída","Entrada (Definition of Ready): pré-condições para iniciar atividade (ex.: ambiente pronto). Saída (Definition of Done): condições para concluir (ex.: 95% casos executados, sem defeitos críticos abertos)."),
    ("Cap5 - Gerenciamento","Estimativa de teste (técnicas)","Métricas-based (ex.: dados históricos), Expert-based (Wideband Delphi, Planning Poker)."),
    ("Cap5 - Gerenciamento","Pirâmide de testes","Modelo que sugere muitos testes de unidade (base), menos de integração (meio), poucos de UI/E2E (topo). Favorece feedback rápido e baixo custo."),
    ("Cap5 - Gerenciamento","Quadrantes de teste","Q1: tecnologia, suporta equipe (unit/component). Q2: negócio, suporta equipe (funcional, histórias). Q3: negócio, critica produto (exploratório, UAT). Q4: tecnologia, critica produto (performance, segurança)."),
    ("Cap5 - Gerenciamento","Gerenciamento de riscos","Risco = probabilidade x impacto. Análise de risco: identificação e avaliação. Controle de risco: mitigação, monitoramento, contingência."),
    ("Cap5 - Gerenciamento","Risco de produto vs risco de projeto","Produto: software pode falhar em atender necessidades (funcional, desempenho, segurança). Projeto: problemas que afetam o andamento (atraso, falta de recursos, habilidade)."),
    ("Cap5 - Gerenciamento","Análise de risco do produto","Usada para priorizar testes, definir profundidade/escopo, escolher técnicas. Testes focam nas áreas de maior risco."),
    ("Cap5 - Gerenciamento","Métricas de teste","Monitoram progresso, qualidade e eficácia. Exemplos: % casos executados, densidade de defeitos, taxa de aprovação, cobertura, defeitos encontrados vs corrigidos."),
    ("Cap5 - Gerenciamento","Relatório de progresso vs Relatório de conclusão","Progresso: status durante o teste (andamento, bloqueios, riscos). Conclusão: resumo ao final (o que foi testado, defeitos, cobertura, lições aprendidas, recomendação)."),
    ("Cap5 - Gerenciamento","Gerenciamento de defeitos","Processo de registrar, classificar, priorizar, atribuir, corrigir, verificar e fechar defeitos. Relato deve ser claro e reproduzível."),
    ("Cap5 - Gerenciamento","Conteúdo típico de um relatório de defeito","ID, título, resumo, passos para reproduzir, resultado esperado x atual, severidade/prioridade, ambiente, evidências (logs/screenshots), status."),
    ("Cap5 - Gerenciamento","Gerenciamento de configuração","Controla versões e integridade de itens de teste (casos, scripts, dados, ambientes, builds). Permite rastreabilidade e reprodução."),
    # Cap 6
    ("Cap6 - Ferramentas","Categorias de ferramentas de teste","Gestão de testes, teste estático, automação funcional, performance, segurança, cobertura, análise de código, CI/CD, colaboração/defeitos."),
    ("Cap6 - Ferramentas","Benefícios da automação de teste","Redução de trabalho repetitivo, maior consistência, execução mais rápida, melhor cobertura de regressão, feedback rápido em CI."),
    ("Cap6 - Ferramentas","Riscos da automação de teste","Expectativas irreais, custo inicial alto, manutenção de scripts, dependência de ferramenta, falso senso de segurança."),
    ("Cap6 - Ferramentas","Sucesso com ferramentas","Avaliar necessidade, prova de conceito, piloto, padrão de uso, treinamento, métricas de ROI, integração ao processo."),
    # Extras práticos
    ("Geral - Prova","Formato da prova CTFL v4.0 (BSTQB/ISTQB)","40 questões de múltipla escolha. 60 minutos (75 min para não nativos). Aprovação: 65% = 26 acertos."),
    ("Geral - Prova","Dica de prova: como ler questões","Leia o enunciado com calma; identifique palavras-chave (MELHOR, EXCETO, NÃO). Elimine opções claramente erradas. Atenção em 'SELECIONE DUAS'."),
    ("Geral - Prova","Dica de prova: gestão do tempo","60 min / 40 questões = ~1,5 min por questão. Marque as difíceis e volte depois. Não deixe em branco."),
]

def build_flashcards_sheet():
    widths = [1.2, 4.5, 10.5, 14.0, 2.5]
    rows = []
    rows.append(row([cell('FLASHCARDS CTFL (baseados no Syllabus CTFL 4.0 BR e Resumão CTFL - Thiago Andrade)', 'Header'), cell_empty(None,4)], 'ro1'))
    rows.append(row([cell('Use o filtro na coluna "Status" para revisar só os que marcou como "Rever". Estude a Frente e tente responder antes de ler o Verso.', 'Note'), cell_empty(None,4)], 'ro1'))
    rows.append(row([cell_empty(None,5)], 'ro1'))
    rows.append(row([cell('ID','Hdr'), cell('Capítulo/Tema','Hdr'), cell('Frente (pergunta/conceito)','Hdr'), cell('Verso (resposta)','Hdr'), cell('Status','Hdr')], 'ro1'))
    for i,(cap,frente,verso) in enumerate(FLASHCARDS, start=1):
        rows.append(row([
            cell(i,None,None,'float'),
            cell(cap,'QText'),
            cell(frente,'QText'),
            cell(verso,'QText'),
            cell('Rever','Input')
        ], 'roQ'))
    return sheet('Flashcards', ''.join(rows), widths)

def build_resumo_sheet(name, title, text, max_lines=250):
    widths = [22]
    rows = []
    rows.append(row([cell(title,'Header')], 'ro1'))
    rows.append(row([cell('Trechos extraídos do PDF para apoio ao estudo (use junto com os flashcards).','Note')], 'ro1'))
    rows.append(row([cell_empty(None,1)], 'ro1'))
    # clean and limit
    lines = []
    for ln in text.splitlines():
        s = ln.rstrip()
        if not s.strip():
            if lines and lines[-1] == '':
                continue
            lines.append('')
        else:
            # skip noisy repeated headers/footers
            if re.search(r'^\s*P.gina\s+\d+', s): continue
            if re.search(r'Certified Tester', s) and len(s.strip()) < 60: continue
            if re.search(r'Vers.o\s+20\d{2}', s) and len(s.strip()) < 60: continue
            lines.append(s.strip())
        if len(lines) >= max_lines:
            break
    for ln in lines:
        style = 'Hdr' if (ln.isupper() and len(ln) > 6) or re.match(r'^\d+(\.\d+)*\s+\S', ln) else 'Note'
        rows.append(row([cell(ln, style)], 'ro1'))
    return sheet(name, ''.join(rows), widths)

def build_flash_instrucoes():
    widths=[20]
    lines = [
        'FLASHCARDS CTFL - MATERIAL DE APOIO (OpenOffice/LibreOffice)',
        '',
        'Fontes incluídas no projeto:',
        '- syllabus_ctfl_4.0br.pdf (Syllabus CTFL 4.0 BR)',
        '- Resumão CTFL - Thiago Andrade.pdf',
        '',
        'Como estudar com os flashcards:',
        '1) Abra a aba "Flashcards".',
        '2) Cubra/ignore a coluna "Verso" e tente responder a "Frente".',
        '3) Leia o Verso e marque o Status: "Sei" ou "Rever".',
        '4) Use Filtro (AutoFiltro) na coluna Status para revisar apenas "Rever".',
        '5) Repita até marcar a maioria como "Sei".',
        '',
        'Abas extras:',
        '- Resumo_Syllabus: trechos extraídos do syllabus_ctfl_4.0br.pdf para consulta rápida.',
        '- Resumo_Resumao: trechos extraídos do Resumão CTFL - Thiago Andrade.pdf.',
        '',
        'Dica: combine flashcards (memorização) + simulados (prática de prova) para chegar forte no exame.',
        '',
        'Gerado em: ' + datetime.now().strftime('%Y-%m-%d %H:%M'),
    ]
    rows=[]
    for i,ln in enumerate(lines):
        rows.append(row([cell(ln,'Header' if i==0 else ('Hdr' if ln.endswith(':') else 'Note'))],'ro1'))
    return sheet('Instrucoes', ''.join(rows), widths)

def build_flash_ods(output_path, a_keys, b_keys_unused=None):
    # build content
    # reuse same ODS infrastructure by building content manually
    sheets = [
        build_flash_instrucoes(),
        build_flashcards_sheet(),
        build_resumo_sheet('Resumo_Syllabus', 'Resumo / Trechos - Syllabus CTFL 4.0 BR (syllabus_ctfl_4.0br.pdf)', read_txt('syllabus.txt'), 300),
        build_resumo_sheet('Resumo_Resumao', 'Resumo / Trechos - Resumão CTFL (Resumão CTFL - Thiago Andrade.pdf)', read_txt('resumao.txt'), 300),
    ]
    with zipfile.ZipFile(output_path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/vnd.oasis.opendocument.spreadsheet', compress_type=zipfile.ZIP_STORED)
        z.writestr('content.xml', content_xml(''.join(sheets)))
        z.writestr('styles.xml', styles_xml())
        z.writestr('meta.xml', meta_xml())
        z.writestr('META-INF/manifest.xml', manifest_xml(False))

def main():
    print('Extraindo textos dos PDFs...')
    extract()
    print('Lendo e parseando simulados...')
    a_q = parse_questions(read_txt('A_q_layout.txt'))
    a_a = parse_answer_key(read_txt('A_a_raw.txt'))
    b_q = parse_questions(read_txt('B_q_layout.txt'))
    b_a = parse_answer_key(read_txt('B_a_raw.txt'))
    print(f'Simulado A: {len(a_q)} questões, {len(a_a)} respostas')
    print(f'Simulado B: {len(b_q)} questões, {len(b_a)} respostas')

    sheets = [
        build_instrucoes(),
        build_dashboard(len(a_q), len(b_q)),
        build_simulado_sheet('Simulado_A', a_q, a_a),
        build_simulado_sheet('Simulado_B', b_q, b_a),
    ]
    answer_keys = {'Simulado_A': a_a, 'Simulado_B': b_a}
    # adiciona flashcards e resumos na mesma planilha
    sheets.append(build_flash_instrucoes())
    sheets.append(build_flashcards_sheet())
    sheets.append(build_resumo_sheet('Resumo_Syllabus', 'Resumo / Trechos - Syllabus CTFL 4.0 BR (syllabus_ctfl_4.0br.pdf)', read_txt('syllabus.txt'), 300))
    sheets.append(build_resumo_sheet('Resumo_Resumao', 'Resumo / Trechos - Resumão CTFL (Resumão CTFL - Thiago Andrade.pdf)', read_txt('resumao.txt'), 300))

    out = os.path.join(BASE, 'CTFL_Treino_Completo.ods')
    build_ods(out, sheets, answer_keys)
    print(f'Planilha única gerada: {out}')

if __name__ == '__main__':
    main()

