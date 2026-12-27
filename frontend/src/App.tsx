import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router";
import type { ReactElement } from "react";
import { AuthContext, UserContext } from "./contexts";
import { Footer, Header, ProtectedRoute } from "./components";
import {
  About,
  Cart,
  ChangePassword,
  EmailConfirm,
  Favorites,
  ForgotPassword,
  Main,
  NotFound,
  RecipeCreate,
  RecipeEdit,
  ResetPasswordConfirm,
  SignIn,
  SignUp,
  SingleCard,
  Subscriptions,
  Technologies,
  Unsubscribe,
  UpdateAvatar,
  User,
} from "./pages";
import { api, authToken } from "./api";
import type { components } from "./api/generated/types";
import { getAuthErrorMessage, getErrorMessage } from "./configs/errors";
import { queryKeys } from "./di/query-cache";
import { queryClient } from "./di/QueryProvider";
import styles from "./styles.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];
type PartialUser = Partial<UserPrivateOut>;

function App(): ReactElement {
  const [loggedIn, setLoggedIn] = useState<boolean | null>(() =>
    authToken.get() === null ? false : null,
  );
  const [user, setUser] = useState<PartialUser>({});
  const [orders, setOrders] = useState(0);
  const [authError, setAuthError] = useState({ submitError: "" });
  const [registrError, setRegistrError] = useState({ submitError: "" });
  const [registrNotice, setRegistrNotice] = useState("");
  const [changePasswordError, setChangePasswordError] = useState({
    submitError: "",
  });

  const loadOrders = useCallback((): void => {
    api.recipes
      .listRecipes({
        page: 1,
        is_in_shopping_cart: 1,
        limit: 1,
      })
      .then((paginated) => {
        setOrders(paginated.count);
      })
      .catch(() => {
        // счётчик не критичен
      });
  }, []);

  useEffect(() => {
    if (authToken.get() === null) {
      return;
    }
    api.auth
      .getCurrentUser()
      .then((me) => {
        setUser(me);
        queryClient.setQueryData(queryKeys.me(), me);
        setLoggedIn(true);
        loadOrders();
      })
      .catch(() => {
        authToken.clear();
        setLoggedIn(false);
      });
  }, [loadOrders]);

  /** Частичное обновление закрытого профиля (почта, рассылки). */
  const patchUser = useCallback((patch: PartialUser): void => {
    setUser((prevUser) => ({ ...prevUser, ...patch }));
  }, []);

  /**
   * Штатный выход без logout-запроса: после сброса пароля по ссылке бэк
   * отозвал все сессии, локальный токен больше не действует.
   */
  const revokeSession = useCallback((): void => {
    authToken.clear();
    queryClient.clear();
    setUser({});
    setLoggedIn(false);
    setOrders(0);
  }, []);

  const authorization = (input: { email: string; password: string }): void => {
    api.auth
      .login(input)
      .then(() => {
        // кэш мог остаться от предыдущего пользователя
        queryClient.clear();
        return api.auth.getCurrentUser();
      })
      .then((me) => {
        setUser(me);
        queryClient.setQueryData(queryKeys.me(), me);
        setLoggedIn(true);
        setAuthError({ submitError: "" });
        loadOrders();
      })
      .catch((err: unknown) => {
        // 401 "user is not active": вход до подтверждения почты
        setAuthError({ submitError: getAuthErrorMessage(err) });
        setLoggedIn(false);
      });
  };

  const registration = (input: {
    email: string;
    password: string;
    username: string;
    first_name: string;
    last_name: string;
  }): void => {
    setRegistrNotice("");
    api.auth
      .register(input)
      .then(() => {
        setRegistrError({ submitError: "" });
        setRegistrNotice(
          `Мы отправили письмо для подтверждения на ${input.email}`,
        );
        authorization({ email: input.email, password: input.password });
      })
      .catch((err: unknown) => {
        setRegistrError({ submitError: getErrorMessage(err) });
        setLoggedIn(false);
      });
  };

  const changePassword = (input: {
    current_password: string;
    new_password: string;
  }): void => {
    api.auth
      .changePassword(input)
      .then(() => {
        setChangePasswordError({ submitError: "" });
      })
      .catch((err: unknown) => {
        setChangePasswordError({ submitError: getErrorMessage(err) });
      });
  };

  /** Обновляет аватар и возвращает текст ошибки либо null при успехе. */
  const changeAvatar = (file: File): Promise<string | null> =>
    api.users
      .updateAvatar(file)
      .then((updated) => {
        setUser(updated);
        void queryClient.invalidateQueries({ queryKey: ["user"] });
        return null;
      })
      .catch((err: unknown) => getErrorMessage(err));

  const onSignOut = (): void => {
    api.auth
      .logout()
      .catch(() => undefined)
      .finally(() => {
        authToken.clear();
        queryClient.clear();
        setUser({});
        setLoggedIn(false);
        setOrders(0);
      });
  };

  const updateOrders = (add: boolean): void => {
    if (!add && orders <= 0) return;
    setOrders(add ? orders + 1 : orders - 1);
  };

  if (loggedIn === null) {
    return <div className={styles.loading}>Загрузка...</div>;
  }

  return (
    <AuthContext.Provider value={loggedIn}>
      <UserContext.Provider value={user}>
        <div className="App">
          <Header orders={orders} loggedIn={loggedIn} onSignOut={onSignOut} />
          <Routes>
            <Route
              path="/user/:id"
              element={
                <User
                  updateOrders={updateOrders}
                  onProfileUpdate={patchUser}
                />
              }
            />
            <Route
              path="/cart"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <Cart
                    orders={orders}
                    loggedIn={loggedIn}
                    updateOrders={updateOrders}
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/subscriptions"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <Subscriptions />
                </ProtectedRoute>
              }
            />
            <Route
              path="/favorites"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <Favorites loggedIn={loggedIn} updateOrders={updateOrders} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/recipes/create"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <RecipeCreate />
                </ProtectedRoute>
              }
            />
            <Route
              path="/recipes/:id/edit"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <RecipeEdit onItemDelete={loadOrders} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/change-password"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <ChangePassword
                    loggedIn={loggedIn}
                    submitError={changePasswordError}
                    setSubmitError={setChangePasswordError}
                    onPasswordChange={changePassword}
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/change-avatar"
              element={
                <ProtectedRoute loggedIn={loggedIn}>
                  <UpdateAvatar
                    loggedIn={loggedIn}
                    onAvatarChange={changeAvatar}
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/recipes/:id"
              element={
                <SingleCard loggedIn={loggedIn} updateOrders={updateOrders} />
              }
            />
            <Route path="/about" element={<About />} />
            <Route path="/technologies" element={<Technologies />} />
            {/* Старый адрес формы сброса пароля: тот же вызов API живёт
                на /forgot-password (с ответом пользователю): дубль удалён. */}
            <Route
              path="/reset-password"
              element={<Navigate to="/forgot-password" replace />}
            />
            {/* Страницы из ссылок в письмах и восстановление пароля -
                публичные: анониму доступны, авторизованному тоже. */}
            <Route
              path="/email-confirm"
              element={<EmailConfirm onProfileUpdate={patchUser} />}
            />
            <Route
              path="/reset-password/confirm"
              element={
                <ResetPasswordConfirm onSessionRevoked={revokeSession} />
              }
            />
            <Route
              path="/unsubscribe"
              element={<Unsubscribe onProfileUpdate={patchUser} />}
            />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route
              path="/recipes"
              element={<Main updateOrders={updateOrders} />}
            />
            <Route
              path="/signin"
              element={
                <SignIn
                  onSignIn={authorization}
                  submitError={authError}
                  setSubmitError={setAuthError}
                />
              }
            />
            <Route
              path="/signup"
              element={
                <SignUp
                  onSignUp={registration}
                  submitError={registrError}
                  setSubmitError={setRegistrError}
                  successNotice={registrNotice}
                />
              }
            />
            <Route path="/" element={<Navigate to="/recipes" replace />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
          <Footer />
        </div>
      </UserContext.Provider>
    </AuthContext.Provider>
  );
}

export default App;
