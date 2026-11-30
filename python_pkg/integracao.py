"""Integracao com os motores externos: SWI-Prolog (logico) e SBCL (funcional).

Por que por subprocess e nao por biblioteca: o enunciado exige que cada
paradigma vaive em sua linguagem nativa, com o processo Python apenas
orquestrando. Tambem deixa explicito o contrato entre os modulos, que e
exatamente o que a comparacao entre paradigmas precisa medir:
  entrada  = uma S-expression / termo Prolog em texto;
  saida    = uma ou duas linhas de texto.

Tudo aqui falha de forma controlada: se `swipl` ou `sbcl` nao estiver no
PATH, devolvemos um Resultado com erro legivel em vez de estourar um
traceback no meio do programa.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


def _pasta_recursos() -> Path:
    """Onde estao prolog/agenda.pl e lisp/agenda.lisp.

    Empacotado pelo PyInstaller, os arquivos embutidos ficam em
    sys._MEIPASS; como script, ficam na raiz do projeto. Sem essa
    distincao o .exe procuraria o Prolog numa pasta temporaria inexistente.
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return Path(__file__).resolve().parent.parent


RAIZ = _pasta_recursos()
ARQUIVO_PROLOG = RAIZ / "prolog" / "agenda.pl"
ARQUIVO_LISP = RAIZ / "lisp" / "agenda.lisp"

TEMPO_LIMITE = 60  # segundos: o CSP pode crescer; 60 e folga suficiente


@dataclass
class Resultado:
    """Resultado de uma chamada externa."""

    ok: bool
    dados: object = None
    saida_bruta: str = ""
    erro: str = ""
    avisos: list[str] = field(default_factory=list)


def _disponivel(programa: str) -> bool:
    return shutil.which(programa) is not None


def _executar(comando: list[str], entrada: str, nome: str) -> Resultado:
    try:
        processo = subprocess.run(
            comando,
            input=entrada,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TEMPO_LIMITE,
        )
    except FileNotFoundError:
        return Resultado(ok=False, erro=f"{nome} nao foi encontrado no PATH.")
    except subprocess.TimeoutExpired:
        return Resultado(ok=False, erro=f"{nome} excedeu o tempo limite de {TEMPO_LIMITE}s.")

    saida = (processo.stdout or "").strip()
    if processo.returncode != 0 and not saida:
        detalhe = (processo.stderr or "").strip().splitlines()
        resumo = detalhe[-1] if detalhe else "sem mensagem de erro"
        return Resultado(ok=False, erro=f"{nome} terminou com codigo {processo.returncode}: {resumo}", saida_bruta=saida)

    if not saida:
        return Resultado(ok=False, erro=f"{nome} nao devolveu resposta.", saida_bruta=saida)

    return Resultado(ok=True, dados=saida, saida_bruta=saida)


# ---------------------------------------------------------------------
# Prolog (CSP)
# ---------------------------------------------------------------------


def consultar_prolog(termo: str) -> Resultado:
    """Envia um termo Prolog, ex.: agenda(['R01','R02'])."""
    if not _disponivel("swipl"):
        return Resultado(ok=False, erro="swipl nao encontrado no PATH. Instale o SWI-Prolog.")
    if not ARQUIVO_PROLOG.exists():
        return Resultado(ok=False, erro=f"Arquivo Prolog ausente: {ARQUIVO_PROLOG}")

    comando = [
        "swipl",
        "-q",                 # sem banner: a saida precisa ser so a resposta
        "-g",
        f"consult('{ARQUIVO_PROLOG.as_posix()}'),main,halt",
        "-t",
        "halt(1)",
    ]
    # O termo precisa terminar em ponto para o read/1 do Prolog.
    entrada = termo.strip() if termo.strip().endswith(".") else termo.strip() + "."
    return _executar(comando, entrada + "\n", "SWI-Prolog")


def _ler_lista_prolog(texto: str) -> list[str]:
    """Extrai os itens de '[a,b,c]' sem depender de parser Prolog."""
    limpo = texto.strip()
    if limpo.startswith("[") and limpo.endswith("]"):
        limpo = limpo[1:-1]
    if not limpo.strip():
        return []
    return [item.strip().strip("'\"") for item in limpo.split(",") if item.strip()]


def _ler_alocacoes(texto: str) -> list[dict[str, str]]:
    """Converte 'alocacao(R01,S1,08:00),...' em dicionarios.

    O formato e controlado por nos (ver executar/1 em agenda.pl), portanto
    a separacao por virgulas de primeiro nivel e suficiente.
    """
    # Remove os colchetes da lista Prolog ANTES de separar. Sem isso, o
    # primeiro item chega como '[alocacao(...' e o ultimo como '...)]',
    # e os dois eram descartados -- foi o que fez R01 e R20 sumirem.
    limpo = texto.strip()
    if limpo.startswith("["):
        limpo = limpo[1:]
    if limpo.endswith("]"):
        limpo = limpo[:-1]

    itens: list[dict[str, str]] = []
    profundidade = 0
    atual: list[str] = []
    for caractere in limpo:
        if caractere == "(":
            profundidade += 1
        elif caractere == ")":
            profundidade -= 1
        if caractere == "," and profundidade == 0:
            itens.append("".join(atual))
            atual = []
        else:
            atual.append(caractere)
    if atual:
        itens.append("".join(atual))

    resultado: list[dict[str, str]] = []
    for item in itens:
        item = item.strip()
        if not item.startswith("alocacao(") or not item.endswith(")"):
            continue
        partes = [p.strip().strip("'\"") for p in item[len("alocacao("):-1].split(",")]
        if len(partes) != 3:
            continue
        resultado.append({"reuniao": partes[0], "sala": partes[1], "inicio": partes[2]})
    return resultado


def _extrair_entre(texto: str, prefixo: str) -> str | None:
    """Devolve o conteudo entre parenteses que segue o prefixo, ou None."""
    posicao = texto.find(prefixo)
    if posicao < 0:
        return None
    inicio = posicao + len(prefixo)
    profundidade = 1
    for indice in range(inicio, len(texto)):
        if texto[indice] == "(":
            profundidade += 1
        elif texto[indice] == ")":
            profundidade -= 1
            if profundidade == 0:
                return texto[inicio:indice]
    return None


def alocar_com_prolog(ids_reunioes: list[str]) -> Resultado:
    """Pede ao Prolog uma alocacao respeitando as restricoes como CSP."""
    lista = "[" + ",".join(f"'{r}'" for r in ids_reunioes) + "]"
    resultado = consultar_prolog(f"agenda({lista})")
    if not resultado.ok:
        return resultado

    saida = str(resultado.dados)
    if "erro(" in saida:
        return Resultado(ok=False, erro="Prolog nao conseguiu montar a agenda.", saida_bruta=saida)

    bloco_alocadas = _extrair_entre(saida, "alocadas(")
    bloco_nao = _extrair_entre(saida, "nao_alocadas(")
    if bloco_alocadas is None:
        return Resultado(ok=False, erro="Resposta do Prolog em formato inesperado.", saida_bruta=saida)

    return Resultado(
        ok=True,
        dados={
            "alocadas": _ler_alocacoes(bloco_alocadas),
            "nao_alocadas": _ler_lista_prolog(bloco_nao or ""),
        },
        saida_bruta=saida,
    )


def enumerar_com_prolog(ids_reunioes: list[str]) -> Resultado:
    """Quantas opcoes (sala, horario) cada reuniao tem isoladamente."""
    lista = "[" + ",".join(f"'{r}'" for r in ids_reunioes) + "]"
    resultado = consultar_prolog(f"enumerar({lista})")
    if not resultado.ok:
        return resultado
    bloco = _extrair_entre(str(resultado.dados), "enumeracao(")
    if bloco is None:
        return Resultado(ok=False, erro="Resposta do Prolog em formato inesperado.", saida_bruta=resultado.saida_bruta)

    # O bloco vem entre colchetes: [R01-25,R02-10,...]. Remover os
    # colchetes ANTES de separar evita que o primeiro id fique com o '['
    # colado (bug que gerava a chave '[R01').
    limpo = bloco.strip()
    if limpo.startswith("[") and limpo.endswith("]"):
        limpo = limpo[1:-1]

    contagem: dict[str, int] = {}
    for par in limpo.split(","):
        if "-" not in par:
            continue
        identificador, valor = par.split("-", 1)
        try:
            contagem[identificador.strip().strip("'\"")] = int(valor.strip())
        except ValueError:
            continue
    return Resultado(ok=True, dados=contagem, saida_bruta=resultado.saida_bruta)


# ---------------------------------------------------------------------
# Lisp (funcional)
# ---------------------------------------------------------------------


def consultar_lisp(expressao: str) -> Resultado:
    """Envia uma S-expression ao SBCL rodando lisp/agenda.lisp."""
    if not _disponivel("sbcl"):
        return Resultado(ok=False, erro="sbcl nao encontrado no PATH. Instale o SBCL.")
    if not ARQUIVO_LISP.exists():
        return Resultado(ok=False, erro=f"Arquivo Lisp ausente: {ARQUIVO_LISP}")

    comando = [
        "sbcl",
        "--non-interactive",     # sem REPL interativo
        "--noinform",            # sem banner na saida
        "--disable-debugger",    # erro vira codigo de saida, nao prompt
        "--load",
        str(ARQUIVO_LISP),
    ]
    return _executar(comando, expressao.strip() + "\n", "SBCL")


def horarios_livres_lisp(ocupados: list[list[tuple[int, int]]], inicio: int, fim: int, duracao_min: int) -> Resultado:
    """Intersecao das listas de horarios livres, calculada em Lisp."""
    texto = "(" + " ".join(
        "(" + " ".join(f"({a} {b})" for a, b in pessoa) + ")" for pessoa in ocupados
    ) + ")"
    expressao = f'(livres "{texto}" {inicio} {fim} {duracao_min})'
    resultado = consultar_lisp(expressao)
    if not resultado.ok:
        return resultado
    saida = str(resultado.dados).strip()
    try:
        numeros = [int(x) for x in saida.split()] if saida and saida != "()" else []
    except ValueError:
        return Resultado(ok=False, erro="SBCL devolveu horarios em formato inesperado.", saida_bruta=saida)
    return Resultado(ok=True, dados=numeros, saida_bruta=saida)


def ranking_salas_lisp(salas: list[tuple[str, int, list[str]]], pessoas: int, requisitos: list[str]) -> Resultado:
    """Ranking de salas viaveis por aproveitamento, calculado em Lisp."""
    def formatar(sala: tuple[str, int, list[str]]) -> str:
        identificador, capacidade, recursos = sala
        lista_recursos = "(" + " ".join(recursos) + ")" if recursos else "nil"
        return f"({identificador} {capacidade} {lista_recursos})"

    texto_salas = "(" + " ".join(formatar(s) for s in salas) + ")"
    lista_req = "(" + " ".join(requisitos) + ")" if requisitos else "nil"
    expressao = f'(ranking "{texto_salas}" {pessoas} {lista_req})'
    resultado = consultar_lisp(expressao)
    if not resultado.ok:
        return resultado

    saida = str(resultado.dados).strip()
    ranking: list[tuple[str, int]] = []
    if saida and saida != "()":
        for par in saida.split():
            if ":" not in par:
                continue
            identificador, valor = par.rsplit(":", 1)
            try:
                ranking.append((identificador, int(valor)))
            except ValueError:
                continue
    return Resultado(ok=True, dados=ranking, saida_bruta=saida)


# ---------------------------------------------------------------------
# Diagnostico do ambiente
# ---------------------------------------------------------------------


def ambiente() -> dict[str, bool]:
    """Diz quais motores estao disponiveis, para avisar o usuario."""
    return {
        "swipl": _disponivel("swipl"),
        "sbcl": _disponivel("sbcl"),
    }
