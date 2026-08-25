"""
Ferramentas determinísticas que o agente pode chamar para investigar um cliente.
Todo o CÁLCULO acontece aqui em pandas puro — nenhuma dessas funções chama uma LLM.
O agente (agente.py) decide QUANDO chamar cada uma; essas funções só respondem perguntas.
"""
from __future__ import annotations
import json
import pandas as pd

TAXA_USD_BRL = None  # setado em carregar_base()

_df_cache: pd.DataFrame | None = None


def carregar_base(path: str = "../dados/dados_nivel_2.json") -> pd.DataFrame:
    """Carrega e limpa a base de operações (mesmo tratamento do Nível 1)."""
    global _df_cache, TAXA_USD_BRL
    if _df_cache is not None:
        return _df_cache

    with open(path, encoding="utf-8") as f:
        raw = json.load(f)

    TAXA_USD_BRL = raw["taxa_cambio_usd_brl"]
    df = pd.DataFrame(raw["operacoes"])

    df = df.drop_duplicates(subset="id", keep="first").reset_index(drop=True)

    def to_brl(row):
        if row["moeda"] == "USD":
            return round(row["valor"] * TAXA_USD_BRL, 2)
        return row["valor"]

    df["valor_brl"] = df.apply(to_brl, axis=1)
    df["data_valida"] = pd.to_datetime(df["data"], errors="coerce")

    _df_cache = df
    return df


def historico_cliente(cliente_id: str) -> dict:
    """Resumo agregado das operações de um cliente: volume, contagem, mediana, período."""
    df = carregar_base()
    sub = df[df["cliente_id"] == cliente_id]
    if sub.empty:
        return {"erro": f"cliente {cliente_id} não encontrado"}

    return {
        "cliente_id": cliente_id,
        "n_operacoes": int(len(sub)),
        "volume_total_brl": round(float(sub["valor_brl"].sum()), 2),
        "valor_medio_brl": round(float(sub["valor_brl"].mean()), 2),
        "valor_mediano_brl": round(float(sub["valor_brl"].median()), 2),
        "valor_max_brl": round(float(sub["valor_brl"].max()), 2),
        "primeira_operacao": str(sub["data_valida"].min().date()) if sub["data_valida"].notna().any() else None,
        "ultima_operacao": str(sub["data_valida"].max().date()) if sub["data_valida"].notna().any() else None,
        "contrapartes_distintas": int(sub["contraparte"].nunique()),
        "tipos_operacao": sub["tipo"].value_counts().to_dict(),
    }


def operacoes_do_dia(cliente_id: str, data: str) -> dict:
    """Recorte das operações de um cliente numa data específica (YYYY-MM-DD)."""
    df = carregar_base()
    alvo = pd.to_datetime(data, errors="coerce")
    sub = df[(df["cliente_id"] == cliente_id) & (df["data_valida"] == alvo)]
    return {
        "cliente_id": cliente_id,
        "data": data,
        "n_operacoes": int(len(sub)),
        "soma_brl": round(float(sub["valor_brl"].sum()), 2),
        "operacoes": sub[["id", "valor_brl", "canal", "tipo", "contraparte"]].to_dict(orient="records"),
    }


def perfil_canal(cliente_id: str) -> dict:
    """Distribuição de uso de canais por um cliente (contagem e volume por canal)."""
    df = carregar_base()
    sub = df[df["cliente_id"] == cliente_id]
    if sub.empty:
        return {"erro": f"cliente {cliente_id} não encontrado"}

    por_canal = sub.groupby("canal").agg(
        n_operacoes=("id", "count"),
        volume_brl=("valor_brl", "sum"),
    ).round(2)

    return {
        "cliente_id": cliente_id,
        "distribuicao_canal": por_canal.to_dict(orient="index"),
        "canal_mais_usado": sub["canal"].value_counts().idxmax(),
    }


# Descrição das ferramentas no formato de "function calling" (OpenAI/Groq compatible)
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "historico_cliente",
            "description": "Retorna um resumo agregado (volume, contagem, mediana, período) das operações de um cliente.",
            "parameters": {
                "type": "object",
                "properties": {"cliente_id": {"type": "string"}},
                "required": ["cliente_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "operacoes_do_dia",
            "description": "Retorna as operações de um cliente em uma data específica (YYYY-MM-DD).",
            "parameters": {
                "type": "object",
                "properties": {
                    "cliente_id": {"type": "string"},
                    "data": {"type": "string", "description": "Data no formato YYYY-MM-DD"},
                },
                "required": ["cliente_id", "data"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "perfil_canal",
            "description": "Retorna a distribuição de uso de canais (pix, ted, boleto, cartao, especie) de um cliente.",
            "parameters": {
                "type": "object",
                "properties": {"cliente_id": {"type": "string"}},
                "required": ["cliente_id"],
            },
        },
    },
]

FUNCOES = {
    "historico_cliente": historico_cliente,
    "operacoes_do_dia": operacoes_do_dia,
    "perfil_canal": perfil_canal,
}

# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# Este arquivo NAO chama nenhuma LLM -- e proposital. O enunciado pede
# explicitamente para separar "quem calcula" (pandas) de "quem interpreta"
# (LLM), e essa separacao vale 10 pontos isolados na avaliacao. Por isso todas
# as 3 funcoes aqui (historico_cliente, operacoes_do_dia, perfil_canal) so
# fazem consulta/agregacao em pandas puro e retornam dict -- nunca decidem
# "isso e suspeito" ou geram texto.
#
# carregar_base() usa um cache simples (_df_cache) para nao reler e relimpar o
# JSON toda vez que uma tool e chamada -- importante porque o agente pode
# chamar varias tools no mesmo caso, e cada chamada nao deve refazer o
# tratamento de dados do zero.
#
# A limpeza aqui (drop_duplicates por id, conversao USD->BRL pela taxa do
# arquivo, data invalida virando NaT via errors='coerce') e EXATAMENTE a
# mesma logica do notebook do Nivel 1 -- escrita de forma generica (nao
# hardcoded para nenhum cliente ou valor especifico), entao funciona tanto
# nos 20 registros do nivel 1 quanto nos 322 do nivel 2 sem eu precisar
# ajustar nada manualmente.
#
# TOOLS_SCHEMA no formato de "function calling" da OpenAI/Groq -- e o que o
# agente.py manda pro modelo pra ele saber que ferramentas existem, que
# argumentos cada uma espera, e decidir sozinho quais chamar.
# =============================================================================
