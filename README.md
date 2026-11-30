# Trabalho Final — Laboratório de Programação 2026/2

**Tema escolhido: Agenda de Reuniões** (opção 4)

Sistema que aloca reuniões em salas e horários, respeitando restrições de
capacidade, recursos, compromissos dos participantes e pré-requisitos.
O mesmo problema é resolvido sob **três paradigmas**, e o programa mostra
os resultados lado a lado para comparação.

---

## 1. Divisão dos paradigmas

| Paradigma | Linguagem | Responsabilidade no sistema |
|---|---|---|
| Orientado a objetos | Python 3.12 | Orquestração: classes `Agenda`, `Reuniao`, `Sala`, `Participante`, `Recurso`. Algoritmo **guloso** de alocação, leitura/validação do JSON, chamada dos outros módulos, montagem da saída. |
| Lógico | SWI-Prolog | O problema como **CSP**: restrições declaradas separadamente, unificação, backtracking, predicados recursivos e `findall/3` para enumerar opções. |
| Funcional | Common Lisp (SBCL) | Funções **puras**: interseção das listas de horários livres, filtragem de salas viáveis, ranking. `map` / `reduce` / `filter` e recursão de cauda. |

### Por que cada paradigma ficou com essa parte

- **Python (OO)** ficou com o que tem *estado e sequência*: reservar uma sala
  altera o objeto `Sala`, alocar uma reunião altera `Reuniao`. Isso é
  natural em OO e seria desajeitado em Lisp puro.
- **Prolog (lógico)** ficou com o que é *restrição sobre um conjunto de
  escolhas*. Descrever "a sala comporta as pessoas", "ninguém pode estar em
  dois lugares" e "pré-requisito vem antes" é declarar regras; a busca fica
  com o motor de inferência. A alocação completa por backtracking é o
  contraste direto com o guloso do Python.
- **Lisp (funcional)** ficou com as *transformações de dados*: dado o
  conjunto de horários ocupados de cada pessoa, obter o conjunto comum é uma
  interseção; dado o conjunto de salas, filtrar as viáveis é um `filter`.
  Nada disso precisa de estado, então a pureza é o encaixe correto.

---

## 2. Arquitetura

```
main.py                     ← ponto de entrada único (terminal)
python_pkg/
  modelo.py                 ← classes de domínio (OO, herança/composição)
  dados.py                  ← contrato JSON: leitura + validação + escrita
  alocacao.py               ← algoritmo guloso + verificação independente
  integracao.py             ← conversa com swipl e sbcl via subprocess
prolog/agenda.pl            ← fatos, restrições e busca CSP
lisp/agenda.lisp            ← funções puras (horários, salas, ranking)
dados/entrada.json          ← entrada (contrato documentado abaixo)
dados/saida.json            ← saída gerada
testes/test_nucleo.py       ← testes automatizados (unittest)
site/app.py                 ← servidor Flask (versão web)
site/templates/index.html   ← página do site
ferramentas/gerar_exe.py    ← gera dist/agenda.exe com PyInstaller
ferramentas/comandos_lisp.py← exemplos de comandos Lisp a partir dos dados
iniciar_site.bat            ← atalho: sobe o site e abre o navegador
```

Fluxo de execução:

```
entrada.json
     │
     ▼
[dados.py] valida ──erro──► mensagem clara, encerra com código 2
     │
     ▼
[alocacao.py] guloso em Python  ──────────────┐
     │                                        │
     ▼                                        │
[verificação independente] ──violação──► aviso │
     │                                        │
     ├──► [integracao.py] ──► swipl: CSP ─────┤
     │                                        ├──► dados/saida.json
     └──► [integracao.py] ──► sbcl: puro ─────┘
```

**Composição vs herança (justificativa):**
- `Agenda` **tem** salas, participantes e reuniões → composição.
- `Sala` e `Participante` **são** `Recurso` (coisa que pode ser reservada em
  um horário) → herança, porque é especialização real e permite escrever a
  regra de conflito uma única vez em `Recurso.ocupado`.

**Algoritmo clássico próprio:** alocação **gulosa** com ordenação por
prioridade, mais o uso de ordenação (`sorted` com chave composta) e a
verificação de sobreposição de intervalos. Está em `python_pkg/alocacao.py`,
com justificativa de por que guloso e qual é seu limite.

---

## 3. Versões e dependências

| Item | Versão usada | Observação |
|---|---|---|
| Python | 3.12 | Só biblioteca padrão (`json`, `dataclasses`, `subprocess`, `unittest`, `argparse`) |
| SWI-Prolog | 9.x | Necessário apenas para o módulo lógico (`swipl`) |
| SBCL | 2.x | Necessário apenas para o módulo funcional (`sbcl`) |
| Sistema | Windows 10/11 (testado), Linux sem alterações | |

Nenhuma biblioteca externa precisa ser instalada com `pip` ou `npm`.

### Instalação das ferramentas

Windows (PowerShell, como administrador):

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id SWI-Prolog.SWI-Prolog
winget install -e --id SBCL.SBCL
```

Ubuntu/Debian:

```bash
sudo apt install python3 swi-prolog sbcl
```

Se o `winget` não existir na máquina, os instaladores oficiais funcionam:

| Ferramenta | Onde baixar | Observação |
|---|---|---|
| Python 3.12 | python.org/downloads | Marcar "Add python.exe to PATH" |
| SWI-Prolog | swi-prolog.org/download/stable | Instalador `.x64.exe` |
| SBCL | sbcl.org/platform-table.html | Instalador `.msi` (Windows x86-64) |

> **Situação desta máquina na entrega:** Python 3.12.7 e SWI-Prolog 10.1.21
> foram instalados e testados. O **SBCL não pôde ser baixado** porque o site
> oficial (SourceForge) bloqueou o download automático. Por isso a seção do
> Lisp aparece como "Indisponível" ao rodar o programa aqui. O código Lisp
> está completo; assim que o SBCL for instalado, ele passa a ser executado
> automaticamente, sem nenhuma alteração.
>
> Para conferir depois de instalar: `python main.py --comparar` deve mostrar
> a seção "4) LISP (funcional)" preenchida, e
> `python -m unittest discover -s testes` deve rodar os 22 testes sem pular
> nenhum.

Confira:

```bash
python --version
swipl --version
sbcl --version
```

> Se `swipl` ou `sbcl` não estiverem instalados, o programa continua
> funcionando apenas com o módulo Python e avisa no terminal.

---

## 4. Comandos

O projeto tem **três formas de usar**, todas com o mesmo núcleo de regras:

| Forma | Como abrir | Indicação |
|---|---|---|
| Terminal | `python main.py --comparar` | execução completa, relatório detalhado |
| Executável | duplo clique em `dist\agenda.exe` | sem instalar Python |
| Site | duplo clique em `iniciar_site.bat` | ver e navegar nos resultados |

### Passo a passo no Windows

1. Abra a pasta do projeto no Explorador de Arquivos.
2. Clique na barra de endereço, digite `powershell` e aperte Enter.
   (Abre o terminal já dentro da pasta certa.)
3. Digite um dos comandos abaixo.

> **Importante:** todos os comandos são executados **de dentro da pasta do
> projeto** (a que contém o `main.py`). Se aparecer
> `can't open file 'main.py'`, você está na pasta errada.

```bash
# Execução padrão (Python + Prolog + Lisp, se instalados)
python main.py

# Rodar o Prolog (CSP) e comparar com o resultado do Python
python main.py --comparar

# Só o módulo Python (não chama motores externos)
python main.py --sem-externos

# Outros arquivos de entrada/saída
python main.py --entrada dados/entrada.json --saida dados/saida.json
```

Se o Windows reclamar que não conhece o comando `python`, use `py` no lugar:

```powershell
py main.py --comparar
```

Testes:

```bash
python -m unittest discover -s testes -v
```

### Executável (Windows, sem instalar Python)

Para gerar `dist\agenda.exe`:

```bash
python -m pip install pyinstaller
python ferramentas/gerar_exe.py
```

O executável tem cerca de 7 MB e já vem com `prolog/agenda.pl`,
`lisp/agenda.lisp` e `dados/entrada.json` embutidos. Uso:

- **Duplo clique** em `dist\agenda.exe`: roda e mantém a janela aberta até
  você apertar Enter.
- **No terminal:** `dist\agenda.exe --comparar` (aceita os mesmos argumentos
  do `main.py`).

O resultado é gravado em `dist\dados\saida.json`, ao lado do `.exe`.

> **Limite importante:** o executável **não** contém o SWI-Prolog nem o SBCL.
> Eles são programas separados e precisam estar instalados na máquina. Sem
> eles, o `.exe` roda apenas com o módulo Python e avisa no terminal. Para
> levar o trabalho a outro computador com o Prolog funcionando, instale o
> SWI-Prolog lá também.

### Site (versão web)

```bash
python -m pip install flask
python site/app.py
```

Depois abra **http://localhost:5000**. No Windows, o atalho
`iniciar_site.bat` faz tudo: sobe o servidor e abre o navegador.

O site mostra:

- cartões com totais (alocadas, não alocadas, violações, salas, participantes);
- a tabela das reuniões alocadas pelo Python;
- a **comparação lado a lado** com o Prolog, marcando o que coincidiu e o que
  divergiu;
- as salas com capacidade e recursos;
- botão **Salvar em saida.json**, que grava no mesmo formato do `main.py`.

O site importa `python_pkg` diretamente, então não há regra duplicada: o que
muda no núcleo aparece automaticamente na web.

Chamada manual dos módulos externos (para demonstrar em apresentação):

```bash
# Prolog: alocar três reuniões
echo "agenda(['R01','R02','R03'])." | swipl -q -g "consult('prolog/agenda.pl'),main,halt"

# Lisp: horários livres em comum entre duas pessoas
echo '(livres "((480 540) (840 900))" 480 1080 60)' | sbcl --script lisp/agenda.lisp
```

Códigos de saída do `main.py`:

| Código | Significado |
|---|---|
| 0 | sucesso, nenhuma violação de restrição |
| 1 | alocação feita, mas a verificação encontrou violações |
| 2 | erro de contrato no JSON de entrada |
| 3 | erro durante a alocação |
| 4 | não foi possível gravar o arquivo de saída |

---

## 5. Contrato do JSON de entrada

```jsonc
{
  "horarios": ["08:00", "09:00", "..."],   // grade de inícios possíveis (HH:MM, ordem crescente)

  "salas": [
    { "id": "S1", "nome": "Sala Ipê", "capacidade": 6, "recursos": ["projetor", "quadro"] }
  ],

  "participantes": [
    { "id": "P01", "nome": "Ana Souza", "cargo": "Gerente",
      "ocupado": [["08:00", "09:00"]] }    // compromissos que JÁ existem
  ],

  "reunioes": [
    { "id": "R01", "titulo": "Planejamento trimestral",
      "participantes": ["P01", "P03"],
      "duracao": 1,                         // em horas inteiras
      "prioridade": 5,                      // 1 (baixa) a 5 (alta)
      "requisitos": ["projetor"],           // recursos exigidos da sala
      "pre_requisitos": [] }                // reuniões que devem ocorrer antes
  ],

  "solicitacoes": [ { "reuniao": "R01" } ]  // quais reuniões alocar (omitir = todas)
}
```

### Validações feitas na fronteira (`python_pkg/dados.py`)

- JSON sintaticamente válido e raiz como objeto;
- horários no formato `HH:MM` e em ordem crescente;
- ids únicos de salas, participantes e reuniões;
- capacidade ≥ 1 e prioridade entre 1 e 5;
- participantes citados por reuniões existem;
- pré-requisitos existem e não formam auto-dependência;
- **viabilidade prévia:** se nenhuma sala comporta a reunião (capacidade +
  recursos), o erro é reportado imediatamente, antes de qualquer busca;
- solicitações apontam para reuniões existentes.

O arquivo de dados já traz **68 registros fictícios** (60 participantes,
8 salas e 20 reuniões), acima do mínimo de 50 exigido.

---

## 6. Restrições modeladas

| # | Restrição | Onde é tratada |
|---|---|---|
| 1 | Sala precisa comportar todos os participantes | Python (`Sala.atende`) e Prolog (`restricao_sala/3`) |
| 2 | Sala precisa ter os recursos exigidos | idem |
| 3 | Ninguém pode estar em duas reuniões no mesmo horário | Python (`verificar_alocacao`) e Prolog (`restricao_participantes/2`) |
| 4 | Uma sala não pode receber duas reuniões no mesmo horário | Python (`Recurso.reservar`) e Prolog (`sem_conflito/2`) |
| 5 | Compromissos que já existiam precisam ser respeitados | `Participante.compromissos_fixos` e fatos `ocupado/3` |
| 6 | Pré-requisito deve terminar antes da reunião dependente | `_cabe_apos_pre_requisitos` e `restricao_pre_requisito/3` |

Intervalos são tratados como **meio-abertos**: `08:00–09:00` e `09:00–10:00`
não conflitam, o que permite reuniões em sequência.

---

## 7. Comparação entre os paradigmas

| Aspecto | Python (OO) | Prolog (lógico) | Lisp (funcional) |
|---|---|---|---|
| Unidade de organização | objetos e mensagens | fatos e regras | funções puras |
| Como resolve a alocação | guloso, passo a passo | declara restrições e deixa o backtracking buscar | não decide: descreve o espaço de soluções |
| Estado | mutável e explícito (reservas) | implícito na busca (sem efeito colateral global) | nenhum |
| Garantia de ótimo | não (heurístico) | sim, se houver tempo para explorar | não se aplica |
| Facilidade de mudar uma regra | editar um `if` no método | acrescentar uma cláusula | compor outra função |
| Risco principal | travar numa escolha ruim cedo | explosão combinatória | abstração longe do problema |
| Papel certo | orquestrar e decidir rápido | verificar e provar viabilidade | transformar dados |

### Resultado medido com os dados de `dados/entrada.json`

Execução real com `python main.py --comparar`:

| Métrica | Python (guloso) | Prolog (CSP) |
|---|---|---|
| Reuniões alocadas | 20 de 20 | 20 de 20 |
| Tempo | ~0,6 ms | ~62 ms |
| Violações de restrição | 0 | 0 |

Os dois chegaram à mesma cobertura, mas com **decisões diferentes**: 7
reuniões ficaram na mesma sala/horário e 13 divergiram. O padrão observado
é revelador:

- o **Python** escolhe a menor sala que serve (`S4`, `S5`, `S7`), preservando
  as grandes;
- o **Prolog** tende a usar sempre a primeira sala que unifica (`S1`), porque
  a ordem das cláusulas define a ordem de tentativa. Ele não busca a "melhor"
  sala, apenas **uma** válida.

Isso mostra, na prática, a diferença entre *otimizar por heurística* (Python)
e *satisfazer restrições* (Prolog) — e é o argumento central da comparação.

**Limite honesto do guloso:** ordenar por prioridade e escolher o primeiro
horário livre favorece quem tem prioridade alta, mas pode "queimar" um
horário que só servia a uma reunião de prioridade baixa. Por isso a
verificação de restrições é refeita de forma independente em
`verificar_alocacao`: ela não confia no resultado do guloso.

---

## 8. Estrutura da saída

`dados/saida.json`:

```jsonc
{
  "resumo": { "reunioes_solicitadas": 20, "alocadas": 20, "nao_alocadas": 0,
              "violacoes_de_restricao": 0, "tempo_python_ms": 1.2 },
  "alocacao_python": [ { "reuniao": "R01", "sala": "S1", "horario": "09:00-10:00" } ],
  "nao_alocadas_python": [ { "reuniao": "R05", "motivo": "..." } ],
  "verificacao": { "ok": true, "violacoes": [] },
  "alocacao_prolog": { "alocadas": [], "nao_alocadas": [] }
}
```

---

## 9. O que foi entregue por requisito

- [x] Ponto de entrada único `python main.py`
- [x] Contrato JSON com validação e tratamento de erro
- [x] Python com classes encapsuladas, type hints, herança e composição justificadas
- [x] Algoritmo clássico próprio (guloso + ordenação + verificação de intervalos)
- [x] Prolog com fatos, regras, recursão, unificação, backtracking e `findall/3`
- [x] Lisp com funções puras, recursão de cauda e `map`/`reduce`/`filter`
- [x] Ao menos 50 registros fictícios (68)
- [x] Testes automatizados com `unittest`
- [x] README com versões, dependências e comandos

---

## 10. Possíveis extensões

- Durações fracionárias (30 min) e múltiplos dias.
- Troca de sala de última hora com realocação incremental.
- Equipamentos móveis (`Equipamento` já existe no modelo, ainda sem uso).
- Pesos diferentes por participante (reunião obrigatória vs. opcional).
