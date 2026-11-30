"""Pacote da agenda de reunioes (Trabalho Final 2026/2).

Organizacao:
  modelo.py    - classes de dominio (Agenda, Reuniao, Sala, Participante)
  dados.py     - contrato JSON: leitura, validacao e escrita
  alocacao.py  - algoritmo guloso proprio + verificacao independente
  integracao.py- chamada do SWI-Prolog e do SBCL por subprocess
"""

__all__ = ["modelo", "dados", "alocacao", "integracao"]
