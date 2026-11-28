# Indicadores acadêmicos

O endpoint `GET /api/v1/analytics` calcula os indicadores a partir dos resultados no MySQL. O parâmetro `threshold` aceita valores de 0 a 100 e tem padrão de 60%. O corte influencia as listas `critical_students` e `critical_topics`. Os demais indicadores mantêm os valores do recorte selecionado.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/analytics?period=2026.2&threshold=65'
```

É possível combinar `period`, `subject_id`, `class_id`, `student_id`, `assessment_id` e `topic_id`. Para escolher identificadores, use [`GET /api/v1/filters`](api.md). Ao selecionar um tópico, o indicador geral inclui cada resultado das avaliações que registraram aquele tópico uma única vez. Os indicadores por tópico e o mapa de calor incluem as linhas do tópico selecionado.

| Campo | Cálculo |
| --- | --- |
| `summary` | Contagens distintas de alunos, ofertas de turma e avaliações, quantidade de resultados gerais e média dos percentuais gerais. Cada percentual é `100 × nota geral / máximo da avaliação`. |
| `students`, `classes`, `subjects` | Média aritmética dos percentuais gerais agrupados por aluno, oferta de turma ou disciplina. Cada resultado tem o mesmo peso dentro do grupo. |
| `topics`, `heatmap` | `100 × soma dos pontos obtidos / soma dos pontos possíveis`, por tópico ou por célula oferta × tópico. O máximo corresponde ao tópico na avaliação em que foi aplicado. Cada célula indica se o valor está abaixo do limiar antes do arredondamento. |
| `critical_students`, `critical_topics` | Grupos com aproveitamento estritamente abaixo do limiar, avaliados antes do arredondamento de exibição. |
| `distribution` | Contagem de resultados gerais nas faixas `[0, 20)`, `[20, 40)`, `[40, 60)`, `[60, 80)` e `[80, 100]`. |
| `evolution` | Média dos percentuais gerais de cada avaliação, ordenada pela data. Avaliações na mesma data continuam identificadas individualmente. |

Os percentuais exibidos são arredondados para duas casas decimais e o `count` indica quantos resultados contribuíram para o item. As listas de alunos, ofertas, disciplinas e tópicos começam pelos menores aproveitamentos. Um recorte vazio retorna contagens zeradas, média geral `null`, faixas com zero ocorrências e listas sem itens.

No CSV de referência, a conferência independente identificou 360 resultados gerais com média de 69,036111…%. Sob o corte de 60%, seis alunos e dez tópicos ficaram abaixo do limiar. O tópico `SIN-TOP-07` contém 114,6 pontos obtidos em 150 possíveis, com aproveitamento de 76,4%.

Os indicadores descrevem o desempenho observado nas avaliações e ajudam a localizar itens para revisão pedagógica. O aproveitamento reflete o conjunto de resultados no recorte selecionado.
