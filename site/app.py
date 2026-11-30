"""Servidor web (Flask) do Trabalho Final - Agenda de reunioes.

Uso:
    python site/app.py
    -> abre em http://localhost:5000

O site reaproveita exatamente o mesmo nucleo do programa de terminal
(python_pkg), portanto as regras nao sao duplicadas: se a alocacao mudar
no main.py, o site acompanha.
"""

from __future__ import annotations

import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from python_pkg.alocacao import alocar_guloso, verificar_alocacao  # noqa: E402
from python_pkg.dados import carregar, gravar_resultado  # noqa: E402
from python_pkg.integracao import ambiente, alocar_com_prolog  # noqa: E402
from python_pkg.modelo import ErroDeAlocacao  # noqa: E402

app = Flask(__name__)

ENTRADA = RAIZ / "dados" / "entrada.json"


def _resolver(input_json: dict | None) -> tuple[Path, bool]:
    """Escolhe a entrada: o JSON enviado pelo navegador ou o arquivo padrao.

    Quando o navegador manda dados, eles sao gravados em um arquivo
    temporario para reaproveitar o validador de dados.py -- assim o site
    aceita exatamente o mesmo formato do programa de terminal.
    """
    if not input_json:
        return ENTRADA, False
    import json
    import tempfile

    temporario = Path(tempfile.gettempdir()) / "agenda_site_entrada.json"
    temporario.write_text(json.dumps(input_json, ensure_ascii=False), encoding="utf-8")
    return temporario, True


def _calcular(input_json: dict | None, usar_prolog: bool) -> dict:
    caminho, temporario = _resolver(input_json)
    agenda, solicitacoes = carregar(caminho)
    if temporario:
        caminho.unlink(missing_ok=True)

    alocacoes, falhas = alocar_guloso(agenda, solicitacoes)
    violacoes = verificar_alocacao(agenda, alocacoes)

    resposta: dict = {
        "ok": True,
        "resumo": {
            "reunioes": len(agenda.reunioes),
            "solicitadas": len(solicitacoes),
            "alocadas": len(alocacoes),
            "nao_alocadas": len(falhas),
            "violacoes": len(violacoes),
            "salas": len(agenda.salas),
            "participantes": len(agenda.participantes),
        },
        "python": [a.como_texto() for a in alocacoes],
        "falhas": [f.como_texto() for f in falhas],
        "violacoes": violacoes,
        "salas": [
            {
                "id": s.id,
                "nome": s.nome,
                "capacidade": s.capacidade,
                "recursos": sorted(s.recursos),
            }
            for s in agenda.salas
        ],
        "grade": [str(h) for h in agenda.grade],
    }

    if usar_prolog:
        disponivel = ambiente()
        if not disponivel.get("swipl"):
            resposta["prolog"] = {"disponivel": False, "motivo": "SWI-Prolog nao instalado."}
        else:
            ids_solicitados = {r.id for r in solicitacoes}
            ids = [r.id for r in agenda.ordenar_por_prioridade() if r.id in ids_solicitados]
            resultado = alocar_com_prolog(ids)
            if resultado.ok and resultado.dados:
                dados = resultado.dados
                mapa_py = {a.reuniao.id: (a.sala, str(a.horario).split("-")[0]) for a in alocacoes}
                mapa_pl = {a["reuniao"]: (a["sala"], a["inicio"]) for a in dados["alocadas"]}
                comuns = sorted(set(mapa_py) & set(mapa_pl))
                resposta["prolog"] = {
                    "disponivel": True,
                    "alocadas": dados["alocadas"],
                    "iguais": sum(1 for r in comuns if mapa_py[r] == mapa_pl[r]),
                    "divergentes": sum(1 for r in comuns if mapa_py[r] != mapa_pl[r]),
                    "comparacao": [
                        {
                            "reuniao": r,
                            "python": f"{mapa_py[r][0]} {mapa_py[r][1]}",
                            "prolog": f"{mapa_pl[r][0]} {mapa_pl[r][1]}",
                            "igual": mapa_py[r] == mapa_pl[r],
                        }
                        for r in comuns
                    ],
                }
            else:
                resposta["prolog"] = {"disponivel": False, "motivo": resultado.erro}
    return resposta


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/api/alocar", methods=["POST"])
def alocar():
    """Recebe (opcionalmente) um JSON de entrada e devolve a alocacao."""
    corpo = request.get_json(silent=True) or {}
    usar_prolog = bool(corpo.get("usar_prolog", True))
    dados_entrada = corpo.get("entrada") or None
    try:
        return jsonify(_calcular(dados_entrada, usar_prolog))
    except Exception as erro:  # mensagem amigavel em vez de erro 500 feio
        from python_pkg.dados import ErroDeDados

        if isinstance(erro, ErroDeDados):
            return jsonify({"ok": False, "erro": str(erro)}), 400
        if isinstance(erro, ErroDeAlocacao):
            return jsonify({"ok": False, "erro": str(erro)}), 400
        return jsonify({"ok": False, "erro": f"Erro inesperado: {erro}"}), 500


@app.route("/api/entrada")
def ver_entrada():
    """Devolve o JSON de entrada atual, para editar no navegador."""
    import json

    return jsonify(json.loads(ENTRADA.read_text(encoding="utf-8")))


@app.route("/api/salvar", methods=["POST"])
def salvar():
    """Grava a alocacao atual em dados/saida.json (mesmo formato do main.py)."""
    corpo = request.get_json(silent=True) or {}
    try:
        resultado = _calcular(None, False)
    except Exception as erro:
        return jsonify({"ok": False, "erro": str(erro)}), 400

    gravar_resultado(
        RAIZ / "dados" / "saida.json",
        {
            "resumo": resultado["resumo"],
            "alocadas": resultado["python"],
            "nao_alocadas": resultado["falhas"],
            "violacoes": resultado["violacoes"],
        },
    )
    return jsonify({"ok": True, "arquivo": str(RAIZ / "dados" / "saida.json")})


if __name__ == "__main__":
    print("=" * 60)
    print(" Agenda de reunioes - versao web")
    print(" Abra no navegador: http://localhost:5000")
    print("=" * 60)
    app.run(host="127.0.0.1", port=5000, debug=False)
