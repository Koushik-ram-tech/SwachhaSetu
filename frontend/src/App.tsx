import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { AuthProvider } from "./auth/AuthContext.tsx"
import { PlannedState } from "./components/PlannedState.tsx"
import { PublicLayout } from "./components/PublicLayout.tsx"
import { RequireRole } from "./components/RequireRole.tsx"
import { RoleShell } from "./components/RoleShell.tsx"
import { AboutPage } from "./pages/AboutPage.tsx"
import { LandingPage } from "./pages/LandingPage.tsx"
import { NotFoundPage } from "./pages/NotFoundPage.tsx"
import { ProfilePage } from "./pages/ProfilePage.tsx"
import { RegisterPage } from "./pages/RegisterPage.tsx"
import { BlocksPage } from "./pages/operations/BlocksPage.tsx"
import { DatasetsPage } from "./pages/operations/DatasetsPage.tsx"
import { FacilitiesPage } from "./pages/operations/FacilitiesPage.tsx"
import { FleetPage } from "./pages/operations/FleetPage.tsx"
import { OperationsHome } from "./pages/operations/OperationsHome.tsx"
import { PlannerPage } from "./pages/operations/PlannerPage.tsx"
import { ProvenancePage } from "./pages/operations/ProvenancePage.tsx"
import { TasksPage } from "./pages/operations/TasksPage.tsx"
import { WorkforcePage } from "./pages/operations/WorkforcePage.tsx"
import { CitizenComplaintDetailPage, CitizenComplaintsPage } from "./pages/CitizenComplaintsPage.tsx"
import { SupervisorComplaintDetailPage, SupervisorComplaintsPage } from "./pages/operations/ComplaintsPage.tsx"
import { ReportWastePage } from "./pages/ReportWastePage.tsx"
import { RoleHomePage } from "./pages/RoleHomePage.tsx"
import { SignInPage } from "./pages/SignInPage.tsx"
import { UnauthorizedPage } from "./pages/UnauthorizedPage.tsx"
import { ThemeProvider } from "./theme/ThemeContext.tsx"
import { ReferencePreview } from "./pages/ReferencePreview.tsx"

export function AppRoutes() {
  return (
    <Routes>
      <Route index element={<LandingPage />} />
      <Route path="__reference" element={<ReferencePreview />} />
      <Route element={<PublicLayout />}>
        <Route path="about" element={<AboutPage />} />
        <Route path="sign-in" element={<SignInPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="unauthorized" element={<UnauthorizedPage />} />
      </Route>

      <Route path="app/citizen" element={<RequireRole role="citizen" />}>
        <Route element={<RoleShell role="citizen" />}>
          <Route index element={<RoleHomePage role="citizen" />} />
          <Route path="report" element={<ReportWastePage />} />
          <Route path="complaints" element={<CitizenComplaintsPage />} />
          <Route path="complaints/:complaintId" element={<CitizenComplaintDetailPage />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="app/supervisor" element={<RequireRole role="supervisor" />}>
        <Route element={<RoleShell role="supervisor" />}>
          <Route index element={<RoleHomePage role="supervisor" />} />
          <Route path="workforce" element={<WorkforcePage />} />
          <Route path="fleet" element={<FleetPage />} />
          <Route path="tasks" element={<TasksPage />} />
          <Route path="blocks" element={<BlocksPage />} />
          <Route path="provenance" element={<ProvenancePage />} />
          <Route path="complaints" element={<SupervisorComplaintsPage />} />
          <Route path="complaints/:complaintId" element={<SupervisorComplaintDetailPage />} />
          <Route path="planner" element={<PlannerPage />} />
          <Route path="recovery" element={<PlannedState title="Disruption recovery" detail="Absence and breakdown recovery are a later stage." />} />
          <Route path="facilities" element={<FacilitiesPage />} />
          <Route path="analytics" element={<PlannedState title="Analytics" detail="Experiment comparison is not available. No sample rates are shown." />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="app/worker" element={<RequireRole role="worker" />}>
        <Route element={<RoleShell role="worker" />}>
          <Route index element={<RoleHomePage role="worker" />} />
          <Route path="tasks" element={<PlannedState title="Assigned tasks" detail="A worker’s task list is not assigned yet." />} />
          <Route path="issue" element={<PlannedState title="Report issue" detail="Field issue reporting is a later stage." />} />
          <Route path="evidence" element={<PlannedState title="Cleanup evidence" detail="Completion photographs are not collected yet." />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="app/driver" element={<RequireRole role="driver" />}>
        <Route element={<RoleShell role="driver" />}>
          <Route index element={<RoleHomePage role="driver" />} />
          <Route path="vehicle" element={<PlannedState title="Assigned vehicle" detail="No vehicle is assigned in this stage." />} />
          <Route path="routes" element={<PlannedState title="Collection routes" detail="Sequenced stops are not available." />} />
          <Route path="breakdown" element={<PlannedState title="Report breakdown" detail="Breakdown reporting is a later stage." />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="app/administrator" element={<RequireRole role="administrator" />}>
        <Route element={<RoleShell role="administrator" />}>
          <Route index element={<RoleHomePage role="administrator" />} />
          <Route path="users" element={<PlannedState title="User management" detail="Role changes stay in the database seed for this stage." />} />
          <Route path="datasets" element={<DatasetsPage />} />
          <Route path="configuration" element={<OperationsHome title="Scenario configuration" />} />
          <Route path="provenance" element={<ProvenancePage />} />
          <Route path="experiments" element={<PlannedState title="Research experiments" detail="Baseline comparison is not running." />} />
          <Route path="audit" element={<PlannedState title="Audit logs" detail="The audit table exists for administrators through the database. This screen does not list it yet." />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="app" element={<Navigate to="/" replace />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  )
}
