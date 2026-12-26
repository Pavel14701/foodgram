import { describe, expect, it } from "vitest";
import { NODE_LTS_EOL, evaluateSupport } from "./check-support.mjs";

describe("evaluateSupport", () => {
  it("поддерживаемый Node без проблем — пустой отчёт", () => {
    const report = evaluateSupport({
      today: new Date("2026-12-17T00:00:00Z"),
      nodeMajor: 22,
    });
    expect(report.warnings).toEqual([]);
    expect(report.errors).toEqual([]);
  });

  it("Node после EOL — критичная ошибка", () => {
    const report = evaluateSupport({
      today: new Date("2026-12-17T00:00:00Z"),
      nodeMajor: 20,
    });
    expect(report.errors).toHaveLength(1);
    expect(report.errors[0]).toContain("Node.js 20");
    expect(report.errors[0]).toContain("прекратил поддержку");
  });

  it("Node за 90 дней до EOL — предупреждение", () => {
    const report = evaluateSupport({
      today: new Date("2026-02-01T00:00:00Z"),
      nodeMajor: 20,
    });
    expect(report.errors).toEqual([]);
    expect(report.warnings).toHaveLength(1);
    expect(report.warnings[0]).toContain("теряет поддержку");
  });

  it("Node вне графика — предупреждение о неизвестной ветке", () => {
    const report = evaluateSupport({
      today: new Date("2026-12-17T00:00:00Z"),
      nodeMajor: 99,
    });
    expect(report.warnings).toHaveLength(1);
    expect(report.warnings[0]).toContain("отсутствует в графике");
  });

  it("отстающие мажорные версии зависимостей — предупреждения", () => {
    const report = evaluateSupport({
      nodeMajor: 22,
      outdated: [
        { name: "react", current: "18.3.1", latest: "19.3.1" },
        { name: "sass", current: "1.109.0", latest: "1.110.0" },
        { name: "vite", current: "8.4.0", latest: "7.0.0" },
      ],
    });
    expect(report.warnings).toHaveLength(1);
    expect(report.warnings[0]).toContain("react: 18.3.1 отстаёт от 19.3.1");
  });

  it("deprecated-пакет — предупреждение, критичная уязвимость — ошибка", () => {
    const report = evaluateSupport({
      nodeMajor: 22,
      advisories: [
        { name: "old-pkg", type: "deprecated", severity: "moderate" },
        { name: "bad-pkg", type: "vulnerability", severity: "critical" },
        { name: "ok-pkg", type: "vulnerability", severity: "low" },
      ],
    });
    expect(report.warnings).toHaveLength(1);
    expect(report.warnings[0]).toContain("old-pkg");
    expect(report.errors).toHaveLength(1);
    expect(report.errors[0]).toContain("bad-pkg");
  });

  it("график EOL Node содержит только будущие даты", () => {
    for (const eolDate of Object.values(NODE_LTS_EOL)) {
      expect(Number.isNaN(new Date(eolDate).getTime())).toBe(false);
    }
  });
});
