#!/usr/bin/env python3
"""Ponto de entrada unico do Trabalho Final 2026/2 - Agenda de reunioes.

Uso:
    python main.py                          # usa dados/entrada.json e grava dados/saida.json
    python main.py --entrada outro.json --saida resultado.json
    python main.py --sem-externos           # so Python, sem chamar Prolog/Lisp
    python main.py --comparar               # roda tambem o Prolog (CSP) e compara

Tambem pode ser empacotado como executavel (ver ferramentas/gerar_exe.py):

    agenda.exe            # duplo clique: roda tudo e deixa a janela aberta

O programa:
  1. le e VALIDA o JSON na fronteira (erros viram mensagem, nao traceback);
  2. aloca as reunioes com o guloso em Python (OO);
  3. opcionalmente pede ao Prolog uma alocacao por CSP e ao Lisp os
     horarios livres/ranking de salas, e compara os resultados;
  4. grava dados/saida.json e mostra um relatorio no terminal.

Sobre os caminhos: dentro de um executavel gerado pelo PyInstaller, os
arquivos embutidos ficam em sys._MEIPASS (pasta temporaria), enquanto os
dados do usuario devem ficar AO LADO do .exe. As duas pastas sao
calculadas separadamente em _pasta_recursos() e _pasta_dados().
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from python_pkg.alocacao import Alocacao, Falha, alocar_guloso, verificar_alocacao
from python_pkg.dados import ErroDeDados, carregar, gravar_resultado
from python_pkg.integracao import (
    ambiente,
    alocar_com_prolog,
    enumerar_com_prolog,
    horarios_livres_lisp,
    ranking_salas_lisp,
)
from python_pkg.modelo import Agenda, ErroDeAlocacao, minutos


def empacotado() -> bool:
    """Verdadeiro quando roda como .exe (PyInstaller), falso como script."""
    return getattr(sys, "frozen", False)


def _pasta_recursos() -> Path:
    """Onde estao os arquivos SOMENTE LEITURA (prolog/agenda.pl, lisp/...).

    Empacotado: sys._MEIPASS, a pasta temporaria onde o PyInstaller
    descompacta o conteudo embutido. Como script: a pasta do main.py.
    """
    if empacotado():
        return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return Path(__file__).resolve().parent


def _pasta_dados() -> Path:
    """Onde ficam os arquivos do usuario (entrada.json e saida.json).

    Empacotado: a pasta do .exe, para o resultado nao some quando o
    programa fecha (a pasta temporaria do _MEIPASS e apagada).
    Como script: a pasta do projeto, como antes.
    """
    if empacotado():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


RAIZ = _pasta_recursos()
PASTA_DADOS = _pasta_dados()
ENTRADA_PADRAO = PASTA_DADOS / "dados" / "entrada.json"
SAIDA_PADRAO = PASTA_DADOS / "dados" / "saida.json"


def _linha(titulo: str = "") -> str:
    if not titulo:
        return "-" * 78
    return f"{titulo} ".ljust(78, "-")


def relatorio_python(agenda: Agenda, alocacoes: list[Alocacao], falhas: list[Falha], duracao: float) -> None:
    print(_linha("1) PYTHON (OO) - alocacao gulosa"))
    print(f"Algoritmo: ordenacao por prioridade + escolha do primeiro horario livre")
    print(f"Reunioes alocadas: {len(alocacoes)}/{len(alocacoes) + len(falhas)}   tempo: {duracao * 1000:.1f} ms")
    print()
    print(f"{'Reuniao':<9}{'Sala':<6}{'Horario':<15}{'Pri.':<6}Titulo")
    for alocacao in alocacoes:
        print(
            f"{alocacao.reuniao.id:<9}{alocacao.sala:<6}{str(alocacao.horario):<15}"
            f"{alocacao.reuniao.prioridade:<6}{alocacao.reuniao.titulo}"
        )
    if falhas:
        print()
        print("Nao alocadas:")
        for falha in falhas:
            print(f"  - {falha.reuniao.id}: {falha.motivo}")


def relatorio_verificacao(agenda: Agenda, alocacoes: list[Alocacao]) -> list[str]:
    violacoes = verificar_alocacao(agenda, alocacoes)
    print()
    print(_linha("2) VERIFICACAO INDEPENDENTE DAS RESTRICOES"))
    if violacoes:
        print(f"{len(violacoes)} violacao(oes) encontrada(s):")
        for violacao in violacoes:
            print(f"  X {violacao}")
    else:
        print("Nenhuma violacao: salas compativeis, ninguem em dois lugares ao mesmo tempo.")
    return violacoes


def relatorio_prolog(agenda: Agenda, ids_ordenados: list[str]) -> dict[str, object] | None:
    print()
    print(_linha("3) PROLOG (logico) - CSP com backtracking"))
    inicio = time.perf_counter()
    resultado = alocar_com_prolog(ids_ordenados)
    gasto = time.perf_counter() - inicio
    if not resultado.ok:
        print(f"Indisponivel: {resultado.erro}")
        return None

    dados = resultado.dados or {}
    alocadas = dados.get("alocadas", [])
    nao_alocadas = dados.get("nao_alocadas", [])
    print(f"Restricoes declaradas: capacidade, recursos, participante ocupado, sala ocupada, pre-requisito")
    print(f"Alocadas: {len(alocadas)}/{len(ids_ordenados)}   nao alocadas: {len(nao_alocadas)}   tempo: {gasto * 1000:.1f} ms")
    print()
    print(f"{'Reuniao':<9}{'Sala':<6}Horario")
    for item in sorted(alocadas, key=lambda a: (a["inicio"], a["reuniao"])):
        print(f"{item['reuniao']:<9}{item['sala']:<6}{item['inicio']}")
    if nao_alocadas:
        print(f"Nao alocadas nesta passada: {', '.join(nao_alocadas)}")

    numeracao = enumerar_com_prolog(ids_ordenados)
    if numeracao.ok:
        contagem = numeracao.dados or {}
        sem_opcao = [rid for rid, n in contagem.items() if n == 0]
        print()
        print("Opcoes de (sala, horario) por reuniao, contadas com findall/3:")
        print("  " + "  ".join(f"{rid}={n}" for rid, n in sorted(contagem.items())))
        if sem_opcao:
            print(f"  Reunioes sem NENHUMA opcao individual: {', '.join(sem_opcao)}")
    return dados


def relatorio_lisp(agenda: Agenda) -> None:
    print()
    print(_linha("4) LISP (funcional) - horarios livres e ranking de salas"))
    reuniao = next((r for r in agenda.reunioes if len(r.participantes) >= 2), None)
    if reuniao is None:
        print("Sem reuniao adequada para demonstrar.")
        return

    grade_inicio = minutos(agenda.grade[0])
    grade_fim = minutos(agenda.grade[-1]) + 60
    ocupados = [
        [(c.inicio, c.fim) for c in agenda.participante(pid).compromissos_fixos]
        for pid in reuniao.participantes
    ]
    resultado = horarios_livres_lisp(ocupados, grade_inicio, grade_fim, reuniao.duracao * 60)
    print(f"Reuniao demonstrada: {reuniao.id} - {reuniao.titulo} ({len(reuniao.participantes)} pessoas)")
    if resultado.ok:
        livres = resultado.dados or []
        texto = ", ".join(f"{m // 60:02d}:{m % 60:02d}" for m in livres) or "nenhum"
        print(f"Horarios livres em comum (intersecao das listas): {texto}")
    else:
        print(f"Horarios livres: indisponivel ({resultado.erro})")

    salas = [(s.id, s.capacidade, sorted(s.recursos)) for s in agenda.salas]
    ranking = ranking_salas_lisp(salas, len(reuniao.participantes), sorted(reuniao.requisitos))
    if ranking.ok:
        pares = ranking.dados or []
        if pares:
            texto = ", ".join(f"{identificador} (folga {folga})" for identificador, folga in pares)
            print(f"Salas viaveis por aproveitamento: {texto}")
        else:
            print("Salas viaveis: nenhuma atende essa reuniao.")
    else:
        print(f"Ranking de salas: indisponivel ({ranking.erro})")


def comparar(python_alocadas: list[dict[str, str]], prolog: dict[str, object] | None) -> None:
    print()
    print(_linha("5) COMPARACAO ENTRE PARADIGMAS"))
    if prolog is None:
        print("Sem o Prolog nao ha comparacao. Instale o SWI-Prolog para ver esta secao.")
        return

    # Normaliza antes de comparar: o Python devolve a faixa "14:00-15:00"
    # e o Prolog devolve o inicio "14:00". Comparar os textos crus faria
    # TODA reuniao parecer divergente, escondendo as divergencias reais.
    mapa_py = {
        a["reuniao"]: (a["sala"], a["horario"].split("-")[0]) for a in python_alocadas
    }
    mapa_pl = {a["reuniao"]: (a["sala"], a["inicio"]) for a in prolog.get("alocadas", [])}
    comuns = sorted(set(mapa_py) & set(mapa_pl))
    iguais = [r for r in comuns if mapa_py[r] == mapa_pl[r]]
    divergentes = [r for r in comuns if mapa_py[r] != mapa_pl[r]]

    print(f"Reunioes alocadas pelos dois: {len(comuns)}")
    print(f"  mesma sala e mesmo horario: {len(iguais)}")
    print(f"  decisoes diferentes:        {len(divergentes)}")
    if divergentes:
        print()
        print(f"  {'Reuniao':<9}{'Python':<20}{'Prolog'}")
        for rid in divergentes:
            print(f"  {rid:<9}{str(mapa_py[rid]):<20}{mapa_pl[rid]}")
    print()
    print("Leitura: o Python decide de forma gulosa e deterministica; o Prolog")
    print("explora combinacoes com backtracking. Divergencias sao esperadas e")
    print("mostram que o guloso NAO garante o otimo -- por isso a conferencia.")


def montar_saida(
    agenda: Agenda,
    alocacoes: list[Alocacao],
    falhas: list[Falha],
    violacoes: list[str],
    prolog: dict[str, object] | None,
    duracao: float,
) -> dict[str, object]:
    return {
        "resumo": {
            "reunioes_solicitadas": len(alocacoes) + len(falhas),
            "alocadas": len(alocacoes),
            "nao_alocadas": len(falhas),
            "violacoes_de_restricao": len(violacoes),
            "tempo_python_ms": round(duracao * 1000, 2),
            "salas_disponiveis": len(agenda.salas),
            "participantes": len(agenda.participantes),
        },
        "alocacao_python": [a.como_texto() for a in alocacoes],
        "nao_alocadas_python": [f.como_texto() for f in falhas],
        "verificacao": {"ok": not violacoes, "violacoes": violacoes},
        "alocacao_prolog": prolog if prolog is not None else {"disponivel": False},
    }


def principal(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aloca reunioes em salas e horarios usando tres paradigmas."
    )
    parser.add_argument("--entrada", type=Path, default=ENTRADA_PADRAO, help="arquivo JSON de entrada")
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO, help="arquivo JSON de saida")
    parser.add_argument("--sem-externos", action="store_true", help="nao chama Prolog nem Lisp")
    parser.add_argument("--comparar", action="store_true", help="roda o Prolog e compara com o Python")
    argumentos = parser.parse_args(argv)

    print("=" * 78)
    print(" TRABALHO FINAL 2026/2 - AGENDA DE REUNIOES")
    print("=" * 78)

    # Entrada: se nao houver arquivo ao lado do .exe, usa o embutido. Isso
    # permite copiar o agenda.exe para qualquer pasta e ele ainda rodar.
    entrada = argumentos.entrada
    if not entrada.exists() and entrada == ENTRADA_PADRAO:
        embutida = _pasta_recursos() / "dados" / "entrada.json"
        if embutida.exists():
            entrada = embutida

    # --- 1. Fronteira: ler e validar -------------------------------
    try:
        agenda, solicitacoes = carregar(entrada)
    except ErroDeDados as erro:
        print(f"\n[ERRO DE DADOS] {erro}")
        print("Nada foi alocado. Corrija o arquivo e rode de novo.")
        return 2

    print(
        f"Entrada: {entrada.name}  |  "
        f"{len(agenda.salas)} salas, {len(agenda.participantes)} participantes, "
        f"{len(agenda.reunioes)} reunioes, {len(solicitacoes)} solicitacoes"
    )
    disponibilidade = ambiente()
    if not argumentos.sem_externos:
        faltando = [nome for nome, ok in disponibilidade.items() if not ok]
        if faltando:
            print(f"Aviso: {', '.join(faltando)} nao encontrado(s) no PATH. Seguindo so com Python.")

    # --- 2. Python: guloso ----------------------------------------
    inicio = time.perf_counter()
    try:
        alocacoes, falhas = alocar_guloso(agenda, solicitacoes)
    except ErroDeAlocacao as erro:
        print(f"\n[ERRO DE ALOCACAO] {erro}")
        return 3
    duracao = time.perf_counter() - inicio

    print()
    relatorio_python(agenda, alocacoes, falhas, duracao)
    violacoes = relatorio_verificacao(agenda, alocacoes)

    # --- 3. Prolog -------------------------------------------------
    dados_prolog: dict[str, object] | None = None
    if not argumentos.sem_externos and disponibilidade["swipl"] and argumentos.comparar:
        # Comparar por ID, nao por objeto: Reuniao e uma dataclass com
        # __eq__ por valor, e o guloso ja alterou horario/sala desses
        # objetos -- o teste `r in solicitacoes` poderia dar falso negativo.
        ids_solicitados = {r.id for r in solicitacoes}
        ids = [r.id for r in agenda.ordenar_por_prioridade() if r.id in ids_solicitados]
        dados_prolog = relatorio_prolog(agenda, ids)

    # --- 4. Lisp ---------------------------------------------------
    if not argumentos.sem_externos and disponibilidade["sbcl"]:
        relatorio_lisp(agenda)
    elif not argumentos.sem_externos:
        print()
        print(_linha("4) LISP (funcional)"))
        print("Indisponivel: sbcl nao encontrado no PATH.")

    # --- 5. Comparacao (somente com --comparar) --------------------
    if argumentos.comparar and dados_prolog is not None:
        alocadas_texto = [
            {"reuniao": a.reuniao.id, "sala": a.sala, "horario": str(a.horario)} for a in alocacoes
        ]
        comparar(alocadas_texto, dados_prolog)

    # --- 6. Saida --------------------------------------------------
    resultado = montar_saida(agenda, alocacoes, falhas, violacoes, dados_prolog, duracao)
    try:
        gravar_resultado(argumentos.saida, resultado)
    except OSError as erro:
        print(f"\n[ERRO DE ESCRITA] Nao foi possivel gravar {argumentos.saida}: {erro}")
        return 4

    print()
    print(_linha())
    print(f"Saida gravada em: {argumentos.saida}")
    if violacoes:
        print(f"Atencao: {len(violacoes)} violacao(oes) de restricao. Veja a secao 2.")
        return 1
    return 0


def _pausar_se_duplo_clique() -> None:
    """Evita que a janela feche antes de o usuario ler o resultado.

    So pausa quando o programa foi aberto por duplo clique no .exe, o que
    e detectado por nao haver argumentos e existir um console interativo.
    Rodando pelo terminal, ou com flags, nada muda (nem trava scripts).
    """
    if not empacotado():
        return
    if len(sys.argv) > 1:
        return
    try:
        if sys.stdin is not None and sys.stdin.isatty():
            input("\nPressione Enter para fechar...")
    except (EOFError, KeyboardInterrupt):
        pass


def _executar_com_pausa(argv: list[str] | None = None) -> int:
    """Roda principal() e pausa no fim quando aberto por duplo clique."""
    try:
        return principal(argv)
    except SystemExit as saida:
        # argparse encerra com SystemExit (ex.: --help ou flag invalida).
        codigo = saida.code if isinstance(saida.code, int) else 1
        _pausar_se_duplo_clique()
        return codigo


if __name__ == "__main__":
    codigo = _executar_com_pausa()
    _pausar_se_duplo_clique()
    sys.exit(codigo)
