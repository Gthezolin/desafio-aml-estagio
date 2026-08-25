# Uso de IA no desenvolvimento deste desafio

**Ferramenta usada:** Claude (Anthropic), via chat, para estruturar o repositório, escrever o
notebook e os scripts, e revisar a lógica das regras.

**Onde ajudou:** organização da estrutura de pastas, geração do boilerplate de código
(tools.py, agente.py, confronto.py), redação da documentação, e diagnóstico inicial dos
problemas nos dados (duplicata, data nula, moeda mista).

**Onde levou por um caminho que precisou correção:** o ambiente de desenvolvimento usado
pela IA não tem acesso de rede a provedores de LLM externos (Groq, Gemini, etc.), então
o código de todas as partes que dependem de chamada à LLM (Nível 1 Parte B e Nível 2 inteiro)
foi escrito mas não pôde ser executado e validado automaticamente ali — precisou ser rodado
manualmente, com uma chave de API real, e isso revelou 3 problemas reais que só apareciam
em execução (não em revisão de código): o modelo sugerido inicialmente
(`llama-3.3-70b-versatile`) estava descontinuado pelo Groq; faltava o campo `name` numa
mensagem de resposta de ferramenta; e um bug do formato interno "Harmony" dos modelos
`gpt-oss` que corrompe o nome de uma ferramenta em alguns casos (ver detalhe em
`docs/DECISOES.md`). Todos foram corrigidos e re-testados.

**Modelo usado no pipeline de análise em si (não confundir com a ferramenta acima):**
Groq, free tier — `openai/gpt-oss-120b` no notebook do Nível 1, e `openai/gpt-oss-20b` no
agente do Nível 2 (trocado no meio do desenvolvimento porque os dois modelos têm limite
diário de tokens contado separadamente, e o 120b tinha esgotado a cota do dia em testes).
