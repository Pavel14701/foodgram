import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type {
  ChangeEvent,
  KeyboardEvent,
  ReactElement,
  SyntheticEvent,
} from "react";
import { useNavigate } from "react-router";
import cn from "classnames";
import { api } from "../../api";
import type { components } from "../../api/generated/types";
import { getRecipeErrorMessage } from "../../configs/errors";
import { applyRecipeUpdate, queryKeys } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import { Button } from "../button";
import { CheckboxGroup } from "../checkbox-group";
import { Container } from "../container";
import { FileInput } from "../file-input";
import { Form } from "../form";
import { Icons } from "../icons";
import { IngredientsSearch } from "../ingredients-search";
import { Input } from "../input";
import { Main } from "../main";
import { Textarea } from "../textarea";
import { Title } from "../title";
import styles from "../../pages/recipe.module.scss";

type TagOut = components["schemas"]["TagOut"];
type IngredientOut = components["schemas"]["IngredientOut"];

export type RecipeFormMode = "create" | "edit";

interface TagWithValue extends TagOut {
  value: boolean;
}

interface IngredientValue {
  name: string;
  id: number | null;
  amount: string;
  measurement_unit: string;
}

interface RecipeIngredientState {
  id: number;
  name: string;
  amount: number | string;
  measurement_unit: string;
}

const emptyIngredientValue: IngredientValue = {
  name: "",
  id: null,
  amount: "",
  measurement_unit: "",
};

const FORM_TITLES: Record<RecipeFormMode, string> = {
  create: "Создание рецепта",
  edit: "Редактирование рецепта",
};

export interface RecipeFormProps {
  mode: RecipeFormMode;
  /** id рецепта; обязателен для mode="edit". */
  recipeId?: number | undefined;
  onItemDelete?: (() => void) | undefined;
}

export function RecipeForm({
  mode,
  recipeId,
  onItemDelete,
}: RecipeFormProps): ReactElement {
  const isEdit = mode === "edit";
  const formTitle = FORM_TITLES[mode];

  const [tags, setTags] = useState<TagWithValue[]>([]);
  const [recipeName, setRecipeName] = useState("");
  const navigate = useNavigate();
  const [ingredientValue, setIngredientValue] = useState<IngredientValue>(
    emptyIngredientValue,
  );
  const [recipeIngredients, setRecipeIngredients] = useState<
    RecipeIngredientState[]
  >([]);
  const [recipeText, setRecipeText] = useState("");
  const [recipeTime, setRecipeTime] = useState("");
  const [recipeFile, setRecipeFile] = useState<File | string | null>(null);

  const [ingredients, setIngredients] = useState<IngredientOut[]>([]);
  const [showIngredients, setShowIngredients] = useState(false);
  const [loading, setLoading] = useState(isEdit);
  const [submitError, setSubmitError] = useState({ submitError: "" });
  const [ingredientError, setIngredientError] = useState("");

  const visibleIngredients = ingredientValue.name === "" ? [] : ingredients;

  const handleAddIngredient = (): string | undefined => {
    const amount = ingredientValue.amount;
    if (isEdit && amount !== "" && !/^\d+$/.test(amount)) {
      return "Количество ингредиента должно быть целым числом";
    }

    if (
      amount === "" ||
      ingredientValue.name === "" ||
      ingredientValue.id === null
    ) {
      return "Ингредиент не выбран";
    }

    if (
      recipeIngredients.find(({ name }) => name === ingredientValue.name) !==
      undefined
    ) {
      return "Ингредиент уже выбран";
    }

    setRecipeIngredients([
      ...recipeIngredients,
      {
        id: ingredientValue.id,
        name: ingredientValue.name,
        amount,
        measurement_unit: ingredientValue.measurement_unit,
      },
    ]);
    setIngredientValue(emptyIngredientValue);
    return undefined;
  };

  useEffect(() => {
    if (ingredientValue.name === "") {
      return;
    }
    let cancelled = false;
    void api.ingredients
      .searchIngredients({ name: ingredientValue.name })
      .then((response) => {
        if (cancelled) {
          return;
        }
        setIngredients(response.page.object_list);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [ingredientValue.name]);

  useEffect(() => {
    let cancelled = false;
    void api.tags
      .listTags()
      .then((tagsList) => {
        if (cancelled) {
          return;
        }
        setTags(tagsList.map((tag) => ({ ...tag, value: true })));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isEdit || tags.length === 0 || !loading || recipeId === undefined) {
      return;
    }
    let cancelled = false;
    void api.recipes
      .getRecipe(recipeId)
      .then((response) => {
        if (cancelled) {
          return;
        }
        const {
          image,
          tags: recipeTags,
          cooking_time,
          name,
          ingredients: fetchedIngredients,
          text,
        } = response;
        setRecipeText(text);
        setRecipeName(name);
        setRecipeTime(String(cooking_time));
        setRecipeFile(image);
        setRecipeIngredients(fetchedIngredients);
        setTags((prevTags) =>
          prevTags.map((entry) => ({
            ...entry,
            value: recipeTags.some((tag) => tag.id === entry.id),
          })),
        );
        setLoading(false);
      })
      .catch(() => {
        if (!cancelled) {
          void navigate("/recipes");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isEdit, tags, loading, recipeId, navigate]);

  const handleTagsChange = (tagId: number | string): void => {
    setTags((prevTags) =>
      prevTags.map((tag) =>
        tag.id === tagId ? { ...tag, value: !tag.value } : tag,
      ),
    );
  };

  const handleIngredientAutofill = ({
    id,
    name,
    measurement_unit,
  }: IngredientOut): void => {
    setIngredientValue((prevValue) => ({
      ...prevValue,
      id,
      name,
      measurement_unit,
    }));
  };

  const checkIfDisabled = (): boolean => {
    if (
      recipeText === "" ||
      recipeName === "" ||
      recipeIngredients.length === 0 ||
      recipeTime === "" ||
      recipeFile === "" ||
      recipeFile === null
    ) {
      setSubmitError({ submitError: "Заполните все поля!" });
      return true;
    }

    if (tags.filter((tag) => tag.value).length === 0) {
      setSubmitError({ submitError: "Выберите хотя бы один тег" });
      return true;
    }
    return false;
  };

  const submitMutation = useMutation({
    mutationFn: (): Promise<void> => {
      const payload = {
        text: recipeText,
        name: recipeName,
        ingredients: recipeIngredients.map((ingredient) => ({
          id: ingredient.id,
          amount: Number(ingredient.amount),
        })),
        tags: tags.filter((tag) => tag.value).map((tag) => tag.slug),
        cooking_time: Number(recipeTime),
      };
      if (isEdit && recipeId !== undefined) {
        return api.recipes
          .updateRecipe(recipeId, {
            ...payload,
            ...(recipeFile instanceof File ? { file: recipeFile } : {}),
          })
          .then((updated) => {
            applyRecipeUpdate(queryClient, updated);
            void navigate(`/recipes/${String(recipeId)}`);
          });
      }
      if (!(recipeFile instanceof File)) {
        return Promise.reject(new Error("Файл рецепта не выбран"));
      }
      return api.recipes
        .createRecipe({ ...payload, file: recipeFile })
        .then((created) => {
          queryClient.setQueryData(queryKeys.recipe(created.id), created);
          void queryClient.invalidateQueries({ queryKey: ["recipes"] });
          void navigate(`/recipes/${String(created.id)}`);
        });
    },
    onSuccess: () => {
      setSubmitError({ submitError: "" });
    },
    onError: (error: unknown) => {
      setSubmitError({ submitError: getRecipeErrorMessage(error) });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (): Promise<void> => {
      if (recipeId === undefined) {
        return Promise.reject(new Error("recipeId отсутствует"));
      }
      return api.recipes.deleteRecipe(recipeId);
    },
    onSuccess: () => {
      queryClient.removeQueries({
        queryKey: queryKeys.recipe(recipeId ?? 0),
      });
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      onItemDelete?.();
      void navigate("/recipes");
    },
    onError: (error: unknown) => {
      setSubmitError({ submitError: getRecipeErrorMessage(error) });
    },
  });

  return (
    <Main>
      <Container>
        <title>{formTitle}</title>
        <meta name="description" content={`Фудграм - ${formTitle}`} />
        <meta property="og:title" content={formTitle} />
        <Title title={formTitle} />
        <Form
          className={styles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            if (checkIfDisabled()) {
              return;
            }
            submitMutation.mutate();
          }}
        >
          <Input
            label="Название рецепта"
            onChange={(event: ChangeEvent<HTMLInputElement>) => {
              setSubmitError({ submitError: "" });
              setIngredientError("");
              const nextValue = event.target.value;
              setRecipeName(nextValue);
            }}
            value={recipeName}
            className={styles.mb36}
          />
          <CheckboxGroup
            label="Теги"
            emptyText="Нет загруженных тегов"
            values={tags}
            className={styles.checkboxGroup}
            labelClassName={styles.checkboxGroupLabel}
            handleChange={handleTagsChange}
          />
          <div>
            <div className={styles.ingredientsInputs}>
              <Input
                label="Ингредиенты"
                className={styles.ingredientsNameInput}
                inputClassName={styles.ingredientsInput}
                placeholder="Начните вводить название"
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  setSubmitError({ submitError: "" });
                  setIngredientError("");
                  const nextValue = event.target.value;
                  setIngredientValue({
                    ...ingredientValue,
                    name: nextValue,
                  });
                }}
                onFocus={() => {
                  setShowIngredients(true);
                }}
                value={ingredientValue.name}
              />
              <div className={styles.ingredientsAmountInputContainer}>
                <p className={styles.amountText}>в количестве </p>
                <Input
                  onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      setIngredientError(handleAddIngredient() ?? "");
                    }
                  }}
                  className={styles.ingredientsAmountInput}
                  inputClassName={styles.ingredientsAmountValue}
                  onChange={(event: ChangeEvent<HTMLInputElement>) => {
                    setSubmitError({ submitError: "" });
                    setIngredientError("");
                    const nextValue = event.target.value;
                    setIngredientValue({
                      ...ingredientValue,
                      amount: nextValue,
                    });
                  }}
                  placeholder="0"
                  value={ingredientValue.amount}
                  type="number"
                />
                {ingredientValue.measurement_unit !== "" && (
                  <div className={styles.measurementUnit}>
                    {ingredientValue.measurement_unit}
                  </div>
                )}
              </div>
              {showIngredients && visibleIngredients.length > 0 && (
                <IngredientsSearch
                  ingredients={visibleIngredients}
                  onClick={(ingredient) => {
                    handleIngredientAutofill(ingredient);
                    setIngredients([]);
                    setShowIngredients(false);
                  }}
                />
              )}
            </div>
            <div
              className={styles.ingredientAdd}
              onClick={() => {
                setIngredientError(handleAddIngredient() ?? "");
              }}
            >
              Добавить ингредиент
            </div>
            {ingredientError && (
              <p className={cn(styles.error, styles.errorIngredient)}>
                {ingredientError}
              </p>
            )}
            <div className={styles.ingredientsAdded}>
              {recipeIngredients.map((ingredient) => {
                return (
                  <div
                    className={styles.ingredientsAddedItem}
                    key={ingredient.id}
                  >
                    <span className={styles.ingredientsAddedItemTitle}>
                      {ingredient.name}
                    </span>{" "}
                    {mode === "create" ? <span>, </span> : <span>-</span>}{" "}
                    <span>
                      {ingredient.amount}
                      {ingredient.measurement_unit}
                    </span>{" "}
                    <span
                      className={styles.ingredientsAddedItemRemove}
                      onClick={() => {
                        const recipeIngredientsUpdated =
                          recipeIngredients.filter((selected) => {
                            return selected.id !== ingredient.id;
                          });
                        setRecipeIngredients(recipeIngredientsUpdated);
                      }}
                    >
                      <Icons.IngredientDelete />
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
          {isEdit && (
            <div
              className={cn(
                styles.ingredientsAmountInputContainer,
                styles.ingredientsAmountInputContainerMob,
              )}
            >
              <p className={styles.amountText}>в количестве </p>
              <Input
                className={styles.ingredientsAmountInput}
                inputClassName={styles.ingredientsAmountValue}
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  setSubmitError({ submitError: "" });
                  setIngredientError("");
                  const nextValue = event.target.value;
                  setIngredientValue({
                    ...ingredientValue,
                    amount: nextValue,
                  });
                }}
                placeholder="0"
                value={ingredientValue.amount}
              />
              {ingredientValue.measurement_unit !== "" && (
                <div className={styles.measurementUnit}>
                  {ingredientValue.measurement_unit}
                </div>
              )}
            </div>
          )}
          <div className={styles.cookingTime}>
            <Input
              label="Время приготовления"
              className={styles.ingredientsTimeInput}
              inputClassName={styles.ingredientsTimeValue}
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                const nextValue = event.target.value;
                setRecipeTime(nextValue);
              }}
              placeholder="0"
              value={recipeTime}
            />
            <div className={styles.cookingTimeUnit}>мин.</div>
          </div>
          <Textarea
            label="Описание рецепта"
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) => {
              const nextValue = event.target.value;
              setRecipeText(nextValue);
            }}
            value={recipeText}
            placeholder="Опишите действия"
          />
          <FileInput
            onChange={(file) => {
              setRecipeFile(file);
            }}
            fileTypes={["image/png", "image/jpeg"]}
            fileSize={5000}
            className={styles.fileInput}
            label="Загрузить фото"
            file={recipeFile}
          />
          {isEdit ? (
            <div className={styles.actions}>
              <Button
                modifier="style_dark"
                type="submit"
                className={styles.button}
              >
                Сохранить
              </Button>
              <div
                className={styles.deleteRecipe}
                onClick={() => {
                  deleteMutation.mutate();
                }}
              >
                Удалить
              </div>
            </div>
          ) : (
            <Button
              modifier="style_dark"
              type="submit"
              className={styles.button}
            >
              Создать рецепт
            </Button>
          )}
          {submitError.submitError && (
            <p className={styles.error}>{submitError.submitError}</p>
          )}
        </Form>
      </Container>
    </Main>
  );
}

export default RecipeForm;
