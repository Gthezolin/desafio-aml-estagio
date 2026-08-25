"""
Agente de investigação de AML.

Diferença crucial em relação a um script: o agente NAO chama todas as ferramentas sempre.
Ele recebe o caso (cliente ja sinalizado por uma regra deterministica), decide quais das
3 ferramentas de tools.py precisa consultar para formar opiniao, e so entao produz o parecer
final estruturado. A decisao de QUAIS tools chamar e QUANDO parar e do modelo (function calling
em loop), nao uma sequencia fixa escrita por nos.
"""
from __future__ import annotations
import json
import os
import re
import time

from dotenv import load_dotenv
from groq import Groq

from tools import TOOLS_SCHEMA, FUNCOES

load_dotenv("../.env")

MODEL = "openai/gpt-oss-20b"
MAX_TURNOS = 8

SYSTEM_PROMPT = """Voce e um analista de PLD (Prevencao a Lavagem de Dinheiro) de um banco.
Voce recebe um cliente que ja foi sinalizado por uma regra deterministica (fracionamento e/ou
valor atipico). Sua tarefa e investigar o caso usando as ferramentas disponiveis - chame apenas
as ferramentas que forem realmente uteis para este caso especifico, nao chame todas por padrao.
Normalmente 1 a 3 chamadas de ferramenta sao suficientes; nao repita a mesma ferramenta com os
mesmos argumentos.

Depois de reunir informacao suficiente (ou se decidir que ja tem o suficiente), responda com o
parecer final em JSON, e SOMENTE o JSON, neste formato:
{
  "nivel_risco": "baixo" | "medio" | "alto",
  "tipologia_suspeita": string,
  "red_flags": [string, ...],
  "justificativa": string,
  "ferramentas_usadas": [string, ...]
}
"""


def _parsear(texto: str):
    match = re.search(r"\{.*\}", texto, re.DOTALL)
    if not match:
        return None, "Nenhum JSON encontrado na resposta"
    try:
        obj = json.loads(match.group(0))
        campos = {"nivel_risco", "tipologia_suspeita", "red_flags", "justificativa"}
        faltando = campos - obj.keys()
        if faltando:
            return None, f"Campos faltando: {faltando}"
        return obj, None
    except json.JSONDecodeError as e:
        return None, f"JSON malformado: {e}"


def investigar_cliente(cliente_id: str, motivo_sinalizacao: str, client=None) -> dict:
    """Roda o loop do agente para um cliente e retorna o parecer + metricas de custo/latencia."""
    client = client or Groq(api_key=os.environ.get("GROQ_API_KEY"))

    mensagens = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Cliente sinalizado: {cliente_id}\n"
                f"Motivo da sinalizacao (regra deterministica): {motivo_sinalizacao}\n"
                "Investigue e de seu parecer."
            ),
        },
    ]

    inicio = time.time()
    tokens_total = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    ferramentas_chamadas = []
    texto = "{}"
    turno = 0

    for turno in range(MAX_TURNOS):
        # na ultima rodada, nem envia a lista de tools -- assim o modelo fica
        # fisicamente impossibilitado de tentar chamar uma (gpt-oss-120b, em
        # alguns casos, ignora tool_choice="none" e tenta chamar mesmo assim,
        # o que o Groq rejeita com erro "Tool choice is none, but model called
        # a tool" -- omitir 'tools' de vez evita esse bug)
        ultima_rodada = turno == MAX_TURNOS - 1
        kwargs_tools = {} if ultima_rodada else {"tools": TOOLS_SCHEMA, "tool_choice": "auto"}
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=mensagens,
                parallel_tool_calls=False,  # gpt-oss-120b as vezes corrompe o nome da tool
                temperature=0.1,             # quando tenta chamar 2 tools em paralelo (bug conhecido)
                **kwargs_tools,
            )
        except Exception:
            # retry unico (falha passageira de rede/API) antes de desistir deste cliente
            time.sleep(2)
            resp = client.chat.completions.create(
                model=MODEL,
                messages=mensagens,
                parallel_tool_calls=False,
                temperature=0.1,
                **kwargs_tools,
            )
        msg = resp.choices[0].message

        for k in tokens_total:
            tokens_total[k] += getattr(resp.usage, k, 0)

        if msg.tool_calls:
            mensagens.append(msg)
            for call in msg.tool_calls:
                nome = call.function.name
                args = json.loads(call.function.arguments)
                ferramentas_chamadas.append({"turno": turno, "ferramenta": nome, "args": args})
                resultado = FUNCOES[nome](**args)
                mensagens.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": nome,
                    "content": json.dumps(resultado, ensure_ascii=False, default=str),
                })
            continue  # deixa o agente ver o resultado e decidir o proximo passo

        texto = msg.content or ""
        break

    duracao = time.time() - inicio

    parsed, erro = _parsear(texto)
    if erro:
        parsed = {
            "nivel_risco": "indeterminado", "tipologia_suspeita": None,
            "red_flags": [], "justificativa": f"Falha ao parsear: {erro}",
            "ferramentas_usadas": [f["ferramenta"] for f in ferramentas_chamadas],
        }

    return {
        "cliente_id": cliente_id,
        "parecer": parsed,
        "ferramentas_chamadas": ferramentas_chamadas,
        "n_turnos": turno + 1,
        "duracao_s": round(duracao, 2),
        "tokens": tokens_total,
        "erro_parse": erro,
    }


if __name__ == "__main__":
    # Teste manual rapido com um unico cliente (requer GROQ_API_KEY no .env)
    resultado = investigar_cliente(
        "CLI-014",
        "Valor atipico: operacao > 5x a mediana do cliente (ver outputs/ranking_regras_top10.json)",
    )
    print(json.dumps(resultado, indent=2, ensure_ascii=False, default=str))


# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# Ponto central: tool_choice="auto" (linha do client.chat.completions.create).
# E essa unica configuracao que transforma isso em "agente" e nao em "script".
# Eu NAO forcei o modelo a chamar as 3 tools sempre -- ele decide, caso a
# caso, se quer consultar historico_cliente, operacoes_do_dia, perfil_canal,
# nenhuma delas, ou varias em sequencia. Se eu tivesse escrito
# "sempre chame as 3 antes de responder", isso seria um script determinado
# por mim, nao uma decisao do agente -- e o enunciado pede explicitamente
# que o agente decida.
#
# O loop (for turno in range(MAX_TURNOS)) existe porque function calling as
# vezes precisa de mais de uma rodada: o modelo pede uma tool, ve o
# resultado, e so ai decide se quer chamar outra ou ja responder. MAX_TURNOS=8
# e uma trava de seguranca contra loop infinito (custo/tempo). Na ultima
# rodada, force tool_choice="none" para garantir que o modelo sempre responda
# em texto (o parecer final) mesmo se estiver "viciado" em chamar ferramentas
# -- isso corrigiu um bug real: com MAX_TURNOS=5 sem essa trava, alguns
# clientes gastavam as 5 rodadas so chamando tools e nunca davam o parecer.
#
# _parsear() com regex (re.search de {.*}) existe porque LLMs as vezes
# devolvem o JSON cercado de texto explicativo mesmo quando voce pede "so
# JSON" -- entao em vez de dar erro direto, eu tento extrair o bloco JSON de
# dentro da resposta antes de desistir e cair no fallback
# (nivel_risco='indeterminado').
#
# MUDANCA IMPORTANTE em relacao a Parte B do Nivel 1: la eu comparei 2
# versoes FIXAS de prompt (v1 vs v2) para um unico cliente. Aqui no agente
# nao existe "prompt v1/v2" -- o SYSTEM_PROMPT e unico, porque a variacao
# que importa no Nivel 2 e o COMPORTAMENTO do agente (quais tools ele
# escolhe) e nao mais o texto do prompt em si.
# =============================================================================
