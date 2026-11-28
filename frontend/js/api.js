const base = "/api/v1/";

async function request(resource, filters, signal) {
  const url = new URL(base + resource, window.location.origin);
  url.search = filters.toString();
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    if (response.status === 503) {
      throw new Error("O banco de dados está indisponível no momento.");
    }
    if (response.status === 422) {
      throw new Error("Revise os filtros selecionados e o limiar crítico.");
    }
    throw new Error("A API retornou um erro ao consultar os dados.");
  }
  return response.json();
}

export function getFilters(filters, signal) {
  const options = new URLSearchParams(filters);
  options.delete("threshold");
  return request("filters", options, signal);
}

export function getAnalytics(filters, signal) {
  return request("analytics", filters, signal);
}
