"""
Nivel 3 - Trilha B: servidor MCP local que expoe as ferramentas de investigacao
(historico_cliente, operacoes_do_dia, perfil_canal) definidas em nivel_2/tools.py,
para que qualquer cliente MCP (Claude Desktop, outro agente, etc.) possa consultar
a base de operacoes via protocolo padrao, sem precisar importar o codigo Python direto.

Rodar: `python mcp_server.py` (usa stdio transport, padrao do MCP).
Config de exemplo para Claude Desktop em README.md.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "nivel_2"))

from mcp.server.fastmcp import FastMCP
from tools import historico_cliente, operacoes_do_dia, perfil_canal

mcp = FastMCP("aml-investigacao")


@mcp.tool()
def historico_cliente_tool(cliente_id: str) -> dict:
    """Resumo agregado (volume, contagem, mediana, periodo) das operacoes de um cliente."""
    return historico_cliente(cliente_id)


@mcp.tool()
def operacoes_do_dia_tool(cliente_id: str, data: str) -> dict:
    """Operacoes de um cliente numa data especifica (YYYY-MM-DD)."""
    return operacoes_do_dia(cliente_id, data)


@mcp.tool()
def perfil_canal_tool(cliente_id: str) -> dict:
    """Distribuicao de uso de canais (pix, ted, boleto, cartao, especie) de um cliente."""
    return perfil_canal(cliente_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")


# =============================================================================
# RACIOCINIO / O QUE FOI FEITO NESTE ARQUIVO
# =============================================================================
# Escolhi a Trilha B (servidor MCP) em vez de A (multiagente) ou C (interface
# conversacional) porque as tools do Nivel 2 (tools.py) ja estavam escritas
# como funcoes puras, isoladas de qualquer logica de LLM -- isso torna trivial
# so "embrulhar" elas com o decorator @mcp.tool() do FastMCP, sem duplicar
# codigo. Reaproveitei historico_cliente/operacoes_do_dia/perfil_canal
# importando direto de nivel_2/tools.py (sys.path.insert no topo), em vez de
# reescrever a logica aqui -- assim, se eu corrigir um bug na limpeza de
# dados, corrige nos dois lugares de uma vez.
#
# transport="stdio" (em vez de HTTP/SSE) porque e o padrao mais simples do
# MCP para rodar local e conectar num cliente tipo Claude Desktop sem
# precisar subir servidor web/porta.
#
# LIMITACAO: nao testei este servidor conectado a um cliente MCP real (nao
# tenho como simular isso neste ambiente) -- so validei que o arquivo
# compila sem erro de sintaxe. Ver ENTREGA.yaml.
# =============================================================================
