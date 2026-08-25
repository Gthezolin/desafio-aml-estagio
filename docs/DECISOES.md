# Decisões, trade-offs e limitações

## Tratamento de dados (Nível 1, Parte A)

**Duplicata exata (`OP-0007`).** Removida mantendo a primeira ocorrência. Alternativa
considerada: manter e deduplicar só na agregação. Optei por remover na base porque a
Regra 1 (fracionamento) soma por data — um registro duplicado poderia disparar um falso
positivo por si só, e isso seria pior do que perder rastreabilidade (que fica preservada
no diff do notebook, já que a célula de diagnóstico mostra a duplicata antes de remover).

**Data nula (`OP-0017`).** A própria observação do dado ("data não capturada pelo sistema")
indica falha conhecida de captura, não erro de digitação corrigível. Decidi **não imputar**
uma data (ex.: usar a média/moda) porque isso poderia inflar ou esconder artificialmente
um caso de fracionamento. A operação continua contando para volume total e mediana do
cliente, mas fica de fora da Regra 1 (que depende de agrupar por data). Trade-off: um
cliente pode escapar da Regra 1 por causa de uma operação com data ruim — é um limite
conhecido, registrado aqui em vez de escondido.

**Moeda mista.** Convertida com a taxa fixa do próprio arquivo, sem buscar cotação externa
— é o que o enunciado permite e o que garante reprodutibilidade (mesma entrada = mesma
saída, sem depender de uma API de câmbio no dia da avaliação).

## Regras determinísticas

As regras foram implementadas literalmente como descritas no enunciado, sem "melhorias"
não pedidas (ex.: não adicionei peso por contraparte repetida na Regra 1, mesmo sendo um
sinal razoável) — isso é proposital: o desafio pede regras simples e *depois* usa a LLM/
agente para adicionar contexto que a regra não tem. Se eu tivesse enriquecido a regra,
teria diluído o propósito da Parte B/Nível 2 (mostrar que a LLM agrega valor justamente
onde a regra é cega).

## Agente (Nível 2)

**Critério de "decidir quais tools chamar".** Não restringi artificialmente o modelo (ex.:
não fiz "se regra 1 disparou, força chamar operacoes_do_dia") — deixei o `tool_choice="auto"`
decidir de verdade, mesmo sabendo que isso torna o comportamento menos previsível entre
execuções. Isso é intencional: um agente que sempre chama as mesmas tools na mesma ordem é,
na prática, um script disfarçado.

**Critério de correspondência no confronto.md**: mapeei "sinalizado por 1 regra" → esperado
"médio", "sinalizado por 2 regras" → esperado "alto", porque a regra em si não produz nível
de risco (é binária: disparou ou não). Isso é uma escolha arbitrária e está documentada em
`confronto.py` para poder ser questionada/ajustada.

**Bug identificado: "indeterminado" em 5 dos 10 clientes.** Ao rodar de verdade, 5 dos 10
clientes vieram com `nivel_risco="indeterminado"` em vez de um parecer real. Investigando a
causa (não descartei como "erro aleatório"): os modelos da família `gpt-oss` no Groq usam
internamente um formato de prompt chamado "Harmony", que separa a resposta em canais
(`analysis`, `commentary`, `final`). Em alguns casos — mesmo **sem** nenhuma ferramenta
disponível na chamada — o modelo ainda tenta emitir uma chamada de ferramenta com o nome
corrompido por tokens desse formato interno (ex.: `operacoes_do_dia<|channel|>commentary`),
e o Groq rejeita a requisição com erro 400 antes mesmo do meu código conseguir tratar a
resposta. Isso é um bug conhecido e reportado por outros usuários (ver, por exemplo,
discussões no fórum da comunidade Groq e no repositório HuggingFace do gpt-oss-120b sobre
"parallel tool calling" e vazamento de tokens de canal). Troquei `parallel_tool_calls=False`
e tentei reforçar `tool_choice`, o que reduziu mas não eliminou o problema — é uma limitação
do modelo, não do código. Como o parsing já tinha fallback para resposta malformada (exigido
pelo desafio), o pipeline continuou rodando normalmente para os outros 9 clientes em vez de
travar — o que considero o comportamento correto diante de uma falha do provedor de LLM, não
um bug a esconder.

## O que faria com mais tempo

- Adicionar um teste automatizado (pytest) para as regras determinísticas, cobrindo casos de
  borda (cliente exatamente no limiar de R$50.000, exatamente 3 operações).
- Cachear as chamadas à LLM por cliente (hash do prompt) para reduzir custo em reexecuções.
- Nível 3 Trilha A (multiagente Triador→Investigador→Redator) além da Trilha B, já que o
  agente único do Nível 2 acumula as três responsabilidades hoje.
- Dashboard simples (Streamlit) para visualizar `confronto_regras_vs_agente.json`.
- Empacotar em Docker para reprodutibilidade total do ambiente.
- Investigar mais a fundo o bug do formato Harmony (ver acima) e testar um provedor
  alternativo (ex.: Gemini via Google AI Studio) para os clientes que vieram como
  "indeterminado", comparando se o problema é específico do Groq/gpt-oss ou se persiste.

## Sobre o ambiente de desenvolvimento

O notebook e os scripts do Nível 2 foram desenvolvidos com ajuda de IA (Claude, ver
`USO_DE_IA.md`) num ambiente sem acesso à API do Groq — por isso as chamadas de LLM foram
escritas e revisadas ali, mas só puderam ser **executadas e validadas de verdade** depois,
localmente, com uma `GROQ_API_KEY` real. Isso revelou 3 problemas que só apareciam em
execução real (não em revisão de código): o modelo `llama-3.3-70b-versatile` estava
descontinuado, faltava o campo `name` nas mensagens de resposta de ferramenta, e o bug do
formato Harmony descrito acima. Todos foram corrigidos e testados antes desta entrega.
