# CTFL Universe — Sistema de Treino NodeJS

Sistema web local para treinar a certificação **ISTQB/BSTQB CTFL**, com simulados no modo prova, timer, flashcards e dashboard em tema azul universo com detalhes em amarelo manga.

## Como executar

```bash
cd D:\ProjetoCtflPlanilha
npm start
```

Acesse: **http://localhost:3000**

Para regerar os dados a partir dos PDFs (questões, respostas, flashcards e resumos):

```bash
npm run export
```

## Funcionalidades

- **Dashboard** com média geral, melhor simulado, quantidade de provas feitas e previsão de aprovação.
- **Simulados A e B** com as 40 questões dos PDFs de amostra CTFL 1.7 BR.
- **Modo prova**: gabarito oculto; resultado aparece somente ao clicar **Finalizar**.
- **Dropdown** de respostas (a, b, c, d, e), contador de respondidas.
- **Timer regressivo de 60 minutos**, atualizado em tempo real.
- **Flashcards** com frente/verso, marcar **Sei** ou **Rever** e navegação/aleatório.
- **Resumos** extraídos do `syllabus_ctfl_4.0br.pdf` e do `Resumão CTFL - Thiago Andrade.pdf`.
- Progresso salvo em `data/progress.json`.
- Visual: gradiente azul universo, estrelas e acentos amarelo manga.

## Critério de aprovação

CTFL v4.0: 40 questões, 60 minutos (75 min para não nativo, quando aplicável), aprovação com **65% = 26 acertos**.

## Arquivos principais

- `server.js` — servidor HTTP NodeJS (sem dependências externas).
- `public/index.html`, `public/styles.css`, `public/app.js` — interface.
- `exportar_dados.js` — extrai dados dos PDFs para `data/ctfl-data.json`.
- `data/ctfl-data.json` — base de questões, respostas, flashcards e resumos.
- `data/progress.json` — progresso do usuário.
