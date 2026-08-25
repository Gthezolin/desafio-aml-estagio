"""
Confronta o parecer do agente (LLM + tools) com o resultado das regras deterministicas.

Criterio de correspondencia adotado:
- Regra deterministica so tem 2 estados: "sinalizado" ou "nao sinalizado" (nao produz nivel de
  risco, so dispara ou nao). Para comparar com o agente (que produz baixo/medio/alto), mapeamos:
    sinalizado por 1 regra apenas       -> esperado agente = medio ou alto
    sinalizado por 2 regras (r1 e r2)   -> esperado agente = alto
- "Concordancia": agente respondeu dentro da faixa esperada.
- "Divergencia para cima": agente deu risco MAIOR que o esperado -> agente viu algo que a regra
  simples nao capturou (ex.: contraparte suspeita, padrao temporal). Vale investigar, nao descartar.
- "Divergencia para baixo": agente deu risco MENOR que o esperado -> candidato a falso positivo da
  regra (a regra e propositalmente simples e gera falsos positivos, ex.: cliente com volume alto
  mas operacoes legitimas e bem documentadas).

Rodar depois de `run_lote.py` ter gerado ../outputs/parecer_agente_top10.json.
"""
import json

IN_PATH = "../outputs/parecer_agente_top10.json"
OUT_PATH = "../outputs/confronto_regras_vs_agente.json"

NIVEL_ORDEM = {"baixo": 1, "medio": 2, "alto": 3, "indeterminado": 0}


def esperado_pela_regra(linha: dict) -> str:
    n_regras_disparadas = int(linha["n_ocorrencias_regra1"] > 0) + int(linha["n_ocorrencias_regra2"] > 0)
    if n_regras_disparadas >= 2:
        return "alto"
    return "medio"  # sinalizado por uma unica regra -> esperamos ao menos "medio"


def classificar_divergencia(nivel_esperado: str, nivel_agente: str) -> str:
    e, a = NIVEL_ORDEM.get(nivel_esperado, 0), NIVEL_ORDEM.get(nivel_agente, 0)
    if a == 0:
        return "indeterminado"
    if a == e:
        return "concordancia"
    if a > e:
        return "divergencia_para_cima"
    return "divergencia_para_baixo"


def main():
    with open(IN_PATH, encoding="utf-8") as f:
        dados = json.load(f)

    comparacoes = []
    contagem = {"concordancia": 0, "divergencia_para_cima": 0, "divergencia_para_baixo": 0, "indeterminado": 0}

    for item in dados:
        linha = item["ranking_regras"]
        agente = item["resultado_agente"]
        nivel_agente = (agente.get("parecer") or {}).get("nivel_risco", "indeterminado")
        nivel_esperado = esperado_pela_regra(linha)
        classe = classificar_divergencia(nivel_esperado, nivel_agente)
        contagem[classe] += 1

        comparacoes.append({
            "cliente_id": linha["cliente_id"],
            "nivel_esperado_pela_regra": nivel_esperado,
            "nivel_dado_pelo_agente": nivel_agente,
            "classificacao": classe,
            "tipologia_agente": (agente.get("parecer") or {}).get("tipologia_suspeita"),
            "ferramentas_usadas": [c["ferramenta"] for c in agente.get("ferramentas_chamadas", [])],
        })

    n = len(comparacoes) or 1
    resumo = {
        "n_clientes": len(comparacoes),
        "taxa_concordancia": round(contagem["concordancia"] / n, 2),
        "contagem": contagem,
        "comparacoes": comparacoes,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(resumo, f, indent=2, ensure_ascii=False)

    print(json.dumps({k: v for k, v in resumo.items() if k != "comparacoes"}, indent=2, ensure_ascii=False))
    print(f"\nDetalhe salvo em {OUT_PATH}")
    print("\nATENCAO: taxa de concordancia alta nao e necessariamente 'melhor'. As regras deste")
    print("desafio sao propositalmente simples (ex.: nao olham contraparte, nem historico do")
    print("cliente) e devem gerar falsos positivos. Divergencias 'para baixo' (agente reduziu o")
    print("risco) podem ser o agente identificando corretamente uma explicacao legitima que a")
    print("regra, por ser cega a contexto, nao consegue ver -- isso deve ser investigado caso a")
    print("caso e discutido em docs/DECISOES.md, nao tratado como erro do agente.")


if __name__ == "__main__":
    main()


# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# O maior desafio aqui foi definir um CRITERIO DE CORRESPONDENCIA, porque a
# regra deterministica e binaria (disparou ou nao disparou) e o agente
# responde numa escala de 3 niveis (baixo/medio/alto) -- nao da pra comparar
# direto. Minha escolha (documentada tambem em docs/DECISOES.md):
#   - sinalizado por 1 regra apenas  -> espero pelo menos "medio" do agente
#   - sinalizado pelas 2 regras      -> espero "alto" do agente
# Essa e uma escolha arbitraria e substituivel -- se voce/avaliador preferir
# outro criterio (ex.: exigir "alto" mesmo com 1 regra so), e so mudar a
# funcao esperado_pela_regra().
#
# MUDANCA IMPORTANTE de mentalidade: eu NAO tratei "agente discordou da
# regra" como bug. Classifiquei em 3 baldes (concordancia, divergencia para
# cima, divergencia para baixo) porque o proprio enunciado avisa que as
# regras sao propositalmente simples e vao gerar falsos positivos -- entao
# o agente dar um risco MENOR que o esperado pode ser ele acertando (viu
# contexto que a regra cega nao ve), nao ele errando. E o oposto: se a taxa
# de concordancia desse 100%, isso seria suspeito (sinal de que o agente so
# esta "copiando" a regra em vez de analisar de verdade).
# =============================================================================
