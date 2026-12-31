import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  directDeclarations,
  findAccentViolations,
  flattenRules,
  hasDeclaration,
  listScssModules,
  mediaBody,
  parseScss,
  readModule,
  ruleBody,
  ruleBodyWithin,
  ruleBodies,
} from "./scss-rules";

/**
 * Проверки вёрстки, поломавшейся в прошлых волнах (баги №11-15 из
 * скилла foodgram-frontend). В jsdom нет layout, поэтому проверяется
 * исходник .module.scss как текст. Значения: эталоны из разделов 5 и 6 скилла.
 *
 * Часть ассертов перенесена из components/recipe-blocks/index.test.tsx
 * (стили блоков статьи), чтобы статические проверки жили в одном месте.
 */

const CARD_MODULE = "src/components/card.module.scss";
const SINGLE_CARD_MODULE = "src/pages/single-card/single-card.module.scss";
const BLOCKS_MODULE = "src/components/recipe-blocks/recipe-blocks.module.scss";
const TEXT_EDITOR_MODULE =
  "src/components/recipe-text-editor/recipe-text-editor.module.scss";
const EMAIL_STATUS_MODULE = "src/pages/email-status.module.scss";

/**
 * Стиль страницы редактора собран из частей: recipe.module.scss только
 * подключает их через @use в исходном порядке правил. Проверки читают
 * конкатенацию частей: тот же набор правил, что раньше в одном файле.
 */
const RECIPE_PARTIALS = [
  "src/pages/recipe/_form.scss",
  "src/pages/recipe/_ingredients.scss",
  "src/pages/recipe/_blocks.scss",
  "src/pages/recipe/_gallery-editor.scss",
  "src/pages/recipe/_preview.scss",
  "src/pages/recipe/_tags.scss",
];

function readRecipeModule(): string {
  return RECIPE_PARTIALS.map((path) => readModule(path)).join("\n");
}

/** Полные строчные // -комментарии из TSX-исходника. */
function stripLineComments(source: string): string {
  return source.replace(/^ *\/\/.*$/gm, "");
}

/**
 * Исходники формы рецепта: сам компонент, разделы (теги, ингредиенты,
 * блоки, предпросмотр) и общие константы, вынесенные из него. Проверки
 * читают конкатенацию: разметка та же, что раньше в одном файле index.tsx.
 */
const FORM_SOURCES = [
  "src/components/recipe-form/index.tsx",
  "src/components/recipe-form/shared.ts",
  "src/components/recipe-form/tags-section.tsx",
  "src/components/recipe-form/ingredients-section.tsx",
  "src/components/recipe-form/blocks-editor.tsx",
  "src/components/recipe-form/block-body.tsx",
  "src/components/recipe-form/preview-overlay.tsx",
];

function readFormSource(): string {
  return stripLineComments(
    FORM_SOURCES.map((path) =>
      readFileSync(resolve(process.cwd(), path), "utf8"),
    ).join("\n"),
  );
}

describe("Баг №11: пагинация: компактный ряд, клетки вплотную", () => {
  const source = readModule(CARD_MODULE);

  it("клетка номера: hit-зона 36x44 наращивается padding, без margin", () => {
    const direct = directDeclarations(ruleBody(source, ".paginationItem"));
    expect(direct).toContainDeclaration("min-width", "36px");
    expect(direct).toContainDeclaration("height", "44px");
    expect(direct).toContainDeclaration("padding", "0 6px");
    expect(direct).not.toContainDeclaration("margin-right");
    expect(direct).not.toContainDeclaration("margin-left");
  });

  it("многоточие: узкая клетка 20px", () => {
    expect(ruleBody(source, ".paginationDots")).toContainDeclaration(
      "min-width",
      "20px",
    );
  });

  it("стрелки: 8px отступ к ряду номеров, не 24px", () => {
    const left = directDeclarations(ruleBody(source, ".arrowLeft"));
    const right = directDeclarations(ruleBody(source, ".arrowRight"));
    expect(left).toContainDeclaration("margin-right", "8px");
    expect(right).toContainDeclaration("margin-left", "8px");
    expect(left).not.toContainDeclaration("margin-right", "24px");
    expect(right).not.toContainDeclaration("margin-left", "24px");
  });

  it("мобильный откат <=660px: клетка 23/30/40, стрелка 40px", () => {
    const media = "max-width: 660px";
    const cell = directDeclarations(
      mediaBody(source, media, ".paginationItem"),
    );
    expect(cell).toContainDeclaration("font-size", "23px");
    expect(cell).toContainDeclaration("min-width", "30px");
    expect(cell).toContainDeclaration("height", "40px");
    const arrow = directDeclarations(mediaBody(source, media, ".arrow"));
    expect(arrow).toContainDeclaration("height", "40px");
  });
});

describe("Баг №13: у рядов кнопок есть зазор, кнопки не склеены", () => {
  const recipe = readRecipeModule();
  const card = readModule(CARD_MODULE);
  const singleCard = readModule(SINGLE_CARD_MODULE);

  it("обязательные ряды редактора рецепта содержат gap", () => {
    expect(ruleBody(recipe, ".actions")).toContainDeclaration("gap", "16px");
    expect(ruleBody(recipe, ".previewActions")).toContainDeclaration(
      "gap",
      "16px",
    );
    expect(ruleBody(recipe, ".variationActions")).toContainDeclaration(
      "gap",
      "16px",
    );
    expect(ruleBody(recipe, ".blockFileRow")).toContainDeclaration(
      "gap",
      "12px",
    );
    expect(ruleBody(recipe, ".blocksAddRow")).toContainDeclaration(
      "gap",
      "12px",
    );
    expect(ruleBody(recipe, ".blockLayoutToggle")).toContainDeclaration(
      "gap",
      "2px",
    );
    expect(ruleBody(recipe, ".blocksList")).toContainDeclaration(
      "gap",
      "24px",
    );
  });

  it("ряды карточки и страницы рецепта: каждый со своим зазором", () => {
    // два элемента по краям: gap не нужен (правило из раздела 5 скилла)
    expect(ruleBody(card, ".card__controls")).toContainDeclaration(
      "justify-content",
      "space-between",
    );
    // клетки пагинации вплотную (gap 0), зазор только на переносе рядов
    expect(ruleBody(card, ".pagination")).toContainDeclaration(
      "row-gap",
      "8px",
    );
    expect(ruleBody(singleCard, ".single-card__buttons")).toContainDeclaration(
      "gap",
      "16px",
    );
    expect(ruleBody(singleCard, ".btnsBox")).toContainDeclaration(
      "gap",
      "20px",
    );
    expect(
      ruleBody(singleCard, ".single-card__extra-info"),
    ).toContainDeclaration("gap", "16px");
  });

  it("эвристика по всем module.scss: flex-ряд кнопок имеет gap или space-between", () => {
    const rowPattern = /actions|buttons|controls|btns/i;
    // Задокументированные исключения: не горизонтальные ряды кнопок.
    // .account:hover .accountControls: вертикальное меню, column задан
    // в базовом .accountControls. .buttonSubscribe: одиночная кнопка
    // с иконкой (матчится /buttons/i по "buttonS"ubscribe).
    const exempted = new Set([
      ".account:hover .accountControls",
      ".buttonSubscribe",
    ]);
    const violations: string[] = [];
    // Части recipe.module.scss не *.module.scss: обходим их вместе с
    // модулями, чтобы эвристика по-прежнему видела ряды редактора рецепта.
    const sources = [
      ...listScssModules(resolve(process.cwd(), "src")),
      ...RECIPE_PARTIALS,
    ];
    for (const modulePath of sources) {
      const moduleSource = readModule(modulePath);
      for (const rule of flattenRules(parseScss(moduleSource))) {
        const direct = directDeclarations(rule.body);
        if (!hasDeclaration(direct, "display", "flex")) continue;
        if (hasDeclaration(direct, "flex-direction", "column")) continue;
        if (!rowPattern.test(rule.selector)) continue;
        if (exempted.has(rule.selector)) continue;
        const separated =
          hasDeclaration(direct, "gap") ||
          hasDeclaration(direct, "justify-content", "space-between");
        if (!separated) violations.push(`${modulePath} -> ${rule.selector}`);
      }
    }
    expect(violations).toEqual([]);
  });

  it("легаси-исключения эвристики зафиксированы явно", () => {
    const popup = readModule("src/components/popup/popup.module.scss");
    const account = readModule("src/components/account/account.module.scss");
    const pages = readModule("src/pages/pages.module.scss");
    // попап чинен под баг №13: зазор: gap, не margin-last-child
    expect(ruleBody(popup, ".popup__buttons")).toContainDeclaration(
      "gap",
      "8px",
    );
    expect(ruleBody(popup, ".popup__button")).not.toContainDeclaration(
      "margin-left",
    );
    // вертикальное меню аккаунта: column в базовом правиле
    expect(ruleBody(account, ".accountControls")).toContainDeclaration(
      "flex-direction",
      "column",
    );
    // одиночная кнопка подписки: иконка от подписи: margin svg 8px
    expect(ruleBody(pages, ".buttonSubscribe")).toContain(
      "margin-right: 8px;",
    );
  });
});

describe("Баг №12: превью медиа в редакторе: миниатюра, не статья", () => {
  const source = readRecipeModule();

  it("превью фото: кап по высоте 240px, без капа ширины и драга", () => {
    const direct = directDeclarations(ruleBody(source, ".blockPreviewImage"));
    expect(direct).toContainDeclaration("max-height", "240px");
    expect(direct).not.toContainDeclaration("max-width", "640px");
    expect(direct).not.toContainDeclaration("cursor", "grab");
    expect(direct).not.toContainDeclaration("width", "100%");
    expect(source).not.toContain("cursor: grab");
    expect(source).not.toContain("scale(0.97)");
  });

  it("превью видео: компактный плеер 427x240", () => {
    const direct = directDeclarations(ruleBody(source, ".blockPreviewVideo"));
    expect(direct).toContainDeclaration("max-width", "427px");
    expect(direct).toContainDeclaration("max-height", "240px");
  });

  it("миниатюры галереи редактора: высота 140px", () => {
    const direct = directDeclarations(ruleBody(source, ".galleryEditorImage"));
    expect(direct).toContainDeclaration("height", "140px");
  });

  it("wide-превью фото: мини-баннер 100%x120px с cover", () => {
    const direct = directDeclarations(
      ruleBody(source, ".blockPreviewImageWide"),
    );
    expect(direct).toContainDeclaration("width", "100%");
    expect(direct).toContainDeclaration("height", "120px");
    expect(direct).toContainDeclaration("object-fit", "cover");
  });
});

describe("Переключатель разметки: центрированный segmented-control", () => {
  const source = readRecipeModule();

  it("flex + fit-content + авто-маргины; не inline-flex; не прячется", () => {
    const direct = directDeclarations(ruleBody(source, ".blockLayoutToggle"));
    expect(direct).toContainDeclaration("display", "flex");
    expect(direct).not.toContainDeclaration("display", "inline-flex");
    expect(direct).toContainDeclaration("width", "fit-content");
    expect(direct).toContainDeclaration("margin", "8px auto 0");
    expect(direct).not.toContainDeclaration("opacity", "0");
  });
});

describe("Баг №15: фото в статье ограничено долей вьюпорта, капсулы нет", () => {
  const source = readModule(BLOCKS_MODULE);

  it("поток блоков: block-flow + clearfix, ритм 24/40, отмена float <=610px", () => {
    // блоки: обычный поток (не flex-колонка): float-фото обтекает текст
    expect(source).toMatch(/\.blocks\s*{\s*display: block;/);
    expect(source).toMatch(/\.blocks > \* \{\s*margin-bottom: 24px;/);
    expect(source).toMatch(
      /&::after \{\s*content: "";\s*display: block;\s*clear: both;\s*\}/,
    );
    // float-варианты на мобильных разворачиваются в full width
    const floats = [
      ...ruleBodies(source, ".imageFloatLeft"),
      ...ruleBodies(source, ".imageFloatRight"),
    ];
    expect(floats).toHaveLength(2);
    for (const body of floats) {
      expect(body).toContain("@media screen and (max-width: t.$bp-mobile)");
      expect(body).toContain("float: none;");
      expect(body).toContain("width: 100%;");
    }
  });

  it("базовое фото (wide): баннер во всю ширину с cover и капом 40vh", () => {
    expect(ruleBodies(source, ".image")).toHaveLength(1);
    const banner = ruleBody(source, ".image");
    const direct = directDeclarations(banner);
    expect(direct).toContainDeclaration("width", "100%");
    expect(direct).toContainDeclaration("height", "min(360px, 40vh)");
    expect(direct).toContainDeclaration("object-fit", "cover");
    expect(direct).toContainDeclaration("object-position", "center");
    // не "натуральный размер по центру": width: auto у базы нет
    expect(direct).not.toContainDeclaration("width", "auto");
    // мобильный баннер ниже
    expect(banner).toContain("height: min(240px, 40vh);");
  });

  it("normal: натуральные пропорции по центру, кап 40vh, сброс базы", () => {
    expect(ruleBodies(source, ".imageNormal")).toHaveLength(1);
    const direct = directDeclarations(ruleBody(source, ".imageNormal"));
    expect(direct).toContainDeclaration("width", "auto");
    expect(direct).toContainDeclaration("height", "auto");
    expect(direct).toContainDeclaration("max-width", "100%");
    expect(direct).toContainDeclaration("max-height", "min(360px, 40vh)");
    expect(direct).toContainDeclaration("margin-left", "auto");
    // мобильный откат капа normal до 55vh: ровно один в модуле
    expect(source.match(/max-height: 55vh;/g) ?? []).toHaveLength(1);
  });

  it("float-врезки: 306px к краю текста, натуральная высота", () => {
    const left = ruleBody(source, ".imageFloatLeft");
    const right = ruleBody(source, ".imageFloatRight");
    expect(left).toContainDeclaration("float", "left");
    expect(left).toContainDeclaration("width", "306px");
    expect(left).toContainDeclaration("margin", "4px 24px 12px 0");
    expect(right).toContainDeclaration("float", "right");
    expect(right).toContainDeclaration("width", "306px");
    expect(right).toContainDeclaration("margin", "4px 0 12px 24px");
    for (const body of [left, right]) {
      expect(body).toContainDeclaration("height", "auto");
      expect(body).not.toContainDeclaration("max-height", "none");
    }
  });

  it("капсула убрана: текст/видео/эмбед/ссылка без max-width, без 680px", () => {
    // текст и медиа одной ширины с одними краями: ни капсулы 680px,
    // ни calc-офсетов float'ов. calc остаётся только в капе ширины
    // кадра карусели (.galleryCarouselFrame, см. "Варианты галерей")
    expect(source).not.toContain("680px");
    for (const name of [
      "text",
      "image",
      "imageNormal",
      "imageFloatLeft",
      "imageFloatRight",
    ]) {
      expect(ruleBody(source, `.${name}`)).not.toContain("calc(");
    }
    for (const name of ["text", "video", "embed", "linkCard"]) {
      expect(ruleBodies(source, `.${name}`)).toHaveLength(1);
      const direct = directDeclarations(ruleBody(source, `.${name}`));
      expect(direct).not.toContainDeclaration("max-width");
    }
  });
});

describe("Баг №14: галерея: центрированный ряд натуральных пропорций", () => {
  const source = readModule(BLOCKS_MODULE);

  it("галерея: flex-ряд по центру, не uniform-сетка", () => {
    expect(ruleBodies(source, ".gallery")).toHaveLength(1);
    const direct = directDeclarations(ruleBody(source, ".gallery"));
    expect(direct).toContainDeclaration("display", "flex");
    expect(direct).toContainDeclaration("justify-content", "center");
    expect(direct).toContainDeclaration("flex-wrap", "wrap");
    expect(direct).not.toContainDeclaration("grid-template-columns");
  });

  it("фото галереи: высота 220px, ширина по кадру; <=610px: 150px", () => {
    expect(ruleBodies(source, ".galleryImage")).toHaveLength(1);
    const body = ruleBody(source, ".galleryImage");
    expect(body).toContainDeclaration("height", "220px");
    expect(body).toContainDeclaration("width", "auto");
    expect(body).toContainDeclaration("object-fit", "cover");
    expect(body).toContain("@media screen and (max-width: t.$bp-mobile)");
    expect(body).toContain("height: 150px;");
  });
});

describe("Масштаб отступов: секции формы 40px, без магических хаков", () => {
  const source = readRecipeModule();

  it(".section: 40px (32px на <=820)", () => {
    expect(ruleBodies(source, ".section")).toHaveLength(1);
    const direct = directDeclarations(ruleBody(source, ".section"));
    expect(direct).toContainDeclaration("margin-bottom", "40px");
    expect(ruleBody(source, ".section")).toContain("margin-bottom: 32px;");
  });

  it("margin-bottom: 60px не вернулся ни в одном правиле; .mb36 нет", () => {
    // подстрока "60px" входит в 160px/260px: проверяем декларации
    const wide = flattenRules(parseScss(source))
      .filter((rule) =>
        hasDeclaration(directDeclarations(rule.body), "margin-bottom", "60px"),
      )
      .map((rule) => rule.selector);
    expect(wide).toEqual([]);
    expect(source).not.toContain(".mb36");
  });
});

describe("Deslop: без бейджа разметки; панель контролов блока: в потоке", () => {
  const source = readRecipeModule();

  it("класс .blockLayoutBadge вычищен", () => {
    expect(source).not.toContain(".blockLayoutBadge");
  });

  it("контролы блока: панель в потоке, никаких absolute и пилюль", () => {
    // классы-пилюли и вынос наружу блока удалены
    expect(source).not.toContain(".blockControlsCorner");
    expect(source).not.toContain(".blockControlsText");
    const panel = ruleBody(source, ".blockControls");
    expect(panel).not.toBe("");
    const panelDirect = directDeclarations(panel);
    expect(panelDirect).not.toContainDeclaration("position", "absolute");
    expect(panelDirect).not.toContainDeclaration("opacity", "0");
    expect(panelDirect).toContainDeclaration("display", "flex");
    expect(panelDirect).toContainDeclaration("justify-content", "flex-end");
    expect(panelDirect).toContainDeclaration("gap", "4px");
    expect(panelDirect).toContainDeclaration("height", "34px");
    expect(panelDirect).toContainDeclaration("margin-bottom", "8px");
    // видимость не возвращается через hover-правило карточки
    expect(source).not.toContain(".blockCard:hover > .blockControls");
    expect(source).not.toContain(".blockCard:focus-within > .blockControls");
  });

  it("кнопка контрола: 34x34 без рамок, hit-зона 44x44 через ::before", () => {
    const control = directDeclarations(ruleBody(source, ".blockControl"));
    expect(control).toContainDeclaration("width", "34px");
    expect(control).toContainDeclaration("height", "34px");
    expect(control).toContainDeclaration("position", "relative");
    expect(control).toContainDeclaration("border", "none");
    const hitZone = ruleBodyWithin(
      ruleBody(source, ".blockControl"),
      "&::before",
    );
    expect(hitZone).not.toBe("");
    expect(directDeclarations(hitZone)).toContainDeclaration("inset", "-5px");
  });
});

describe("Deslop: подсказка блочного редактора: одна строка", () => {
  const source = readFormSource();

  it("текст подсказки дословный и встречается ровно один раз", () => {
    const hint =
      /<p className=\{styles\.blocksHint\}>\s*Блоки:\s+текст,\s+фото,\s+видео,\s+галерея\.\s+Порядок\s+-\s+стрелками\s+в\s+меню\s+блока\.\s*<\/p>/g;
    expect([...source.matchAll(hint)]).toHaveLength(1);
  });

  it("старая формулировка («стрелками слева от блока») не вернулась", () => {
    expect(source).not.toContain("слева от блока");
    expect(readRecipeModule()).not.toContain("слева от блока");
  });
});

describe("Варианты галерей: strip / carousel / collage, normal не тронут", () => {
  const source = readModule(BLOCKS_MODULE);

  it("strip: одна строка с прокруткой и scroll-snap, скроллбар скрыт", () => {
    const strip = directDeclarations(ruleBody(source, ".galleryStrip"));
    expect(strip).toContainDeclaration("display", "flex");
    expect(strip).toContainDeclaration("overflow-x", "auto");
    expect(strip).toContainDeclaration("scroll-snap-type", "x mandatory");
    expect(strip).toContainDeclaration("scrollbar-width", "none");
    const webkit = ruleBodyWithin(
      ruleBody(source, ".galleryStrip"),
      "&::-webkit-scrollbar",
    );
    expect(webkit).not.toBe("");
    expect(directDeclarations(webkit)).toContainDeclaration("display", "none");
    const image = directDeclarations(ruleBody(source, ".galleryStripImage"));
    expect(image).toContainDeclaration("flex", "0 0 auto");
    expect(image).toContainDeclaration("scroll-snap-align", "start");
    expect(image).toContainDeclaration("height", "260px");
  });

  it("carousel: слайд 100% и cover, стрелки 44x44, трек без скроллбара", () => {
    const slide = directDeclarations(
      ruleBody(source, ".galleryCarouselSlide"),
    );
    expect(slide).toContainDeclaration("flex", "0 0 100%");
    expect(slide).toContainDeclaration("scroll-snap-align", "start");
    const image = directDeclarations(
      ruleBody(source, ".galleryCarouselImage"),
    );
    expect(image).toContainDeclaration("width", "100%");
    expect(image).toContainDeclaration("height", "100%");
    expect(image).toContainDeclaration("object-fit", "cover");
    const track = directDeclarations(
      ruleBody(source, ".galleryCarouselTrack"),
    );
    expect(track).toContainDeclaration("scroll-snap-type", "x mandatory");
    expect(track).toContainDeclaration("scrollbar-width", "none");
    const arrow = directDeclarations(
      ruleBody(source, ".galleryCarouselArrow"),
    );
    expect(arrow).toContainDeclaration("width", "44px");
    expect(arrow).toContainDeclaration("height", "44px");
    expect(arrow).toContainDeclaration("border-radius", "t.$radius-round");
  });

  it("carousel: кадр истинно 3:2 по центру, без max-height-капа", () => {
    expect(ruleBodies(source, ".galleryCarouselFrame")).toHaveLength(1);
    const frame = directDeclarations(
      ruleBody(source, ".galleryCarouselFrame"),
    );
    expect(frame).toContainDeclaration(
      "width",
      "min(100%, calc(min(520px, 55vh) * 3 / 2))",
    );
    expect(frame).toContainDeclaration("aspect-ratio", "3 / 2");
    expect(frame).toContainDeclaration("margin", "0 auto");
    expect(frame).not.toContainDeclaration("max-height");
  });

  it("collage: сетка 3 колонки, featured span 2x2; для 2-4 фото: 2 колонки", () => {
    const grid = directDeclarations(ruleBody(source, ".galleryCollage"));
    expect(grid).toContainDeclaration("display", "grid");
    expect(grid).toContainDeclaration(
      "grid-template-columns",
      "repeat(3, 1fr)",
    );
    const featured = directDeclarations(
      ruleBody(source, ".galleryCollageFeatured"),
    );
    expect(featured).toContainDeclaration("grid-column", "span 2");
    expect(featured).toContainDeclaration("grid-row", "span 2");
    const two = directDeclarations(ruleBody(source, ".galleryCollageTwo"));
    expect(two).toContainDeclaration(
      "grid-template-columns",
      "repeat(2, 1fr)",
    );
    const image = directDeclarations(ruleBody(source, ".galleryCollageImage"));
    expect(image).toContainDeclaration("object-fit", "cover");
  });

  it("normal не тронут (баг №14): центрированный ряд, фото 220px", () => {
    const gallery = directDeclarations(ruleBody(source, ".gallery"));
    expect(gallery).toContainDeclaration("display", "flex");
    expect(gallery).toContainDeclaration("justify-content", "center");
    expect(ruleBody(source, ".galleryImage")).toContainDeclaration(
      "height",
      "220px",
    );
  });
});

describe("Конвенция цвета: карусель галереи: чёрный актив, без синего", () => {
  const source = readModule(BLOCKS_MODULE);

  it("активная точка: чёрная (как активная страница пагинации), не синяя", () => {
    const active = directDeclarations(
      ruleBody(source, ".galleryCarouselDotActive"),
    );
    expect(active).toContainDeclaration("background-color", "t.$color-black");
    expect(active).not.toContainDeclaration(
      "background-color",
      "t.$color-accent",
    );
  });

  it("неактивная точка: база muted, hover чёрный: без синего", () => {
    const dotBody = ruleBody(source, ".galleryCarouselDot");
    expect(directDeclarations(dotBody)).toContainDeclaration(
      "background-color",
      "t.$color-muted",
    );
    const hover = ruleBodyWithin(dotBody, "&:hover");
    expect(hover).not.toBe("");
    expect(hover).not.toContain("t.$color-accent");
    expect(directDeclarations(hover)).toContainDeclaration(
      "background-color",
      "t.$color-black",
    );
  });

  it("стрелки: hover: белый фон, иконка-шеврон чёрная, синего нет", () => {
    const arrowBody = ruleBody(source, ".galleryCarouselArrow");
    const hover = ruleBodyWithin(arrowBody, "&:hover");
    expect(hover).not.toBe("");
    expect(hover).not.toContain("t.$color-accent");
    expect(directDeclarations(hover)).toContainDeclaration(
      "background-color",
      "t.$color-white",
    );
    // иконка: шеврон из общего набора (стрелки пагинации), не текстовый глиф
    const icon = ruleBodyWithin(arrowBody, "svg path");
    expect(icon).not.toBe("");
    expect(icon).toContain("stroke: t.$color-black");
  });

  it("во всех правилах galleryCarousel*/galleryStrip*/galleryCollage* нет синего", () => {
    const gallerySelector = /\.(galleryCarousel|galleryStrip|galleryCollage)/;
    const offenders = flattenRules(parseScss(source))
      .filter((rule) => gallerySelector.test(rule.selector))
      .filter((rule) => rule.body.includes("t.$color-accent"))
      .map((rule) => rule.selector);
    expect(offenders).toEqual([]);
  });
});

describe("Конвенция цвета: активные опции переключателей редактора: чёрные", () => {
  const source = readRecipeModule();

  it("активная опция «Файл | Ссылка»: чёрная пилюля с белым текстом", () => {
    const direct = directDeclarations(
      ruleBody(source, ".blockVideoOptionActive"),
    );
    expect(direct).toContainDeclaration("background-color", "t.$color-black");
    expect(direct).toContainDeclaration("color", "t.$color-white");
    const hover = ruleBodyWithin(
      ruleBody(source, ".blockVideoOptionActive"),
      "&:hover",
    );
    expect(hover).not.toBe("");
    expect(hover).not.toContain("t.$color-accent");
    expect(directDeclarations(hover)).toContainDeclaration(
      "color",
      "t.$color-white",
    );
  });

  it("активная опция разметки/вариантов галереи: так же, чёрная пилюля", () => {
    const direct = directDeclarations(
      ruleBody(source, ".blockLayoutOptionActive"),
    );
    expect(direct).toContainDeclaration("background-color", "t.$color-black");
    expect(direct).toContainDeclaration("color", "t.$color-white");
    const hover = ruleBodyWithin(
      ruleBody(source, ".blockLayoutOptionActive"),
      "&:hover",
    );
    expect(hover).not.toBe("");
    expect(hover).not.toContain("t.$color-accent");
    expect(directDeclarations(hover)).toContainDeclaration(
      "color",
      "t.$color-white",
    );
  });

  it("в правилах blockLayoutOption*/blockVideoOption* нет синего (ни accent, ни rgba)", () => {
    const toggleSelector = /^\.(blockLayoutOption|blockVideoOption)/;
    const offenders = flattenRules(parseScss(source))
      .filter((rule) => toggleSelector.test(rule.selector))
      .filter(
        (rule) =>
          rule.body.includes("t.$color-accent") ||
          rule.body.includes("rgba(74, 97, 221"),
      )
      .map((rule) => rule.selector);
    expect(offenders).toEqual([]);
  });
});

describe("Теги на карточке: одна строка, длинные имена с многоточием", () => {
  const source = readModule(CARD_MODULE);

  it("ряд тегов на карточке: nowrap + overflow hidden, пилюля сжимается", () => {
    const cardRow = directDeclarations(ruleBody(source, ".card__tag"));
    expect(cardRow).toContainDeclaration("position", "absolute");
    expect(cardRow).toContainDeclaration("flex-wrap", "nowrap");
    expect(cardRow).toContainDeclaration("overflow", "hidden");
    const tag = directDeclarations(ruleBody(source, ".tag"));
    expect(tag).toContainDeclaration("white-space", "nowrap");
    expect(tag).toContainDeclaration("text-overflow", "ellipsis");
    expect(tag).toContainDeclaration("min-width", "0");
  });

  it("счётчик «+N»: не выталкивается за край (flex none), приглушённый", () => {
    const more = directDeclarations(ruleBody(source, ".tagMore"));
    expect(more).toContainDeclaration("flex", "none");
    expect(more).toContainDeclaration("white-space", "nowrap");
    expect(more).toContainDeclaration("overflow", "hidden");
    expect(more).toContainDeclaration("color", "t.$color-text-secondary");
    expect(more).toContainDeclaration(
      "background-color",
      "rgba(0, 0, 0, 0.05)",
    );
  });
});

describe("Конвенция цвета: синий в редакторе: только по allowlist", () => {
  // Конвенция: активное состояние: чёрный, синий ($color-accent /
  // rgba(74, 97, 221)): только настоящие ссылки и рамка фокуса полей.
  // Рецидив отслеживается по каждому правилу (селектор -> тело), нарушитель
  // падает с именем селектора.
  it("recipe.module.scss (страница редактора): синего нет нигде", () => {
    const violations = findAccentViolations(parseScss(readRecipeModule()), []);
    expect(violations).toEqual([]);
  });

  it("recipe-text-editor.module.scss: синий только у .bubbleLinkInput (фокус поля URL) и ссылок a внутри .editorArea", () => {
    const violations = findAccentViolations(
      parseScss(readModule(TEXT_EDITOR_MODULE)),
      [".bubbleLinkInput", "a"],
    );
    expect(violations).toEqual([]);
  });

  it("recipe-blocks.module.scss: синий только у ссылок a, .linkCard и .linkCardCta", () => {
    const violations = findAccentViolations(
      parseScss(readModule(BLOCKS_MODULE)),
      ["a", ".linkCard", ".linkCardCta"],
    );
    expect(violations).toEqual([]);
  });

  it("механизм проверки: правило вне allowlist падает с именем селектора", () => {
    expect(
      findAccentViolations(parseScss(".foo { color: t.$color-accent; }"), [
        "a",
      ]),
    ).toEqual([".foo"]);
    expect(
      findAccentViolations(
        parseScss(
          ".bar:hover { box-shadow: 0 0 0 2px rgba(74, 97, 221, 0.08); }",
        ),
        ["a"],
      ),
    ).toEqual([".bar:hover"]);
  });

  it("механизм проверки: псевдоклассы allowlist-селектора пропускаются, чужие: нет", () => {
    expect(
      findAccentViolations(
        parseScss(
          ".bubbleLinkInput { &:focus { border-color: t.$color-accent; } }",
        ),
        [".bubbleLinkInput"],
      ),
    ).toEqual([]);
    expect(
      findAccentViolations(
        parseScss(".bubbleLinkInputFake { color: t.$color-accent; }"),
        [".bubbleLinkInput"],
      ),
    ).toEqual([".bubbleLinkInputFake"]);
    expect(
      findAccentViolations(
        parseScss(".editorArea { a { color: t.$color-accent; } }"),
        ["a"],
      ),
    ).toEqual([]);
  });
});

describe("Deslop: поиск тега: один label, счётчик, без дублей", () => {
  const source = readFormSource();

  it("инпут: aria-label «Поиск тега» + placeholder «Название тега»", () => {
    expect(source.match(/aria-label="Поиск тега"/g) ?? []).toHaveLength(1);
    expect(source).toContain('placeholder="Название тега"');
  });

  it("счётчик «0/10» из MAX_RECIPE_TAGS; лейбла «Поиск тегов» нет", () => {
    expect(source).toContain("export const MAX_RECIPE_TAGS = 10;");
    expect(source).toContain(
      "{String(selectedTagsCount)}/{String(MAX_RECIPE_TAGS)}",
    );
    expect(source).not.toContain("Поиск тегов");
  });
});

describe("Предпросмотр формы = страница рецепта (SingleCardView)", () => {
  const recipe = readRecipeModule();
  const formSource = readFormSource();
  const cardPage = stripLineComments(
    readFileSync(
      resolve(process.cwd(), "src/pages/single-card/index.tsx"),
      "utf8",
    ),
  );

  it("мёртвые классы собственной вёрстки превью вычищены из модуля формы", () => {
    for (const dead of [
      "previewInner",
      "previewPage",
      "previewCover",
      "previewHeader",
      "previewName",
      "previewMeta",
      "previewTime",
      "previewIngredients",
    ]) {
      expect(recipe).not.toContain(dead);
    }
  });

  it("липкая панель превью осталась: sticky, белый фон, ряд с gap 16", () => {
    const top = directDeclarations(ruleBody(recipe, ".previewTop"));
    expect(top).toContainDeclaration("position", "sticky");
    expect(top).toContainDeclaration("background-color", "t.$color-white");
    expect(top).toContainDeclaration("gap", "16px");
    expect(ruleBody(recipe, ".previewActions")).toContainDeclaration(
      "gap",
      "16px",
    );
  });

  it("форма рендерит SingleCardView в режиме preview (вёрстка страницы)", () => {
    expect(formSource).toContain("SingleCardView");
    expect(formSource).toContain('mode="preview"');
    // собственные preview-классы страницы в разметке формы не вернулись
    expect(formSource).not.toContain("styles.previewPage");
    expect(formSource).not.toContain("styles.previewCover");
  });

  it("страница рецепта рендерит SingleCardView в режиме page с actions", () => {
    expect(cardPage).toContain("<SingleCardView");
    expect(cardPage).toContain('mode="page"');
    expect(cardPage).toContain("actions={{");
  });
});

describe("Страницы-состояния: статусный текст поверх фото: чёрный", () => {
  const source = readModule(EMAIL_STATUS_MODULE);

  it(".message: цвет t.$color-black, белого в правиле нет", () => {
    // Надпись "...мы отправили письмо со ссылкой" на /forgot-password
    // выводится поверх оранжевого фото-баннера: светлый текст (secondary/
    // white) читается плохо: как заголовки статусов соседних страниц.
    const direct = directDeclarations(ruleBody(source, ".message"));
    expect(direct).toContainDeclaration("color", "t.$color-black");
    expect(ruleBody(source, ".message")).not.toContain("t.$color-white");
  });
});

describe("Инфо-страницы: блочный дизайн карточек восстановлен", () => {
  const source = readModule("src/pages/info.module.scss");

  it("сетка: 3 колонки с зазором 22px, 2 колонки на <=820, 1 на <=610", () => {
    expect(ruleBodies(source, ".grid")).toHaveLength(1);
    const direct = directDeclarations(ruleBody(source, ".grid"));
    expect(direct).toContainDeclaration(
      "grid-template-columns",
      "repeat(3, 1fr)",
    );
    expect(direct).toContainDeclaration("gap", "22px");
    expect(ruleBody(source, ".grid")).toContain(
      "grid-template-columns: repeat(2, 1fr);",
    );
    expect(ruleBody(source, ".grid")).toContain("grid-template-columns: 1fr;");
  });

  it("карточка: белый фон, radius-lg, мягкая тень", () => {
    expect(ruleBodies(source, ".card")).toHaveLength(1);
    const direct = directDeclarations(ruleBody(source, ".card"));
    expect(direct).toContainDeclaration("background", "t.$color-white");
    expect(direct).toContainDeclaration("border-radius", "t.$radius-lg");
    expect(direct).toContainDeclaration("padding", "24px 22px");
    expect(direct).toContainDeclaration(
      "box-shadow",
      "0 15px 45px rgba(0, 0, 0, 0.15)",
    );
  });

  it("заголовок карточки: акцентный шрифт, 21px, чёрный", () => {
    const direct = directDeclarations(ruleBody(source, ".cardTitle"));
    expect(direct).toContainDeclaration("font-family", "t.$font-accent");
    expect(direct).toContainDeclaration("font-size", "21px");
    expect(direct).toContainDeclaration("color", "t.$color-black");
  });

  it("текст карточки: 15px, второстепенный цвет", () => {
    const direct = directDeclarations(ruleBody(source, ".cardText"));
    expect(direct).toContainDeclaration("font-size", "15px");
    expect(direct).toContainDeclaration("color", "t.$color-text-secondary");
  });

  it("чипсов нет: списки библиотек не вернулись", () => {
    expect(source).not.toContain(".chip");
    expect(source).not.toContain(".grid2");
  });

  it("синий в модуле только у ссылки на документацию", () => {
    const accentSpots = flattenRules(parseScss(source)).filter((rule) =>
      directDeclarations(rule.body).includes("t.$color-accent"),
    );
    expect(accentSpots.map((rule) => rule.selector)).toEqual(["a"]);
  });

  it("цвета только токенами: сырых hex в модуле нет", () => {
    expect(source).not.toMatch(/#[0-9a-f]{3,8}\b/i);
  });
});
