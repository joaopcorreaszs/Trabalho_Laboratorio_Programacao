"""Algoritmo classico proprio: alocacao gulosa com ordenacao previa.

Por que guloso: o problema de alocar reunioes em horarios e salas com
restricoes de conflito e da familia do *interval scheduling*, que e
NP-dificil na forma geral. Um guloso bem ordenado resolve rapido e de forma
previsivel; e o que se espera de uma agenda real, que precisa responder em
milissegundos e nao em horas de busca exaustiva.

A estrategia:
  1. ORDENAR as reunioes por prioridade (a decisao mais importante do
     guloso: quem chega primeiro na fila tem mais chance de escolher).
  2. Para cada reuniao, na ordem, testar os horarios da grade do comeco
     para o fim e, em cada horario, a MENOR sala viavel.
  3. Se nenhum horario servir, registrar a reuniao como nao alocada com o
     motivo, em vez de falhar tudo: uma agenda que perde 1 de 20 reunioes
     ainda e util, uma que nao entrega nada nao e.

Honestidade academica: o guloso NAO garante a solucao otima. Por isso
tambem ha a verificacao via Prolog (CSP com backtracking), que procura
uma alocacao completa e valida; o main.py compara os dois resultados.
"""

from __future__ import annotations

from dataclasses import dataclass

from .modelo import Agenda, Intervalo, Reuniao


@dataclass
class Alocacao:
    """Resultado de uma reuniao alocada."""

    reuniao: Reuniao
    sala: str
    horario: Intervalo

    def como_texto(self) -> dict[str, object]:
        return {
            "reuniao": self.reuniao.id,
            "titulo": self.reuniao.titulo,
            "sala": self.sala,
            "horario": str(self.horario),
            "participantes": list(self.reuniao.participantes),
            "prioridade": self.reuniao.prioridade,
        }


@dataclass
class Falha:
    """Reuniao que nao pode ser encaixada, com o motivo explicado."""

    reuniao: Reuniao
    motivo: str

    def como_texto(self) -> dict[str, object]:
        return {"reuniao": self.reuniao.id, "titulo": self.reuniao.titulo, "motivo": self.motivo}


def _respeita_pre_requisito(reuniao: Reuniao, alocadas: dict[str, Alocacao]) -> str | None:
    """Devolve o id do pre-requisito ainda nao alocado, ou None se ok."""
    for pre in reuniao.pre_requisitos:
        if pre not in alocadas:
            return pre
    return None


def _cabe_apos_pre_requisitos(reuniao: Reuniao, intervalo: Intervalo, alocadas: dict[str, Alocacao]) -> bool:
    """Restricao extra do tema: uma reuniao de encerramento nao pode
    acontecer antes da reuniao que ela conclui."""
    for pre in reuniao.pre_requisitos:
        anterior = alocadas[pre].horario
        if intervalo.inicio < anterior.fim:
            return False
    return True


def _explicar_motivo(motivos: list[str]) -> str:
    """Resume por que nenhum horario serviu.

    Por que agregar: o relatorio precisa dizer a CAUSA REAL. Uma reuniao
    pode falhar por tres motivos diferentes em horarios diferentes, e
    mostrar so o ultimo ("pre-requisito") esconderia que na verdade as
    pessoas estavam ocupadas. Ordenamos por frequencia e deixamos claro
    quantos horarios foram descartados por cada causa.
    """
    if not motivos:
        return "nao ha horario na grade compativel com a duracao"
    contagem = {
        "participantes": motivos.count("participantes"),
        "salas": motivos.count("salas"),
        "pre-requisito": motivos.count("pre-requisito"),
    }
    partes: list[str] = []
    if contagem["participantes"]:
        partes.append(f"{contagem['participantes']} horario(s) com participante ocupado")
    if contagem["salas"]:
        partes.append(f"{contagem['salas']} horario(s) sem sala livre")
    if contagem["pre-requisito"]:
        partes.append(f"{contagem['pre-requisito']} horario(s) antes do pre-requisito")
    return "; ".join(partes)


def alocar_guloso(agenda: Agenda, solicitacoes: list[Reuniao]) -> tuple[list[Alocacao], list[Falha]]:
    """Executa o guloso. Limpa o estado antes, para poder ser chamado 2x."""
    agenda.limpar_alocacoes()

    alocadas: dict[str, Alocacao] = {}
    falhas: list[Falha] = []
    pendentes = {r.id for r in solicitacoes}

    # Passada unica ordenada por prioridade. Ordenar por prioridade e nao
    # por horario e a escolha que faz o guloso "defender" o que importa mais.
    for reuniao in sorted(solicitacoes, key=lambda r: (-r.prioridade, -r.duracao, r.id)):
        # Pre-requisito que ficou de fora invalida a dependente.
        faltando = _respeita_pre_requisito(reuniao, alocadas)
        if faltando is not None:
            falhas.append(Falha(reuniao, f"pre-requisito {faltando} nao foi alocado"))
            pendentes.discard(reuniao.id)
            continue

        salas_viaveis = agenda.salas_viaveis(reuniao)
        if not salas_viaveis:
            falhas.append(Falha(reuniao, "nenhuma sala atende capacidade e recursos"))
            pendentes.discard(reuniao.id)
            continue

        escolhida: Alocacao | None = None
        motivos: list[str] = []
        for intervalo in agenda.horarios_possiveis(reuniao):
            if not _cabe_apos_pre_requisitos(reuniao, intervalo, alocadas):
                motivos.append("pre-requisito")
                continue
            if not agenda.participantes_livres(reuniao, intervalo):
                motivos.append("participantes")
                continue
            # Menor sala viavel primeiro: preserva as grandes para quem precisa.
            for sala in salas_viaveis:
                if sala.ocupado(intervalo):
                    continue
                escolhida = Alocacao(reuniao=reuniao, sala=sala.id, horario=intervalo)
                break
            if escolhida is not None:
                break
            motivos.append("salas")

        if escolhida is None:
            falhas.append(Falha(reuniao, _explicar_motivo(motivos)))
            pendentes.discard(reuniao.id)
            continue

        # Efetiva a reserva: daqui em diante o estado do dominio sabe dela.
        agenda.sala(escolhida.sala).reservar(escolhida.horario)
        for participante_id in reuniao.participantes:
            agenda.participante(participante_id).reservar(escolhida.horario)
        reuniao.horario = escolhida.horario
        reuniao.sala = escolhida.sala
        alocadas[reuniao.id] = escolhida
        pendentes.discard(reuniao.id)

    ordenadas = sorted(alocadas.values(), key=lambda a: (a.horario.inicio, a.sala, a.reuniao.id))
    return ordenadas, falhas


def verificar_alocacao(agenda: Agenda, alocacoes: list[Alocacao]) -> list[str]:
    """Reconferencia independente do resultado.

    Por que existir: o guloso decide com estado mutavel; um bug de reserva
    poderia "achar" que alocou algo invalido. Esta funcao recomputa as
    restricoes do zero e devolve a lista de violacoes encontradas (vazia =
    tudo certo). Serve tambem de base para os testes automatizados.
    """
    violacoes: list[str] = []

    por_participante: dict[str, list[tuple[str, Intervalo]]] = {}
    por_sala: dict[str, list[tuple[str, Intervalo]]] = {}

    for alocacao in alocacoes:
        sala = agenda.sala(alocacao.sala)
        reuniao = alocacao.reuniao

        if sala.capacidade < len(reuniao.participantes):
            violacoes.append(f"{reuniao.id}: sala {sala.id} nao comporta {len(reuniao.participantes)} pessoas")
        if not reuniao.requisitos.issubset(sala.recursos):
            violacoes.append(f"{reuniao.id}: sala {sala.id} sem os recursos {sorted(reuniao.requisitos)}")

        for participante_id in reuniao.participantes:
            pessoa = agenda.participante(participante_id)
            for fixo in pessoa.compromissos_fixos:
                if fixo.conflita(alocacao.horario):
                    violacoes.append(
                        f"{reuniao.id}: {participante_id} ja tem compromisso {fixo} "
                        f"conflitando com {alocacao.horario}"
                    )
            por_participante.setdefault(participante_id, []).append((reuniao.id, alocacao.horario))

        por_sala.setdefault(sala.id, []).append((reuniao.id, alocacao.horario))

    # Conflitos entre reunioes alocadas (O(n^2) e aceitavel: n e pequeno).
    for participante_id, itens in por_participante.items():
        for i in range(len(itens)):
            for j in range(i + 1, len(itens)):
                if itens[i][1].conflita(itens[j][1]):
                    violacoes.append(
                        f"{participante_id}: reunioes {itens[i][0]} e {itens[j][0]} se sobrepoem"
                    )
    for sala_id, itens in por_sala.items():
        for i in range(len(itens)):
            for j in range(i + 1, len(itens)):
                if itens[i][1].conflita(itens[j][1]):
                    violacoes.append(f"sala {sala_id}: reunioes {itens[i][0]} e {itens[j][0]} se sobrepoem")

    return violacoes
