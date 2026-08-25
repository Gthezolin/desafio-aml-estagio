# Desafio Técnico — Estágio em Engenharia de IA (AML/PLD)

Solução para o desafio técnico de detecção de fracionamento e valor atípico em operações
financeiras, combinando regras determinísticas (pandas) com análise assistida por LLM.

## Estrutura

```
├── dados/                      # dados_nivel_1.json, dados_nivel_2.json
├── nivel_1/nivel_1.ipynb       # limpeza, regras, validação (Parte A) + análise LLM (Parte B)
├── nivel_2/
│   ├── tools.py                # 3 ferramentas determinísticas (sem LLM)
│   ├── regras.py                # regras reaplicadas na base maior + ranking top 10
│   ├── agente.py                # agente com function calling (decide quais tools chamar)
│   ├── run_lote.py              # roda o agente nos top 10 clientes, salva em outputs/
│   └── confronto.py             # compara risco do agente vs. regras determinísticas
├── nivel_3/mcp_server.py       # Trilha B: servidor MCP expondo as tools do Nível 2
├── outputs/                    # resultados salvos (ranking, pareceres, confronto)
└── docs/
    ├── DECISOES.md              # trade-offs e limitações (leitura recomendada primeiro)
    └── USO_DE_IA.md
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # preencha GROQ_API_KEY (gratuita: console.groq.com/keys)

# Nível 1
jupyter notebook nivel_1/nivel_1.ipynb   # rodar todas as células, inclusive Parte B

# Nível 2
cd nivel_2
python regras.py > ../outputs/ranking_regras_top10.json   # já vem pronto no repo
python run_lote.py                                        # gera outputs/parecer_agente_top10.json
python confronto.py                                        # gera outputs/confronto_regras_vs_agente.json

# Nível 3 (opcional, Trilha B)
python nivel_3/mcp_server.py   # servidor MCP via stdio
```

## Status da entrega

Ver `ENTREGA.yaml` para o detalhamento honesto do que está completo, parcial ou pendente —
em resumo: toda a Parte A do Nível 1 (limpeza + regras) está **executada com saídas reais**;
as partes que dependem de chamada a LLM (Parte B do Nível 1, todo o Nível 2, Nível 3) têm
**código completo** mas precisam ser rodadas localmente com uma `GROQ_API_KEY` antes do
commit final — motivo detalhado em `docs/DECISOES.md`.
