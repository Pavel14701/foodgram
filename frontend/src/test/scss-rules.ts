import { readFileSync } from "node:fs";
import { readdirSync } from "node:fs";
import { resolve } from "node:path";
import { expect } from "vitest";

/**
 * Статические тесты стилей: в jsdom нет layout, поэтому .module.scss
 * читается как текст (паттерн: components/recipe-blocks/index.test.tsx).
 *
 * Хелпер разбирает исходник SCSS на дерево правил с балансировкой фигурных
 * скобок: top-level правила, вложенные правила (`&:hover`) и вложенные
 * `@media` (и top-level, и внутри правил). Комментарии вычищаются, чтобы
 * текст в комментариях не матчился как декларация.
 */

export interface ScssRule {
  /** Заголовок правила как в исходнике (для @media: её условие). */
  readonly selector: string;
  /** Тело между сбалансированными скобками, комментарии вычищены. */
  readonly body: string;
  /** Правила непосредственно внутри тела (в т.ч. вложенные @media). */
  readonly nested: readonly ScssRule[];
  /** true для узла `@media` (его условие лежит в selector). */
  readonly atMedia: boolean;
}

/** Убирает строчные и блочные комментарии, не трогая кавычки. */
function stripComments(source: string): string {
  let stripped = "";
  let index = 0;
  while (index < source.length) {
    const char = source[index] ?? "";
    const next = index + 1 < source.length ? (source[index + 1] ?? "") : "";
    if (char === "/" && next === "*") {
      const end = source.indexOf("*/", index + 2);
      const stop = end === -1 ? source.length : end + 2;
      stripped += source.slice(index, stop).replace(/[^\n]/g, " ");
      index = stop;
      continue;
    }
    if (char === "/" && next === "/") {
      const end = source.indexOf("\n", index);
      const stop = end === -1 ? source.length : end;
      stripped += source.slice(index, stop).replace(/[^\n]/g, " ");
      index = stop;
      continue;
    }
    if (char === '"' || char === "'") {
      const quote = char;
      stripped += char;
      index += 1;
      while (index < source.length) {
        const inner = source[index] ?? "";
        stripped += inner;
        index += 1;
        if (inner === "\\") {
          if (index < source.length) {
            stripped += source[index] ?? "";
            index += 1;
          }
          continue;
        }
        if (inner === quote) break;
      }
      continue;
    }
    stripped += char;
    index += 1;
  }
  return stripped;
}

/** Индекс закрывающей `}` для `text[openIndex] === "{"` (или -1). */
function matchingBrace(
  text: string,
  openIndex: number,
  limit: number,
): number {
  let depth = 1;
  for (let index = openIndex + 1; index < limit; index += 1) {
    const char = text[index];
    if (char === "{") depth += 1;
    else if (char === "}") {
      depth -= 1;
      if (depth === 0) return index;
    }
  }
  return -1;
}

/**
 * Заголовок правила без "хвоста" предыдущего текста: парсер считает
 * началом правила первый `{`, поэтому в заголовок попадают `@use`
 * перед первым правилом и декларации родителя перед вложенным правилом
 * (`width: 190px; ... &:focus`). Реальный селектор: текст после
 * последнего `;` (декларации всегда закрыты `;`, селекторы `;` не
 * содержат). Для `@media`-условий и обычных селекторов без `;`
 * возвращается весь заголовок.
 */
function cleanRuleHeader(header: string): string {
  const lastSemicolon = header.lastIndexOf(";");
  const clean =
    lastSemicolon === -1 ? header : header.slice(lastSemicolon + 1);
  return clean.trim();
}

function collectRules(text: string, from: number, to: number): ScssRule[] {
  const rules: ScssRule[] = [];
  let headerStart = from;
  let index = from;
  while (index < to) {
    const char = text[index];
    if (char === "{") {
      const selector = cleanRuleHeader(text.slice(headerStart, index));
      const close = matchingBrace(text, index, to);
      const bodyEnd = close === -1 ? to : close;
      rules.push({
        selector,
        body: text.slice(index + 1, bodyEnd),
        nested: collectRules(text, index + 1, bodyEnd),
        atMedia: selector.startsWith("@media"),
      });
      headerStart = bodyEnd + 1;
      index = headerStart;
      continue;
    }
    index += 1;
  }
  return rules;
}

/** Разбирает исходник SCSS (без комментариев) на top-level правила. */
export function parseScss(source: string): ScssRule[] {
  return collectRules(stripComments(source), 0, source.length);
}

/** Все правила дерева в порядке следования (@media-узлы пропускаются). */
export function flattenRules(rules: readonly ScssRule[]): ScssRule[] {
  const flat: ScssRule[] = [];
  for (const rule of rules) {
    if (!rule.atMedia) flat.push(rule);
    flat.push(...flattenRules(rule.nested));
  }
  return flat;
}

function selectorParts(header: string): string[] {
  return header
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/** Тела всех top-level правил с точным селектором (без @media-блоков). */
export function ruleBodies(source: string, selector: string): string[] {
  return parseScss(source)
    .filter(
      (rule) =>
        !rule.atMedia && selectorParts(rule.selector).includes(selector),
    )
    .map((rule) => rule.body);
}

/** Тело первого top-level правила ("": если селектора нет). */
export function ruleBody(source: string, selector: string): string {
  return ruleBodies(source, selector)[0] ?? "";
}

/**
 * Тела правил с точным селектором внутри top-level `@media`, чьё условие
 * содержит mediaSubstring (например "max-width: 660px").
 */
export function mediaBodies(
  source: string,
  mediaSubstring: string,
  selector: string,
): string[] {
  const found: string[] = [];
  for (const media of parseScss(source)) {
    if (!media.atMedia) continue;
    if (!media.selector.includes(mediaSubstring)) continue;
    for (const rule of media.nested) {
      if (rule.atMedia) continue;
      if (selectorParts(rule.selector).includes(selector)) {
        found.push(rule.body);
      }
    }
  }
  return found;
}

/** Тело первого правила из mediaBodies ("": если не найдено). */
export function mediaBody(
  source: string,
  mediaSubstring: string,
  selector: string,
): string {
  return mediaBodies(source, mediaSubstring, selector)[0] ?? "";
}

/**
 * Тело правила с селектором selector внутри тела родителя (на любой
 * глубине вложенности), например `.blockControl` внутри пилюли
 * `.blockControlsCorner`. "": если не найдено.
 */
export function ruleBodyWithin(parentBody: string, selector: string): string {
  const pattern = new RegExp(`${escapeRegExp(selector)}\\s*\\{`);
  const match = pattern.exec(parentBody);
  if (match === null) return "";
  const open = match.index + match[0].length - 1;
  const close = matchingBrace(parentBody, open, parentBody.length);
  return close === -1 ? "" : parentBody.slice(open + 1, close);
}

/**
 * Тело правила без вложенных блоков: остаются только собственные
 * декларации (заголовки вложенных правил и @media выкидываются вместе
 * с блоками: их декларации не считаются декларациями правила).
 */
export function directDeclarations(body: string): string {
  let decls = "";
  let chunkStart = 0;
  let index = 0;
  while (index < body.length) {
    const char = body[index];
    if (char === "{") {
      const close = matchingBrace(body, index, body.length);
      const stop = close === -1 ? body.length : close + 1;
      decls += " ";
      index = stop;
      chunkStart = index;
      continue;
    }
    if (char === ";" || char === "}") {
      decls += body.slice(chunkStart, index + 1);
      index += 1;
      chunkStart = index;
      continue;
    }
    index += 1;
  }
  decls += body.slice(chunkStart);
  return decls;
}

const quotePattern = /["']/g;

function normalizeText(text: string): string {
  return text
    .replace(quotePattern, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Значение декларации -> паттерн: пробелы схлопываются, кавычки сняты. */
function valuePattern(expected: string): string {
  return expected
    .replace(quotePattern, "")
    .trim()
    .split(/\s+/)
    .map((part) => escapeRegExp(part))
    .join("\\s*");
}

function declarationPattern(property: string, expected?: string): RegExp {
  const head = `(?:^|[;{}])\\s*${escapeRegExp(property)}\\s*:`;
  if (expected === undefined) return new RegExp(head);
  return new RegExp(`${head}\\s*${valuePattern(expected)}\\s*(?:[;}]|$)`);
}

/**
 * Есть ли в тексте декларация `property: expected` (или просто
 * `property:`, если expected не задан). Границы свойства строгие:
 * поиск "width" не матчит "max-width", значение - по границе `;`/`}`.
 */
export function hasDeclaration(
  body: string,
  property: string,
  expected?: string,
): boolean {
  return declarationPattern(property, expected).test(normalizeText(body));
}

function toBodyList(received: unknown): string[] {
  if (typeof received === "string") return [received];
  if (Array.isArray(received)) {
    const bodies: string[] = [];
    for (const entry of received) {
      if (typeof entry === "string") bodies.push(entry);
    }
    return bodies;
  }
  return [];
}

function previewText(received: unknown): string {
  const raw =
    typeof received === "string" ? received : JSON.stringify(received);
  return raw.length > 160 ? `${raw.slice(0, 160)}...` : raw;
}

declare module "vitest" {
  interface Assertion<R, T> {
    /**
     * string: тело содержит декларацию. string[]: ХОТЯ БЫ ОДНО тело
     * содержит (`.not` - ни одно). Значение опционально: проверка
     * только свойства.
     */
    toContainDeclaration: (property: string, expectedValue?: T) => R;
    /**
     * Для списка тел: КАЖДОЕ тело содержит декларацию («все вхождения»;
     * `.not` - хотя бы одно тело без неё).
     */
    eachToContainDeclaration: (property: string, expectedValue?: T) => R;
  }
}

interface MatcherResult {
  readonly pass: boolean;
  readonly message: () => string;
}

expect.extend({
  toContainDeclaration(
    received: unknown,
    property: string,
    expectedValue?: string,
  ): MatcherResult {
    const bodies = toBodyList(received);
    const matched = bodies.filter((entry) =>
      hasDeclaration(entry, property, expectedValue),
    );
    const pass = matched.length > 0;
    const declaration =
      expectedValue === undefined ? property : `${property}: ${expectedValue}`;
    return {
      pass,
      message: () =>
        `ожидаемая декларация «${declaration}» ${pass ? "не должна" : "должна"} встречаться в ${previewText(received)}`,
    };
  },
  eachToContainDeclaration(
    received: unknown,
    property: string,
    expectedValue?: string,
  ): MatcherResult {
    const bodies = toBodyList(received);
    const missing = bodies.filter(
      (entry) => !hasDeclaration(entry, property, expectedValue),
    );
    const pass = missing.length === 0;
    const declaration =
      expectedValue === undefined ? property : `${property}: ${expectedValue}`;
    return {
      pass,
      message: () =>
        `декларация «${declaration}» ${pass ? "не должна" : "должна"} быть во всех телах из ${previewText(received)}`,
    };
  },
});

/** Читает файл (SCSS-модуль или исходник) с вычищенными комментариями. */
export function readModule(relativePath: string): string {
  return stripComments(
    readFileSync(resolve(process.cwd(), relativePath), "utf8"),
  );
}

/**
 * Селектор правила с путём вложенности: `&` разворачивается в родителя,
 * остальное склеивается пробелом (`.text` -> `a` = ".text a").
 */
function fullSelectorPath(parentPath: string, selector: string): string {
  if (parentPath === "") return selector;
  if (selector.startsWith("&")) return `${parentPath}${selector.slice(1)}`;
  return `${parentPath} ${selector}`;
}

/**
 * Разрешён ли селектор allowlist'ом: совпадение по последнему звену пути
 * с учётом псевдоклассов (`.linkCard` матчит `.linkCard:hover`, `a` -
 * `.editorArea a` и `.editorArea a:hover`, но не `.editorArea`).
 */
function isSelectorAllowed(
  fullPath: string,
  allowlist: readonly string[],
): boolean {
  const lastSegment = fullPath.split(" ").at(-1) ?? "";
  return allowlist.some((pattern) => {
    if (lastSegment === pattern) return true;
    if (!lastSegment.startsWith(pattern)) return false;
    const next = lastSegment.slice(pattern.length, pattern.length + 1);
    return next === ":";
  });
}

/**
 * Нарушители цветовой конвенции: правила, в СОБСТВЕННЫХ декларациях
 * которых (вложенные правила проверяются отдельно) встречается синий
 * - `t.$color-accent` или его rgb-запись `rgba(74, 97, 221` - при том
 * что их селектор не в allowlist. Возвращает полные пути селекторов
 * (для сообщения об ошибке с именем нарушившего селектора).
 */
export function findAccentViolations(
  rules: readonly ScssRule[],
  allowlist: readonly string[],
  parentPath = "",
): string[] {
  const violations: string[] = [];
  for (const rule of rules) {
    if (rule.atMedia) {
      violations.push(
        ...findAccentViolations(rule.nested, allowlist, parentPath),
      );
      continue;
    }
    const fullPath = fullSelectorPath(parentPath, rule.selector);
    const direct = directDeclarations(rule.body);
    const hasBlue =
      direct.includes("t.$color-accent") ||
      direct.includes("rgba(74, 97, 221");
    if (hasBlue && !isSelectorAllowed(fullPath, allowlist)) {
      violations.push(fullPath);
    }
    violations.push(...findAccentViolations(rule.nested, allowlist, fullPath));
  }
  return violations;
}

/** Все *.module.scss под root (абсолютные пути, отсортированы). */
export function listScssModules(root: string): string[] {
  const found: string[] = [];
  for (const dirent of readdirSync(root, { withFileTypes: true })) {
    const entryPath = resolve(root, dirent.name);
    if (dirent.isDirectory()) {
      found.push(...listScssModules(entryPath));
    } else if (dirent.name.endsWith(".module.scss")) {
      found.push(entryPath);
    }
  }
  return found.sort();
}
