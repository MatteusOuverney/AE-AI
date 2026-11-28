# Histórico de versões

## Em desenvolvimento

- MySQL 8.4 em Docker Compose, nove tabelas relacionais e carga transacional com reimportação idempotente.
- API REST, filtros combináveis e cadastros sem vínculo acadêmico com operações de criação, atualização e exclusão.
- Indicadores acadêmicos, dashboard interativo, consultas SQL e testes do fluxo.

## 0.1.0 — 2026-11-27

- Validação da estrutura, dos campos e dos vínculos acadêmicos do CSV.
- Registro de inconsistências por linha, descarte rastreável de duplicatas e conferência da nota geral pelos tópicos.
- Configuração do pacote Python com layout `src` e testes do ETL.

## 0.0.1 — 2026-11-27

- Estrutura inicial do projeto, ambiente Python e extração do CSV com Pandas.
- Leitura verificada no ambiente virtual com 1.440 registros e 16 colunas.
