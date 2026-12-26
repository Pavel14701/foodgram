import { Navigate } from "react-router";
import type { ReactElement, ReactNode } from "react";

export interface ProtectedRouteProps {
  loggedIn: boolean | null;
  children: ReactNode;
}

export function ProtectedRoute({
  loggedIn,
  children,
}: ProtectedRouteProps): ReactElement {
  if (!loggedIn) {
    return <Navigate to="/recipes" replace />;
  }
  return <>{children}</>;
}

export default ProtectedRoute;
