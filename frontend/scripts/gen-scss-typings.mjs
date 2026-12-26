#!/usr/bin/env node
// Генератор типов для SCSS-модулей: заменяет typed-scss-modules,
// который несовместим с sass 2.x (удалён legacy JS API).
//
// Запуск: `npm run gen:scss` → `node scripts/gen-scss-typings.mjs [dir]`
// Для каждого `*.module.scss` пишет рядом `*.scss.d.ts` с ключами классов
// из скомпилированного CSS (формат совместим с прежними файлами).
import { compileAsync } from "sass";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const searchDir = process.argv[2] ?? "src";

/** Рекурсивно собирает все *.module.scss под корнем. */
function findModuleScss(dir) {
  const found = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === "dist") continue;
      found.push(...findModuleScss(full));
    } else if (entry.name.endsWith(".module.scss")) {
      found.push(full);
    }
  }
  return found;
}

/** Класс-селекторы из скомпилированного CSS. */
function extractClassNames(css) {
  const names = new Set();
  const pattern = /\.(-?[A-Za-z_][\w-]*)/g;
  let match = pattern.exec(css);
  while (match !== null) {
    names.add(match[1]);
    match = pattern.exec(css);
  }
  return [...names];
}

/** Валидный идентификатор TS? Иначе ключ берётся в кавычки. */
function isSafeKey(key) {
  return /^[A-Za-z_$][\w$]*$/.test(key);
}

function renderTypings(classNames) {
  const keys = [...classNames].sort().map((key) =>
    isSafeKey(key) ? `  ${key}: string;` : `  ${JSON.stringify(key)}: string;`,
  );
  return [
    "export type Styles = {",
    ...(keys.length > 0 ? keys : ["  [key: string]: string;"]),
    "};",
    "",
    "export type ClassNames = keyof Styles;",
    "",
    "declare const styles: Styles;",
    "",
    "export default styles;",
    "",
  ].join("\n");
}

const files = findModuleScss(join(rootDir, searchDir));
let changed = 0;
for (const file of files) {
  const compiled = await compileAsync(file, {
    loadPaths: [dirname(file), join(rootDir, searchDir)],
  });
  const typings = renderTypings(extractClassNames(compiled.css));
  const dtsFile = `${file}.d.ts`;
  let existing;
  try {
    existing = readFileSync(dtsFile, "utf8");
  } catch {
    existing = null;
  }
  if (existing !== typings) {
    writeFileSync(dtsFile, typings, "utf8");
    changed += 1;
  }
}
console.log(
  `gen:scss: ${String(files.length)} модулей, обновлено ${String(changed)}`,
);
