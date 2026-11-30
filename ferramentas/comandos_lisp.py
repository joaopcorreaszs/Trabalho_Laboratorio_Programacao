"""Gera os comandos Lisp a partir do JSON real, para teste manual.

Uso:  python ferramentas/comandos_lisp.py
Imprime as linhas prontas para colar no console do SBCL.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from python_pkg.dados import carregar
from python_pkg.modelo import minutos


def main() -> None:
    agenda, solicitacoes = carregar(RAIZ / "dados" / "entrada.json")
    inicio = minutos(agenda.grade[0])
    fim = minutos(agenda.grade[-1]) + 60

    print(";; Cole no console:  sbcl --script lisp/agenda.lisp")
    print()

    for reuniao in agenda.reunioes[:3]:
        ocupados = [
            [(c.inicio, c.fim) for c in agenda.participante(pid).compromissos_fixos]
            for pid in reuniao.participantes
        ]
        texto = "(" + " ".join(
            "(" + " ".join(f"({a} {b})" for a, b in pessoa) + ")" for pessoa in ocupados
        ) + ")"
        print(f";; {reuniao.id} - {reuniao.titulo}")
        print(f'(livres "{texto}" {inicio} {fim} {reuniao.duracao * 60})')

        salas = "(" + " ".join(
            f"({s.id} {s.capacidade} (" + " ".join(sorted(s.recursos)) + "))"
            for s in agenda.salas
        ) + ")"
        req = "(" + " ".join(sorted(reuniao.requisitos)) + ")" if reuniao.requisitos else "nil"
        print(f'(ranking "{salas}" {len(reuniao.participantes)} {req})')
        print()


if __name__ == "__main__":
    main()
