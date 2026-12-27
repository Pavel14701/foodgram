import * as jestDomMatchers from "@testing-library/jest-dom/matchers";
import { cleanup } from "@testing-library/react";
import { afterEach, expect } from "vitest";

// Типы матчеров для TS (augmentation vitest.Assertion).
import "@testing-library/jest-dom/vitest";

// Явная регистрация: в этой версии jest-dom путь "/vitest" расширяет
// не тот экземпляр expect, поэтому матчеры добавляем вручную.
expect.extend(jestDomMatchers);

// Автоочистка RTL включается только при vitest globals: у нас явные импорты.
afterEach(() => {
  cleanup();
});

// jsdom не реализует Range/Element.getClientRects|getBoundingClientRect,
// а ProseMirror (TipTap) вызывает их при каждом обновлении редактора
// (scrollToSelection). Пустые прямоугольники достаточно для тестов.
const stubRectList = (): DOMRectList =>
  ({
    length: 0,
    // eslint-disable-next-line id-denylist -- контракт DOMRectList.item
    item: (): DOMRect | null => null,
  }) as unknown as DOMRectList;
const stubRect = (): DOMRect => ({
  x: 0,
  y: 0,
  top: 0,
  bottom: 0,
  left: 0,
  right: 0,
  width: 0,
  height: 0,
  toJSON: () => ({}),
});
interface RectHost {
  getClientRects?: () => DOMRectList;
  getBoundingClientRect?: () => DOMRect;
}
for (const prototype of [Range.prototype, Element.prototype]) {
  const host = prototype as unknown as RectHost;
  if (typeof host.getClientRects !== "function") {
    host.getClientRects = stubRectList;
  }
  if (typeof host.getBoundingClientRect !== "function") {
    host.getBoundingClientRect = stubRect;
  }
}

// document.elementFromPoint нужен ProseMirror при клике по редактору
// (posAtCoords); jsdom его не реализует.
const docWithHit = document as Document & {
  elementFromPoint?: (x: number, y: number) => Element | null;
};
if (typeof docWithHit.elementFromPoint !== "function") {
  docWithHit.elementFromPoint = () => null;
}

// scrollIntoView (скролл к незаполненному месту в форме) в jsdom нет.
if (typeof Element.prototype.scrollIntoView !== "function") {
  Element.prototype.scrollIntoView = function scrollIntoView(): void {
    // no-op: геометрии в jsdom нет
  };
}

// ResizeObserver (показ тултипа react-tooltip через floating-ui autoUpdate -
// клик по кнопке "в избранное") в jsdom нет; колбэк в тестах не нужен: no-op.
if (typeof globalThis.ResizeObserver !== "function") {
  globalThis.ResizeObserver = class ResizeObserverStub {
    observe(): void {
      // no-op: наблюдение за размером в тестах не используется
    }
    unobserve(): void {
      // no-op
    }
    disconnect(): void {
      // no-op
    }
  };
}
