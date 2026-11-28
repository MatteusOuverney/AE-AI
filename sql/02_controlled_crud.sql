-- AE-AI | Exercício de DDL e DML. Use o schema de teste com as tabelas criadas.
-- O ID é único para cada execução e a sessão encerra a transação com ROLLBACK.

-- name: criar_tabela_temporaria
CREATE TEMPORARY TABLE ae_ai_sql_exercise (
    student_id VARCHAR(64) NOT NULL,
    purpose VARCHAR(160) NOT NULL,
    PRIMARY KEY (student_id)
) ENGINE=InnoDB DEFAULT CHARACTER SET=utf8mb4 COLLATE=utf8mb4_bin;

-- name: iniciar_transacao
START TRANSACTION;

-- name: selecionar_identificador
SET @demo_student = CONCAT('SQL-DEMO-', UUID());

-- name: inserir_aluno
INSERT INTO students (id, name) VALUES (@demo_student, 'Aluno de demonstração');

-- name: registrar_exercicio
INSERT INTO ae_ai_sql_exercise (student_id, purpose)
VALUES (@demo_student, 'Alterar e remover um aluno controlado');

-- name: atualizar_aluno
UPDATE students SET name = 'Aluno de demonstração atualizado' WHERE id = @demo_student;

-- name: conferir_atualizacao
SELECT s.id, s.name, e.purpose
FROM students AS s
INNER JOIN ae_ai_sql_exercise AS e ON e.student_id = s.id
WHERE s.id = @demo_student;

-- name: excluir_aluno
DELETE FROM students WHERE id = @demo_student;

-- name: conferir_exclusao
SELECT COUNT(*) AS restantes FROM students WHERE id = @demo_student;

-- name: preparar_reversao
INSERT INTO students (id, name) VALUES (@demo_student, 'Aluno para teste de reversão');

-- name: reverter_transacao
ROLLBACK;

-- name: conferir_reversao
SELECT COUNT(*) AS restantes FROM students WHERE id = @demo_student;

-- name: remover_tabela_temporaria
DROP TEMPORARY TABLE ae_ai_sql_exercise;
