import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import type { UserRole } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function RequireRole({ role, children }: { role?: UserRole; children: ReactNode }) {
  const { session, isRestoring } = useAuth();
  const location = useLocation();
  if (isRestoring) return <p className="muted">Restoring session…</p>;
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (role && session.account.role !== role) {
    return (
      <div className="card">
        <h2>Not available for {session.account.role}s</h2>
        <p className="muted">This page is for {role}s. Sign in with a {role} account to use it.</p>
      </div>
    );
  }
  return <>{children}</>;
}
