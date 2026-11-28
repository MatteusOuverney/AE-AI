# API REST

Base local `http://127.0.0.1:8000/api/v1`. O FastAPI serve a documentação interativa em `/docs` e o esquema em `/openapi.json`.

| Método | Rota relativa à base | Resposta |
| --- | --- | --- |
| GET | `/health` | Disponibilidade da API e resposta do MySQL |
| GET | `/students`, `/students/{id}` | Lista e detalhe de alunos |
| POST | `/students` | Cria um aluno, com status 201 e cabeçalho `Location` |
| PATCH | `/students/{id}` | Atualiza o nome de um aluno sem vínculo acadêmico |
| DELETE | `/students/{id}` | Exclui um aluno sem vínculo acadêmico, com status 204 |
| GET | `/classes`, `/classes/{id}` | Ofertas de turma por disciplina e período |
| GET | `/subjects`, `/subjects/{id}` | Disciplinas |
| GET | `/assessments`, `/assessments/{id}` | Avaliações, datas e máximos |
| GET | `/topics`, `/topics/{id}` | Tópicos por disciplina |
| GET | `/results` | Notas gerais no recorte selecionado |
| GET | `/results/{student_id}/{assessment_id}` | Nota geral e detalhes por tópico |
| GET | `/filters` | Opções compatíveis com as demais seleções |
| GET | `/analytics` | Indicadores, distribuição, evolução, mapa de calor e dificuldades |

Listas de recursos e resultados aceitam `limit` (1 a 200, padrão 100) e `offset` (a partir de zero). Os resultados, filtros e indicadores aceitam `period`, `subject_id`, `class_id`, `student_id`, `assessment_id` e `topic_id`. Com filtro por tópico, os resultados gerais são limitados às avaliações daquele aluno em que o tópico aparece. O parâmetro `threshold` dos indicadores define o corte de dificuldade entre 0 e 100, com padrão 60.

Uma requisição passa pelo schema Pydantic e pela rota, que usa uma sessão SQLAlchemy para consultar o MySQL. A resposta serializa os campos previstos no OpenAPI. Entradas inválidas retornam 422, recursos ausentes retornam 404, conflitos de cadastro retornam 409 e indisponibilidade do MySQL retorna 503.

Exemplos para PowerShell, com a API em execução:

```powershell
$base = 'http://127.0.0.1:8000/api/v1'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/results?period=2026.2&limit=5"
Invoke-RestMethod "$base/filters"
Invoke-RestMethod "$base/analytics?period=2026.2&threshold=65"

$id = "DEMO-$([guid]::NewGuid().ToString('N'))"
$student = @{ id = $id; name = 'Cadastro de demonstração' } | ConvertTo-Json
$update = @{ name = 'Cadastro atualizado' } | ConvertTo-Json
Invoke-RestMethod "$base/students" -Method Post -ContentType 'application/json' -Body $student
Invoke-RestMethod "$base/students/$id" -Method Patch -ContentType 'application/json' -Body $update
Invoke-RestMethod "$base/students/$id" -Method Delete
```
