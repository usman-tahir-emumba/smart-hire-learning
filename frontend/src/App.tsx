import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { RequireRole } from "./components/RequireRole";
import { ApiConsolePage } from "./pages/ApiConsolePage";
import { CandidateApplicationsPage } from "./pages/candidate/CandidateApplicationsPage";
import { JobBoardPage } from "./pages/JobBoardPage";
import { JobDetailPage } from "./pages/JobDetailPage";
import { LoginPage } from "./pages/LoginPage";
import { OutboxPage } from "./pages/OutboxPage";
import { ProfilePage } from "./pages/ProfilePage";
import { CandidateSearchPage } from "./pages/recruiter/CandidateSearchPage";
import { CreateJobPage } from "./pages/recruiter/CreateJobPage";
import { RecruiterJobPage } from "./pages/recruiter/RecruiterJobPage";
import { RecruiterJobsPage } from "./pages/recruiter/RecruiterJobsPage";
import { RegisterPage } from "./pages/RegisterPage";

function HomeRedirect() {
  const { session, isRestoring } = useAuth();
  if (isRestoring) return <p className="muted">Restoring session…</p>;
  if (!session) return <Navigate to="/login" replace />;
  return <Navigate to={session.account.role === "recruiter" ? "/recruiter/jobs" : "/jobs"} replace />;
}

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomeRedirect />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="jobs" element={<JobBoardPage />} />
        <Route path="jobs/:jobId" element={<JobDetailPage />} />
        <Route path="outbox" element={<OutboxPage />} />
        <Route path="console" element={<ApiConsolePage />} />
        <Route path="profile" element={<RequireRole><ProfilePage /></RequireRole>} />
        <Route
          path="applications"
          element={<RequireRole role="candidate"><CandidateApplicationsPage /></RequireRole>}
        />
        <Route path="recruiter/jobs" element={<RequireRole role="recruiter"><RecruiterJobsPage /></RequireRole>} />
        <Route path="recruiter/jobs/new" element={<RequireRole role="recruiter"><CreateJobPage /></RequireRole>} />
        <Route
          path="recruiter/jobs/:jobId"
          element={<RequireRole role="recruiter"><RecruiterJobPage /></RequireRole>}
        />
        <Route
          path="recruiter/candidates"
          element={<RequireRole role="recruiter"><CandidateSearchPage /></RequireRole>}
        />
        <Route path="*" element={<div className="card"><h2>Page not found</h2></div>} />
      </Route>
    </Routes>
  );
}
