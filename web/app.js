'use strict';

/* ================= utilidades ================= */

const $ = (s, r = document) => r.querySelector(s);
const SVG = 'http://www.w3.org/2000/svg';
const ATIVAS = new Set(['fila', 'baixando', 'processando']);

function el(tag, props = {}, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'text') n.textContent = v;
    else if (k === 'style') n.style.cssText = v;
    else if (k === 'dataset') Object.assign(n.dataset, v);
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) {
    if (f == null || f === false) continue;
    n.append(f instanceof Node ? f : document.createTextNode(String(f)));
  }
  return n;
}

function icone(nome) {
  const s = document.createElementNS(SVG, 'svg');
  s.setAttribute('class', 'ic');
  s.setAttribute('aria-hidden', 'true');
  const u = document.createElementNS(SVG, 'use');
  u.setAttribute('href', '#i-' + nome);
  s.append(u);
  return s;
}

function imagem(capas, alt = '') {
  const lista = (capas || []).filter(Boolean);
  const img = el('img', { alt, decoding: 'async', referrerpolicy: 'no-referrer' });
  let i = 0;
  img.addEventListener('load', () => img.classList.add('carregada'));
  img.addEventListener('error', () => { if (++i < lista.length) img.src = lista[i]; });
  if (lista.length) img.src = lista[0];
  return img;
}

/* ================= ponte com o Python ================= */

const ponte = (() => {
  const token = window.__DOKA_TOKEN;
  const pronta = token ? Promise.resolve() : new Promise((ok) => {
    if (window.pywebview?.api?.inicio) return ok();
    window.addEventListener('pywebviewready', () => ok(), { once: true });
  });
  async function chamar(nome, ...args) {
    await pronta;
    if (token) {
      const r = await fetch('/api/' + nome, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Doka-Token': token },
        body: JSON.stringify(args),
      });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }
    return window.pywebview.api[nome](...args);
  }
  return { chamar, pronta };
})();

/* ================= formatação ================= */

const N0 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
const N1 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

function tamanho(b) {
  if (!b || !isFinite(b) || b <= 0) return '';
  const u = ['B', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
  return `${i >= 2 && b < 10 ? N1.format(b) : N0.format(b)} ${u[i]}`;
}

const doisDigitos = (n) => String(n).padStart(2, '0');

function duracao(s) {
  s = Math.round(s || 0);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), ss = s % 60;
  return h ? `${h}:${doisDigitos(m)}:${doisDigitos(ss)}` : `${m}:${doisDigitos(ss)}`;
}

function duracaoLonga(s) {
  const m = Math.round((s || 0) / 60);
  if (m < 60) return `${Math.max(m, 1)} min`;
  return `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
}

function restante(s) {
  if (s == null || !isFinite(s) || s <= 0) return '';
  s = Math.max(1, Math.round(s));
  if (s < 60) return `${s === 1 ? 'falta' : 'faltam'} ${s} s`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m === 1 ? 'falta' : 'faltam'} ${m} min`;
  return `faltam ${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
}

function visualizacoes(n) {
  if (n == null) return '';
  if (n >= 1e9) return `${N1.format(n / 1e9)} bi de visualizações`;
  if (n >= 1e6) return `${(n >= 1e8 ? N0 : N1).format(n / 1e6)} mi de visualizações`;
  if (n >= 1e3) return `${N0.format(n / 1e3)} mil visualizações`;
  return `${n} ${n === 1 ? 'visualização' : 'visualizações'}`;
}

function dataBR(s) {
  if (!/^\d{8}$/.test(s || '')) return '';
  const d = new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8));
  return d.toLocaleDateString('pt-BR', { day: 'numeric', month: 'short', year: 'numeric' });
}

/* ================= vocabulário ================= */

const MODOS = {
  av: { nome: 'Vídeo com som', num: 1, desc: 'MP4 ou MKV, de 144p a 8K' },
  a: { nome: 'Só o áudio', num: 2, desc: 'MP3, M4A, Opus, WAV ou FLAC' },
  v: { nome: 'Só o vídeo', num: 3, desc: 'Sem a faixa de som, pra editar' },
};
const RECIPIENTES = {
  mp4: { nome: 'MP4', ajuda: 'Abre em qualquer lugar: TV, celular e editores de vídeo.' },
  mkv: { nome: 'MKV', ajuda: 'Guarda o melhor codec que o YouTube oferece (AV1 ou VP9) e o áudio Opus. Ótimo para assistir no PC e arquivar.' },
};
const FORMATOS_AUDIO = {
  mp3: { nome: 'MP3', ajuda: 'O mais compatível: toca em qualquer aparelho.' },
  m4a: { nome: 'M4A', ajuda: 'AAC. Vai bem no iPhone, no Mac e no WhatsApp.' },
  opus: { nome: 'Opus', ajuda: 'A melhor qualidade por megabyte. É o formato que o YouTube usa.' },
  wav: { nome: 'WAV', ajuda: 'Sem compressão, para editar. O arquivo fica grande.', semPerdas: true },
  flac: { nome: 'FLAC', ajuda: 'Sem perdas e bem menor que o WAV.', semPerdas: true },
};
const QUALIDADES = ['0', '320', '256', '192', '128'];
const VOLUMES = [50, 100, 200, 500, 1000, 10000, 100000, 1000000];
const VOLUME_MAX = VOLUMES[VOLUMES.length - 1];
const rotuloVolume = (v) => (v === 100 ? 'Original' : `${v.toLocaleString('pt-BR')}%`);

function ajudaVolume(v) {
  if (v < 100) return 'Mais baixo que o original.';
  if (v === 100) return 'Sem mexer no volume.';
  if (v <= 1000) return 'Bem mais alto. As partes fortes já começam a distorcer.';
  if (v < VOLUME_MAX) return 'Estourado: o som satura quase o tempo todo.';
  return 'Estouradaço: no talo, o som satura do começo ao fim. Cuidado com o fone.';
}
const RES_LISTA = [2160, 1440, 1080, 720, 480, 360];
const RES_TAGS = { 4320: '8K', 2160: '4K', 1440: '2K' };

/* ================= estado ================= */

const est = {
  pronto: false,
  prefs: {},
  modo: 'av',
  info: null,
  aba: 'youtube',
  lendo: false,
  leitura: 0,
  urlLida: '',
  sugerida: '',
  dispensadas: new Set(),
  novas: new Set(),
  sel: {
    p: null, container: 'mp4', audioId: null, audioManual: false, idioma: '',
    audioFormato: 'mp3', audioQualidade: '320', volume: 100, capa: true, legendas: false,
  },
};
const ui = {};
const link = $('#link');

/* ================= seleção e estimativas ================= */

function formatoVideo() {
  const r = est.info?.resolucoes?.find((x) => x.p === est.sel.p);
  return r ? r[est.sel.container] : null;
}

function faixasDoIdioma() {
  return (est.info?.audios || []).filter((a) => (a.idioma || '') === (est.sel.idioma || ''));
}

function melhorFaixa(recipiente = est.sel.container) {
  const fs = faixasDoIdioma();
  if (!fs.length) return null;
  const preferido = recipiente === 'mp4' ? 'AAC' : 'Opus';
  const pontos = (a) => (a.codec === preferido ? 1e4 : 0) + (a.canais <= 2 ? 5e3 : 0) + a.abr;
  return [...fs].sort((x, y) => pontos(y) - pontos(x))[0];
}

function faixaAtual() {
  return faixasDoIdioma().find((a) => a.id === est.sel.audioId) || melhorFaixa();
}

function faixaParaAudio() {
  const fs = faixasDoIdioma();
  if (!fs.length) return null;
  const { audioFormato: f, audioQualidade: q } = est.sel;
  const estereo = fs.filter((a) => a.canais <= 2);
  const base = estereo.length ? estereo : fs;
  const melhor = (lista) => [...lista].sort((x, y) => y.abr - x.abr)[0];
  if (q === '0' && f === 'm4a') return melhor(base.filter((a) => a.codec === 'AAC')) || melhor(base);
  if (q === '0' && f === 'opus') return melhor(base.filter((a) => a.codec === 'Opus')) || melhor(base);
  return [...base].sort((x, y) => (y.abr - x.abr) || ((y.codec === 'Opus') - (x.codec === 'Opus')))[0];
}

function rotuloQualidade() {
  const { audioFormato: f, audioQualidade: q } = est.sel;
  if (FORMATOS_AUDIO[f].semPerdas) return 'sem perdas';
  if (q === '0') return f === 'mp3' ? 'VBR máxima' : 'original';
  return `${q} kbps`;
}

function estimativa() {
  const i = est.info, s = est.sel, dur = i?.duracao || 0;
  if (!i || i.tipo === 'playlist') return null;
  if (est.modo === 'a') {
    const f = s.audioFormato, q = s.audioQualidade, fonte = faixaParaAudio();
    if (f === 'wav') return dur * 48000 * 4;
    if (f === 'flac') return dur * 48000 * 4 * 0.58;
    if (q === '0') return f === 'mp3' ? dur * 245000 / 8 : (fonte?.tamanho || (fonte ? fonte.abr * 125 * dur : null));
    return dur * Number(q) * 125;
  }
  const v = formatoVideo();
  if (!v) return null;
  let t = v.tamanho || 0;
  if (est.modo === 'av' && !v.com_audio) t += faixaAtual()?.tamanho || 0;
  return t || null;
}

function podeBaixar() {
  const i = est.info;
  if (!i || est.lendo) return false;
  if (i.tipo === 'playlist' || est.modo === 'a') return true;
  return Boolean(formatoVideo());
}

function escolherPadroes() {
  const i = est.info, s = est.sel;
  s.audioManual = false;
  const alvo = Number(est.prefs.altura) || 1080;
  if (i.tipo === 'playlist') {
    s.p = RES_LISTA.find((p) => p <= alvo) || 1080;
    return;
  }
  const res = i.resolucoes || [];
  s.p = (res.find((r) => r.p <= alvo) || res[res.length - 1])?.p ?? null;
  const idiomas = i.idiomas || [];
  const pref = est.prefs.idioma;
  s.idioma = (idiomas.find((x) => pref && x.codigo === pref) || idiomas.find((x) => x.original) || idiomas[0])?.codigo ?? '';
  s.audioId = melhorFaixa()?.id ?? null;
  if (!res.length) est.modo = 'a';
}

/* ================= preferências ================= */

let prefsPendentes = {};
let timerPrefs = null;
function salvarPrefs(p) {
  Object.assign(est.prefs, p);
  Object.assign(prefsPendentes, p);
  clearTimeout(timerPrefs);
  timerPrefs = setTimeout(() => {
    const envio = prefsPendentes;
    prefsPendentes = {};
    ponte.chamar('preferencias', envio).catch(() => {});
  }, 400);
}

/* ================= palco: vazio, carregando, vídeo, playlist ================= */

function renderPalco() {
  const palco = $('#palco');
  if (est.lendo) palco.replaceChildren(vistaCarregando());
  else if (!est.info) palco.replaceChildren(vistaVazia());
  else {
    const previa = est.info.tipo === 'playlist' ? previaLista(est.info) : previaVideo(est.info);
    palco.replaceChildren(previa, montarOpcoes());
  }
  sincronizar();
}

function vistaVazia() {
  return el('section', { class: 'vazio' },
    el('h1', { text: 'Cole um link pra começar.' }),
    el('p', { text: 'Vídeos, Shorts, músicas e playlists do YouTube. Escolha o que baixar; dá para trocar depois.' }),
    el('div', { class: 'mapa', role: 'group', 'aria-label': 'O que baixar' },
      Object.entries(MODOS).map(([id, m]) => el('button', {
        class: 'mapa-linha', type: 'button', dataset: { modo: id },
        'aria-pressed': String(est.modo === id), onclick: () => definirModo(id),
      },
      el('span', { class: 'num', text: m.num }),
      el('span', { class: 'mapa-trilho', 'aria-hidden': 'true' }, el('i'), el('i'), el('i')),
      el('span', { class: 'mapa-texto' }, el('b', { text: m.nome }), el('small', { text: m.desc }))))),
    el('div', { class: 'atalhos' },
      el('span', { class: 'atalho' }, el('kbd', { text: 'Ctrl' }), el('kbd', { text: 'V' }), 'cola o link de qualquer lugar'),
      el('span', { class: 'atalho' }, el('kbd', { text: '1' }), el('kbd', { text: '2' }), el('kbd', { text: '3' }), 'trocam o que baixar'),
      el('span', { class: 'atalho' }, el('kbd', { text: 'Ctrl' }), el('kbd', { text: 'Enter' }), 'baixa')));
}

function vistaCarregando() {
  const barra = (w, h, mt = 0) => el('div', { class: 'esqueleto', style: `width:${w};height:${h}px;margin-top:${mt}px` });
  return el('div', { class: 'previa', 'aria-busy': 'true', 'aria-label': 'Lendo o link' },
    el('div', { class: 'previa-capa esqueleto' }),
    el('div', { class: 'previa-texto' }, barra('88%', 22), barra('56%', 22, 8), barra('28%', 14, 20), barra('42%', 14, 8)));
}

function botaoFechar() {
  return el('button', { class: 'icone-botao previa-fechar', type: 'button', title: 'Fechar', 'aria-label': 'Fechar', onclick: limparVideo }, icone('x'));
}

function previaVideo(i) {
  const meta = [visualizacoes(i.visualizacoes), dataBR(i.data)].filter(Boolean).join(' · ');
  return el('article', { class: 'previa' },
    el('div', { class: 'previa-capa' }, imagem(i.capas), i.duracao ? el('span', { class: 'selo', text: duracao(i.duracao) }) : null),
    el('div', { class: 'previa-texto' },
      el('h1', { class: 'previa-titulo', text: i.titulo, title: i.titulo }),
      i.canal ? el('p', { class: 'previa-canal', text: i.canal }) : null,
      meta ? el('p', { class: 'previa-meta', text: meta }) : null,
      i.lista ? el('button', {
        class: 'previa-lista', type: 'button',
        onclick: () => lerLink(`https://www.youtube.com/playlist?list=${i.lista}`),
      }, icone('lista'), 'Baixar a playlist inteira', el('span', { text: 'em vez deste vídeo' })) : null),
    botaoFechar());
}

function previaLista(i) {
  const meta = [`${i.quantidade} ${i.quantidade === 1 ? 'vídeo' : 'vídeos'}`, i.duracao ? duracaoLonga(i.duracao) : null].filter(Boolean).join(' · ');
  const itens = (i.itens || []).slice(0, 6);
  return el('div', {},
    el('article', { class: 'previa' },
      el('div', { class: 'previa-capa' }, imagem(i.capas), el('span', { class: 'selo' }, icone('lista'), String(i.quantidade))),
      el('div', { class: 'previa-texto' },
        el('h1', { class: 'previa-titulo', text: i.titulo, title: i.titulo }),
        i.canal ? el('p', { class: 'previa-canal', text: i.canal }) : null,
        el('p', { class: 'previa-meta', text: meta })),
      botaoFechar()),
    el('ol', { class: 'itens-lista' },
      itens.map((it, n) => el('li', {},
        el('span', { text: n + 1 }),
        el('span', { text: it.titulo, title: it.titulo }),
        el('span', { text: it.duracao ? duracao(it.duracao) : '' }))),
      i.quantidade > itens.length ? el('li', { class: 'mais' }, el('span'), el('span', { text: `e mais ${i.quantidade - itens.length}` })) : null));
}

/* ================= opções ================= */

function linha(rotulo, corpo, modos) {
  return el('div', { class: 'opcao', dataset: { modos: modos.join(' ') } },
    el('span', { class: 'opcao-rotulo', text: rotulo }),
    el('div', { class: 'opcao-corpo' }, corpo));
}

function grupo(classe, itens, aoEscolher, rotulo) {
  return el('div', { class: classe, role: 'radiogroup', 'aria-label': rotulo },
    itens.map(([valor, nome]) => el('button', {
      class: classe === 'chips' ? 'chip' : null, type: 'button', role: 'radio',
      dataset: { valor }, onclick: () => aoEscolher(valor),
    }, nome)));
}

function marcar(container, valor) {
  for (const b of container.querySelectorAll('[role=radio]')) {
    b.setAttribute('aria-checked', String(b.dataset.valor === String(valor)));
  }
}

function chave(texto, ligado, aoMudar) {
  const input = el('input', { type: 'checkbox', onchange: (e) => aoMudar(e.target.checked) });
  input.checked = ligado;
  return el('label', { class: 'chave' }, input, el('span', { class: 'chave-trilho' }), texto);
}

function montarOpcoes() {
  const i = est.info, s = est.sel, lista = i.tipo === 'playlist';

  ui.modos = el('div', { class: 'segmentado modos', role: 'radiogroup', 'aria-label': 'O que baixar' },
    Object.entries(MODOS).map(([id, m]) => el('button', {
      type: 'button', role: 'radio', dataset: { modo: id, valor: id }, onclick: () => definirModo(id),
      disabled: !lista && id !== 'a' && !(i.resolucoes || []).length,
    }, el('span', { class: 'num', text: m.num }), m.nome)));

  ui.resolucoes = el('div', { class: 'resolucoes', role: 'radiogroup', 'aria-label': 'Resolução' });

  ui.recipiente = grupo('segmentado', Object.entries(RECIPIENTES).map(([id, r]) => [id, r.nome]), (id) => {
    s.container = id;
    if (!s.audioManual) s.audioId = melhorFaixa()?.id ?? null;
    salvarPrefs({ container: id });
    sincronizar();
  }, 'Formato do vídeo');
  ui.ajudaRecipiente = el('p', { class: 'ajuda' });

  ui.faixas = el('div', { class: 'chips', role: 'radiogroup', 'aria-label': 'Faixa de áudio' });

  ui.idioma = el('select', {
    class: 'seletor', 'aria-label': 'Idioma do áudio',
    onchange: (e) => {
      const escolhido = (i.idiomas || []).find((x) => x.codigo === e.target.value);
      s.idioma = e.target.value;
      s.audioManual = false;
      s.audioId = melhorFaixa()?.id ?? null;
      salvarPrefs({ idioma: escolhido && !escolhido.original ? escolhido.codigo : null });
      sincronizar();
    },
  });
  const temIdiomas = !lista && (i.idiomas || []).length > 1;
  if (temIdiomas) {
    ui.idioma.replaceChildren(...i.idiomas.map((x) => el('option', { value: x.codigo, text: x.nome + (x.original ? ' · original' : '') })));
  }

  ui.formatosAudio = grupo('chips', Object.entries(FORMATOS_AUDIO).map(([id, f]) => [id, f.nome]), (id) => {
    s.audioFormato = id;
    salvarPrefs({ audio_formato: id });
    sincronizar();
  }, 'Formato do áudio');
  ui.ajudaFormatoAudio = el('p', { class: 'ajuda' });

  ui.qualidades = grupo('chips', QUALIDADES.map((q) => [q, q]), (q) => {
    s.audioQualidade = q;
    salvarPrefs({ audio_qualidade: q });
    sincronizar();
  }, 'Qualidade do áudio');
  ui.ajudaQualidade = el('p', { class: 'ajuda' });

  ui.volumes = grupo('chips', VOLUMES.map((v) => [String(v), rotuloVolume(v)]), (v) => {
    s.volume = Number(v);
    sincronizar();
  }, 'Volume do áudio');
  ui.ajudaVolume = el('p', { class: 'ajuda' });

  ui.legendas = chave('Legendas em português, quando houver', s.legendas, (v) => { s.legendas = v; salvarPrefs({ legendas: v }); });
  const capa = chave('Capa e informações dentro do arquivo', s.capa, (v) => { s.capa = v; salvarPrefs({ capa: v }); });

  ui.linhas = [
    linha('O que baixar', ui.modos, ['av', 'a', 'v']),
    linha('Resolução', ui.resolucoes, ['av', 'v']),
    linha('Formato', [ui.recipiente, ui.ajudaRecipiente], ['av', 'v']),
    lista ? null : (ui.linhaAudio = linha('Áudio', ui.faixas, ['av'])),
    temIdiomas ? linha('Idioma', ui.idioma, ['av', 'a']) : null,
    linha('Formato', [ui.formatosAudio, ui.ajudaFormatoAudio], ['a']),
    linha('Qualidade', [ui.qualidades, ui.ajudaQualidade], ['a']),
    linha('Volume', [ui.volumes, ui.ajudaVolume], ['a']),
    linha('Extras', el('div', { class: 'extras' }, capa, ui.legendas), ['av', 'a', 'v']),
  ].filter(Boolean);
  if (lista) ui.linhaAudio = null;
  return el('div', { class: 'opcoes' }, ui.linhas);
}

function renderResolucoes() {
  const i = est.info, s = est.sel, lista = i.tipo === 'playlist';
  const chaveAtual = [lista, s.container, est.modo, s.audioId].join('|');
  if (ui.resolucoes.dataset.chave !== chaveAtual) {
    ui.resolucoes.dataset.chave = chaveAtual;
    const extraAudio = est.modo === 'av' ? (faixaAtual()?.tamanho || 0) : 0;
    const itens = lista ? RES_LISTA.map((p) => ({ p })) : i.resolucoes;
    ui.resolucoes.replaceChildren(...itens.map((r) => {
      const f = r[s.container];
      const fps = f && f.fps > 30 ? f.fps : '';
      const total = f ? (f.tamanho || 0) + (f.com_audio ? 0 : extraAudio) : 0;
      return el('button', {
        class: 'res', type: 'button', role: 'radio', dataset: { valor: r.p },
        onclick: () => { s.p = r.p; salvarPrefs({ altura: r.p }); sincronizar(); },
      },
      el('span', { class: 'res-linha' },
        el('span', { class: 'res-p' }, String(r.p), el('small', { text: 'p' + fps })),
        RES_TAGS[r.p] ? el('span', { class: 'res-tag', text: RES_TAGS[r.p] }) : null),
      lista ? null : el('span', { class: 'res-tam', text: tamanho(total) || '—' }));
    }));
  }
  marcar(ui.resolucoes, s.p);
}

function rotuloCanais(n) {
  return n === 6 ? ' 5.1' : n === 8 ? ' 7.1' : n > 2 ? ` ${n} canais` : '';
}

function renderFaixas() {
  if (!ui.linhaAudio) return;
  const fs = faixasDoIdioma();
  const v = formatoVideo();
  if (est.modo !== 'av' || !fs.length || v?.com_audio) {
    ui.linhaAudio.hidden = true;
    return;
  }
  const chaveAtual = fs.map((a) => a.id).join(',');
  if (ui.faixas.dataset.chave !== chaveAtual) {
    ui.faixas.dataset.chave = chaveAtual;
    ui.faixas.replaceChildren(...fs.map((a) => el('button', {
      class: 'chip', type: 'button', role: 'radio', dataset: { valor: a.id },
      onclick: () => { est.sel.audioId = a.id; est.sel.audioManual = true; sincronizar(); },
    }, a.codec + rotuloCanais(a.canais), el('small', { text: `${a.abr} kbps` }))));
  }
  if (!fs.some((a) => a.id === est.sel.audioId)) est.sel.audioId = melhorFaixa()?.id ?? null;
  marcar(ui.faixas, est.sel.audioId);
}

function ajudaRecipiente() {
  const s = est.sel;
  const v = est.info.tipo === 'playlist' ? null : formatoVideo();
  if (s.container === 'mp4' && v?.codec && v.codec !== 'H.264') {
    return `Nesta resolução o YouTube só entrega ${v.codec}. Abre no VLC, nos navegadores e em players atuais; players antigos podem não abrir.`;
  }
  return RECIPIENTES[s.container].ajuda;
}

function ajudaQualidade() {
  const s = est.sel, f = FORMATOS_AUDIO[s.audioFormato];
  if (f.semPerdas) return 'Formato sem perdas: não tem taxa para escolher.';
  if (s.audioQualidade === '0') {
    return s.audioFormato === 'mp3'
      ? 'MP3 de taxa variável, perto de 245 kbps: a melhor qualidade possível em MP3.'
      : 'Sem recodificar: o áudio sai exatamente como está no YouTube.';
  }
  const fonte = est.info.tipo === 'playlist' ? null : faixaParaAudio();
  if (fonte && Number(s.audioQualidade) > fonte.abr * 1.25) {
    return `O áudio original tem ${fonte.abr} kbps. Uma taxa maior não melhora o som, só aumenta o arquivo.`;
  }
  return '';
}

function sincronizar() {
  $('#app').dataset.modo = est.modo;
  for (const b of document.querySelectorAll('.mapa-linha')) b.setAttribute('aria-pressed', String(b.dataset.modo === est.modo));
  if (est.info && ui.linhas?.[0]?.isConnected) {
    const s = est.sel;
    for (const row of ui.linhas) row.hidden = !row.dataset.modos.split(' ').includes(est.modo);
    marcar(ui.modos, est.modo);
    renderResolucoes();
    marcar(ui.recipiente, s.container);
    ui.ajudaRecipiente.textContent = ajudaRecipiente();
    renderFaixas();
    if (ui.idioma.options.length) ui.idioma.value = s.idioma ?? '';
    marcar(ui.formatosAudio, s.audioFormato);
    ui.ajudaFormatoAudio.textContent = FORMATOS_AUDIO[s.audioFormato].ajuda;
    const semPerdas = Boolean(FORMATOS_AUDIO[s.audioFormato].semPerdas);
    for (const b of ui.qualidades.querySelectorAll('button')) {
      b.disabled = semPerdas;
      if (b.dataset.valor === '0') b.textContent = s.audioFormato === 'mp3' ? 'Máxima' : 'Original';
      else b.replaceChildren(b.dataset.valor, ' ', el('small', { text: 'kbps' }));
    }
    marcar(ui.qualidades, semPerdas ? '' : s.audioQualidade);
    marcar(ui.volumes, s.volume);
    ui.ajudaVolume.textContent = ajudaVolume(s.volume);
    ui.ajudaQualidade.textContent = ajudaQualidade();
    ui.legendas.hidden = est.modo === 'a';
  }
  atualizarRota();
}

function definirModo(modo) {
  if (!MODOS[modo] || est.modo === modo) return;
  const i = est.info;
  if (i?.tipo === 'video' && modo !== 'a' && !(i.resolucoes || []).length) return;
  est.modo = modo;
  salvarPrefs({ modo });
  sincronizar();
}

/* ================= rota (o trajeto antes de baixar) ================= */

function paradasDaRota() {
  const i = est.info, s = est.sel, m = est.modo;
  const total = estimativa();
  const fim = ['Pronto', total ? `≈ ${tamanho(total)}` : 'na pasta escolhida'];
  if (i.tipo === 'playlist') {
    const cada = m === 'a'
      ? `${FORMATOS_AUDIO[s.audioFormato].nome} · ${rotuloQualidade()}`
      : `até ${s.p}p · ${s.container.toUpperCase()}${m === 'v' ? ' · sem som' : ''}`;
    return [['Lista', `${i.quantidade} ${i.quantidade === 1 ? 'vídeo' : 'vídeos'}`], ['Cada vídeo', cada], ['Pronto', 'numa pasta com o nome da lista']];
  }
  if (m === 'a') {
    const fonte = faixaParaAudio(), f = FORMATOS_AUDIO[s.audioFormato];
    const extrai = s.audioQualidade === '0' && s.volume === 100 && (s.audioFormato === 'm4a' || s.audioFormato === 'opus');
    return [
      ['Áudio', fonte ? `${fonte.codec} · ${fonte.abr} kbps` : 'o melhor disponível'],
      [extrai ? 'Extrair' : 'Converter', `${f.nome} · ${rotuloQualidade()}`],
      fim,
    ];
  }
  const v = formatoVideo();
  const rotulo = v ? `${s.p}p${v.fps > 30 ? v.fps : ''}` : 'melhor';
  const recipiente = s.container.toUpperCase();
  const descVideo = [rotulo, v?.codec, tamanho(v?.tamanho)].filter(Boolean).join(' · ');
  if (m === 'v') return [['Vídeo', descVideo], ['Ajustar', `${recipiente}, sem som`], fim];
  const a = faixaAtual();
  if (v?.com_audio || !a) return [['Baixar', descVideo], ['Ajustar', `em ${recipiente}`], fim];
  return [
    ['Vídeo', descVideo],
    ['Áudio', [`${a.codec}${rotuloCanais(a.canais)} ${a.abr} kbps`, tamanho(a.tamanho)].filter(Boolean).join(' · ')],
    ['Juntar', `em ${recipiente}`],
    fim,
  ];
}

function atualizarRota() {
  const partida = $('#partida');
  if (!est.info || est.lendo) {
    partida.hidden = true;
    return;
  }
  partida.hidden = false;
  const rota = $('#rota');
  const paradas = paradasDaRota();
  rota.style.setProperty('--n', paradas.length);
  // Cada parada ganha espaço proporcional ao texto, para nada ficar cortado.
  rota.style.gridTemplateColumns = paradas
    .map(([t, d]) => `minmax(0, ${Math.max(t.length, (d || '').length) + 6}fr)`)
    .join(' ');
  rota.replaceChildren(...paradas.map(([t, d]) => el('li', {}, el('b', { text: t }), el('span', { text: d || ' ', title: d || '' }))));
  const botao = $('#baixar');
  if (!botao.dataset.ocupado) botao.disabled = !podeBaixar();
}

/* ================= baixar ================= */

function resumoPedido() {
  const i = est.info, s = est.sel, m = est.modo;
  let texto;
  if (m === 'a') texto = `${FORMATOS_AUDIO[s.audioFormato].nome} · ${rotuloQualidade()}${s.volume !== 100 ? ` · volume ${rotuloVolume(s.volume)}` : ''}`;
  else {
    const v = i.tipo === 'playlist' ? null : formatoVideo();
    const rotulo = v ? `${s.p}p${v.fps > 30 ? v.fps : ''}` : `até ${s.p}p`;
    texto = [rotulo, s.container.toUpperCase(), m === 'v' ? 'sem som' : null].filter(Boolean).join(' · ');
  }
  return i.tipo === 'playlist' ? `${i.quantidade} ${i.quantidade === 1 ? 'vídeo' : 'vídeos'} · ${texto}` : texto;
}

function montarPedido() {
  const i = est.info, s = est.sel, m = est.modo;
  const pedido = {
    url: i.url, tipo: i.tipo, modo: m, titulo: i.titulo, miniatura: (i.capas || [])[0] || null,
    capa: s.capa, legendas: s.legendas && m !== 'a', container: s.container,
    audio_formato: s.audioFormato, audio_qualidade: s.audioQualidade, volume: s.volume,
    chave_info: i.chave_info || null, resumo: resumoPedido(),
  };
  if (i.tipo === 'playlist') {
    return Object.assign(pedido, { altura: s.p, rotulo: `${s.p}p`, quantidade: i.quantidade });
  }
  if (m === 'a') {
    pedido.audio_id = faixaParaAudio()?.id ?? null;
    return pedido;
  }
  const v = formatoVideo();
  Object.assign(pedido, {
    altura: v?.altura ?? s.p, video_id: v?.id ?? null, tam_video: v?.tamanho ?? null,
    rotulo: v ? `${s.p}p${v.fps > 30 ? v.fps : ''}` : `${s.p}p`,
  });
  if (m === 'av' && v && !v.com_audio) {
    const a = faixaAtual();
    Object.assign(pedido, { audio_id: a?.id ?? null, tam_audio: a?.tamanho ?? null });
  }
  return pedido;
}

async function baixar() {
  const botao = $('#baixar');
  if (!podeBaixar() || botao.dataset.ocupado) return;
  botao.dataset.ocupado = '1';
  botao.disabled = true;
  let r;
  try {
    r = await ponte.chamar('baixar', montarPedido());
  } catch {
    r = { erro: 'Não consegui iniciar o download.' };
  }
  if (r?.erro) {
    aviso(r.erro, { tipo: 'erro' });
    delete botao.dataset.ocupado;
    botao.disabled = !podeBaixar();
    return;
  }
  est.novas.add(r.id);
  const rota = $('#rota');
  rota.classList.remove('partiu');
  void rota.offsetWidth;
  rota.classList.add('partiu');
  botao.replaceChildren(icone('ok'), el('span', { text: 'Na fila' }));
  setTimeout(() => {
    botao.replaceChildren(icone('baixar'), el('span', { text: 'Baixar' }));
    delete botao.dataset.ocupado;
    botao.disabled = !podeBaixar();
  }, 1200);
  atualizarFila();
}

/* ================= link ================= */

function atualizarAcaoLink() {
  const v = link.value.trim();
  const buscar = Boolean(v) && v !== est.urlLida;
  const botao = $('#acao-link');
  if (botao.dataset.modo === (buscar ? 'buscar' : 'colar')) return;
  botao.dataset.modo = buscar ? 'buscar' : 'colar';
  botao.replaceChildren(icone(buscar ? 'seta' : 'colar'), el('span', { text: buscar ? 'Buscar' : 'Colar' }));
}

function mostrarErro(texto, neutro = false) {
  const p = $('#link-erro');
  p.classList.toggle('neutro', neutro);
  p.replaceChildren(icone('alerta'), el('span', { text: texto }));
  p.hidden = false;
}

function esconderErro() {
  $('#link-erro').hidden = true;
}

async function lerLink(texto) {
  texto = (texto || '').trim();
  if (!texto) return;
  esconderSugestao();
  const n = ++est.leitura;
  est.lendo = true;
  est.urlLida = texto;
  est.info = null;
  link.value = texto;
  $('#form-link').classList.add('lendo');
  esconderErro();
  atualizarAcaoLink();
  renderPalco();
  let r;
  try {
    r = await ponte.chamar('info', texto);
  } catch {
    r = { erro: 'Não consegui falar com o Doka. Feche e abra de novo.' };
  }
  if (n !== est.leitura || r?.substituida) return;
  est.lendo = false;
  $('#form-link').classList.remove('lendo');
  if (r?.erro) {
    est.urlLida = '';
    mostrarErro(r.erro);
    atualizarAcaoLink();
    renderPalco();
    return;
  }
  est.info = r.dados;
  escolherPadroes();
  renderPalco();
}

function limparVideo() {
  est.leitura++;
  est.info = null;
  est.lendo = false;
  est.urlLida = '';
  link.value = '';
  $('#form-link').classList.remove('lendo');
  esconderErro();
  atualizarAcaoLink();
  renderPalco();
  link.focus();
}

async function colar() {
  let t = '';
  try { t = await ponte.chamar('area_de_transferencia'); } catch { /* sem acesso */ }
  if (!t) {
    mostrarErro('A área de transferência não tem um link. Copie o endereço do vídeo e tente de novo.', true);
    return;
  }
  lerLink(t);
}

async function verificarAreaDeTransferencia() {
  if (!est.pronto || est.lendo) return;
  let t = '';
  try { t = await ponte.chamar('area_de_transferencia'); } catch { return; }
  const atual = link.value.trim();
  if (!t || !/youtu\.?be/i.test(t) || t === atual || t === est.urlLida || est.dispensadas.has(t)) {
    esconderSugestao();
    return;
  }
  est.sugerida = t;
  $('#sugestao-url').textContent = t.replace(/^https?:\/\/(www\.)?/i, '');
  $('#sugestao').hidden = false;
}

function esconderSugestao() {
  $('#sugestao').hidden = true;
}

/* ================= fila ================= */

const tarefasUI = new Map();
const estadosVistos = new Map();
let filaOcupada = false;
let filaDeNovo = false;
let timerFila = null;

async function atualizarFila() {
  if (filaOcupada) { filaDeNovo = true; return; }
  filaOcupada = true;
  clearTimeout(timerFila);
  let ativa = false;
  try {
    const r = await ponte.chamar('estado');
    const lista = r?.tarefas || [];
    ativa = lista.some((t) => ATIVAS.has(t.estado));
    renderFila(lista);
  } catch (e) {
    console.error(e);
  } finally {
    filaOcupada = false;
    if (filaDeNovo) { filaDeNovo = false; atualizarFila(); }
    else if (!document.hidden) timerFila = setTimeout(atualizarFila, ativa ? 400 : 10000);
  }
}

function renderFila(lista) {
  const ol = $('#fila');
  const vistos = new Set();
  let anterior = null;
  for (const t of lista) {
    vistos.add(t.id);
    let li = tarefasUI.get(t.id);
    if (!li) {
      li = criarTarefa(t);
      tarefasUI.set(t.id, li);
    }
    atualizarTarefa(li, t);
    const esperado = anterior ? anterior.nextElementSibling : ol.firstElementChild;
    if (esperado !== li) ol.insertBefore(li, esperado);
    anterior = li;
    const antes = estadosVistos.get(t.id);
    if (antes && ATIVAS.has(antes) && antes !== t.estado) anunciar(t);
    estadosVistos.set(t.id, t.estado);
  }
  for (const [id, li] of tarefasUI) {
    if (!vistos.has(id)) {
      li.remove();
      tarefasUI.delete(id);
      estadosVistos.delete(id);
    }
  }
  $('#fila-vazia').hidden = lista.length > 0;
  $('#limpar').hidden = !lista.some((t) => !ATIVAS.has(t.estado));
}

function anunciar(t) {
  if (t.estado === 'pronto') {
    aviso([el('b', { text: 'Pronto: ' }), t.titulo], {
      cor: t.modo, acao: [t.tipo === 'playlist' ? 'Abrir pasta' : 'Abrir', () => acao('abrir', t.id)],
    });
  } else if (t.estado === 'erro') {
    aviso([el('b', { text: 'Não deu certo: ' }), t.titulo], { tipo: 'erro' });
  }
}

function criarTarefa(t) {
  const r = {};
  const li = el('li', { class: 'tarefa' + (est.novas.has(t.id) ? ' nova' : ''), dataset: { id: t.id } },
    el('div', { class: 'tarefa-cabeca' },
      (r.capa = el('div', { class: 'tarefa-capa' })),
      el('div', { class: 'tarefa-texto' },
        (r.titulo = el('p', { class: 'tarefa-titulo' })),
        (r.resumo = el('p', { class: 'tarefa-resumo' }))),
      (r.x = el('button', { class: 'icone-botao', type: 'button' }, icone('x')))),
    (r.trajeto = el('div', { class: 'trajeto' },
      el('div', { class: 'trajeto-trilho' }, el('i', { class: 'trajeto-feito' }), el('i', { class: 'trajeto-marcha' })),
      (r.paradas = el('ol', { class: 'paradas' })))),
    (r.status = el('p', { class: 'tarefa-status' })),
    (r.aviso = el('p', { class: 'tarefa-aviso', hidden: true })),
    (r.acoes = el('div', { class: 'tarefa-acoes' })));
  est.novas.delete(t.id);
  if (t.miniatura) r.capa.append(imagem([t.miniatura]));
  r.x.addEventListener('click', () => {
    const d = li._dados;
    if (d) acao(ATIVAS.has(d.estado) ? 'cancelar' : 'remover', d.id);
  });
  li._ref = r;
  return li;
}

function textoStatus(t) {
  switch (t.estado) {
    case 'fila':
      return ['Na fila'];
    case 'baixando': {
      if (t.mensagem === 'Preparando') return ['Preparando…'];
      const partes = [t.mensagem, el('b', { text: `${Math.floor((t.pct || 0) * 100)}%` })];
      if (t.velocidade) partes.push(`${tamanho(t.velocidade)}/s`);
      const falta = restante(t.eta);
      if (falta) partes.push(falta);
      return partes.flatMap((p, i) => (i ? [' · ', p] : [p]));
    }
    case 'processando':
      return [`${t.mensagem || 'Finalizando'}…`];
    case 'pronto': {
      const partes = [el('b', { text: 'Pronto' })];
      if (t.tipo === 'playlist' && t.mensagem) partes.push(t.mensagem);
      if (t.tamanho) partes.push(tamanho(t.tamanho));
      if (t.existe === false) partes.push('arquivo movido ou apagado');
      return partes.flatMap((p, i) => (i ? [' · ', p] : [p]));
    }
    case 'erro':
      return [t.erro || 'Não deu certo.'];
    default:
      return ['Cancelado'];
  }
}

function atualizarTarefa(li, t) {
  const r = li._ref, antes = li._dados;
  li._dados = t;
  li.dataset.estado = t.estado;
  li.dataset.modo = t.modo;
  if (!antes || antes.titulo !== t.titulo) {
    r.titulo.textContent = t.titulo;
    r.titulo.title = t.titulo;
  }
  if (!antes || antes.resumo !== t.resumo) r.resumo.textContent = t.resumo || '';

  const n = t.etapas.length;
  if (!antes || antes.etapas.join() !== t.etapas.join()) {
    r.trajeto.style.setProperty('--n', n);
    r.paradas.replaceChildren(...t.etapas.map((nome, i) => el('li', { style: `--i:${i}` }, el('span', { text: nome }))));
  }
  let feito = 0;
  if (t.estado === 'pronto') feito = 1;
  else if (t.estado !== 'fila') feito = (t.etapa + (t.estado === 'processando' ? 0 : t.fracao || 0)) / (n - 1);
  r.trajeto.style.setProperty('--feito', Math.max(0, Math.min(1, feito)).toFixed(4));
  const alcancadas = t.estado === 'pronto' ? n : t.estado === 'fila' ? 0 : t.etapa + 1;
  [...r.paradas.children].forEach((p, i) => {
    p.classList.toggle('feita', i < alcancadas);
    p.classList.toggle('proxima', i === alcancadas && ATIVAS.has(t.estado));
  });

  r.status.replaceChildren(...textoStatus(t));
  r.aviso.hidden = !t.aviso;
  r.aviso.textContent = t.aviso || '';
  const rotuloX = ATIVAS.has(t.estado) ? 'Cancelar' : 'Tirar da lista';
  r.x.title = rotuloX;
  r.x.setAttribute('aria-label', rotuloX);
  if (!antes || antes.estado !== t.estado || antes.existe !== t.existe) renderAcoes(r.acoes, t);
}

function renderAcoes(caixa, t) {
  const botao = (rotulo, nome, fn, desativado = false) => el('button', {
    class: 'botao-mini', type: 'button', onclick: fn, disabled: desativado,
  }, icone(nome), rotulo);
  if (t.estado === 'pronto') {
    const sumiu = t.existe === false;
    const botoes = [botao(t.tipo === 'playlist' ? 'Abrir pasta' : 'Abrir', t.tipo === 'playlist' ? 'pasta' : 'play', () => acao('abrir', t.id), sumiu)];
    if (t.tipo !== 'playlist') botoes.push(botao('Mostrar na pasta', 'pasta', () => acao('mostrar', t.id), sumiu));
    caixa.replaceChildren(...botoes);
  } else if (t.estado === 'erro' || t.estado === 'cancelado') {
    caixa.replaceChildren(botao('Tentar de novo', 'repetir', () => acao('repetir', t.id)));
  } else {
    caixa.replaceChildren();
  }
}

async function acao(nome, id) {
  let r;
  try {
    r = await ponte.chamar(nome, ...(id ? [id] : []));
  } catch {
    r = { erro: 'Não consegui fazer isso agora.' };
  }
  if (r?.erro) aviso(r.erro, { tipo: 'erro' });
  atualizarFila();
}

/* ================= avisos ================= */

function aviso(texto, { tipo = 'info', acao: botaoAcao = null, cor = null, tempo = 5500 } = {}) {
  const caixa = $('#avisos');
  const n = el('div', { class: 'aviso' + (tipo === 'erro' ? ' erro' : ''), role: tipo === 'erro' ? 'alert' : 'status' },
    el('span', { class: 'aviso-ponto' }),
    el('span', { class: 'aviso-texto' }, texto),
    botaoAcao ? el('button', { class: 'botao-mini', type: 'button', onclick: () => { botaoAcao[1](); fechar(); } }, botaoAcao[0]) : null);
  if (cor) n.style.setProperty('--cor', `var(--c-${cor})`);
  let fechado = false;
  function fechar() {
    if (fechado) return;
    fechado = true;
    n.classList.add('saindo');
    setTimeout(() => n.remove(), 320);
  }
  caixa.append(n);
  while (caixa.children.length > 3) caixa.firstElementChild.remove();
  setTimeout(fechar, tempo);
}

function mostrarFalta(lista) {
  const textos = {
    'yt-dlp': 'o yt-dlp (coloque o yt-dlp.exe na pasta bin)',
    ffmpeg: 'o ffmpeg (sem ele não dá para juntar vídeo e áudio nem converter para MP3)',
    'Node ou Deno': 'o Node.js ou o Deno (o YouTube exige um deles para liberar os downloads)',
  };
  const caixa = $('#falta');
  caixa.replaceChildren(icone('alerta'), el('span', { text: `Está faltando ${lista.map((x) => textos[x] || x).join(' e ')}.` }));
  caixa.hidden = false;
}

/* ================= abas: YouTube e Músicas ================= */

function definirAba(aba) {
  if (est.aba === aba) return;
  est.aba = aba;
  $('#app').dataset.aba = aba;
  $('#mesa').hidden = aba !== 'youtube';
  $('#musicas').hidden = aba !== 'musicas';
  $('#cortar').hidden = aba !== 'cortar';
  if (aba !== 'cortar' && !corVideo.paused) corVideo.pause();
  ponte.chamar('definir_aba', aba).catch(() => {});
  for (const b of document.querySelectorAll('#abas [role=tab]')) {
    b.setAttribute('aria-selected', String(b.dataset.aba === aba));
  }
  if (aba === 'musicas') atualizarMusicas();
  else if (aba === 'cortar') atualizarCortes();
  else atualizarRota();
}

/* ================= músicas do PC: estourar ================= */

const mus = {
  volume: VOLUME_MAX, formato: 'mesmo', itens: [], ocupado: false, pasta: '',
  linhas: new Map(), timer: 0,
};

const ESTADOS_MUSICA = {
  espera: 'Esperando',
  fila: 'Na fila',
  processando: 'Estourando',
  pronto: 'Estourada',
  erro: 'Erro',
};

function montarMusicas() {
  const volumes = grupo('chips', VOLUMES.map((v) => [String(v), rotuloVolume(v)]), (v) => {
    mus.volume = Number(v);
    sincronizarMusicas();
  }, 'Volume das músicas');
  $('#mus-volumes').replaceWith(Object.assign(volumes, { id: 'mus-volumes' }));
  const formatos = grupo('chips', [['mesmo', 'Mesmo formato'], ['mp3', 'Tudo em MP3']], (f) => {
    mus.formato = f;
    sincronizarMusicas();
  }, 'Formato das músicas estouradas');
  $('#mus-formatos').replaceWith(Object.assign(formatos, { id: 'mus-formatos' }));
  sincronizarMusicas();
}

function sincronizarMusicas() {
  marcar($('#mus-volumes'), mus.volume);
  marcar($('#mus-formatos'), mus.formato);
  $('#mus-ajuda-volume').textContent = ajudaVolume(mus.volume);
  $('#mus-ajuda-formato').textContent = mus.formato === 'mp3'
    ? 'Todas saem em MP3 320 kbps, que toca em qualquer lugar.'
    : 'Cada música sai no formato dela (MP3, M4A, WAV, FLAC, OGG ou Opus). As outras saem em MP3.';

  const itens = mus.itens, n = itens.length;
  const feitas = itens.filter((m) => m.estado === 'pronto').length;
  const pendentes = itens.filter((m) => m.estado === 'espera' || m.estado === 'erro').length;
  const botao = $('#mus-estourar');
  if (mus.ocupado) {
    const total = itens.filter((m) => ['fila', 'processando', 'pronto'].includes(m.estado)).length;
    $('#mus-resumo').textContent = `Estourando… ${feitas} de ${total} prontas`;
    botao.replaceChildren(icone('x'), el('span', { text: 'Parar' }));
    botao.disabled = false;
    botao.dataset.acao = 'parar';
  } else {
    botao.dataset.acao = 'estourar';
    botao.replaceChildren(icone('som'), el('span', { text: pendentes || !n ? 'Estourar tudo' : 'Estourar de novo' }));
    botao.disabled = n === 0;
    if (!n) $('#mus-resumo').textContent = 'Nenhuma música escolhida ainda.';
    else {
      const alvo = pendentes || n;
      $('#mus-resumo').replaceChildren(
        el('b', { text: `${alvo} ${alvo === 1 ? 'música' : 'músicas'}` }),
        ` · volume ${rotuloVolume(mus.volume)} · salva em “Músicas estouradas”`);
    }
  }
  $('#mus-topo').hidden = n === 0;
  $('#mus-contagem').textContent = n === 1 ? '1 música' : `${n} músicas`;
  $('#mus-limpar').disabled = mus.ocupado;
  $('#mus-vazia').hidden = n > 0;
}

function criarLinhaMusica(m) {
  const li = el('li', { class: 'musica' });
  li.nome = el('span', { class: 'musica-nome' });
  li.info = el('span', { class: 'musica-info' });
  li.barra = el('span', { class: 'musica-barra' }, el('i'));
  li.acoes = el('span', { class: 'musica-acoes' });
  li.append(el('span', { class: 'musica-texto' }, li.nome, li.info), li.acoes, li.barra);
  return li;
}

function atualizarLinhaMusica(li, m) {
  const chave = [m.estado, Math.floor(m.pct), m.erro, m.saida_nome].join('|');
  if (li.dataset.chave === chave) return;
  li.dataset.chave = chave;
  li.dataset.estado = m.estado;
  li.nome.textContent = m.nome;
  li.nome.title = m.nome;
  let info = ESTADOS_MUSICA[m.estado] || m.estado;
  if (m.estado === 'processando' && m.pct) info += ` · ${Math.floor(m.pct)}%`;
  else if (m.estado === 'pronto') info = `Estourada em ${rotuloVolume(m.volume)}`;
  else if (m.estado === 'erro') info = m.erro || 'Erro';
  else if (m.tamanho) info += ` · ${tamanho(m.tamanho)}`;
  li.info.textContent = info;
  li.barra.firstChild.style.width = `${m.estado === 'pronto' ? 100 : m.estado === 'processando' ? m.pct : 0}%`;
  const acoes = [];
  if (m.estado === 'pronto') {
    acoes.push(el('button', {
      class: 'botao-mini', type: 'button', title: m.saida_nome || '',
      onclick: () => acaoMusica('musicas_abrir', m.id),
    }, icone('play'), 'Ouvir'));
  }
  if (!['fila', 'processando'].includes(m.estado)) {
    acoes.push(el('button', {
      class: 'icone-botao', type: 'button', title: 'Tirar da lista', 'aria-label': `Tirar ${m.nome} da lista`,
      onclick: () => acaoMusica('musicas_remover', m.id),
    }, icone('x')));
  }
  li.acoes.replaceChildren(...acoes);
}

function renderMusicas() {
  const lista = $('#mus-lista');
  const vivos = new Set();
  let anterior = null;
  for (const m of mus.itens) {
    vivos.add(m.id);
    let li = mus.linhas.get(m.id);
    if (!li) {
      li = criarLinhaMusica(m);
      mus.linhas.set(m.id, li);
    }
    atualizarLinhaMusica(li, m);
    const esperado = anterior ? anterior.nextSibling : lista.firstChild;
    if (esperado !== li) lista.insertBefore(li, esperado);
    anterior = li;
  }
  for (const [id, li] of mus.linhas) {
    if (!vivos.has(id)) {
      li.remove();
      mus.linhas.delete(id);
    }
  }
  sincronizarMusicas();
}

async function atualizarMusicas() {
  clearTimeout(mus.timer);
  try {
    const r = await ponte.chamar('musicas_estado');
    const terminou = mus.ocupado && !r.ocupado;
    mus.itens = r.itens || [];
    mus.ocupado = Boolean(r.ocupado);
    mus.pasta = r.pasta || '';
    renderMusicas();
    if (terminou) {
      const ok = mus.itens.filter((m) => m.estado === 'pronto').length;
      const erros = mus.itens.filter((m) => m.estado === 'erro').length;
      aviso(erros ? `${ok} estouradas, ${erros} com erro.` : `Pronto! ${ok} ${ok === 1 ? 'música estourada' : 'músicas estouradas'}.`, {
        tipo: erros && !ok ? 'erro' : 'info',
        acao: ok ? ['Abrir pasta', () => ponte.chamar('musicas_abrir_pasta')] : null,
        tempo: 9000,
      });
    }
  } catch { /* tenta de novo no próximo ciclo */ }
  const rapido = mus.ocupado || est.aba === 'musicas';
  clearTimeout(mus.timer);
  if (!document.hidden && (rapido || mus.ocupado)) mus.timer = setTimeout(atualizarMusicas, mus.ocupado ? 500 : 5000);
}

async function acaoMusica(nome, ...args) {
  let r;
  try { r = await ponte.chamar(nome, ...args); } catch { r = { erro: 'Não consegui fazer isso agora.' }; }
  if (r?.erro) aviso(r.erro, { tipo: 'erro' });
  atualizarMusicas();
  return r;
}

function avisarAdicionadas(n) {
  if (n > 0) aviso(`${n} ${n === 1 ? 'música adicionada' : 'músicas adicionadas'}.`);
  else aviso('Nenhuma música nova aí. Aceita MP3, M4A, WAV, FLAC, OGG, Opus, WMA e vídeos.', { tipo: 'erro' });
}

// Chamado pela janela nativa quando arquivos ou pastas são arrastados para o Doka.
window.musicasSoltas = (n) => {
  definirAba('musicas');
  avisarAdicionadas(n);
  atualizarMusicas();
};

async function estourarMusicas() {
  const b = $('#mus-estourar');
  if (b.dataset.acao === 'parar') {
    await acaoMusica('musicas_parar');
    aviso('Parado. As que já estavam prontas continuam na pasta.');
    return;
  }
  b.disabled = true;
  const r = await acaoMusica('musicas_estourar', mus.volume, mus.formato);
  if (r?.ok) aviso(`Estourando ${r.quantidade} ${r.quantidade === 1 ? 'música' : 'músicas'} em ${rotuloVolume(mus.volume)}…`);
}

/* ================= cortar clipes ================= */

const cor = {
  clipe: null, ini: 0, fim: 0, trechos: [], modo: 'rapido', volume: 100,
  cortes: [], ocupado: false, linhas: new Map(), timer: 0, ateFim: null, arrastando: null, quadro: 0,
};
const corVideo = $('#cor-video');

const MODOS_CORTE = {
  rapido: { nome: 'Rápido', ajuda: 'Sai na hora e sem perder qualidade. O começo pode voltar alguns segundos, porque o corte cai no quadro-chave mais próximo.' },
  preciso: { nome: 'Preciso', ajuda: 'Corta exatamente nas marcas. Demora mais porque refaz o vídeo (sai em MP4).' },
};

function tempoCorte(s) {
  s = Math.max(0, s || 0);
  const m = Math.floor(s / 60), seg = s - m * 60;
  const h = Math.floor(m / 60);
  const ss = seg.toFixed(1).padStart(4, '0');
  return h ? `${h}:${String(m % 60).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
}

function duracaoClipe() {
  return cor.clipe?.duracao || corVideo.duration || 0;
}

function montarCortar() {
  const modos = grupo('chips', Object.entries(MODOS_CORTE).map(([id, m]) => [id, m.nome]), (m) => {
    cor.modo = m;
    sincronizarCortar();
  }, 'Tipo de corte');
  $('#cor-modos').replaceWith(Object.assign(modos, { id: 'cor-modos' }));
  const volumes = grupo('chips', VOLUMES.map((v) => [String(v), rotuloVolume(v)]), (v) => {
    cor.volume = Number(v);
    sincronizarCortar();
  }, 'Volume do corte');
  $('#cor-volumes').replaceWith(Object.assign(volumes, { id: 'cor-volumes' }));
  sincronizarCortar();
}

function abrirClipe(r) {
  if (!r) return;
  if (r.erro) {
    aviso(r.erro, { tipo: 'erro' });
    return;
  }
  if (!r.ok || !r.clipe) return;
  const c = (cor.clipe = r.clipe);
  cor.ini = 0;
  cor.fim = c.duracao;
  cor.trechos = [];
  cor.ateFim = null;
  $('#cor-aviso').hidden = true;
  corVideo.src = c.url;
  $('#cor-nome').textContent = c.nome;
  const meta = [tempoCorte(c.duracao), c.largura ? `${c.largura}×${c.altura}` : null,
    c.fps ? `${Math.round(c.fps)} fps` : null, tamanho(c.tamanho)].filter(Boolean);
  $('#cor-meta').textContent = meta.join(' · ');
  $('#cor-cabeca').hidden = true;
  $('#cor-editor').hidden = false;
  renderTrechos();
  sincronizarCortar();
}

async function escolherClipe() {
  let r;
  try { r = await ponte.chamar('cortar_escolher'); } catch { r = { erro: 'Não consegui abrir a janela de escolher o clipe.' }; }
  abrirClipe(r);
}

// Chamado pela janela nativa quando um vídeo é arrastado para a aba Cortar.
window.clipeSolto = (r) => {
  definirAba('cortar');
  abrirClipe(r);
};

corVideo.addEventListener('error', async () => {
  if (!cor.clipe || cor.clipe.previa) {
    if (cor.clipe) mostrarAvisoPlayer('O player não abriu esse vídeo. Ainda dá para cortar: marque os tempos e salve.');
    return;
  }
  mostrarAvisoPlayer('Preparando o vídeo para o player… (o corte usa o arquivo original)');
  let r;
  try { r = await ponte.chamar('cortar_previa'); } catch { r = { erro: 'Não consegui preparar o vídeo.' }; }
  if (r?.ok) {
    cor.clipe = r.clipe;
    corVideo.src = r.clipe.url;
    $('#cor-aviso').hidden = true;
  } else mostrarAvisoPlayer(r?.erro || 'Não consegui preparar o vídeo.');
});

function mostrarAvisoPlayer(texto) {
  const a = $('#cor-aviso');
  a.textContent = texto;
  a.hidden = false;
}

function pularPara(t) {
  const d = duracaoClipe();
  if (!d) return;
  corVideo.currentTime = Math.min(Math.max(0, t), d);
  desenharLinha();
}

function alternarTocar() {
  if (!cor.clipe) return;
  if (corVideo.paused) {
    cor.ateFim = null;
    corVideo.play().catch(() => {});
  } else corVideo.pause();
}

function verTrecho(ini = cor.ini, fim = cor.fim) {
  if (!cor.clipe) return;
  corVideo.currentTime = ini;
  cor.ateFim = fim;
  corVideo.play().catch(() => {});
}

function marcarInicio() {
  if (!cor.clipe) return;
  cor.ini = Math.min(corVideo.currentTime, duracaoClipe() - 0.1);
  if (cor.fim <= cor.ini + 0.05) cor.fim = duracaoClipe();
  sincronizarCortar();
}

function marcarFim() {
  if (!cor.clipe) return;
  cor.fim = Math.max(corVideo.currentTime, 0.1);
  if (cor.ini >= cor.fim - 0.05) cor.ini = 0;
  sincronizarCortar();
}

function adicionarTrecho() {
  if (!cor.clipe) return;
  if (cor.fim - cor.ini < 0.1) {
    aviso('Marque um trecho maior.', { tipo: 'erro' });
    return;
  }
  const repetido = cor.trechos.some((t) => Math.abs(t.ini - cor.ini) < 0.05 && Math.abs(t.fim - cor.fim) < 0.05);
  if (repetido) {
    aviso('Esse trecho já está na lista.');
    return;
  }
  cor.trechos.push({ ini: cor.ini, fim: cor.fim });
  cor.trechos.sort((a, b) => a.ini - b.ini);
  renderTrechos();
  sincronizarCortar();
  aviso(`Trecho adicionado (${tempoCorte(cor.ini)} → ${tempoCorte(cor.fim)}).`);
}

function desenharLinha() {
  const d = duracaoClipe();
  if (!d) return;
  const pct = (t) => `${(Math.min(Math.max(t, 0), d) / d) * 100}%`;
  const sel = $('#cor-selecao');
  sel.style.left = pct(cor.ini);
  sel.style.width = `${((cor.fim - cor.ini) / d) * 100}%`;
  $('#cor-pega-ini').style.left = pct(cor.ini);
  $('#cor-pega-fim').style.left = pct(cor.fim);
  $('#cor-agulha').style.left = pct(corVideo.currentTime);
  $('#cor-tempo').textContent = `${tempoCorte(corVideo.currentTime)} / ${tempoCorte(d)}`;
}

function renderMarcados() {
  const d = duracaoClipe();
  $('#cor-marcados').replaceChildren(...(d ? cor.trechos.map((t) => el('i', {
    style: `left:${(t.ini / d) * 100}%;width:${((t.fim - t.ini) / d) * 100}%`,
  })) : []));
}

function renderTrechos() {
  const lista = $('#cor-trechos');
  lista.replaceChildren(...cor.trechos.map((t, i) => el('li', { class: 'musica' },
    el('span', { class: 'musica-texto' },
      el('span', { class: 'musica-nome', text: `Trecho ${i + 1}` }),
      el('span', { class: 'musica-info', text: `${tempoCorte(t.ini)} → ${tempoCorte(t.fim)} · ${(t.fim - t.ini).toFixed(1)} s` })),
    el('span', { class: 'musica-acoes' },
      el('button', { class: 'botao-mini', type: 'button', onclick: () => verTrecho(t.ini, t.fim) }, icone('play'), 'Ver'),
      el('button', { class: 'botao-mini', type: 'button', title: 'Usar como seleção para ajustar', onclick: () => {
        cor.ini = t.ini; cor.fim = t.fim; pularPara(t.ini); sincronizarCortar();
      } }, 'Ajustar'),
      el('button', { class: 'icone-botao', type: 'button', title: 'Tirar da lista', 'aria-label': `Tirar o trecho ${i + 1}`,
        onclick: () => { cor.trechos.splice(i, 1); renderTrechos(); sincronizarCortar(); } }, icone('x'))))));
  renderMarcados();
}

function sincronizarCortar() {
  marcar($('#cor-modos'), cor.modo);
  marcar($('#cor-volumes'), cor.volume);
  $('#cor-ajuda-modo').textContent = MODOS_CORTE[cor.modo].ajuda;
  $('#cor-ajuda-volume').textContent = cor.volume === 100 ? 'O som fica como está no clipe.' : ajudaVolume(cor.volume);
  const n = cor.trechos.length;
  $('#cor-topo-trechos').hidden = n === 0;
  $('#cor-contagem').textContent = n === 1 ? '1 trecho na lista' : `${n} trechos na lista`;
  if (cor.clipe) {
    $('#cor-ajuda-sel').textContent = `Seleção: ${tempoCorte(cor.ini)} → ${tempoCorte(cor.fim)} (${(cor.fim - cor.ini).toFixed(1)} s). `
      + 'Espaço toca/pausa · I e O marcam · ← → andam 1 s (Shift: 5 s) · , e . andam um quadro.';
  }
  const b = $('#cor-salvar');
  const quantos = n || (cor.clipe ? 1 : 0);
  b.disabled = !cor.clipe;
  b.lastElementChild.textContent = quantos > 1 ? `Salvar ${quantos} cortes` : 'Salvar corte';
  if (!cor.clipe) $('#cor-resumo').textContent = 'Nenhum clipe aberto.';
  else if (cor.ocupado) {
    const feitos = cor.cortes.filter((x) => x.estado === 'pronto').length;
    $('#cor-resumo').textContent = `Salvando… ${feitos} de ${cor.cortes.length} prontos`;
  } else {
    const alvo = n ? `${n} ${n === 1 ? 'trecho' : 'trechos'}` : `${(cor.fim - cor.ini).toFixed(1)} s`;
    $('#cor-resumo').replaceChildren(el('b', { text: alvo }),
      ` · ${MODOS_CORTE[cor.modo].nome.toLowerCase()}${cor.volume !== 100 ? ` · volume ${rotuloVolume(cor.volume)}` : ''} · salva em “Clipes cortados”`);
  }
  desenharLinha();
  renderMarcados();
}

async function salvarCortes() {
  if (!cor.clipe) return;
  const trechos = (cor.trechos.length ? cor.trechos : [{ ini: cor.ini, fim: cor.fim }]).map((t) => [t.ini, t.fim]);
  let r;
  try { r = await ponte.chamar('cortar_exportar', trechos, cor.modo, cor.volume); } catch { r = { erro: 'Não consegui salvar agora.' }; }
  if (r?.erro) {
    aviso(r.erro, { tipo: 'erro' });
    return;
  }
  aviso(`Salvando ${r.quantidade} ${r.quantidade === 1 ? 'corte' : 'cortes'}…`);
  cor.trechos = [];
  renderTrechos();
  atualizarCortes();
}

function atualizarLinhaCorte(li, x) {
  const chave = [x.estado, Math.floor(x.pct), x.erro, x.saida_nome].join('|');
  if (li.dataset.chave === chave) return;
  li.dataset.chave = chave;
  li.dataset.estado = x.estado;
  li.nome.textContent = x.saida_nome || `${x.origem} · ${tempoCorte(x.ini)} → ${tempoCorte(x.fim)}`;
  li.nome.title = li.nome.textContent;
  const modo = MODOS_CORTE[x.modo]?.nome || x.modo;
  li.info.textContent = x.estado === 'pronto' ? `Pronto · ${(x.fim - x.ini).toFixed(1)} s · ${modo.toLowerCase()}`
    : x.estado === 'erro' ? (x.erro || 'Erro')
      : x.estado === 'processando' ? `Cortando${x.pct ? ` · ${Math.floor(x.pct)}%` : '…'}` : 'Na fila';
  li.barra.firstChild.style.width = `${x.estado === 'pronto' ? 100 : x.estado === 'processando' ? x.pct : 0}%`;
  const acoes = [];
  if (x.estado === 'pronto') {
    acoes.push(el('button', { class: 'botao-mini', type: 'button', onclick: () => acaoCorte('cortar_abrir', x.id) }, icone('play'), 'Abrir'));
    acoes.push(el('button', { class: 'botao-mini', type: 'button', onclick: () => acaoCorte('cortar_mostrar', x.id) }, icone('pasta'), 'Mostrar'));
  }
  if (!['fila', 'processando'].includes(x.estado)) {
    acoes.push(el('button', { class: 'icone-botao', type: 'button', title: 'Tirar da lista',
      onclick: () => acaoCorte('cortar_remover', x.id) }, icone('x')));
  }
  li.acoes.replaceChildren(...acoes);
}

function renderCortes() {
  const lista = $('#cor-cortes');
  const vivos = new Set();
  let anterior = null;
  for (const x of [...cor.cortes].reverse()) {
    vivos.add(x.id);
    let li = cor.linhas.get(x.id);
    if (!li) {
      li = criarLinhaMusica(x);
      cor.linhas.set(x.id, li);
    }
    atualizarLinhaCorte(li, x);
    const esperado = anterior ? anterior.nextSibling : lista.firstChild;
    if (esperado !== li) lista.insertBefore(li, esperado);
    anterior = li;
  }
  for (const [id, li] of cor.linhas) {
    if (!vivos.has(id)) { li.remove(); cor.linhas.delete(id); }
  }
  $('#cor-topo-cortes').hidden = cor.cortes.length === 0;
}

async function atualizarCortes() {
  clearTimeout(cor.timer);
  try {
    const r = await ponte.chamar('cortar_estado');
    const terminou = cor.ocupado && !r.ocupado;
    cor.cortes = r.cortes || [];
    cor.ocupado = Boolean(r.ocupado);
    renderCortes();
    sincronizarCortar();
    if (terminou) {
      const ok = cor.cortes.filter((x) => x.estado === 'pronto').length;
      const erros = cor.cortes.filter((x) => x.estado === 'erro').length;
      aviso(erros ? `${ok} prontos, ${erros} com erro.` : 'Cortes prontos!', {
        tipo: erros && !ok ? 'erro' : 'info',
        acao: ok ? ['Abrir pasta', () => ponte.chamar('cortar_abrir_pasta')] : null,
        tempo: 9000,
      });
    }
  } catch { /* tenta de novo */ }
  const rapido = cor.ocupado || est.aba === 'cortar';
  clearTimeout(cor.timer);
  if (!document.hidden && (rapido || cor.ocupado)) cor.timer = setTimeout(atualizarCortes, cor.ocupado ? 500 : 5000);
}

async function acaoCorte(nome, ...args) {
  let r;
  try { r = await ponte.chamar(nome, ...args); } catch { r = { erro: 'Não consegui fazer isso agora.' }; }
  if (r?.erro) aviso(r.erro, { tipo: 'erro' });
  atualizarCortes();
}

function tempoDoPonteiro(e) {
  const caixa = $('#cor-linha').getBoundingClientRect();
  return Math.min(Math.max(0, (e.clientX - caixa.left) / caixa.width), 1) * duracaoClipe();
}

function ligarLinhaDoTempo() {
  const linha = $('#cor-linha');
  linha.addEventListener('pointerdown', (e) => {
    if (!cor.clipe) return;
    const caixa = linha.getBoundingClientRect();
    const d = duracaoClipe();
    const x = (t) => caixa.left + (t / d) * caixa.width;
    if (Math.abs(e.clientX - x(cor.ini)) <= 9) cor.arrastando = 'ini';
    else if (Math.abs(e.clientX - x(cor.fim)) <= 9) cor.arrastando = 'fim';
    else cor.arrastando = 'agulha';
    linha.setPointerCapture(e.pointerId);
    moverPonteiro(e);
  });
  linha.addEventListener('pointermove', (e) => { if (cor.arrastando) moverPonteiro(e); });
  const soltar = () => { cor.arrastando = null; };
  linha.addEventListener('pointerup', soltar);
  linha.addEventListener('pointercancel', soltar);
}

function moverPonteiro(e) {
  const t = tempoDoPonteiro(e);
  if (cor.arrastando === 'ini') {
    cor.ini = Math.min(t, cor.fim - 0.1);
    pularPara(cor.ini);
  } else if (cor.arrastando === 'fim') {
    cor.fim = Math.max(t, cor.ini + 0.1);
    pularPara(cor.fim);
  } else {
    cor.ateFim = null;
    pularPara(t);
  }
  sincronizarCortar();
}

function laçoDoPlayer() {
  if (cor.ateFim != null && corVideo.currentTime >= cor.ateFim) {
    corVideo.pause();
    corVideo.currentTime = cor.ateFim;
    cor.ateFim = null;
  }
  desenharLinha();
  if (!corVideo.paused) cor.quadro = requestAnimationFrame(laçoDoPlayer);
}

corVideo.addEventListener('play', () => {
  $('#cor-tocar').replaceChildren(icone('pausa'), el('span', { text: 'Pausar' }));
  cancelAnimationFrame(cor.quadro);
  cor.quadro = requestAnimationFrame(laçoDoPlayer);
});
corVideo.addEventListener('pause', () => {
  $('#cor-tocar').replaceChildren(icone('play'), el('span', { text: 'Tocar' }));
  desenharLinha();
});
corVideo.addEventListener('seeked', desenharLinha);
corVideo.addEventListener('loadedmetadata', desenharLinha);
corVideo.addEventListener('click', alternarTocar);

function teclaCortar(e) {
  if (est.aba !== 'cortar' || !cor.clipe) return false;
  const quadro = 1 / (cor.clipe.fps || 30);
  const passo = e.shiftKey ? 5 : 1;
  const acoes = {
    ' ': alternarTocar, i: marcarInicio, I: marcarInicio, o: marcarFim, O: marcarFim,
    ArrowLeft: () => { corVideo.pause(); pularPara(corVideo.currentTime - passo); },
    ArrowRight: () => { corVideo.pause(); pularPara(corVideo.currentTime + passo); },
    ',': () => { corVideo.pause(); pularPara(corVideo.currentTime - quadro); },
    '.': () => { corVideo.pause(); pularPara(corVideo.currentTime + quadro); },
    Enter: adicionarTrecho,
  };
  const f = acoes[e.key];
  if (!f) return false;
  e.preventDefault();
  f();
  return true;
}

/* ================= eventos ================= */

function ligarEventos() {
  for (const b of document.querySelectorAll('#abas [role=tab]')) {
    b.addEventListener('click', () => definirAba(b.dataset.aba));
  }
  $('#mus-arquivos').addEventListener('click', async () => {
    const r = await acaoMusica('musicas_escolher_arquivos');
    if (r?.ok && r.adicionadas !== undefined) avisarAdicionadas(r.adicionadas);
  });
  $('#mus-pasta').addEventListener('click', async () => {
    const r = await acaoMusica('musicas_escolher_pasta');
    if (r?.ok) avisarAdicionadas(r.adicionadas);
  });
  $('#mus-estourar').addEventListener('click', estourarMusicas);
  $('#cor-abrir').addEventListener('click', escolherClipe);
  $('#cor-trocar').addEventListener('click', escolherClipe);
  $('#cor-tocar').addEventListener('click', alternarTocar);
  $('#cor-ini').addEventListener('click', marcarInicio);
  $('#cor-fim').addEventListener('click', marcarFim);
  $('#cor-ver').addEventListener('click', () => verTrecho());
  $('#cor-adicionar').addEventListener('click', adicionarTrecho);
  $('#cor-salvar').addEventListener('click', salvarCortes);
  $('#cor-limpar').addEventListener('click', () => { cor.trechos = []; renderTrechos(); sincronizarCortar(); });
  $('#cor-abrir-pasta').addEventListener('click', () => acaoCorte('cortar_abrir_pasta'));
  ligarLinhaDoTempo();
  $('#mus-limpar').addEventListener('click', () => acaoMusica('musicas_limpar'));
  $('#mus-abrir-pasta').addEventListener('click', () => acaoMusica('musicas_abrir_pasta'));

  $('#form-link').addEventListener('submit', (e) => {
    e.preventDefault();
    lerLink(link.value);
  });
  link.addEventListener('input', () => {
    atualizarAcaoLink();
    esconderErro();
  });
  $('#acao-link').addEventListener('click', () => {
    if ($('#acao-link').dataset.modo === 'buscar') lerLink(link.value);
    else colar();
  });
  $('#sugestao-usar').addEventListener('click', () => lerLink(est.sugerida));
  $('#sugestao-fechar').addEventListener('click', () => {
    est.dispensadas.add(est.sugerida);
    esconderSugestao();
  });
  $('#baixar').addEventListener('click', baixar);
  $('#limpar').addEventListener('click', () => acao('limpar'));
  $('#abrir-pasta').addEventListener('click', () => acao('abrir_pasta'));

  $('#destino').addEventListener('click', async () => {
    let r;
    try { r = await ponte.chamar('escolher_pasta'); } catch { return; }
    if (!r?.ok) return;
    est.prefs.pasta = r.pasta;
    $('#destino-nome').textContent = r.nome;
    $('#destino').title = `Salvando em ${r.pasta}. Clique para trocar.`;
    aviso(['Os próximos downloads vão para ', el('b', { text: r.nome }), '.']);
  });

  $('#atualizar').addEventListener('click', async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    b.textContent = 'Atualizando…';
    let r;
    try { r = await ponte.chamar('atualizar_ytdlp'); } catch { r = { ok: false, mensagem: 'Não consegui atualizar agora.' }; }
    b.disabled = false;
    b.textContent = 'Atualizar yt-dlp';
    if (r.versao) $('#versao').textContent = `yt-dlp ${r.versao}`;
    aviso(r.mensagem, { tipo: r.ok ? 'info' : 'erro' });
  });

  document.addEventListener('paste', (e) => {
    if (e.target === link) {
      setTimeout(() => {
        const v = link.value.trim();
        if (v && v !== est.urlLida) lerLink(v);
      }, 0);
      return;
    }
    if (e.target.closest?.('input, textarea, select')) return;
    const texto = e.clipboardData?.getData('text')?.trim();
    if (!texto) return;
    e.preventDefault();
    definirAba('youtube');
    lerLink(texto);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      if (est.aba === 'cortar') {
        e.preventDefault();
        if (!$('#cor-salvar').disabled) salvarCortes();
        return;
      }
      if (est.aba === 'musicas') {
        if (!$('#mus-estourar').disabled) {
          e.preventDefault();
          estourarMusicas();
        }
        return;
      }
      if (est.info && !$('#baixar').disabled) {
        e.preventDefault();
        baixar();
      }
      return;
    }
    if (e.target.closest?.('input, select, textarea') || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.target.closest?.('button') && (e.key === ' ' || e.key === 'Enter')) return;
    if (teclaCortar(e)) return;
    const modo = { 1: 'av', 2: 'a', 3: 'v' }[e.key];
    if (modo && est.aba === 'youtube') definirModo(modo);
  });

  window.addEventListener('focus', verificarAreaDeTransferencia);
}

async function iniciar() {
  ligarEventos();
  montarMusicas();
  montarCortar();
  atualizarAcaoLink();
  renderPalco();
  await ponte.pronta;
  let r;
  try {
    r = await ponte.chamar('inicio');
  } catch {
    mostrarErro('Não consegui iniciar. Feche e abra o Doka Links YouTube de novo.');
    return;
  }
  const p = (est.prefs = r.preferencias || {});
  est.modo = MODOS[p.modo] ? p.modo : 'av';
  Object.assign(est.sel, {
    container: RECIPIENTES[p.container] ? p.container : 'mp4',
    audioFormato: FORMATOS_AUDIO[p.audio_formato] ? p.audio_formato : 'mp3',
    audioQualidade: QUALIDADES.includes(String(p.audio_qualidade)) ? String(p.audio_qualidade) : '320',
    capa: p.capa !== false,
    legendas: p.legendas === true,
  });
  $('#destino-nome').textContent = r.pasta_nome || 'Downloads';
  $('#destino').title = `Salvando em ${p.pasta}. Clique para trocar.`;
  $('#versao').textContent = r.versao ? `yt-dlp ${r.versao}` : 'yt-dlp';
  if (r.faltando?.length) mostrarFalta(r.faltando);
  est.pronto = true;
  renderPalco();
  atualizarFila();
  atualizarMusicas();
  atualizarCortes();
  verificarAreaDeTransferencia();
  link.focus();
}

// Arrastar arquivos para a janela. O WebView2 só passa o caminho completo para o Python
// por postMessageWithAdditionalObjects; sem isso, ele abriria o arquivo no lugar do app.
function temArquivos(e) {
  return [...(e.dataTransfer?.types || [])].includes('Files');
}
window.addEventListener('dragover', (e) => {
  if (!temArquivos(e)) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = 'copy';
  document.body.classList.add('soltando');
});
window.addEventListener('dragleave', (e) => {
  if (!e.relatedTarget) document.body.classList.remove('soltando');
});
window.addEventListener('drop', (e) => {
  document.body.classList.remove('soltando');
  if (!temArquivos(e)) return;
  e.preventDefault();
  const arquivos = e.dataTransfer.files;
  const ponte = window.chrome?.webview;
  if (ponte?.postMessageWithAdditionalObjects && arquivos.length) {
    ponte.postMessageWithAdditionalObjects('FilesDropped', arquivos);
  }
});

// Janela minimizada: para de consultar. Ao voltar, atualiza tudo uma vez.
document.addEventListener('visibilitychange', () => {
  if (document.hidden) return;
  atualizarFila();
  atualizarMusicas();
  atualizarCortes();
});

iniciar();
