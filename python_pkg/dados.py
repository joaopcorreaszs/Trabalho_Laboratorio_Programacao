"""Leitura, validacao e escrita do contrato JSON da agenda.

Por que este modulo existe separado: o JSON e a fronteira entre os tres
modulos (Python, Prolog, Lisp). Se o arquivo chegar malformado, o erro
precisa aparecer AQUI, com mensagem clara em portugues, e nao como um
stack trace obscuro dentro do subprocess ou do motor logico.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .modelo import (
    Agenda,
    ErroDeDados,
    Intervalo,
    Participante,
    Reuniao,
    Sala,
    minutos,
)

__all__ = ["ErroDeDados", "carregar", "validar", "gravar_resultado"]


def _exigir_lista(valor: Any, campo: str) -> list[Any]:
    if not isinstance(valor, list):
        raise ErroDeDados(f"O campo '{campo}' deveria ser uma lista.")
    return valor


def _exigir_texto(valor: Any, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ErroDeDados(f"O campo '{campo}' deveria ser um texto nao vazio.")
    return valor.strip()


def _exigir_inteiro(valor: Any, campo: str, minimo: int = 0) -> int:
    # bool e subclasse de int em Python; recusar explicitamente evita que
    # "true" no JSON passe como capacidade 1.
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErroDeDados(f"O campo '{campo}' deveria ser inteiro, veio {valor!r}.")
    if valor < minimo:
        raise ErroDeDados(f"O campo '{campo}' deveria ser >= {minimo}, veio {valor}.")
    return valor


def _ler_intervalo(bruto: Any, campo: str) -> Intervalo:
    if not isinstance(bruto, list) or len(bruto) != 2:
        raise ErroDeDados(f"{campo} deveria ser um par [inicio, fim].")
    try:
        return Intervalo(minutos(str(bruto[0])), minutos(str(bruto[1])))
    except ErroDeDados as erro:
        raise ErroDeDados(f"{campo}: {erro}") from erro


# ---------------------------------------------------------------------
# Salas
# ---------------------------------------------------------------------


def _ler_salas(bruto: Any) -> list[Sala]:
    salas: list[Sala] = []
    for indice, item in enumerate(_exigir_lista(bruto, "salas")):
        if not isinstance(item, dict):
            raise ErroDeDados(f"salas[{indice}] deveria ser um objeto JSON.")
        recursos = item.get("recursos", [])
        if not isinstance(recursos, list) or not all(isinstance(r, str) for r in recursos):
            raise ErroDeDados(f"salas[{indice}].recursos deveria ser lista de textos.")
        salas.append(
            Sala(
                id=_exigir_texto(item.get("id"), f"salas[{indice}].id"),
                nome=_exigir_texto(item.get("nome"), f"salas[{indice}].nome"),
                capacidade=_exigir_inteiro(item.get("capacidade"), f"salas[{indice}].capacidade", 1),
                recursos=frozenset(r.lower() for r in recursos),
            )
        )
    if not salas:
        raise ErroDeDados("Nao ha nenhuma sala cadastrada.")
    return salas


# ---------------------------------------------------------------------
# Participantes
# ---------------------------------------------------------------------


def _ler_participantes(bruto: Any) -> list[Participante]:
    participantes: list[Participante] = []
    for indice, item in enumerate(_exigir_lista(bruto, "participantes")):
        if not isinstance(item, dict):
            raise ErroDeDados(f"participantes[{indice}] deveria ser um objeto JSON.")
        pessoa = Participante(
            id=_exigir_texto(item.get("id"), f"participantes[{indice}].id"),
            nome=_exigir_texto(item.get("nome"), f"participantes[{indice}].nome"),
            cargo=str(item.get("cargo", "")),
        )
        for j, faixa in enumerate(_exigir_lista(item.get("ocupado", []), f"participantes[{indice}].ocupado")):
            pessoa.adicionar_compromisso_fixo(_ler_intervalo(faixa, f"participantes[{indice}].ocupado[{j}]"))
        participantes.append(pessoa)
    if not participantes:
        raise ErroDeDados("Nao ha nenhum participante cadastrado.")
    return participantes


# ---------------------------------------------------------------------
# Reunioes e solicitacoes
# ---------------------------------------------------------------------


def _ler_reunioes(bruto: Any, ids_participantes: set[str]) -> list[Reuniao]:
    reunioes: list[Reuniao] = []
    for indice, item in enumerate(_exigir_lista(bruto, "reunioes")):
        if not isinstance(item, dict):
            raise ErroDeDados(f"reunioes[{indice}] deveria ser um objeto JSON.")
        pessoas = _exigir_lista(item.get("participantes"), f"reunioes[{indice}].participantes")
        if not pessoas:
            raise ErroDeDados(f"reunioes[{indice}] nao tem participantes.")
        for pessoa in pessoas:
            if pessoa not in ids_participantes:
                raise ErroDeDados(f"reunioes[{indice}] cita o participante inexistente {pessoa!r}.")
        requisitos = item.get("requisitos", [])
        if not isinstance(requisitos, list) or not all(isinstance(r, str) for r in requisitos):
            raise ErroDeDados(f"reunioes[{indice}].requisitos deveria ser lista de textos.")
        # Validar o TIPO aqui e essencial: sem isso, uma string como
        # "R01" viraria a tupla ('R','0','1') e o erro so apareceria
        # muito depois, na validacao de pre-requisitos.
        pre_requisitos = item.get("pre_requisitos", [])
        if not isinstance(pre_requisitos, list) or not all(isinstance(p, str) for p in pre_requisitos):
            raise ErroDeDados(f"reunioes[{indice}].pre_requisitos deveria ser lista de textos.")
        prioridade = _exigir_inteiro(item.get("prioridade"), f"reunioes[{indice}].prioridade", 1)
        if prioridade > 5:
            raise ErroDeDados(f"reunioes[{indice}].prioridade deve estar entre 1 e 5.")
        reunioes.append(
            Reuniao(
                id=_exigir_texto(item.get("id"), f"reunioes[{indice}].id"),
                titulo=_exigir_texto(item.get("titulo"), f"reunioes[{indice}].titulo"),
                participantes=tuple(pessoas),
                duracao=_exigir_inteiro(item.get("duracao"), f"reunioes[{indice}].duracao", 1),
                prioridade=prioridade,
                requisitos=frozenset(r.lower() for r in requisitos),
                pre_requisitos=tuple(pre_requisitos),
            )
        )
    return reunioes


def _validar_reunioes(reunioes: list[Reuniao], salas: list[Sala], grade: list[str]) -> None:
    """Checagens que so fazem sentido com o conjunto completo."""
    ids = [r.id for r in reunioes]
    if len(ids) != len(set(ids)):
        raise ErroDeDados("Ha ids de reunioes repetidos.")

    conhecidos = set(ids)
    for reuniao in reunioes:
        for pre in reuniao.pre_requisitos:
            if pre not in conhecidos:
                raise ErroDeDados(f"A reuniao {reuniao.id} depende de {pre}, que nao existe.")
            if pre == reuniao.id:
                raise ErroDeDados(f"A reuniao {reuniao.id} depende dela mesma.")

        # Viabilidade obvia: sem sala que comporte as pessoas e os recursos,
        # nenhum algoritmo resolvera. Falhar aqui evita busca inutil.
        viaveis = [s for s in salas if s.atende(reuniao.requisitos, len(reuniao.participantes))]
        if not viaveis:
            raise ErroDeDados(
                f"A reuniao {reuniao.id} precisa de uma sala para "
                f"{len(reuniao.participantes)} pessoas com {sorted(reuniao.requisitos) or 'nenhum recurso'}, "
                "e nao ha nenhuma que atenda."
            )

        # Cabe no dia? Ultimo inicio da grade + duracao nao pode passar do fim.
        ultimo_inicio = minutos(grade[-1])
        if ultimo_inicio + reuniao.duracao * 60 > 24 * 60:
            raise ErroDeDados(f"A reuniao {reuniao.id} nao caberia na grade de horarios.")


# ---------------------------------------------------------------------
# Entrada principal
# ---------------------------------------------------------------------


def validar(bruto: Any) -> tuple[Agenda, list[Reuniao]]:
    """Transforma o JSON bruto em objetos validados.

    Devolve (agenda, solicitacoes). As solicitacoes indicam quais reunioes
    o usuario quer alocar, permitindo reaproveitar o mesmo cadastro.
    """
    if not isinstance(bruto, dict):
        raise ErroDeDados("A raiz do arquivo deveria ser um objeto JSON.")

    grade_texto = _exigir_lista(bruto.get("horarios"), "horarios")
    if not grade_texto:
        raise ErroDeDados("A grade de horarios esta vazia.")
    grade = [str(h) for h in grade_texto]
    for horario in grade:
        minutos(horario)  # valida o formato
    if grade != sorted(grade, key=minutos):
        raise ErroDeDados("Os horarios devem estar em ordem crescente.")

    salas = _ler_salas(bruto.get("salas"))
    participantes = _ler_participantes(bruto.get("participantes"))
    ids_participantes = {p.id for p in participantes}
    if len(ids_participantes) != len(participantes):
        raise ErroDeDados("Ha ids de participantes repetidos.")
    if len({s.id for s in salas}) != len(salas):
        raise ErroDeDados("Ha ids de salas repetidos.")

    reunioes = _ler_reunioes(bruto.get("reunioes"), ids_participantes)
    _validar_reunioes(reunioes, salas, grade)

    agenda = Agenda(salas=salas, participantes=participantes, reunioes=reunioes, grade_horarios=grade)

    solicitacoes: list[Reuniao] = []
    for indice, item in enumerate(_exigir_lista(bruto.get("solicitacoes", []), "solicitacoes")):
        if not isinstance(item, dict):
            raise ErroDeDados(f"solicitacoes[{indice}] deveria ser um objeto JSON.")
        identificador = item.get("reuniao")
        if identificador not in {r.id for r in reunioes}:
            raise ErroDeDados(f"solicitacoes[{indice}] pede a reuniao {identificador!r}, que nao existe.")
        solicitacoes.append(agenda.reuniao(identificador))

    if not solicitacoes:
        # Sem solicitacoes, alocar todas e o comportamento mais util.
        solicitacoes = list(reunioes)
    return agenda, solicitacoes


def carregar(caminho: Path) -> tuple[Agenda, list[Reuniao]]:
    if not caminho.exists():
        raise ErroDeDados(f"Arquivo de entrada nao encontrado: {caminho}")
    try:
        with caminho.open("r", encoding="utf-8") as arquivo:
            bruto = json.load(arquivo)
    except json.JSONDecodeError as erro:
        raise ErroDeDados(
            f"JSON invalido em {caminho.name}, linha {erro.lineno}, coluna {erro.colno}: {erro.msg}"
        ) from erro
    return validar(bruto)


def gravar_resultado(caminho: Path, resultado: dict[str, Any]) -> None:
    """Grava a saida preservando acentos (ensure_ascii=False)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(resultado, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")
