#!/usr/bin/env node
// Отслеживание окончания поддержки (EOL) тулчейна и зависимостей.
//
// Источники сигналов:
//  1. Версия Node против публичного графика LTS (endoflife.date/nodejs).
//  2. `npm outdated` — отставание мажорных версий (апстрим мог перестать
//     поддерживать текущую мажорную ветку).
//  3. `npm audit` — advisories типа "deprecated" и уязвимости.
//
// Запуск: `npm run deps:check` (сообщает и падает только на критичных
// ситуациях), `node scripts/check-support.mjs --strict` (падает на любом
// предупреждении — для CI).
import { spawnSync } from "node:child_process";

// Публичный график окончания поддержки LTS-веток Node.js (даты EOL).
export const NODE_LTS_EOL = {
  18: "2025-04-30",
  20: "2026-04-30",
  22: "2027-04-30",
  24: "2028-04-30",
};

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * Чистая функция оценки состояния поддержки.
 * @param {{
 *   today?: Date,
 *   nodeMajor?: number | null,
 *   outdated?: Array<{ name: string, current: string, latest: string }>,
 *   advisories?: Array<{ name: string, type: string, severity: string }>,
 * }} input
 * @returns {{ warnings: string[], errors: string[] }}
 */
export function evaluateSupport(input = {}) {
  const { today = new Date(), nodeMajor = null, outdated = [], advisories = [] } = input;
  const warnings = [];
  const errors = [];

  if (nodeMajor !== null) {
    const eolDate = NODE_LTS_EOL[nodeMajor];
    if (eolDate === undefined) {
      warnings.push(
        `Node.js ${String(nodeMajor)} отсутствует в графике поддержки (NODE_LTS_EOL в scripts/check-support.mjs) — проверьте релиз вручную.`,
      );
    } else {
      const daysLeft = Math.round(
        (new Date(eolDate).getTime() - today.getTime()) / DAY_MS,
      );
      if (daysLeft < 0) {
        errors.push(
          `Node.js ${String(nodeMajor)} прекратил поддержку ${eolDate} — обновите рантайм.`,
        );
      } else if (daysLeft <= 90) {
        warnings.push(
          `Node.js ${String(nodeMajor)} теряет поддержку через ${String(daysLeft)} дн. (${eolDate}) — запланируйте обновление.`,
        );
      }
    }
  }

  for (const entry of outdated) {
    const currentMajor = Number.parseInt(entry.current, 10);
    const latestMajor = Number.parseInt(entry.latest, 10);
    if (
      Number.isNaN(currentMajor) ||
      Number.isNaN(latestMajor) ||
      currentMajor >= latestMajor
    ) {
      continue;
    }
    warnings.push(
      `${entry.name}: ${entry.current} отстаёт от ${entry.latest} — мажорная ветка может быть вне поддержки апстрима.`,
    );
  }

  for (const advisory of advisories) {
    if (advisory.type === "deprecated") {
      warnings.push(
        `${advisory.name}: пакет объявлен deprecated (${advisory.severity}) — замените зависимость.`,
      );
    } else if (advisory.severity === "critical" || advisory.severity === "high") {
      errors.push(
        `${advisory.name}: уязвимость "${advisory.type}" (${advisory.severity}) — обновите зависимость.`,
      );
    }
  }

  return { warnings, errors };
}

function nodeMajorFromProcess() {
  const match = /^v(\d+)\./.exec(process.version);
  return match === null ? null : Number.parseInt(match[1], 10);
}

function runJson(command, args) {
  // args+shell:true вызывает DEP0190, поэтому на Windows собираем строку.
  const useShell = process.platform === "win32";
  const result = spawnSync(
    useShell ? [command, ...args].join(" ") : command,
    useShell ? [] : args,
    {
      encoding: "utf8",
      shell: useShell,
      cwd: new URL("..", import.meta.url).pathname.replace(/^\/(\w:)/, "$1"),
    },
  );
  if (result.status !== 0 && result.stdout.trim() === "") {
    return null;
  }
  try {
    return JSON.parse(result.stdout) ?? null;
  } catch {
    return null;
  }
}

function main() {
  const strict = process.argv.includes("--strict");
  const npm = process.platform === "win32" ? "npm.cmd" : "npm";

  const outdatedJson = runJson(npm, [
    "outdated",
    "--json",
  ]);
  const outdated = Object.entries(outdatedJson ?? {}).map(([name, info]) => ({
    name,
    current: String(info.current ?? ""),
    latest: String(info.latest ?? ""),
  }));

  const auditJson = runJson(npm, [
    "audit",
    "--json",
    "--omit=dev",
  ]);
  const advisories = Object.values(auditJson?.advisories ?? {}).map((a) => ({
    name: String(a.module_name ?? ""),
    type: "vulnerability",
    severity: String(a.severity ?? ""),
    title: String(a.title ?? ""),
  }));

  const { warnings, errors } = evaluateSupport({
    today: new Date(),
    nodeMajor: nodeMajorFromProcess(),
    outdated,
    advisories,
  });

  if (warnings.length === 0 && errors.length === 0) {
    console.log("deps:check — всё в рамках поддержки.");
    return;
  }
  for (const message of warnings) {
    console.warn(`[deps:check][предупреждение] ${message}`);
  }
  for (const message of errors) {
    console.error(`[deps:check][критично] ${message}`);
  }
  if (errors.length > 0 || strict) {
    process.exitCode = 1;
  }
}

const isDirectRun = process.argv[1]?.replace(/\\/g, "/").endsWith("check-support.mjs");
if (isDirectRun) {
  main();
}
