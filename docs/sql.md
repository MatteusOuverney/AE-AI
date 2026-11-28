# Consultas SQL do AE-AI

Os scripts em `sql/` consultam o modelo acadêmico do MySQL e exercitam operações de escrita com um aluno criado para demonstração. A definição das tabelas da aplicação está nos [modelos SQLAlchemy](../src/ae_ai/models/__init__.py). Os comandos `SHOW CREATE TABLE` do primeiro script exibem as chaves primárias e estrangeiras, os índices e as restrições que o MySQL realmente instalou.

| Arquivo | Operações e finalidade |
|---|---|
| [01_read_only.sql](../sql/01_read_only.sql) | `SELECT`, `DISTINCT`, `INNER JOIN` e `LEFT JOIN`, períodos, desempenho por oferta e disciplina, médias e extremos, aproveitamento por tópico, tópicos críticos com `HAVING`, avaliações por matrícula e evolução a partir de um período observado. |
| [02_controlled_crud.sql](../sql/02_controlled_crud.sql) | `CREATE TEMPORARY TABLE`, `INSERT`, `UPDATE`, `DELETE` e `ROLLBACK`. Usa um identificador com UUID para o aluno de demonstração. A tabela temporária pertence à conexão e o script a remove ao terminar. |

## Como os indicadores são calculados

- **Desempenho geral.** A consulta calcula `100 × nota / máximo` para cada resultado geral antes de aplicar `AVG`, `MIN` ou `MAX`. A chave aluno × avaliação garante que a nota geral participe uma vez, mesmo com vários tópicos na avaliação.
- **Aproveitamento por tópico.** A consulta soma os pontos obtidos e divide pela soma dos pontos possíveis. O máximo vem de `assessment_topics`, na chave avaliação × tópico. O exemplo de tópicos críticos usa corte estrito abaixo de 60% antes de arredondar a saída.
- **Avaliações por aluno.** A consulta parte das matrículas. O `LEFT JOIN` preserva uma matrícula com zero resultados. O identificador da oferta diferencia turmas com o mesmo rótulo em disciplinas distintas.
- **Evolução.** O período `2026.2` corresponde ao CSV original. A cláusula `WHERE` seleciona o período e a ordenação usa a data da avaliação. Avaliações na mesma data continuam identificadas separadamente.

O backend usa SQLAlchemy para compor consultas com parâmetros, como o identificador de um estudante ou os filtros do dashboard. Os scripts mostram as junções e agregações em SQL explícito sobre as mesmas tabelas.

## Consultar o banco povoado

Execute o script a partir da raiz do repositório, após importar o dataset e com o serviço `mysql` em execução. Exemplo no Bash UCRT64.

```bash
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" exec mysql --default-character-set=utf8mb4 --user="$MYSQL_USER" --database="$MYSQL_DATABASE"' < sql/01_read_only.sql
```

O cliente `mysql` do próprio container lê as instruções da entrada padrão. O comando usa o usuário da aplicação e a configuração já disponibilizada ao serviço.

## Executar testes no schema isolado

Na primeira execução, o administrador do MySQL local pode abrir o cliente e criar o schema de teste. A concessão usa a conta da aplicação existente. Se `MYSQL_USER` foi alterado em `.env`, use o nome configurado na concessão.

```bash
docker compose exec mysql mysql --user=root --password
```

```sql
CREATE DATABASE IF NOT EXISTS ae_ai_test CHARACTER SET utf8mb4;
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES,
      CREATE TEMPORARY TABLES ON `ae\_ai\_test`.* TO 'ae_ai_app'@'%';
```

O teste exige um schema vazio, um nome `ae_ai_test` ou `ae_ai_test_<sufixo>` e um banco distinto de `MYSQL_DATABASE`. Ele usa as mesmas configurações de host, porta e usuário da aplicação. A fixture cria as tabelas, importa o CSV e remove as próprias tabelas ao final. A variável de ambiente deve ser definida no processo que executa Pytest.

```powershell
$env:AE_AI_TEST_DATABASE = 'ae_ai_test'
.\.venv\Scripts\python.exe -m pytest -m integration -q tests/test_mysql_integration.py
```

Para executar apenas o exercício de escrita, acrescente `-k controlled_crud_sql`. O teste lê e executa o arquivo SQL, verifica a atualização e confirma que a exclusão e a reversão deixam zero linhas para o identificador de demonstração. Com `AE_AI_TEST_DATABASE` ausente, esses testes são explicitamente pulados.

Referências do MySQL 8.4 sobre [tabelas temporárias](https://dev.mysql.com/doc/refman/8.4/en/create-temporary-table.html) e [concessão de privilégios](https://dev.mysql.com/doc/refman/8.4/en/grant.html).
