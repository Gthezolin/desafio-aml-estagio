"""Regras deterministicas de sinalizacao, reaplicadas na base do Nivel 2 (mesma logica do notebook)."""
from __future__ import annotations
import pandas as pd
from tools import carregar_base


def aplica_regra1(df: pd.DataFrame):
    """Fracionamento: 3+ ops no mesmo dia, soma > 50k, nenhuma isolada >= 20k."""
    flags = {}
    sub = df.dropna(subset=["data_valida"])
    for (cliente, data), g in sub.groupby(["cliente_id", "data_valida"]):
        n_ops = len(g)
        soma = g["valor_brl"].sum()
        maior = g["valor_brl"].max()
        if n_ops >= 3 and soma > 50000 and maior < 20000:
            flags.setdefault(cliente, []).append({
                "data": str(data.date()), "n_ops": int(n_ops),
                "soma_brl": round(float(soma), 2), "maior_operacao_brl": round(float(maior), 2),
            })
    return flags


def aplica_regra2(df: pd.DataFrame):
    """Valor atipico: operacao > 5x mediana do cliente, so para clientes com 4+ ops."""
    mediana = df.groupby("cliente_id")["valor_brl"].transform("median")
    n_ops = df.groupby("cliente_id")["valor_brl"].transform("count")
    mask = (df["valor_brl"] > 5 * mediana) & (n_ops >= 4)
    flags = {}
    for _, row in df[mask].iterrows():
        flags.setdefault(row["cliente_id"], []).append({
            "id": row["id"], "valor_brl": round(float(row["valor_brl"]), 2),
            "mediana_cliente_brl": round(float(mediana[row.name]), 2),
        })
    return flags


def ranking_top10(path: str = "../dados/dados_nivel_2.json"):
    df = carregar_base(path)
    r1 = aplica_regra1(df)
    r2 = aplica_regra2(df)

    volume = df.groupby("cliente_id")["valor_brl"].sum()
    clientes = set(r1) | set(r2)

    linhas = []
    for c in clientes:
        score = len(r1.get(c, [])) * 2 + len(r2.get(c, []))  # fracionamento pesa mais
        linhas.append({
            "cliente_id": c,
            "score_regras": score,
            "n_ocorrencias_regra1": len(r1.get(c, [])),
            "n_ocorrencias_regra2": len(r2.get(c, [])),
            "volume_total_brl": round(float(volume.get(c, 0)), 2),
            "detalhe_regra1": r1.get(c, []),
            "detalhe_regra2": r2.get(c, []),
        })

    linhas.sort(key=lambda x: (x["score_regras"], x["volume_total_brl"]), reverse=True)
    return linhas[:10]


if __name__ == "__main__":
    import json
    top10 = ranking_top10()
    print(json.dumps(top10, indent=2, ensure_ascii=False))


# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# Este arquivo reaplica, na base maior (322 operacoes / 30 clientes), as MESMAS
# duas regras deterministicas ja validadas no notebook do Nivel 1 (nao reescrevi
# a logica do zero, para garantir que o comportamento e identico nas duas bases).
#
# aplica_regra1(): agrupa por (cliente, data) e checa as 3 condicoes da regra de
# fracionamento ao mesmo tempo (3+ operacoes, soma > 50k, nenhuma isolada >= 20k).
# So considera datas validas (dropna) -- mesma decisao tomada no Nivel 1 para a
# operacao com data nula (ver docs/DECISOES.md).
#
# aplica_regra2(): usa groupby().transform('median') em vez de groupby().median()
# porque transform mantem o mesmo numero de linhas do DataFrame original (a
# mediana de cada cliente e "colada" de volta em cada linha), o que permite
# comparar valor a valor sem precisar de merge.
#
# ranking_top10(): score = ocorrencias_regra1 * 2 + ocorrencias_regra2. Dei peso
# maior pro fracionamento porque, na literatura de AML, e considerado um padrao
# mais deliberado (estruturacao para escapar de limite de reporte) do que um
# valor atipico isolado, que pode ter explicacao legitima mais facilmente.
# Esse peso e uma escolha minha, documentada aqui e no DECISOES.md -- pode
# ajustar se quiser priorizar diferente.
# =============================================================================
