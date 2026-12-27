/**
 * Страница списка из URL (?page=N): целое >=1, иначе 1.
 * Списки держат состояние в URL: переживают refresh и "назад".
 */
export function readPageParam(params: URLSearchParams): number {
  const raw = params.get("page");
  if (raw === null) {
    return 1;
  }
  const parsed = Number.parseInt(raw, 10);
  return Number.isNaN(parsed) || parsed < 1 ? 1 : parsed;
}

/**
 * Запись страницы в параметры: 1: дефолт, параметр не пишем.
 * Мутирует переданный объект (перед вызовом: new URLSearchParams(...)).
 */
export function writePageParam(params: URLSearchParams, page: number): void {
  if (page <= 1) {
    params.delete("page");
  } else {
    params.set("page", String(page));
  }
}
