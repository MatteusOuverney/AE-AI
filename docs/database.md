# Modelo relacional

O CSV tem uma linha por aluno, avaliação e tópico. A nota geral se repete nessas linhas. O armazenamento separa os 360 resultados gerais dos 1.440 resultados por tópico previstos para o CSV de referência.

```mermaid
erDiagram
    SUBJECTS ||--o{ CLASS_OFFERINGS : agrupa
    SUBJECTS ||--o{ TOPICS : agrupa
    STUDENTS ||--o{ ENROLLMENTS : possui
    CLASS_OFFERINGS ||--o{ ENROLLMENTS : registra
    CLASS_OFFERINGS ||--o{ ASSESSMENTS : oferece
    ENROLLMENTS ||--o{ ASSESSMENT_RESULTS : recebe
    ASSESSMENTS ||--o{ ASSESSMENT_RESULTS : produz
    ASSESSMENTS ||--o{ ASSESSMENT_TOPICS : inclui
    TOPICS ||--o{ ASSESSMENT_TOPICS : compoe
    ASSESSMENT_RESULTS ||--o{ TOPIC_RESULTS : detalha
    ASSESSMENT_TOPICS ||--o{ TOPIC_RESULTS : delimita
```

| Tabela | Chave primária | Registros no CSV de referência |
| --- | --- | ---: |
| `students` | `id` | 30 |
| `subjects` | `id` | 4 |
| `class_offerings` | `id` | 8 |
| `enrollments` | `student_id, class_id` | 120 |
| `assessments` | `id` | 24 |
| `topics` | `id` | 40 |
| `assessment_topics` | `assessment_id, topic_id` | 96 |
| `assessment_results` | `student_id, assessment_id` | 360 |
| `topic_results` | `student_id, assessment_id, topic_id` | 1.440 |

Cada identificador de turma no CSV representa uma oferta por disciplina e período. O rótulo pode se repetir em ofertas distintas. A nota máxima por tópico pertence a `assessment_topics`, pois o mesmo tópico pode ter pesos diferentes em avaliações distintas.

As chaves estrangeiras compostas confirmam que o resultado pertence à turma em que o aluno está matriculado e que o tópico e a avaliação pertencem à mesma disciplina. As notas usam `DECIMAL(10,4)`. O banco exige notas não negativas e máximos positivos. O ETL valida limites que envolvem duas tabelas, a consistência das somas e o conjunto de tópicos.

`src/ae_ai/models/__init__.py` é a fonte do esquema. `ae_ai.etl.load` cria as tabelas ausentes e grava os dados em uma transação. Durante a carga, um bloqueio consultivo do MySQL serializa importações do mesmo banco. Para cada chave, são gravados apenas registros novos. Chaves presentes com conteúdo divergente abortam a transação inteira.
