"""
Roda o agente (agente.py) em lote sobre os 10 clientes mais sinalizados pelas regras
deterministicas, salva o resultado em ../outputs/ e imprime um resumo de custo/latencia.

Requer GROQ_API_KEY configurada em ../.env (ver .env.example).
Rode a partir da pasta nivel_2/: `python run_lote.py`
"""
import json
import time

from regras import ranking_top10
from agente import investigar_cliente

OUT_PATH = "../outputs/parecer_agente_top10.json"


def _motivo(cliente_linha: dict) -> str:
    partes = []
    if cliente_linha["n_ocorrencias_regra1"]:
        partes.append(f"fracionamento em {cliente_linha['n_ocorrencias_regra1']} data(s)")
    if cliente_linha["n_ocorrencias_regra2"]:
        partes.append(f"{cliente_linha['n_ocorrencias_regra2']} operacao(oes) com valor atipico")
    return "Regras deterministicas: " + "; ".join(partes)


def main():
    top10 = ranking_top10()
    resultados = []
    custo_total_tokens = 0
    tempo_total = 0.0

    for i, linha in enumerate(top10, start=1):
        cliente_id = linha["cliente_id"]
        print(f"[{i}/10] investigando {cliente_id}...")
        try:
            r = investigar_cliente(cliente_id, _motivo(linha))
        except Exception as e:
            print(f"  [ERRO] falha ao investigar {cliente_id}: {e}")
            r = {"cliente_id": cliente_id, "erro": str(e)}

        resultados.append({"ranking_regras": linha, "resultado_agente": r})
        custo_total_tokens += r.get("tokens", {}).get("total_tokens", 0)
        tempo_total += r.get("duracao_s", 0)
        time.sleep(1)  # respeita rate limit do free tier

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False, default=str)

    print(f"\nSalvo em {OUT_PATH}")
    print(f"Tokens totais: {custo_total_tokens} | Tempo total: {tempo_total:.1f}s")
    print(f"Media por cliente: {custo_total_tokens/len(top10):.0f} tokens, {tempo_total/len(top10):.1f}s")


if __name__ == "__main__":
    main()


# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# Simples de proposito: pega o ranking_top10() ja calculado em regras.py e
# roda investigar_cliente() (agente.py) um por um, com time.sleep(1) entre
# chamadas -- isso e so para respeitar o rate limit do free tier do Groq
# (nao e logica de negocio, e limitacao de infraestrutura gratuita).
# Se voce trocar para um provedor com rate limit maior/pago, pode remover
# ou reduzir esse sleep.
#
# Guardei custo (tokens) e tempo por cliente E a media geral no final,
# porque isso e o que o enunciado pede em "registrar custo/latencia" -- sem
# isso nao teria como comparar objetivamente se o agente e viavel em escala
# (ex.: rodar em milhares de clientes por dia).
# =============================================================================
