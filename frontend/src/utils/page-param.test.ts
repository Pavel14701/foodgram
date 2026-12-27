import { describe, expect, it } from "vitest";
import { readPageParam, writePageParam } from "./page-param";

describe("readPageParam", () => {
  it.each([
    ["", 1],
    ["?page=3", 3],
    ["?page=12", 12],
    ["?page=abc", 1],
    ["?page=0", 1],
    ["?page=-2", 1],
    ["?tags=завтрак&page=2", 2],
    ["?page=2&page=5", 2],
  ])("«%s» -> страница %s", (search, expected) => {
    expect(readPageParam(new URLSearchParams(search))).toBe(expected);
  });
});

describe("writePageParam", () => {
  it("страница 1: дефолт: параметр удаляется", () => {
    const params = new URLSearchParams("page=5&tags=завтрак");
    writePageParam(params, 1);
    expect(params.get("page")).toBeNull();
    expect(params.get("tags")).toBe("завтрак");
  });

  it("страница >1 пишется в параметр, прочие сохраняются", () => {
    const params = new URLSearchParams("tags=завтрак");
    writePageParam(params, 3);
    expect(params.get("page")).toBe("3");
    expect(params.get("tags")).toBe("завтрак");
  });
});
