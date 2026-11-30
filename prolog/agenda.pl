% =====================================================================
% agenda.pl - Motor logico da agenda de reunioes
% Trabalho Final 2026/2 - Laboratorio de Programacao
%
% Papel deste modulo: resolver a alocacao como um CSP (Constraint
% Satisfaction Problem). Enquanto o Python usa um guloso (rapido, mas sem
% garantia de otimo), aqui declaramos as RESTRICOES e deixamos o motor de
% backtracking do Prolog procurar uma alocacao completa e valida.
%
% Escolhas de projeto (o "por que"):
%  - representacao: alocacao(IdReuniao, Sala, Inicio)
%  - restricoes como predicados separados (restricao_sala/3,
%    restricao_participantes/2, restricao_pre_requisito/3, sem_conflito/2).
%    Declarar cada regra isolada deixa o codigo "se auto explicar" e
%    facilita adicionar restricoes novas sem tocar na busca.
%  - findall/3 para COLETAR todas as solucoes de uma reuniao (e para
%    contar quantas existem), porque queremos enumerar, nao escolher.
%  - a busca e recursiva por lista (alocar_todas/3), com poda a cada
%    escolha: assim que uma restricao falha, o backtracking tenta outra
%    combinacao sem explorar o resto.
% =====================================================================

:- module(agenda, [agenda/3, resolver/3, enumerar/2, main/0]).

% ---------------------------------------------------------------------
% FATOS
% ---------------------------------------------------------------------

horario('08:00'). horario('09:00'). horario('10:00').
horario('11:00'). horario('13:00'). horario('14:00').
horario('15:00'). horario('16:00'). horario('17:00').

sala('S1', 6,  [projetor, quadro]).
sala('S2', 10, [projetor, quadro, videoconferencia]).
sala('S3', 30, [projetor, som, videoconferencia]).
sala('S4', 4,  [quadro]).
sala('S5', 8,  [projetor, som]).
sala('S6', 12, [quadro, videoconferencia]).
sala('S7', 5,  [projetor]).
sala('S8', 20, [som, quadro]).

% reuniao(Id, Participantes, DuracaoHoras, Requisitos)
reuniao('R01', ['P01','P03','P08'],                    1, [projetor]).
reuniao('R02', ['P02','P04','P06'],                    1, [quadro]).
reuniao('R03', ['P05','P07','P15'],                    1, [projetor, quadro]).
reuniao('R04', ['P09','P11','P17'],                    1, []).
reuniao('R05', ['P10','P12','P23'],                    1, [projetor]).
reuniao('R06', ['P13','P16','P19','P22'],              1, [videoconferencia]).
reuniao('R07', ['P04','P06','P14'],                    1, [projetor]).
reuniao('R08', ['P18','P20','P25'],                    1, [som]).
reuniao('R09', ['P01','P16','P29'],                    1, [videoconferencia]).
reuniao('R10', ['P02','P24','P26'],                    1, [projetor]).
reuniao('R11', ['P21','P27','P30'],                    1, [projetor, som]).
reuniao('R12', ['P08','P22','P29','P33','P37'],        1, [projetor, som, videoconferencia]).
reuniao('R13', ['P28','P31','P35'],                    1, [quadro]).
reuniao('R14', ['P32','P34','P36'],                    1, []).
reuniao('R15', ['P37','P42','P49'],                    1, [projetor, som, videoconferencia]).
reuniao('R16', ['P38','P41','P43'],                    1, [quadro]).
reuniao('R17', ['P39','P44','P45'],                    1, [projetor]).
reuniao('R18', ['P40','P46','P50'],                    1, [videoconferencia]).
reuniao('R19', ['P47','P51','P54','P56'],              1, [projetor, som]).
reuniao('R20', ['P01','P13','P19','P22','P52'],        1, [projetor, som]).

% pre_requisito(Reuniao, PrecisaAntes)
pre_requisito('R20', 'R01').

% ocupado(Participante, Inicio, Fim) - compromissos que ja existiam
ocupado('P01', '08:00', '09:00'). ocupado('P01', '14:00', '15:00').
ocupado('P02', '09:00', '10:00'). ocupado('P02', '16:00', '17:00').
ocupado('P03', '08:00', '09:00'). ocupado('P03', '10:00', '11:00'). ocupado('P03', '13:00', '14:00').
ocupado('P04', '08:00', '09:00'). ocupado('P04', '10:00', '11:00'). ocupado('P04', '13:00', '14:00').
ocupado('P05', '11:00', '13:00'). ocupado('P05', '16:00', '17:00').
ocupado('P06', '09:00', '13:00'). ocupado('P06', '15:00', '16:00').
ocupado('P07', '09:00', '11:00'). ocupado('P07', '15:00', '16:00').
ocupado('P08', '13:00', '15:00').
ocupado('P09', '10:00', '11:00'). ocupado('P09', '13:00', '14:00'). ocupado('P09', '16:00', '17:00').
ocupado('P10', '08:00', '09:00'). ocupado('P10', '13:00', '15:00'). ocupado('P10', '16:00', '17:00').
ocupado('P11', '08:00', '09:00'). ocupado('P11', '10:00', '11:00'). ocupado('P11', '16:00', '17:00').
ocupado('P12', '09:00', '11:00'). ocupado('P12', '14:00', '15:00'). ocupado('P12', '16:00', '17:00').
ocupado('P13', '08:00', '11:00'). ocupado('P13', '16:00', '17:00').
ocupado('P14', '13:00', '15:00'). ocupado('P14', '16:00', '17:00').
ocupado('P15', '14:00', '15:00').
ocupado('P16', '09:00', '11:00'). ocupado('P16', '14:00', '15:00').
ocupado('P17', '09:00', '10:00'). ocupado('P17', '14:00', '15:00').
ocupado('P18', '11:00', '13:00'). ocupado('P18', '16:00', '17:00').
ocupado('P19', '10:00', '11:00'). ocupado('P19', '14:00', '15:00').
ocupado('P20', '08:00', '09:00'). ocupado('P20', '09:00', '10:00'). ocupado('P20', '11:00', '13:00').
ocupado('P21', '10:00', '11:00').
ocupado('P22', '08:00', '10:00'). ocupado('P22', '13:00', '14:00').
ocupado('P23', '09:00', '10:00'). ocupado('P23', '15:00', '16:00').
ocupado('P24', '08:00', '09:00'). ocupado('P24', '10:00', '11:00'). ocupado('P24', '14:00', '16:00').
ocupado('P25', '09:00', '11:00'). ocupado('P25', '15:00', '16:00').
ocupado('P26', '08:00', '09:00'). ocupado('P26', '11:00', '13:00').
ocupado('P27', '10:00', '11:00'). ocupado('P27', '15:00', '17:00').
ocupado('P28', '08:00', '09:00'). ocupado('P28', '13:00', '15:00'). ocupado('P28', '16:00', '17:00').
ocupado('P29', '09:00', '10:00'). ocupado('P29', '16:00', '17:00').
ocupado('P30', '08:00', '11:00'). ocupado('P30', '14:00', '15:00').
ocupado('P31', '09:00', '10:00'). ocupado('P31', '11:00', '13:00'). ocupado('P31', '15:00', '16:00').
ocupado('P32', '08:00', '09:00'). ocupado('P32', '10:00', '11:00'). ocupado('P32', '15:00', '17:00').
ocupado('P33', '10:00', '11:00'). ocupado('P33', '14:00', '15:00').
ocupado('P34', '08:00', '10:00'). ocupado('P34', '13:00', '14:00'). ocupado('P34', '16:00', '17:00').
ocupado('P35', '09:00', '10:00'). ocupado('P35', '11:00', '13:00'). ocupado('P35', '14:00', '15:00').
ocupado('P36', '08:00', '09:00'). ocupado('P36', '13:00', '15:00').
ocupado('P37', '08:00', '09:00'). ocupado('P37', '11:00', '13:00'). ocupado('P37', '14:00', '16:00').
ocupado('P38', '10:00', '11:00').
ocupado('P39', '09:00', '10:00'). ocupado('P39', '11:00', '13:00'). ocupado('P39', '14:00', '15:00').
ocupado('P40', '08:00', '10:00'). ocupado('P40', '14:00', '15:00').
ocupado('P41', '10:00', '11:00'). ocupado('P41', '13:00', '14:00'). ocupado('P41', '16:00', '17:00').
ocupado('P42', '11:00', '13:00'). ocupado('P42', '15:00', '17:00').
ocupado('P43', '09:00', '11:00'). ocupado('P43', '16:00', '17:00').
ocupado('P44', '08:00', '09:00'). ocupado('P44', '10:00', '11:00'). ocupado('P44', '14:00', '15:00').
ocupado('P45', '11:00', '13:00'). ocupado('P45', '15:00', '16:00').
ocupado('P46', '09:00', '10:00'). ocupado('P46', '13:00', '15:00').
ocupado('P47', '08:00', '09:00'). ocupado('P47', '10:00', '11:00'). ocupado('P47', '14:00', '16:00').
ocupado('P48', '08:00', '11:00'). ocupado('P48', '13:00', '14:00'). ocupado('P48', '15:00', '16:00').
ocupado('P49', '10:00', '11:00'). ocupado('P49', '14:00', '15:00'). ocupado('P49', '16:00', '17:00').
ocupado('P50', '08:00', '10:00'). ocupado('P50', '11:00', '13:00'). ocupado('P50', '15:00', '16:00').
ocupado('P51', '09:00', '10:00'). ocupado('P51', '14:00', '15:00').
ocupado('P52', '08:00', '09:00'). ocupado('P52', '13:00', '16:00').
ocupado('P53', '10:00', '11:00'). ocupado('P53', '15:00', '17:00').
ocupado('P54', '09:00', '11:00'). ocupado('P54', '13:00', '14:00'). ocupado('P54', '16:00', '17:00').
ocupado('P55', '08:00', '09:00'). ocupado('P55', '10:00', '11:00'). ocupado('P55', '14:00', '15:00').
ocupado('P56', '09:00', '10:00'). ocupado('P56', '11:00', '13:00'). ocupado('P56', '16:00', '17:00').
ocupado('P57', '08:00', '10:00'). ocupado('P57', '13:00', '15:00').
ocupado('P58', '10:00', '11:00'). ocupado('P58', '15:00', '17:00').
ocupado('P59', '09:00', '11:00'). ocupado('P59', '13:00', '14:00'). ocupado('P59', '16:00', '17:00').
ocupado('P60', '08:00', '09:00'). ocupado('P60', '14:00', '16:00').

% ---------------------------------------------------------------------
% Tempo
% ---------------------------------------------------------------------

% minutos('HH:MM', M). Quebra o atomo em duas partes de 2 caracteres em
% volta do ':' e converte. O corte !/0 no fim evita que a unificacao
% backtracke e gere solucoes alternativas absurdas (ex.: HH='1:',
% MM='0' para o mesmo texto).
minutos(Horario, M) :-
    atom(Horario),
    atom_concat(HH, Resto, Horario),
    atom_length(HH, 2),
    atom_concat(':', MM, Resto),
    atom_length(MM, 2),
    atom_number(HH, A), atom_number(MM, B),
    M is A * 60 + B,
    !.

% fim(Inicio, Duracao, Fim): duracao em horas inteiras, com dois digitos.
fim(Inicio, Duracao, FimFim) :-
    minutos(Inicio, M0),
    M1 is M0 + Duracao * 60,
    H is M1 // 60, Min is M1 mod 60,
    duas_partes(H, Min, FimFim).

duas_partes(H, Min, Atomo) :-
    numero_2d(H, PH),
    numero_2d(Min, PM),
    atomic_list_concat([PH, ':', PM], Atomo).

numero_2d(N, Texto) :-
    format(atom(Bruto), '~d', [N]),
    (   atom_length(Bruto, 1)
    ->  atom_concat('0', Bruto, Texto)
    ;   Texto = Bruto
    ).

% sobrepoe(A0, A1, B0, B1): intervalos meio-abertos, encostar nao conta.
sobrepoe(A0, A1, B0, B1) :-
    minutos(A0, X0), minutos(A1, X1), minutos(B0, Y0), minutos(B1, Y1),
    X0 < Y1, Y0 < X1.

% ---------------------------------------------------------------------
% RESTRICOES
% ---------------------------------------------------------------------

% 1) a sala precisa ter capacidade e recursos, e o horario precisa
%    existir na grade. A ordem importa: horario/1 vem primeiro para
%    ancorar Inicio num atomo valido; sem isso, minutos/2 receberia
%    variavel livre e geraria erro em vez de simples falha.
restricao_sala(IdReuniao, Sala, Inicio) :-
    horario(Inicio),
    reuniao(IdReuniao, Pessoas, Duracao, Requisitos),
    sala(Sala, Capacidade, Recursos),
    length(Pessoas, Quantidade),
    Quantidade =< Capacidade,
    forall(member(R, Requisitos), memberchk(R, Recursos)),
    fim(Inicio, Duracao, Fim),
    minutos(Fim, MFim),
    MFim =< 1440.                     % nao passa da meia-noite

% 2) nenhum participante pode estar ocupado no intervalo.
restricao_participantes(IdReuniao, Intervalo) :-
    reuniao(IdReuniao, Pessoas, _, _),
    forall(member(P, Pessoas), pessoa_livre(P, Intervalo)).

% pessoa_livre(Pessoa, inicio(Inicio, Fim)): verdadeiro quando nenhum
% compromisso da pessoa sobrepoe o intervalo pedido. A negacao \+/1 aqui
% e "negacao por falha": se existir algum conflito, a meta falha.
pessoa_livre(Pessoa, inicio(Inicio, Fim)) :-
    \+ ( ocupado(Pessoa, O0, O1), sobrepoe(Inicio, Fim, O0, O1) ).

intervalo_de(IdReuniao, Inicio, inicio(Inicio, Fim)) :-
    reuniao(IdReuniao, _, Duracao, _),
    fim(Inicio, Duracao, Fim).

% 3) pre-requisito: precisa estar alocado ANTES (terminar antes do inicio).
restricao_pre_requisito(IdReuniao, Inicio, Alocadas) :-
    forall(pre_requisito(IdReuniao, Pre),
           ( member(alocacao(Pre, _, InicioPre), Alocadas),
             minutos(InicioPre, MP), minutos(Inicio, MI), MP < MI )).

% 4) sem conflito de sala nem de participante com o que ja foi alocado.
sem_conflito(Nova, Alocadas) :-
    \+ ( member(Outra, Alocadas), conflitam(Nova, Outra) ).

conflitam(alocacao(RA, Sala, IA), alocacao(RB, Sala, IB)) :-
    RA \= RB, intervalo_de(RA, IA, IA2), intervalo_de(RB, IB, IB2),
    sobrepoe(IA, IA2, IB, IB2).
conflitam(alocacao(RA, _, IA), alocacao(RB, _, IB)) :-
    RA \= RB,
    reuniao(RA, PA, _, _), reuniao(RB, PB, _, _),
    member(P, PA), memberchk(P, PB),
    intervalo_de(RA, IA, IA2), intervalo_de(RB, IB, IB2),
    sobrepoe(IA, IA2, IB, IB2).

% ---------------------------------------------------------------------
% BUSCA
% ---------------------------------------------------------------------

% candidato(IdReuniao, Sala, Inicio): unifica todas as combinacoes validas
% considerando apenas as restricoes locais (sala + participantes).
candidato(IdReuniao, Sala, Inicio) :-
    horario(Inicio),
    restricao_sala(IdReuniao, Sala, Inicio),
    intervalo_de(IdReuniao, Inicio, Intervalo),
    restricao_participantes(IdReuniao, Intervalo).

% alocar_todas(ListaReunioes, AlocadasAcumuladas, Resultado)
% Recursao por lista: caso base vazio; passo escolhe um candidato com
% unificacao (candidato/3) e delega o resto. Se o resto falhar, o
% backtracking volta aqui e tenta o proximo candidato -- e o coracao do CSP.
alocar_todas([], Alocadas, Alocadas).
alocar_todas([Id|Resto], Alocadas, Resultado) :-
    candidato(Id, Sala, Inicio),
    restricao_pre_requisito(Id, Inicio, Alocadas),
    sem_conflito(alocacao(Id, Sala, Inicio), Alocadas),
    alocar_todas(Resto, [alocacao(Id, Sala, Inicio)|Alocadas], Resultado).

% agenda/3: aloca o maximo possivel na ordem dada. Se uma reuniao nao
% tem nenhuma combinacao viavel, ela vai para NaoAlocadas e a busca segue.
% Por que usar ->/2 (if-then-else) aqui: queremos decidir de forma
% deterministica; ja a busca completa (resolver/3) usa o backtracking puro.
agenda(Ids, Alocadas, NaoAlocadas) :-
    alocar_ids(Ids, [], Alocadas, NaoAlocadas).

alocar_ids([], Alocadas, Alocadas, []).
alocar_ids([Id|Resto], Acumuladas, Alocadas, NaoAlocadas) :-
    (   candidato(Id, Sala, Inicio),
        restricao_pre_requisito(Id, Inicio, Acumuladas),
        sem_conflito(alocacao(Id, Sala, Inicio), Acumuladas)
    ->  alocar_ids(Resto, [alocacao(Id, Sala, Inicio)|Acumuladas], Alocadas, NaoAlocadas)
    ;   alocar_ids(Resto, Acumuladas, Alocadas, [Id|NaoAlocadas])
    ).

% resolver/3: procura alocacao COMPLETA (todas as reunioes) de uma vez,
% deixando o backtracking fazer o trabalho. Falha se nao existir solucao.
% findall/3 aqui coleta cada solucao COMPLETA encontrada; o primeiro
% resultado e devolvido e a contagem serve de diagnostico.
resolver(Ids, Alocadas, Solucoes) :-
    findall(Resultado, alocar_todas(Ids, [], Resultado), Todas),
    (   Todas = [Primeira|_]
    ->  Alocadas = Primeira,
        length(Todas, Solucoes)
    ;   fail
    ).

% enumerar/2: para cada reuniao, quantas combinacoes (sala, horario) ela
% tem sozinha. Aqui findall/3 e usado para CONTAR todas as solucoes de um
% objetivo -- nao para escolher uma. Tambem eh a base para diagnosticar
% por que uma reuniao nao pode ser encaixada (opcoes = 0).
enumerar(Ids, Resultado) :-
    findall(Id-N,
            ( member(Id, Ids),
              findall(Sala-Inicio, candidato(Id, Sala, Inicio), Opcoes),
              length(Opcoes, N) ),
            Resultado).

% ---------------------------------------------------------------------
% Interface de console (chamada pelo Python via subprocess)
% ---------------------------------------------------------------------
% Entrada: uma linha terminada em ponto, por exemplo:
%   agenda(['R01','R02','R03']).
%   enumerar(['R01','R02']).
% Saida:  uma linha "alocadas([...])" e, na linha seguinte,
%         "nao_alocadas([...])" (ou "enumeracao([...])").

executar(agenda(Ids)) :-
    (   agenda(Ids, Alocadas, Nao)
    ->  sort(Alocadas, AlocadasOrdenadas),
        write(alocadas(AlocadasOrdenadas)), nl,
        write(nao_alocadas(Nao)), nl
    ;   write(erro(falha_na_agenda)), nl
    ).
executar(enumerar(Ids)) :-
    (   enumerar(Ids, Resultado)
    ->  write(enumeracao(Resultado)), nl
    ;   write(erro(falha_na_enumeracao)), nl
    ).
executar(_) :-
    write(erro(consulta_desconhecida)), nl.

main :-
    % read/1 devolve end_of_file quando a entrada acaba. Sem esse teste
    % o processo ficaria preso esperando entrada (o Python espera o fim).
    read(Termo),
    (   Termo == end_of_file
    ->  true
    ;   executar(Termo),
        flush_output
    ).
