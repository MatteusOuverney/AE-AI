-- AE-AI | Consultas acadêmicas de leitura.
-- Execute no schema preenchido. A definição das tabelas é mantida no SQLAlchemy.

-- name: modelo_resultados
SHOW CREATE TABLE assessment_results;

-- name: modelo_topicos
SHOW CREATE TABLE topic_results;

-- name: periodos
SELECT DISTINCT period
FROM class_offerings
ORDER BY period;

-- name: desempenho_por_oferta
-- Cada resultado geral participa uma vez. Uma oferta sem resultados permanece na saída.
SELECT
    c.id AS oferta_id,
    c.label AS turma,
    c.period AS periodo,
    d.name AS disciplina,
    COUNT(r.assessment_id) AS resultados,
    ROUND(AVG(100 * r.score / a.max_score), 2) AS media_pct,
    ROUND(MIN(100 * r.score / a.max_score), 2) AS minimo_pct,
    ROUND(MAX(100 * r.score / a.max_score), 2) AS maximo_pct
FROM class_offerings AS c
INNER JOIN subjects AS d ON d.id = c.subject_id
LEFT JOIN assessments AS a ON a.class_id = c.id
LEFT JOIN assessment_results AS r ON r.assessment_id = a.id AND r.class_id = c.id
GROUP BY c.id, c.label, c.period, d.name
ORDER BY media_pct DESC, oferta_id;

-- name: desempenho_por_disciplina
SELECT
    d.id AS disciplina_id,
    d.name AS disciplina,
    COUNT(DISTINCT r.student_id) AS alunos,
    COUNT(*) AS resultados,
    ROUND(AVG(100 * r.score / a.max_score), 2) AS media_pct
FROM assessment_results AS r
INNER JOIN assessments AS a ON a.id = r.assessment_id
INNER JOIN subjects AS d ON d.id = a.subject_id
GROUP BY d.id, d.name
ORDER BY media_pct, disciplina_id;

-- name: aproveitamento_por_topico
-- O denominador usa o máximo do tópico na avaliação que gerou cada resultado.
SELECT
    t.id AS topico_id,
    t.label AS topico,
    d.name AS disciplina,
    COUNT(*) AS resultados,
    SUM(r.score) AS pontos_obtidos,
    SUM(item.max_score) AS pontos_possiveis,
    ROUND(100 * SUM(r.score) / SUM(item.max_score), 2) AS aproveitamento_pct
FROM topic_results AS r
INNER JOIN assessment_topics AS item
    ON item.assessment_id = r.assessment_id AND item.topic_id = r.topic_id
INNER JOIN topics AS t ON t.id = r.topic_id
INNER JOIN subjects AS d ON d.id = t.subject_id
GROUP BY t.id, t.label, d.name
ORDER BY aproveitamento_pct, topico_id;

-- name: topicos_criticos
-- O exemplo usa o corte de 60 por cento. A comparação ocorre antes do arredondamento.
SELECT
    t.id AS topico_id,
    t.label AS topico,
    COUNT(*) AS resultados,
    ROUND(100 * SUM(r.score) / SUM(item.max_score), 2) AS aproveitamento_pct
FROM topic_results AS r
INNER JOIN assessment_topics AS item
    ON item.assessment_id = r.assessment_id AND item.topic_id = r.topic_id
INNER JOIN topics AS t ON t.id = r.topic_id
GROUP BY t.id, t.label
HAVING 100 * SUM(r.score) < 60 * SUM(item.max_score)
ORDER BY aproveitamento_pct, topico_id;

-- name: avaliacoes_por_aluno
SELECT
    s.id AS aluno_id,
    s.name AS aluno,
    c.id AS oferta_id,
    c.label AS turma,
    c.period AS periodo,
    d.name AS disciplina,
    COUNT(DISTINCT r.assessment_id) AS avaliacoes_com_resultado
FROM students AS s
INNER JOIN enrollments AS e ON e.student_id = s.id
INNER JOIN class_offerings AS c ON c.id = e.class_id
INNER JOIN subjects AS d ON d.id = c.subject_id
LEFT JOIN assessment_results AS r ON r.student_id = e.student_id AND r.class_id = e.class_id
GROUP BY s.id, s.name, c.id, c.label, c.period, d.name
ORDER BY aluno_id, oferta_id;

-- name: evolucao
-- Cada linha identifica uma avaliação e a sua oferta, inclusive se duas avaliações tiverem a mesma data.
SELECT
    a.held_on AS data_avaliacao,
    a.id AS avaliacao_id,
    a.label AS avaliacao,
    c.id AS oferta_id,
    c.period AS periodo,
    COUNT(r.student_id) AS resultados,
    ROUND(AVG(100 * r.score / a.max_score), 2) AS media_pct
FROM assessments AS a
INNER JOIN class_offerings AS c ON c.id = a.class_id
LEFT JOIN assessment_results AS r ON r.assessment_id = a.id AND r.class_id = c.id
WHERE c.period = '2026.2'
GROUP BY a.held_on, a.id, a.label, c.id, c.period
ORDER BY data_avaliacao, avaliacao_id;
