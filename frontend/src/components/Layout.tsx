import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useNotifications } from "../notifications/NotificationContext";

export function Layout() {
  const { session, signOut } = useAuth();
  const { outbox } = useNotifications();
  const navigate = useNavigate();
  const role = session?.account.role;

  return (
    <div className="app-shell">
      <header className="top-bar">
        <span className="brand">SmartHire · test console</span>
        <nav>
          {role === "recruiter" && (
            <>
              <NavLink to="/recruiter/jobs" end>My jobs</NavLink>
              <NavLink to="/recruiter/jobs/new">Post a job</NavLink>
              <NavLink to="/recruiter/candidates">Find candidates</NavLink>
            </>
          )}
          {role === "candidate" && <NavLink to="/applications">My applications</NavLink>}
          <NavLink to="/jobs">Job board</NavLink>
          <NavLink to="/outbox">Email outbox ({outbox.length})</NavLink>
          <NavLink to="/console">API console</NavLink>
        </nav>
        <div className="session">
          {session ? (
            <>
              <NavLink to="/profile" title={session.account.id}>
                {session.fullName} <span className={`badge badge-${role}`}>{role}</span>
              </NavLink>
              <button
                className="secondary"
                onClick={() => {
                  signOut();
                  navigate("/login");
                }}
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login">Sign in</NavLink>
              <NavLink to="/register">Register</NavLink>
            </>
          )}
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
