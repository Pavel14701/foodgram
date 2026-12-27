/**
 * Фейковый tippy для тестов: настоящий не работает в jsdom
 * (cjs-interop без __esModule + геометрия popper). Подключается
 * алиасом test.alias в vite.config только на время тестов.
 *
 * Состояния инстансов пишутся в globalThis.__tippyStates -
 * тесты булбла читают последний элемент (последний tippy-инстанс).
 */
export interface FakeTippyState {
  isVisible: boolean;
}
const registry: FakeTippyState[] = [];
const globalWithRegistry = globalThis as {
  __tippyStates?: FakeTippyState[];
};
globalWithRegistry.__tippyStates = registry;

export function tippy(): {
  state: FakeTippyState;
  popper: HTMLElement;
  show: () => void;
  hide: () => void;
  destroy: () => undefined;
  unmount: () => undefined;
  setProps: () => undefined;
  disable: () => undefined;
  enable: () => undefined;
} {
  const state: FakeTippyState = { isVisible: false };
  registry.push(state);
  return {
    state,
    popper: document.createElement("div"),
    show: (): void => {
      state.isVisible = true;
    },
    hide: (): void => {
      state.isVisible = false;
    },
    destroy: (): undefined => undefined,
    unmount: (): undefined => undefined,
    setProps: (): undefined => undefined,
    disable: (): undefined => undefined,
    enable: (): undefined => undefined,
  };
}

export default tippy;
export const roundArrow = "";
export function inlinePositioning(): undefined {
  return undefined;
}
export function sticky(): undefined {
  return undefined;
}
