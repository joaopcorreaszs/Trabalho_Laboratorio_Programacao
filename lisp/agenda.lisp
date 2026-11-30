;;;; =====================================================================
;;;; agenda.lisp - Nucleo funcional da agenda de reunioes
;;;; Trabalho Final 2026/2 - Laboratorio de Programacao
;;;;
;;;; Papel: o Python guarda o estado (objetos Agenda/Reuniao/Sala) e o
;;;; Prolog faz a busca CSP. Aqui ficam as TRANSFORMACOES PURAS:
;;;;   - interseccao das listas de horarios livres dos participantes;
;;;;   - filtragem das salas viaveis (capacidade e recursos);
;;;;   - ranking de horarios/salas por criterio.
;;;; Nenhuma funcao abaixo altera seus argumentos ou guarda estado entre
;;;; chamadas: recebem dados e devolvem dados novos.
;;;;
;;;; Escolhas de projeto (o "por que"):
;;;;  - Recursao como repeticao principal: nao ha variavel de laco
;;;;    mutavel; o "laco" e a chamada recursiva de cauda.
;;;;  - map/reduce/remove-if (filter) usados onde a intencao e percorrer,
;;;;    agregar ou filtrar colecoes.
;;;;  - Horarios sao inteiros em minutos desde a meia-noite: comparacao
;;;;    numerica e mais simples e segura do que comparar textos "HH:MM".
;;;;  - Um intervalo e a lista (inicio fim), meio-aberto: encostar nao
;;;;    conflita, o que permite reuniao 08:00-09:00 seguida de 09:00-10:00.
;;;; =====================================================================

;;; ---------------------------------------------------------------------
;;; Listas e conjuntos
;;; ---------------------------------------------------------------------

(defun membro? (x lista)
  "Indica se X pertence a LISTA."
  (cond ((null lista) nil)
        ((eql x (first lista)) t)
        (t (membro? x (rest lista)))))

(defun conjunto (lista)
  "Remove repetidos preservando a primeira ocorrencia."
  (cond ((null lista) nil)
        ((membro? (first lista) (rest lista)) (conjunto (rest lista)))
        (t (cons (first lista) (conjunto (rest lista))))))

(defun intersecao (a b)
  "Elementos de A que tambem aparecem em B."
  (cond ((null a) nil)
        ((membro? (first a) b) (cons (first a) (intersecao (rest a) b)))
        (t (intersecao (rest a) b))))

(defun diferenca (a b)
  "Elementos de A que NAO aparecem em B (usa filter)."
  (remove-if (lambda (x) (membro? x b)) a))

;;; ---------------------------------------------------------------------
;;; Tempo
;;; ---------------------------------------------------------------------

(defun intervalo (inicio duracao-min)
  "Monta (inicio fim) a partir do inicio e da duracao em minutos."
  (list inicio (+ inicio duracao-min)))

(defun conflita? (a b)
  "Sobreposicao meio-aberta: A0 < B1 e B0 < A1."
  (and (< (first a) (second b))
       (< (first b) (second a))))

(defun covered? (faixa ocupados)
  "Verdadeiro se a FAIXA toca algum compromisso ja marcado.
   O parametro nao se chama INTERVALO de proposito: sombrearia a funcao
   intervalo/3 definida acima, deixando-a inacessivel dentro daqui."
  (if (null ocupados)
      nil
      (or (conflita? faixa (first ocupados))
          (covered? faixa (rest ocupados)))))

(defun horarios-livres (inicio-fim ocupados duracao-min)
  "Horarios de INICIO disponiveis dentro de (inicio-fim), passo de 1 hora,
   em que a reuniao de DURACAO-MIN nao toca nenhum compromisso.
   Recursao de cauda: o acumulador carrega o que ja foi aceito."
  (labels ((passo (t0 acc)
             (cond
               ((> (+ t0 duracao-min) (second inicio-fim)) acc)
               ((covered? (intervalo t0 duracao-min) ocupados) (passo (+ t0 60) acc))
               (t (passo (+ t0 60) (cons t0 acc))))))
    (reverse (passo (first inicio-fim) nil))))

(defun intersecao-horarios (listas)
  "Listas de horarios livres de cada participante -> horarios comuns a todos.
   Usa reduce: o resultado e a intersecao acumulada, iniciada pela
   primeira lista. Sem participantes, nao ha restricao (devolve nil)."
  (when listas
    (reduce (lambda (acc lista) (intersecao acc lista))
            (rest listas)
            :initial-value (conjunto (first listas)))))

;;; ---------------------------------------------------------------------
;;; Salas
;;; ---------------------------------------------------------------------

;; Sala chega como (id capacidade (recursos...))
(defun sala-id (sala) (first sala))
(defun sala-capacidade (sala) (second sala))
(defun sala-recursos (sala) (third sala))

(defun sala-atende? (sala pessoas requisitos)
  "Capacidade suficiente E todos os recursos pedidos presentes."
  (and (>= (sala-capacidade sala) pessoas)
       (null (diferenca requisitos (sala-recursos sala)))))

(defun salas-viaveis (salas pessoas requisitos)
  "Salas que servem, da MENOR capacidade para a maior. Escolher a menor
   sala possivel preserva as grandes para quem realmente precisa delas.
   map + filter + sort: tres transformacoes puras encadeadas."
  (sort (remove-if-not (lambda (s) (sala-atende? s pessoas requisitos)) salas)
        #'< :key #'sala-capacidade))

;;; ---------------------------------------------------------------------
;;; Ranking
;;; ---------------------------------------------------------------------

(defun pontuar-sala (sala pessoas)
  "Quanto menor a folga de lugares, melhor o aproveitamento (pontos
   maiores). A folga e a diferenca entre capacidade e publico."
  (cons (sala-id sala) (- (sala-capacidade sala) pessoas)))

(defun ranking-salas (salas pessoas requisitos)
  "Pares (id . folga), do melhor aproveitamento para o pior.
   map transforma cada sala em par; sort ordena; empate desempatado pelo
   id em ordem crescente, para o resultado ser deterministico e testavel.
   Usamos string< sobre stringify: os ids chegam do ler-sexp como
   simbolos, e comparar simbolos diretamente nao e portavel entre
   implementacoes (cada uma tem a sua ordem)."
  (sort (mapcar (lambda (s) (pontuar-sala s pessoas))
                (salas-viaveis salas pessoas requisitos))
        (lambda (x y)
          (if (= (cdr x) (cdr y))
              (string< (string (car x)) (string (car y)))
              (< (cdr x) (cdr y))))))

;;; ---------------------------------------------------------------------
;;; Planejamento simples de uma reuniao (versao funcional de referencia)
;;; ---------------------------------------------------------------------

(defun plano-reuniao (participantes-ocupados duracao-min inicio-fim salas requisitos)
  "Devolve (horarios-livres ranking-salas) em uma unica passada.
   Existe para comparar com o guloso do Python: aqui nada e mutavel, e o
   resultado e uma DESCRICAO do espaco de solucao, nao uma escolha."
  (let* ((livres-por-pessoa
           (mapcar (lambda (ocupados)
                     (horarios-livres inicio-fim ocupados duracao-min))
                   participantes-ocupados))
         (comuns (intersecao-horarios livres-por-pessoa))
         (ranking (ranking-salas salas (length participantes-ocupados) requisitos)))
    (list comuns ranking)))

;;; ---------------------------------------------------------------------
;;; Fronteira de console (chamada pelo Python via subprocess)
;;; ---------------------------------------------------------------------
;;; O Python envia UMA linha S-expression, por exemplo:
;;;   (livres "((480 540) (840 900))" 480 1080 60)
;;;   (salas "((S1 6 (projetor quadro)) (S3 30 (projetor som)))" 4 (projetor))
;;;   (ranking "((S1 6 (projetor)) (S7 5 (projetor)))" 3 (projetor))
;;; Respostas em uma linha, numeros separados por espaco.

(defun ler-sexp (texto)
  "Le uma S-expression simples (listas, simbolos e numeros).
   Usar o leitor nativo mantem o parsing declarativo."
  (with-input-from-string (s texto)
    (let ((dados (read s nil nil)))
      dados)))

(defun imprimir-numeros (lista)
  "Imprime os numeros numa linha ou () quando a lista esta vazia.
   O () explicito e necessario porque o Python distingue 'sem resultado'
   de 'resposta vazia/ilegivel': uma linha em branco seria tratada como
   falha na integracao."
  (if (null lista)
      (format t "()~%")
      (format t "~{~a~^ ~}~%" lista)))

(defun imprimir-ids (pares)
  "Imprime pares (id . valor) como id:valor, ou () se vazio."
  (if (null pares)
      (format t "()~%")
      (format t "~{~a~^ ~}~%"
              (mapcar (lambda (p) (format nil "~a:~a" (car p) (cdr p))) pares))))

(defun executar (expressao)
  (let ((tipo (first expressao)))
    (cond
      ((eql tipo 'livres)
       (let* (; ocupados-listas chega como lista de listas de pares:
              ; ((600 660) (840 900)) para pessoas sem compromisso e
              ; ((600 660) (840 900)) para quem tem. O coerce garante
              ; listas simples, mesmo se o leitor devolver vetor.
              (ocupados-listas (mapcar (lambda (l)
                                         (mapcar (lambda (p) (coerce p 'list)) l))
                                       (ler-sexp (second expressao))))
              (inicio (third expressao))
              (fim (fourth expressao))
              (duracao (fifth expressao))
              (resultado (intersecao-horarios
                          (mapcar (lambda (ocupados)
                                    (horarios-livres (list inicio fim) ocupados duracao))
                                  ocupados-listas))))
         (imprimir-numeros resultado)))
      ((eql tipo 'salas)
       (let* ((salas (ler-sexp (second expressao)))
              (pessoas (third expressao))
              (requisitos (fourth expressao))
              (viaveis (mapcar #'sala-id (salas-viaveis salas pessoas requisitos))))
         (if (null viaveis)
             (format t "()~%")
             (imprimir-numeros viaveis))))
      ((eql tipo 'ranking)
       (let* ((salas (ler-sexp (second expressao)))
              (pessoas (third expressao))
              (requisitos (fourth expressao)))
         (imprimir-ids (ranking-salas salas pessoas requisitos))))
      ((eql tipo 'plano)
       (let* ((ocupados-listas (ler-sexp (second expressao)))
              (duracao (third expressao))
              (inicio (fourth expressao))
              (fim (fifth expressao))
              ; sixth/seventh nao existem em Common Lisp padrao:
              ; nth e o acesso generico a enesimo elemento.
              (salas (ler-sexp (nth 5 expressao)))
              (requisitos (nth 6 expressao))
              (comuns (intersecao-horarios
                       (mapcar (lambda (ocupados)
                                 (horarios-livres (list inicio fim) ocupados duracao))
                               ocupados-listas)))
              (ranking (ranking-salas salas (length ocupados-listas) requisitos)))
         (format t "~{~a~^ ~} | ~{~a~^ ~}~%"
                 comuns
                 (mapcar (lambda (p) (format nil "~a:~a" (car p) (cdr p))) ranking))))
      (t (format t "erro:consulta_desconhecida~%")))))

(defun main ()
  "Le uma expressao da entrada padrao e executa.
   O valor de retorno e nil de proposito: com --load, o SBCL imprime o
   valor de cada forma de nivel superior, e nao queremos lixo na saida."
  (let ((expr (read *standard-input* nil 'fim)))
    (unless (eql expr 'fim)
      (executar expr)))
  nil)

;; Chama main e encerra o processo explicitamente. Sem o exit, o SBCL
;; ficaria aguardando entrada no REPL e o subprocess do Python estouraria
;; o tempo limite.
(main)
(finish-output)
(sb-ext:exit :code 0)
