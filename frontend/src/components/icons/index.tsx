import type { ReactElement, SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function StarIcon(props: IconProps): ReactElement {
  return (
    <svg width={22} height={21} fill="none" {...props}>
      <path
        d="M11 1l3.09 6.26L21 8.27l-5 4.87 1.18 6.88L11 16.77l-6.18 3.25L6 13.14 1 8.27l6.91-1.01L11 1z"
        stroke="#F9A62B"
      />
    </svg>
  );
}

function StarActiveIcon(props: IconProps): ReactElement {
  return (
    <svg width={22} height={21} fill="none" {...props}>
      <path
        d="M11 1l3.09 6.26L21 8.27l-5 4.87 1.18 6.88L11 16.77l-6.18 3.25L6 13.14 1 8.27l6.91-1.01L11 1z"
        stroke="#F9A62B"
        fill="#F9A62B"
      />
    </svg>
  );
}

function LikeIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={22}
      height={28}
      fill="none"
      {...props}
    >
      <path
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M20.916 26.75 11 19.667 1.083 26.75V4.083A2.833 2.833 0 0 1 3.916 1.25h14.167a2.833 2.833 0 0 1 2.833 2.833V26.75Z"
      />
    </svg>
  );
}

function LikeActiveIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={22}
      height={28}
      fill="none"
      {...props}
    >
      <path
        fill="#000"
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M20.916 26.75 11 19.667 1.083 26.75V4.083A2.833 2.833 0 0 1 3.916 1.25h14.167a2.833 2.833 0 0 1 2.833 2.833V26.75Z"
      />
    </svg>
  );
}

function ClockIcon(props: IconProps): ReactElement {
  return (
    <svg
      width={20}
      height={20}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M10 18.333a8.333 8.333 0 100-16.666 8.333 8.333 0 000 16.666z"
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M10 5v5l2.5 2.5"
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function UserIcon(props: IconProps): ReactElement {
  return (
    <svg
      width={20}
      height={20}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M17.5 18.333V16.39c0-1.031-.417-2.02-1.16-2.75a3.994 3.994 0 00-2.798-1.139H5.625c-1.05 0-2.057.41-2.799 1.139a3.855 3.855 0 00-1.16 2.75v1.944M9.583 9.167a3.75 3.75 0 100-7.5 3.75 3.75 0 000 7.5z"
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function CheckIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={13}
      height={10}
      fill="none"
      {...props}
    >
      <path
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="m1 5 3.536 3.535 7.07-7.07"
      />
    </svg>
  );
}

function ArrowLeftIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={16}
      height={16}
      fill="none"
      viewBox="0 0 16 16"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M10 3 5 8l5 5"
      />
    </svg>
  );
}

function ArrowUpIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={14}
      height={14}
      fill="none"
      viewBox="0 0 16 16"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M3 10 8 5l5 5"
      />
    </svg>
  );
}

function ArrowDownIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={14}
      height={14}
      fill="none"
      viewBox="0 0 16 16"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="m3 6 5 5 5-5"
      />
    </svg>
  );
}

function ArrowRightIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={16}
      height={16}
      fill="none"
      viewBox="0 0 16 16"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="m6 3 5 5-5 5"
      />
    </svg>
  );
}

function PlusIcon(props: IconProps): ReactElement {
  return (
    <svg
      width={16}
      height={17}
      viewBox="0 0 16 20"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M14 10H2"
        stroke="#FFF"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M8 4V16"
        stroke="#FFF"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function DoneIcon(props: IconProps): ReactElement {
  return (
    <svg
      width={16}
      height={12}
      fill="transparent"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M1 6l4.667 5L15 1"
        stroke={props.color ?? "#4A61DD"}
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function IngredientDeleteIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={18}
      height={19}
      fill="none"
      {...props}
    >
      <path
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.4}
        d="M14 14.5 4 4.5M14 4.5l-10 10"
      />
    </svg>
  );
}

function SavedMenuIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={10}
      height={12}
      fill="none"
      {...props}
    >
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M9.084 11.25 5 8.333.917 11.25V1.917A1.167 1.167 0 0 1 2.084.75h5.833a1.167 1.167 0 0 1 1.167 1.167v9.333Z"
      />
    </svg>
  );
}

function SubscriptionsMenuIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={12}
      height={14}
      fill="none"
      {...props}
    >
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M8.917 9.466c1.36.32 2.333 1.185 2.333 2.2M.75 11.667c0-1.289 1.567-2.333 3.5-2.333s3.5 1.044 3.5 2.333M7.75 7.583a2.333 2.333 0 0 0 0-4.667M4.25 7.583a2.333 2.333 0 1 0 0-4.666 2.333 2.333 0 0 0 0 4.666Z"
      />
    </svg>
  );
}

function LogoutMenuIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={12}
      height={14}
      fill="none"
      {...props}
    >
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M3.25 2.333h3.833a2 2 0 0 1 2 2v5.334a2 2 0 0 1-2 2H3.25M2.667 8.75.917 7m0 0 1.75-1.75M.917 7H6.75"
      />
    </svg>
  );
}

function ResetPasswordMenuIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={12}
      height={14}
      fill="none"
      {...props}
    >
      <g
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        clipPath="url(#index_svg__a)"
      >
        <path d="M1.195 5.236a3.788 3.788 0 0 1 1.11-1.57 4.066 4.066 0 0 1 1.77-.864 4.188 4.188 0 0 1 1.989.056 4.036 4.036 0 0 1 1.712.962l2.057 1.837M1.166 7.343 3.222 9.18a4.037 4.037 0 0 0 1.713.963 4.188 4.188 0 0 0 1.989.055 4.066 4.066 0 0 0 1.77-.864 3.789 3.789 0 0 0 1.11-1.57" />
        <path d="M9.941 3.034v2.708H7.233M1.112 9.967V7.258h2.709" />
      </g>
      <defs>
        <clipPath id="index_svg__a">
          <path fill="#fff" d="M0 0h12v14H0z" />
        </clipPath>
      </defs>
    </svg>
  );
}

function CartIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={24}
      height={24}
      fill="none"
      {...props}
    >
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M6.667 3 4 6.6v12.6c0 .477.187.935.52 1.273.334.337.786.527 1.258.527h12.444c.472 0 .924-.19 1.257-.527.334-.338.521-.796.521-1.273V6.6L17.333 3H6.667ZM4 7h16"
      />
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M16 11a4 4 0 1 1-8 0"
      />
    </svg>
  );
}

function AddUserIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={18}
      height={24}
      fill="none"
      {...props}
    >
      <g
        stroke="#000"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.6}
        clipPath="url(#Minus_L_svg__a)"
      >
        <path d="M6 18c0-1.473 2.09-3 4.667-3s4.666 1.527 4.666 3M3 15.334v-4M1 13.334h4M10.667 12.667a3.333 3.333 0 1 0 0-6.667 3.333 3.333 0 0 0 0 6.667Z" />
      </g>
      <defs>
        <clipPath id="Minus_L_svg__a">
          <path fill="#fff" d="M0 0h18v24H0z" />
        </clipPath>
      </defs>
    </svg>
  );
}

function ReceiptDeleteIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={24}
      height={24}
      fill="none"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M8.571 7V4.8c0-.477.181-.935.503-1.273A1.674 1.674 0 0 1 10.286 3h3.428c.455 0 .891.19 1.213.527.321.338.502.796.502 1.273V7M19 7l-1 12.2c0 .477-.18.935-.502 1.273a1.674 1.674 0 0 1-1.212.527H7.714c-.454 0-.89-.19-1.212-.527A1.847 1.847 0 0 1 6 19.2L5 7h14ZM4 7h16M10 11v5M14 11v5"
      />
    </svg>
  );
}

function ArrowExpandIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={14}
      height={8}
      fill="none"
      {...props}
    >
      <path
        stroke="#14181F"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M12.833 1 6.999 6.833 1.166 1"
      />
    </svg>
  );
}

function PaginationArrowIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={7}
      height={12}
      fill="none"
      {...props}
    >
      <path
        stroke="#fff"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M5.466 10.4 1.066 6l4.4-4.4"
      />
    </svg>
  );
}

function PopupCloseIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={14}
      height={14}
      fill="none"
      {...props}
    >
      <path
        stroke="#A0A0A0"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.5}
        d="M13 13 1 1M13 1 1 13"
      />
    </svg>
  );
}

function AddAvatarIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={24}
      height={24}
      viewBox="0 0 24 24"
      fill="none"
      {...props}
    >
      <path
        d="M21 17.4444C21 17.857 20.8276 18.2527 20.5207 18.5444C20.2138 18.8361 19.7976 19 19.3636 19H4.63636C4.20237 19 3.78616 18.8361 3.47928 18.5444C3.1724 18.2527 3 17.857 3 17.4444V8.88889C3 8.47633 3.1724 8.08067 3.47928 7.78894C3.78616 7.49722 4.20237 7.33333 4.63636 7.33333H7.90909L9.54545 5H14.4545L16.0909 7.33333H19.3636C19.7976 7.33333 20.2138 7.49722 20.5207 7.78894C20.8276 8.08067 21 8.47633 21 8.88889V17.4444Z"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M12 16C13.6569 16 15 14.6569 15 13C15 11.3431 13.6569 10 12 10C10.3431 10 9 11.3431 9 13C9 14.6569 10.3431 16 12 16Z"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function DeleteAvatarIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={24}
      height={24}
      viewBox="0 0 24 24"
      fill="none"
      {...props}
    >
      <path
        d="M8.57143 7V4.8C8.57143 4.32261 8.75204 3.86477 9.07353 3.52721C9.39502 3.18964 9.83106 3 10.2857 3H13.7143C14.1689 3 14.605 3.18964 14.9265 3.52721C15.248 3.86477 15.4286 4.32261 15.4286 4.8V7M19 7L18 19.2C18 19.6774 17.8194 20.1352 17.4979 20.4728C17.1764 20.8104 16.7404 21 16.2857 21H7.71429C7.25963 21 6.82359 20.8104 6.5021 20.4728C6.18061 20.1352 6 19.6774 6 19.2L5 7H19Z"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M4 7H5.77778H20"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M10 11V16"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M14 11V16"
        stroke="white"
        strokeWidth={1.4}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function CopyLinkIcon(props: IconProps): ReactElement {
  return (
    <svg
      width={28}
      height={28}
      viewBox="0 0 800 800"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        id="Path"
        fill="#000000"
        stroke="none"
        d="M 0 636.799988 C 0 676.266663 13.866667 709.866659 41.600002 737.599976 C 69.333337 765.333293 102.933339 779.199951 142.400009 779.199951 L 616 779.199951 C 654.93335 779.199951 688.266683 765.333293 716 737.599976 C 743.733358 709.866659 757.600037 676.266663 757.600037 636.799988 L 757.600037 432.000031 L 663.200012 511.200012 L 663.200012 636.799988 C 663.200012 650.133321 658.666667 661.333333 649.599976 670.400024 C 640.533325 679.466675 629.333333 684.266663 616 684.799988 L 142.400009 684.799988 C 129.066666 684.799988 117.866664 680 108.800003 670.400024 C 99.733337 660.800008 95.200005 649.599996 95.200005 636.799988 L 95.200005 163.200012 C 95.200005 150.400004 99.733337 139.199992 108.800003 129.599976 C 117.866664 120 129.066666 115.466675 142.400009 116 L 379.200012 116 L 379.200012 21.599976 L 142.400009 21.599976 C 102.933339 21.599976 69.333337 35.466654 41.600002 63.200012 C 13.866667 90.933329 0 124.266663 0 163.200012 L 0 636.799988 Z M 142.400009 495.200012 C 142.400009 541.066671 151.46667 585.06665 169.599991 627.199951 C 178.133326 578.133301 196.799998 533.599976 225.600006 493.599976 C 254.399994 453.599996 290.133331 421.333333 332.800018 396.799988 C 375.466665 372.266663 422.399994 358.400004 473.600006 355.200012 L 473.600006 495.200012 L 757.600037 258.400024 L 473.600006 21.599976 L 473.600006 163.200012 C 428.800018 163.200012 385.866679 172 344.799988 189.599976 C 303.733337 207.199992 268.53334 230.933329 239.199997 260.799988 C 209.866664 290.666667 186.133331 325.866669 168 366.399994 C 149.866669 406.933319 141.333338 449.866659 142.400009 495.200012 Z M 800 552 L 800 552 L 800 552 L 800 552 Z"
      />
    </svg>
  );
}

function PlayIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={24}
      height={24}
      viewBox="0 0 24 24"
      fill="none"
      {...props}
    >
      <circle cx={12} cy={12} r={11} fill="#000000" />
      <path d="M10 8.5v7l6-3.5-6-3.5z" fill="#FF8413" />
    </svg>
  );
}

function SearchIcon(props: IconProps): ReactElement {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={14}
      height={14}
      viewBox="0 0 14 14"
      fill="none"
      {...props}
    >
      <circle cx={5.5} cy={5.5} r={4.75} stroke="#A0A0A0" strokeWidth={1.5} />
      <path
        d="m9.3 9.3 3.2 3.2"
        stroke="#A0A0A0"
        strokeWidth={1.5}
        strokeLinecap="round"
      />
    </svg>
  );
}

export const Icons = {
  StarIcon,
  ReceiptDelete: ReceiptDeleteIcon,
  PopupClose: PopupCloseIcon,
  Cart: CartIcon,
  StarActiveIcon,
  AddUser: AddUserIcon,
  ClockIcon,
  UserIcon,
  PaginationArrow: PaginationArrowIcon,
  CheckIcon,
  ArrowLeftIcon,
  ArrowUp: ArrowUpIcon,
  ArrowDown: ArrowDownIcon,
  IngredientDelete: IngredientDeleteIcon,
  ArrowRightIcon,
  PlusIcon,
  DoneIcon,
  LikeIcon,
  LikeActiveIcon,
  ArrowExpand: ArrowExpandIcon,
  SavedMenu: SavedMenuIcon,
  SubscriptionsMenu: SubscriptionsMenuIcon,
  LogoutMenu: LogoutMenuIcon,
  ResetPasswordMenu: ResetPasswordMenuIcon,
  AddAvatarIcon,
  DeleteAvatarIcon,
  CopyLinkIcon,
  PlayIcon,
  SearchIcon,
};

export default Icons;
