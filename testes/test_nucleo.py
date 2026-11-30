"""Testes automatizados do nucleo em Python.

Rode com:  python -m unittest discover -s testes -v
Nao dependem de SWI-Prolog nem de SBCL: os motores externos sao testados
separadamente em test_integracao.py, que se auto-ignora se faltarem.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from python_pkg.alocacao import alocar_guloso, verificar_alocacao  # noqa: E402
from python_pkg.dados import ErroDeDados, carregar, validar  # noqa: E402
from python_pkg.modelo import (  # noqa: E402
    Agenda,
    Intervalo,
    Participante,
    Reuniao,
    Sala,
    formatar_horario,
    minutos,
)

ENTRADA = RAIZ / "dados" / "entrada.json"


def agenda_simples() -> tuple[Agenda, list[Reuniao]]:
    """Cenario minimo e previsivel para testar o guloso sem depender do JSON."""
    salas = [
        Sala(id="S1", nome="Pequena", capacidade=3, recursos=frozenset({"quadro"})),
        Sala(id="S2", nome="Grande", capacidade=20, recursos=frozenset({"projetor", "som"})),
    ]
    p1 = Participante(id="P1", nome="Ana")
    p2 = Participante(id="P2", nome="Bruno")
    p1.adicionar_compromisso_fixo(Intervalo(minutos("08:00"), minutos("09:00")))

    r1 = Reuniao(id="R1", titulo="A", participantes=("P1", "P2"), duracao=1, prioridade=5)
    r2 = Reuniao(id="R2", titulo="B", participantes=("P2",), duracao=1, prioridade=3)
    reunioes = [r1, r2]
    agenda = Agenda(salas=salas, participantes=[p1, p2], reunioes=reunioes, grade_horarios=["08:00", "09:00", "10:00"])
    return agenda, reunioes


class TestTempo(unittest.TestCase):
    def test_minutos_converte(self) -> None:
        self.assertEqual(minutos("00:00"), 0)
        self.assertEqual(minutos("08:30"), 510)
        self.assertEqual(minutos("23:59"), 1439)

    def test_minutos_recusa_formato_invalido(self) -> None:
        for invalido in ("8h", "8:0", "", "24:00", "10:70"):
            with self.subTest(invalido=invalido), self.assertRaises(ErroDeDados):
                minutos(invalido)

    def test_formatar_horario(self) -> None:
        self.assertEqual(formatar_horario(510), "08:30")
        self.assertEqual(formatar_horario(0), "00:00")


class TestIntervalo(unittest.TestCase):
    def test_encostar_nao_conflita(self) -> None:
        a = Intervalo(minutos("08:00"), minutos("09:00"))
        b = Intervalo(minutos("09:00"), minutos("10:00"))
        self.assertFalse(a.conflita(b))
        self.assertFalse(b.conflita(a))

    def test_sobreposicao_conflita(self) -> None:
        a = Intervalo(minutos("08:00"), minutos("10:00"))
        b = Intervalo(minutos("09:00"), minutos("10:00"))
        self.assertTrue(a.conflita(b))

    def test_intervalo_invertido_e_recusado(self) -> None:
        with self.assertRaises(ErroDeDados):
            Intervalo(minutos("10:00"), minutos("09:00"))


class TestRecursos(unittest.TestCase):
    def test_sala_atende_capacidade_e_recursos(self) -> None:
        sala = Sala(id="S", nome="Sala", capacidade=5, recursos=frozenset({"projetor"}))
        self.assertTrue(sala.atende(frozenset({"projetor"}), 5))
        self.assertFalse(sala.atende(frozenset({"projetor"}), 6))
        self.assertFalse(sala.atende(frozenset({"som"}), 2))

    def test_reservar_duas_vezes_no_mesmo_horario_falha(self) -> None:
        sala = Sala(id="S", nome="Sala", capacidade=5)
        horario = Intervalo(minutos("09:00"), minutos("10:00"))
        sala.reservar(horario)
        with self.assertRaises(Exception):
            sala.reservar(horario)

    def test_limpar_nao_apaga_compromissos_fixos(self) -> None:
        pessoa = Participante(id="P", nome="Ana")
        fixo = Intervalo(minutos("08:00"), minutos("09:00"))
        pessoa.adicionar_compromisso_fixo(fixo)
        pessoa.reservar(Intervalo(minutos("10:00"), minutos("11:00")))
        pessoa.limpar_reservas_alocadas()
        self.assertEqual(len(pessoa.reservas), 0)
        self.assertTrue(pessoa.ocupado(fixo))


class TestAlocacaoGulosa(unittest.TestCase):
    def test_aloca_respeitando_compromisso_fixo(self) -> None:
        agenda, reunioes = agenda_simples()
        alocacoes, falhas = alocar_guloso(agenda, reunioes)
        self.assertEqual(falhas, [])
        por_id = {a.reuniao.id: a for a in alocacoes}
        # P1 esta ocupada 08:00-09:00, entao R1 nao pode comecar as 08:00.
        self.assertNotEqual(str(por_id["R1"].horario), "08:00-09:00")
        self.assertEqual(verificar_alocacao(agenda, alocacoes), [])

    def test_escolhe_a_menor_sala_viavel(self) -> None:
        agenda, reunioes = agenda_simples()
        alocacoes, _ = alocar_guloso(agenda, reunioes)
        por_id = {a.reuniao.id: a for a in alocacoes}
        self.assertEqual(por_id["R1"].sala, "S1")  # 2 pessoas cabem na Pequena

    def test_prioridade_ganha_o_horario(self) -> None:
        sala = Sala(id="S1", nome="Sala", capacidade=2)
        p = Participante(id="P1", nome="Ana")
        alta = Reuniao(id="RALTA", titulo="Alta", participantes=("P1",), duracao=1, prioridade=5)
        baixa = Reuniao(id="RBAIXA", titulo="Baixa", participantes=("P1",), duracao=1, prioridade=1)
        agenda = Agenda([sala], [p], [baixa, alta], ["09:00", "10:00"])
        alocacoes, _ = alocar_guloso(agenda, [baixa, alta])
        por_id = {a.reuniao.id: a for a in alocacoes}
        self.assertEqual(str(por_id["RALTA"].horario), "09:00-10:00")

    def test_reuniao_sem_sala_viavel_vira_falha_explicada(self) -> None:
        sala = Sala(id="S1", nome="Sala", capacidade=2)
        p = Participante(id="P1", nome="Ana")
        grande = Reuniao(id="R1", titulo="Grande", participantes=("P1",), duracao=1, prioridade=3)
        # Ajusta para exigir sala maior do que a existente.
        grande.requisitos = frozenset({"videoconferencia"})
        agenda = Agenda([sala], [p], [grande], ["09:00"])
        alocacoes, falhas = alocar_guloso(agenda, [grande])
        self.assertEqual(alocacoes, [])
        self.assertEqual(len(falhas), 1)
        self.assertIn("sala", falhas[0].motivo)

    def test_pre_requisito_nao_alocado_bloqueia_dependente(self) -> None:
        sala = Sala(id="S1", nome="Sala", capacidade=2)
        p = Participante(id="P1", nome="Ana")
        base = Reuniao(id="R1", titulo="Base", participantes=("P1",), duracao=1, prioridade=3)
        base.requisitos = frozenset({"videoconferencia"})  # impossivel: sem sala assim
        final = Reuniao(
            id="R2", titulo="Final", participantes=("P1",), duracao=1, prioridade=3, pre_requisitos=("R1",)
        )
        agenda = Agenda([sala], [p], [base, final], ["09:00", "10:00"])
        alocacoes, falhas = alocar_guloso(agenda, [base, final])
        self.assertEqual(len(alocacoes), 0)
        motivos = " ".join(f.motivo for f in falhas)
        self.assertIn("pre-requisito", motivos)

    def test_alocar_duas_vezes_nao_acumula_estado(self) -> None:
        agenda, reunioes = agenda_simples()
        primeira, _ = alocar_guloso(agenda, reunioes)
        segunda, _ = alocar_guloso(agenda, reunioes)
        self.assertEqual(
            [(a.reuniao.id, a.sala, str(a.horario)) for a in primeira],
            [(a.reuniao.id, a.sala, str(a.horario)) for a in segunda],
        )


class TestVerificacao(unittest.TestCase):
    def test_detecta_conflito_de_participante(self) -> None:
        from python_pkg.alocacao import Alocacao

        sala = Sala(id="S1", nome="Sala", capacidade=2)
        p = Participante(id="P1", nome="Ana")
        r1 = Reuniao(id="R1", titulo="A", participantes=("P1",), duracao=1, prioridade=3)
        r2 = Reuniao(id="R2", titulo="B", participantes=("P1",), duracao=1, prioridade=3)
        agenda = Agenda([sala], [p], [r1, r2], ["09:00"])
        horario = Intervalo(minutos("09:00"), minutos("10:00"))
        alocacoes = [
            Alocacao(reuniao=r1, sala="S1", horario=horario),
            Alocacao(reuniao=r2, sala="S1", horario=horario),
        ]
        violacoes = verificar_alocacao(agenda, alocacoes)
        self.assertTrue(any("sobrepoem" in v for v in violacoes))


class TestDados(unittest.TestCase):
    def setUp(self) -> None:
        self.agenda, self.solicitacoes = carregar(ENTRADA)

    def test_arquivo_real_tem_o_minimo_de_registros(self) -> None:
        total = len(self.agenda.participantes) + len(self.agenda.reunioes) + len(self.agenda.salas)
        self.assertGreaterEqual(total, 50, "O enunciado exige ao menos 50 registros ficticios.")
        self.assertGreaterEqual(len(self.agenda.participantes), 50)

    def test_todas_as_solicitacoes_existem(self) -> None:
        ids = {r.id for r in self.agenda.reunioes}
        for solicitacao in self.solicitacoes:
            self.assertIn(solicitacao.id, ids)

    def test_validar_recusa_capacidade_insuficiente(self) -> None:
        bruto = {
            "horarios": ["09:00"],
            "salas": [{"id": "S1", "nome": "Sala", "capacidade": 1, "recursos": []}],
            "participantes": [
                {"id": "P1", "nome": "Ana", "ocupado": []},
                {"id": "P2", "nome": "Bruno", "ocupado": []},
            ],
            "reunioes": [
                {"id": "R1", "titulo": "X", "participantes": ["P1", "P2"], "duracao": 1, "prioridade": 3}
            ],
            "solicitacoes": [{"reuniao": "R1"}],
        }
        with self.assertRaises(ErroDeDados):
            validar(bruto)

    def test_validar_recusa_participante_inexistente(self) -> None:
        bruto = {
            "horarios": ["09:00"],
            "salas": [{"id": "S1", "nome": "Sala", "capacidade": 10, "recursos": []}],
            "participantes": [{"id": "P1", "nome": "Ana", "ocupado": []}],
            "reunioes": [
                {"id": "R1", "titulo": "X", "participantes": ["P9"], "duracao": 1, "prioridade": 3}
            ],
        }
        with self.assertRaises(ErroDeDados):
            validar(bruto)

    def test_validar_recusa_solicitacao_de_reuniao_inexistente(self) -> None:
        bruto = {
            "horarios": ["09:00"],
            "salas": [{"id": "S1", "nome": "Sala", "capacidade": 10, "recursos": []}],
            "participantes": [{"id": "P1", "nome": "Ana", "ocupado": []}],
            "reunioes": [
                {"id": "R1", "titulo": "X", "participantes": ["P1"], "duracao": 1, "prioridade": 3}
            ],
            "solicitacoes": [{"reuniao": "R99"}],
        }
        with self.assertRaises(ErroDeDados):
            validar(bruto)

    def test_alocacao_completa_do_arquivo_real_e_valida(self) -> None:
        alocacoes, _ = alocar_guloso(self.agenda, self.solicitacoes)
        self.assertTrue(alocacoes)
        self.assertEqual(verificar_alocacao(self.agenda, alocacoes), [])


class TestIntegracaoProlog(unittest.TestCase):
    """Só roda se o SWI-Prolog estiver instalado."""

    @classmethod
    def setUpClass(cls) -> None:
        from python_pkg.integracao import ambiente

        if not ambiente()["swipl"]:
            raise unittest.SkipTest("SWI-Prolog (swipl) nao esta instalado.")

    def test_prolog_devolve_alocacao_valida(self) -> None:
        from python_pkg.integracao import alocar_com_prolog

        resultado = alocar_com_prolog(["R01", "R02", "R03"])
        self.assertTrue(resultado.ok, resultado.erro)
        alocadas = resultado.dados["alocadas"]
        self.assertGreaterEqual(len(alocadas), 1)
        for item in alocadas:
            self.assertIn("sala", item)
            self.assertIn("inicio", item)


class TestParsersExternos(unittest.TestCase):
    """Testes dos parsers de resposta, sem precisar de Prolog nem Lisp.

    Existem porque dois bugs reais ja passaram por aqui: o primeiro item
    era descartado por causa do '[' e o ultimo por causa do ']'. Estes
    testes travam esse comportamento.
    """

    def test_le_todas_as_alocacoes_inclusive_a_primeira_e_a_ultima(self) -> None:
        from python_pkg.integracao import _ler_alocacoes

        texto = (
            "[alocacao(R01,S1,09:00),alocacao(R02,S2,10:00),alocacao(R03,S3,11:00)]"
        )
        alocacoes = _ler_alocacoes(texto)
        self.assertEqual(len(alocacoes), 3)
        self.assertEqual(alocacoes[0]["reuniao"], "R01")
        self.assertEqual(alocacoes[-1]["reuniao"], "R03")

    def test_lista_vazia_devolve_lista_vazia(self) -> None:
        from python_pkg.integracao import _ler_alocacoes

        self.assertEqual(_ler_alocacoes("[]"), [])

    def test_le_contagem_de_enumeracao_sem_colchete_no_id(self) -> None:
        from python_pkg.integracao import _extrair_entre

        bloco = _extrair_entre("enumeracao([R01-25,R02-10])", "enumeracao(")
        self.assertEqual(bloco, "[R01-25,R02-10]")

    def test_extrai_bloco_de_alocadas_ignorando_o_nao_alocadas(self) -> None:
        from python_pkg.integracao import _extrair_entre

        saida = "alocadas([alocacao(R01,S1,09:00)])\nnao_alocadas([])"
        self.assertEqual(_extrair_entre(saida, "alocadas("), "[alocacao(R01,S1,09:00)]")


class TestIntegracaoLisp(unittest.TestCase):
    """Só roda se o SBCL estiver instalado."""

    @classmethod
    def setUpClass(cls) -> None:
        from python_pkg.integracao import ambiente

        if not ambiente()["sbcl"]:
            raise unittest.SkipTest("SBCL (sbcl) nao esta instalado.")

    def test_intersecao_de_horarios(self) -> None:
        from python_pkg.integracao import horarios_livres_lisp

        # P1 livre 09-12 menos 10-11; P2 livre 09-12 inteiro -> comum 09,10,11
        resultado = horarios_livres_lisp([[(600, 660)], []], 540, 720, 60)
        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(resultado.dados, [540, 660])


class TestSite(unittest.TestCase):
    """Testa a versao web sem precisar abrir o navegador.

    Usa o cliente de testes do Flask, que chama as rotas em memoria.
    """

    @classmethod
    def setUpClass(cls) -> None:
        try:
            import flask  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("Flask nao esta instalado.")

    def _cliente(self):
        import sys
        from pathlib import Path

        raiz = Path(__file__).resolve().parent.parent
        if str(raiz / "site") not in sys.path:
            sys.path.insert(0, str(raiz / "site"))
        import importlib

        modulo = importlib.import_module("app")
        importlib.reload(modulo)
        return modulo.app.test_client()

    def test_pagina_inicial_carrega(self) -> None:
        cliente = self._cliente()
        resposta = cliente.get("/")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Agenda de Reuni", resposta.get_data(as_text=True))

    def test_alocar_devolve_vinte_reunioes(self) -> None:
        cliente = self._cliente()
        resposta = cliente.post("/api/alocar", json={"usar_prolog": False})
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.get_json()
        self.assertTrue(dados["ok"])
        self.assertEqual(dados["resumo"]["alocadas"], 20)
        self.assertEqual(dados["resumo"]["violacoes"], 0)
        self.assertEqual(len(dados["python"]), 20)

    def test_entrada_invalida_devolve_erro_legivel(self) -> None:
        cliente = self._cliente()
        quebrado = {
            "horarios": ["08:00"],
            "salas": [],
            "participantes": [],
            "reunioes": [],
        }
        resposta = cliente.post("/api/alocar", json={"entrada": quebrado})
        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(resposta.get_json()["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
