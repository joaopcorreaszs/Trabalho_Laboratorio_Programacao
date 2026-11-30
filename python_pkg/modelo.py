"""Modelo de dominio da agenda de reunioes.

Papel do Python (OO): representar o problema com objetos com estado e
comportamento (Agenda, Reuniao, Sala, Participante) e orquestrar os outros
dois modulos. Aqui ficam apenas as classes; a alocacao gulosa esta em
`alocacao.py` e a conversa com Prolog/Lisp em `integracao.py`.

Escolhas de projeto (o "por que"):
  - A heranca fica em `Recurso` -> `Sala`/`Equipamento`: uma sala "e um"
    recurso que pode ser reservado, e o mesmo vale para um equipamento
    movel. Assim a checagem de disponibilidade e escrita uma vez so. Se nao
    houvesse essa especializacao real, usar heranca so para "reaproveitar
    codigo" seria um erro classico de modelagem.
  - A Agenda usa COMPOSICAO: ela "tem" salas, participantes e reunioes.
  - Objetos de dominio sao mutaveis apenas onde faz sentido (uma reuniao
    recebe horario e sala ao ser alocada); o resto e somente leitura via
    properties.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class ErroDeAlocacao(Exception):
    """Nenhuma alocacao viavel foi encontrada para a agenda."""


class ErroDeDados(Exception):
    """O arquivo JSON de entrada nao respeita o contrato."""


# ---------------------------------------------------------------------
# Tempo
# ---------------------------------------------------------------------


def minutos(horario: str) -> int:
    """Converte 'HH:MM' em minutos desde a meia-noite.

    Comparar minutos inteiros e mais simples e menos sujeito a erro do que
    comparar strings de horario, e permite duracoes fracionarias.

    O formato e exigido ao pe da letra (5 caracteres, HH:MM): aceitar
    '8:0' ou '8:00' criaria dois jeitos de escrever a mesma hora e a
    comparacao entre arquivos ficaria confusa.
    """
    if not isinstance(horario, str) or len(horario) != 5 or horario[2] != ":":
        raise ErroDeDados(f"Horario invalido: {horario!r}. Use o formato HH:MM.")
    try:
        horas, mins = int(horario[:2]), int(horario[3:])
    except ValueError as erro:
        raise ErroDeDados(f"Horario invalido: {horario!r}. Use o formato HH:MM.") from erro
    if not (0 <= horas <= 23 and 0 <= mins <= 59):
        raise ErroDeDados(f"Horario fora do intervalo do dia: {horario!r}.")
    return horas * 60 + mins


def formatar_horario(total_minutos: int) -> str:
    return f"{total_minutos // 60:02d}:{total_minutos % 60:02d}"


@dataclass(frozen=True, order=True)
class Intervalo:
    """Faixa [inicio, fim) em minutos. Imutavel: um horario marcado nao
    deve mudar depois de criado, senao reservas ja feitas ficariam erradas."""

    inicio: int
    fim: int

    def __post_init__(self) -> None:
        if self.fim <= self.inicio:
            raise ErroDeDados(
                f"Intervalo invalido: {formatar_horario(self.inicio)}-{formatar_horario(self.fim)}."
            )

    def conflita(self, outro: "Intervalo") -> bool:
        """Sobreposicao de meia-abertura: encostar nao e conflitar.
        Por isso uma reuniao 08:00-09:00 pode preceder outra 09:00-10:00.
        """
        return self.inicio < outro.fim and outro.inicio < self.fim

    def __str__(self) -> str:
        return f"{formatar_horario(self.inicio)}-{formatar_horario(self.fim)}"

    def como_texto(self) -> dict[str, str]:
        return {"inicio": formatar_horario(self.inicio), "fim": formatar_horario(self.fim)}


# ---------------------------------------------------------------------
# Recursos (heranca)
# ---------------------------------------------------------------------


@dataclass
class Recurso:
    """Base de tudo o que pode ser reservado num horario."""

    id: str
    nome: str
    capacidade: int = 0
    _reservas: list[Intervalo] = field(default_factory=list, repr=False)

    def ocupado(self, intervalo: Intervalo) -> bool:
        return any(reserva.conflita(intervalo) for reserva in self._reservas)

    def reservar(self, intervalo: Intervalo) -> None:
        # Centralizar a checagem aqui evita que cada chamador repita a regra.
        if self.ocupado(intervalo):
            raise ErroDeAlocacao(f"{self.nome} ja esta reservado em {intervalo}.")
        self._reservas.append(intervalo)

    def liberar(self, intervalo: Intervalo) -> None:
        if intervalo in self._reservas:
            self._reservas.remove(intervalo)

    def limpar(self) -> None:
        self._reservas.clear()

    @property
    def reservas(self) -> tuple[Intervalo, ...]:
        return tuple(self._reservas)


@dataclass
class Sala(Recurso):
    """Sala fisica: tem capacidade e recursos (projetor, som...)."""

    recursos: frozenset[str] = frozenset()

    def atende(self, requisitos: frozenset[str], pessoas: int) -> bool:
        # Uma sala so serve se comporta todo mundo E tem todos os recursos.
        return self.capacidade >= pessoas and requisitos.issubset(self.recursos)


@dataclass
class Equipamento(Recurso):
    """Equipamento movel (ex.: projetor portatil). Subclasse alternativa de
    Recurso, mostrando que a heranca nao esta amarrada a "sala".
    Existe no modelo para justificar a generalizacao de Recurso, mas o
    prototipo atual so aloca salas (ver secao de extensoes no README)."""

    tipo: str = ""


# ---------------------------------------------------------------------
# Pessoas e reunioes
# ---------------------------------------------------------------------


@dataclass
class Participante(Recurso):
    """Pessoa. Reaproveita Recurso porque tambem tem compromissos em
    horarios; a capacidade nao se aplica (fica 0).

    Dois tipos de compromisso, propositalmente separados:
      _fixos    - vieram do JSON (campo "ocupado"): a agenda NAO pode apagar.
      _reservas - criados pelas reunioes alocadas por este programa.
    Misturar os dois faria o algoritmo "esquecer" que a pessoa ja tinha
    re reuniao marcada, e ele marcaria em cima dela.
    """

    cargo: str = ""
    _fixos: list[Intervalo] = field(default_factory=list, repr=False)

    def adicionar_compromisso_fixo(self, intervalo: Intervalo) -> None:
        if intervalo not in self._fixos:
            self._fixos.append(intervalo)

    @property
    def compromissos_fixos(self) -> tuple[Intervalo, ...]:
        return tuple(self._fixos)

    def ocupado(self, intervalo: Intervalo) -> bool:
        # sobrescreve Recurso.ocupado somando fixos + alocados
        return any(i.conflita(intervalo) for i in self._fixos) or super().ocupado(intervalo)

    def limpar_reservas_alocadas(self) -> None:
        self.limpar()


@dataclass
class Reuniao:
    """Demanda a ser alocada. Comeca sem horario/sala e ganha esses dados
    quando a alocacao acontece (por isso nao e frozen)."""

    id: str
    titulo: str
    participantes: tuple[str, ...]
    duracao: int
    prioridade: int
    requisitos: frozenset[str] = frozenset()
    pre_requisitos: tuple[str, ...] = ()
    horario: Intervalo | None = None
    sala: str | None = None

    @property
    def alocada(self) -> bool:
        return self.horario is not None and self.sala is not None

    def limpar_alocacao(self) -> None:
        self.horario = None
        self.sala = None

    def como_texto(self) -> dict[str, object]:
        return {
            "id": self.id,
            "titulo": self.titulo,
            "participantes": list(self.participantes),
            "duracao_horas": self.duracao,
            "prioridade": self.prioridade,
            "requisitos": sorted(self.requisitos),
            "pre_requisitos": list(self.pre_requisitos),
        }


# ---------------------------------------------------------------------
# Agenda (composicao)
# ---------------------------------------------------------------------


class Agenda:
    """Reune salas, participantes e reunioes e sabe responder consultas
    sobre o conjunto (capacidade, disponibilidade, ordenacao por prioridade).
    """

    def __init__(
        self,
        salas: list[Sala],
        participantes: list[Participante],
        reunioes: list[Reuniao],
        grade_horarios: list[str],
    ) -> None:
        self._salas = {sala.id: sala for sala in salas}
        self._participantes = {p.id: p for p in participantes}
        self._reunioes = {r.id: r for r in reunioes}
        self._grade = list(grade_horarios)

    # --- acesso somente leitura -------------------------------------
    @property
    def salas(self) -> list[Sala]:
        return list(self._salas.values())

    @property
    def participantes(self) -> list[Participante]:
        return list(self._participantes.values())

    @property
    def reunioes(self) -> list[Reuniao]:
        return list(self._reunioes.values())

    @property
    def grade(self) -> list[str]:
        return list(self._grade)

    def sala(self, identificador: str) -> Sala:
        try:
            return self._salas[identificador]
        except KeyError as erro:
            raise ErroDeDados(f"Sala {identificador} nao existe.") from erro

    def participante(self, identificador: str) -> Participante:
        try:
            return self._participantes[identificador]
        except KeyError as erro:
            raise ErroDeDados(f"Participante {identificador} nao existe.") from erro

    def reuniao(self, identificador: str) -> Reuniao:
        try:
            return self._reunioes[identificador]
        except KeyError as erro:
            raise ErroDeDados(f"Reuniao {identificador} nao existe.") from erro

    # --- consultas de dominio ---------------------------------------
    def horarios_possiveis(self, reuniao: Reuniao) -> list[Intervalo]:
        """Todos os inicios da grade em que a reuniao caberia no dia."""
        return [
            intervalo
            for inicio in self._grade
            if (intervalo := self._intervalo_de(inicio, reuniao.duracao)) is not None
        ]

    @staticmethod
    def _intervalo_de(inicio: str, duracao: int) -> Intervalo | None:
        base = minutos(inicio)
        return Intervalo(base, base + duracao * 60)

    def participantes_livres(self, reuniao: Reuniao, intervalo: Intervalo) -> bool:
        return all(
            not self.participante(pid).ocupado(intervalo) for pid in reuniao.participantes
        )

    def salas_viaveis(self, reuniao: Reuniao) -> list[Sala]:
        """Salas com capacidade e recursos suficientes, da menor para a
        maior: escolher a menor sala que serve usa melhor o espaco."""
        return sorted(
            (s for s in self._salas.values() if s.atende(reuniao.requisitos, len(reuniao.participantes))),
            key=lambda s: (s.capacidade, s.id),
        )

    def ordenar_por_prioridade(self) -> list[Reuniao]:
        """Ordenacao classica: prioridade desc, mais longa primeiro e,
        como desempate final, id. O ultimo criterio garante resultado
        deterministico, essencial para testar."""
        return sorted(
            self._reunioes.values(),
            key=lambda r: (-r.prioridade, -r.duracao, len(r.participantes), r.id),
        )

    # --- estado -----------------------------------------------------
    def limpar_alocacoes(self) -> None:
        """Zera somente o que este programa alocou. Os compromissos que
        vieram do JSON (campo "ocupado") permanecem intactos."""
        for sala in self._salas.values():
            sala.limpar()
        for participante in self._participantes.values():
            participante.limpar_reservas_alocadas()
        for reuniao in self._reunioes.values():
            reuniao.limpar_alocacao()
