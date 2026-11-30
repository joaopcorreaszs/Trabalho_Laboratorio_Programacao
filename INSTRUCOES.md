# Projeto: Trabalho Final — Laboratório de Programação 2026/2

Desenvolvimento, integração e comparação de paradigmas de programação.

## Decisão tomada
- **Opção escolhida: 4. Agenda de reuniões.**

| Paradigma | Papel no sistema |
|---|---|
| Python (OO) | Orquestrador: classes `Agenda`, `Reuniao`, `Sala`, `Participante`; algoritmo guloso de alocação de horários e salas; leitura do JSON, chamada dos módulos, montagem da saída |
| Prolog (lógico) | CSP: restrições (participante ocupado, sala ocupada, capacidade, pré-requisitos), unificação, backtracking e `findall/3` para enumerar alocações válidas |
| Lisp (funcional) | Funções puras: interseção de listas de horários livres, verificação de salas viáveis, ranking/transformações de listas com `map`/`reduce`/`filter` |

## Arquitetura (obrigatória pelo enunciado)
- Ponto de entrada único: `python main.py`
- Contrato JSON (`dados/entrada.json` → `dados/saida.json`) com validação e tratamento de erro nas fronteiras.
- Prolog chamado via `swipl`, Lisp via `sbcl`, sempre por processo externo (subprocess).
- Interface somente por linha de comando.

## Requisitos mínimos a cumprir
- Python: classes encapsuladas, herança/composição justificada, algoritmo clássico próprio (guloso de alocação + ordenação), type hints, testes com unittest.
- Prolog: fatos e regras explícitos, unificação/backtracking, predicado recursivo, `findall/3`, compatível com SWI-Prolog.
- Lisp: funções puras sem efeitos colaterais, recursão como repetição principal, `map/reduce/filter`.
- Dados fictícios com no mínimo 50 registros.
- README com versões, dependências e comandos.

## Regras para próximas conversas
- Comentários no código explicam o "por quê" das escolhas, não apenas o que cada linha faz.
- Nada de sobrescrever arquivos grandes com write_file; usar edit_file em trechos.
- **Não citar o nome do agente em arquivos, nomes de arquivo ou saídas do projeto.** Esse nome foi removido do projeto a pedido do usuário.

## Estado da entrega
- Python 3.12.7: instalado e funcionando. Testes: `python -m unittest discover -s testes` → 30 testes OK (1 pulado).
- SWI-Prolog 10.1.21: **instalado nesta máquina** em `C:\Program Files\swipl`, e adicionado ao PATH do usuário.
- SBCL (Lisp): **NÃO instalado** — o SourceForge bloqueou todos os downloads automáticos (403/HTML no lugar do .msi). O código Lisp está pronto; falta apenas instalar o SBCL e rodar de novo.

## Três formas de executar
1. Terminal: `python main.py --comparar`
2. Executável: `dist\agenda.exe` (gerado por `ferramentas/gerar_exe.py`, ~7 MB). Duplo clique roda e pausa no fim; aceita os mesmos argumentos do main.py.
3. Site: `iniciar_site.bat` ou `python site/app.py` → http://localhost:5000

## Detalhes importantes do empacotamento
- `main.py` separa `_pasta_recursos()` (sys._MEIPASS quando empacotado) de `_pasta_dados()` (pasta do .exe). Sem isso o .exe procuraria dados na pasta temporária.
- `python_pkg/integracao.py` também usa `sys._MEIPASS` para achar `prolog/agenda.pl` e `lisp/agenda.lisp` embutidos.
- Se não houver `entrada.json` ao lado do .exe, usa o embutido — assim o .exe roda em qualquer pasta.
- O .exe NÃO contém swipl nem sbcl: são programas externos e precisam estar instalados na máquina.
- O site importa `python_pkg` direto, sem duplicar regras.

## Bugs corrigidos (não reintroduzir)
- `_ler_alocacoes` descartava o primeiro e o último item por causa dos colchetes `[` `]` (R01 e R20 sumiam).
- `enumerar_com_prolog` gerava a chave `'[R01'` por não limpar os colchetes antes do `split(",")`.
- Comparação Python×Prolog acusava todas as reuniões como diferentes por comparar `"14:00-15:00"` com `"14:00"`.
- Lisp: parâmetro `intervalo` sombreava a função `intervalo`; listas vazias imprimiam linha em branco em vez de `()`.
