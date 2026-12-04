# Doka: sistema visual

Tela de trabalho em preto OLED e branco. O uso é à noite, na mesa do PC, e o preto puro some na tela OLED.

## Ideia

Cada jeito de baixar é uma linha, como num mapa de metrô, e cada download é um trajeto com paradas (Vídeo → Áudio → Juntar → Pronto) que se preenche em branco. O modo se identifica pelo número (1, 2, 3) e pelo nome, não por cor. Selecionado é sempre branco cheio com texto preto.

## Cores (`web/estilo.css`)

- Superfícies: `--chao`, `--chao-2` e `--painel` em `#000000` (preto puro em todas as áreas grandes)
- Controles: `--elev` `#101010` · `--elev-2` `#1b1b1b`
- Bordas: `--linha` `#222222` · `--linha-2` `#353535` · trilho apagado `--apagado` `#2e2e2e`
- Texto: `--texto` `#ffffff` · `--texto-2` `#a3a3a3` · `--texto-3` `#7a7a7a` (mínimo 4,5:1 sobre o preto) · `--tinta` `#000000` sobre o branco
- Destaque: `--c-av`, `--c-a` e `--c-v` são todos branco; trocar esses três volta a ter uma cor por modo
- Única cor fora do preto e branco: `--c-erro` `#ff6b5f`, só para falhas
- A marca usa três faixas escalonadas: `#ffffff`, `#9a9a9a` e `#4d4d4d`

## Tipo

Archivo variável, servida de `web/fontes`. Base 14px; título do estado vazio 34/720; título da prévia 23/650; rótulos de opção 13,5px em `--texto-2`; números com `tabular-nums`. Sem fonte monoespaçada.

## Componentes

Campo de link 54px, raio 13 · segmentado raio 12/9 com bolinha numerada (branca quando ativa) · chips 36px raio 10 · tiles de resolução raio 11 · botão Baixar 52px branco com texto preto · chaves 34×20, brancas quando ligadas.

Trajeto: trilho 4px; paradas de 12px com anel de 3px; parada alcançada preenche de branco com mola; ponto branco com anel escuro marca a posição durante o download; o trecho de pós-processamento anima tracejado. Itens prontos encolhem o trilho para 2px e escondem os nomes das paradas.

## Movimento

`cubic-bezier(.2,.8,.2,1)`; entradas de 0,45 s subindo 6px; avisos entram com `@starting-style`. Tudo respeita `prefers-reduced-motion`.
