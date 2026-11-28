# AE-AI · Adaptive Education AI

Versão local 1.0.0.

Aplicação local para professores explorarem o desempenho acadêmico. O dashboard cruza resultados de alunos, turmas, disciplinas, avaliações e tópicos para mostrar onde o aproveitamento observado é menor.

```text
CSV → validação em Python/Pandas → MySQL no Docker
       → SQLAlchemy e indicadores → FastAPI/JSON → dashboard no navegador
```

O MVP oferece importação transacional, API REST com OpenAPI, gráficos Chart.js, mapa de calor e filtros combináveis. O CSV de referência usa alunos identificados por aliases simulados. O projeto usa Python, Pandas, MySQL 8.4 LTS, Docker Compose, SQLAlchemy, PyMySQL, FastAPI, Pydantic, Uvicorn e Pytest. HTML, CSS e JavaScript são servidos pelo FastAPI e o navegador consulta a API pela mesma origem.

## Executar no Windows

Pré-requisitos: Python 3.13, Git e um Docker Desktop em execução com contêineres Linux e o comando `docker compose`. No Windows, o Docker Desktop pode usar o backend WSL 2. [Instalação do Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)

Na raiz do repositório, use PowerShell:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
```

Crie o ambiente virtual e o `.env` apenas na primeira execução. Edite o `.env` e configure valores fortes e distintos para `MYSQL_PASSWORD` e `MYSQL_ROOT_PASSWORD`. Por padrão, a API usa o usuário dedicado `ae_ai_app` e o banco `ae_ai`. Se a porta 3306 estiver ocupada, ajuste `MYSQL_PORT`. O MySQL fica vinculado a `127.0.0.1`.

```powershell
docker compose config --quiet
docker compose up -d --wait
docker compose ps
.\.venv\Scripts\python.exe -m ae_ai.etl.load
.\.venv\Scripts\python.exe -m uvicorn ae_ai.api.main:app --host 127.0.0.1 --port 8000
```

No Bash UCRT64, use `cp .env.example .env` na configuração inicial e `./.venv/Scripts/python.exe` nos comandos Python. A instalação editável resolve as importações no layout `src`. Execute o servidor a partir da raiz para ler o `.env`.

- Dashboard em [127.0.0.1:8000](http://127.0.0.1:8000/).
- Swagger em [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
- Verificação de saúde em [127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health).

Altere `--port` no Uvicorn se necessário e use a mesma porta no navegador. Para encerrar, pressione Ctrl+C no servidor Python e execute `docker compose stop`. O volume `mysql_data` preserva os dados. Alterar as variáveis de inicialização em um `.env` existente requer atualizar as respectivas contas no MySQL já inicializado.

## Importação e uso

O extrator preserva o arquivo bruto. O transformador verifica estrutura, valores obrigatórios, relação entre entidades e coerência das notas. A importação grava um relatório em `data/processed/import-report.json`, com a posição dos registros rejeitados e os respectivos motivos. Por padrão, qualquer rejeição interrompe a carga. Use `--allow-rejected` para importar as linhas que passaram em todas as regras. Para outro CSV do mesmo formato, informe `--source`.

A nota geral de cada aluno e avaliação participa uma vez de cada agregação. O aproveitamento por tópico pondera as notas máximas. O corte inicial de dificuldade é 60%, e a API aceita outro corte por requisição. No dashboard, selecione uma disciplina e uma turma para reduzir as opções de aluno e investigar os tópicos com menor aproveitamento.

No CSV de referência, o dashboard mostra 30 alunos, 8 ofertas de turma, 24 avaliações e média geral de 69,04%. A importação registra 360 resultados gerais e 1.440 resultados por tópico. Ao importar o mesmo arquivo novamente, nenhuma linha adicional é inserida.

![Dashboard AE-AI com os indicadores do conjunto de dados de referência](docs/dashboard.jpg)

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Os testes de integração usam o MySQL de um schema local e dedicado. Provisione o schema de teste e defina `AE_AI_TEST_DATABASE` conforme a [documentação de SQL](docs/sql.md). Sem essa configuração, o Pytest indica os casos de integração pulados.

## Estrutura

```text
data/raw/             CSV de referência
src/ae_ai/etl/        Extração, transformação e carga
src/ae_ai/database/   Configuração do MySQL e sessões
src/ae_ai/models/     Esquema relacional
src/ae_ai/services/   Seleções acadêmicas e operações de cadastro
src/ae_ai/analytics/  Indicadores de desempenho
src/ae_ai/api/        Rotas e schemas da API
frontend/             HTML, CSS, JavaScript e Chart.js
sql/                  Consultas e exercício transacional
tests/                Testes unitários e de integração
docs/                 Documentação técnica pública
```

Consulte o [modelo relacional](docs/database.md), as [consultas SQL](docs/sql.md), a [referência da API](docs/api.md), as [regras de cálculo](docs/analytics.md) e o [histórico](CHANGELOG.md).

## Limitações e continuidade

O MVP se destina ao uso local com dados simulados. Os recortes mostram resultados observados, sem inferir causas pedagógicas. Uma implantação para dados reais exige controles de acesso e proteção dos dados. As funcionalidades de inteligência artificial estão reservadas para uma etapa futura.

A concepção, a estrutura inicial e a primeira versão do extrator foram desenvolvidas manualmente pelo autor. A continuidade do MVP foi implementada com assistência do Codex.
