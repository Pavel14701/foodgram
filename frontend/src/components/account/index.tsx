import { useContext, useState } from "react";
import type { ReactElement } from "react";
import { LinkComponent } from "../link";
import { Orders } from "../orders";
import { AvatarPopup } from "../avatar-popup";
import { AuthContext, UserContext } from "../../contexts";
import { UserMenu } from "../../configs/navigation";
import { getErrorMessage } from "../../configs/errors";
import { Icons } from "../icons";
import { api } from "../../api";
import type { components } from "../../api/generated/types";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "./account.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

export interface AccountProps {
  onSignOut: () => void;
  orders: number;
}

interface AccountDataProps {
  userContext: Partial<UserPrivateOut>;
}

interface AvatarOverride {
  base: string | null | undefined;
  next: string | null;
}

function AccountData({ userContext }: AccountDataProps): ReactElement {
  return (
    <div className={styles.accountProfile}>
      <div>
        <div className={styles.accountName}>
          {userContext.first_name} {userContext.last_name}
        </div>
        <div className={styles.accountEmail}>{userContext.email}</div>
      </div>
    </div>
  );
}

export function Account({
  onSignOut,
  orders,
}: AccountProps): ReactElement | null {
  const authContext = useContext(AuthContext);
  const userContext = useContext(UserContext);
  const [isChangeAvatarOpen, setIsChangeAvatarOpen] = useState(false);
  const [newAvatar, setNewAvatar] = useState<File | null>(null);
  const [localAvatar, setLocalAvatar] = useState<AvatarOverride | null>(null);
  const [avatarError, setAvatarError] = useState("");

  const currentAvatar =
    localAvatar !== null && localAvatar.base === userContext.avatar
      ? localAvatar.next
      : userContext.avatar;

  const handleSaveAvatar = (): void => {
    if (newAvatar !== null) {
      void api.users
        .updateAvatar(newAvatar)
        .then((updated) => {
          setLocalAvatar({ base: userContext.avatar, next: updated.avatar });
          setAvatarError("");
          setIsChangeAvatarOpen(false);
        })
        .catch((error: unknown) => {
          setAvatarError(getErrorMessage(error));
        });
    } else {
      void api.users
        .deleteAvatar()
        .then(() => {
          setLocalAvatar({ base: userContext.avatar, next: null });
          setAvatarError("");
          setIsChangeAvatarOpen(false);
        })
        .catch((error: unknown) => {
          setAvatarError(getErrorMessage(error));
        });
    }
  };

  if (!authContext) {
    return null;
  }

  return (
    <>
      <LinkComponent href="/cart" title={<Orders orders={orders} />} />
      <div
        style={{
          backgroundImage: `url(${currentAvatar ?? DefaultImage})`,
        }}
        className={styles.accountAvatar}
        onClick={() => {
          setIsChangeAvatarOpen(true);
        }}
      >
        <div className={styles.imageOverlay}>
          <Icons.AddAvatarIcon />
        </div>
      </div>
      <div className={styles.account}>
        <AccountData userContext={userContext} />

        <div className={styles.accountControls}>
          <ul className={styles.accountLinks}>
            {userContext.id !== undefined && (
              <li className={styles.accountLinkItem}>
                <LinkComponent
                  className={styles.accountLink}
                  href={`/user/${String(userContext.id)}`}
                  title={
                    <div className={styles.accountLinkTitle}>
                      <div className={styles.accountLinkIcon}>
                        <Icons.UserIcon />
                      </div>
                      Мой профиль
                    </div>
                  }
                />
              </li>
            )}
            {UserMenu.map((menuItem) => {
              return (
                <li className={styles.accountLinkItem} key={menuItem.href}>
                  <LinkComponent
                    className={styles.accountLink}
                    href={menuItem.href}
                    title={
                      <div className={styles.accountLinkTitle}>
                        <div className={styles.accountLinkIcon}>
                          {menuItem.icon}
                        </div>
                        {menuItem.title}
                      </div>
                    }
                  />
                </li>
              );
            })}
            <li className={styles.accountLinkItem} onClick={onSignOut}>
              <div className={styles.accountLinkIcon}>
                <Icons.LogoutMenu />
              </div>
              Выйти
            </li>
          </ul>
        </div>
      </div>
      {isChangeAvatarOpen && (
        <AvatarPopup
          avatar={currentAvatar}
          onClose={() => {
            setIsChangeAvatarOpen(false);
          }}
          onSubmit={handleSaveAvatar}
          onChange={setNewAvatar}
          error={avatarError}
        />
      )}
    </>
  );
}

export default Account;
