import { lazy, Suspense } from "react"
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom"
import { AuthProvider } from "./auth/AuthContext.tsx"
import { homePath, type AppRole } from "./auth/types.ts"
import { useAuth } from "./auth/useAuth.ts"
const AdminOverview = lazy(() => import("./pages/admin/Overview.tsx").then((m) => ({ default: m.AdminOverview })))
const AdminPeople = lazy(() => import("./pages/admin/People.tsx").then((m) => ({ default: m.AdminPeople })))
const AdminVehicles = lazy(() => import("./pages/admin/Vehicles.tsx").then((m) => ({ default: m.AdminVehicles })))
const AdminAreas = lazy(() => import("./pages/admin/Areas.tsx").then((m) => ({ default: m.AdminAreas })))
const AdminReference = lazy(() => import("./pages/admin/Reference.tsx").then((m) => ({ default: m.AdminReference })))
const CitizenHome = lazy(() => import("./pages/citizen/Home.tsx").then((m) => ({ default: m.CitizenHome })))
const MyReports = lazy(() => import("./pages/citizen/MyReports.tsx").then((m) => ({ default: m.MyReports })))
const CitizenReportDetail = lazy(() => import("./pages/citizen/ReportDetail.tsx").then((m) => ({ default: m.CitizenReportDetail })))
const ReportWaste = lazy(() => import("./pages/citizen/ReportWaste.tsx").then((m) => ({ default: m.ReportWaste })))
const DriverRoute = lazy(() => import("./pages/driver/MyRoute.tsx").then((m) => ({ default: m.DriverRoute })))
const DriverVehicle = lazy(() => import("./pages/driver/MyVehicle.tsx").then((m) => ({ default: m.DriverVehicle })))
const Profile = lazy(() => import("./pages/Profile.tsx").then((m) => ({ default: m.Profile })))
import { Landing } from "./pages/public/Landing.tsx"
const About = lazy(() => import("./pages/public/About.tsx").then((m) => ({ default: m.About })))
const CityMap = lazy(() => import("./pages/public/CityMap.tsx").then((m) => ({ default: m.CityMap })))
const HowItWorks = lazy(() => import("./pages/public/HowItWorks.tsx").then((m) => ({ default: m.HowItWorks })))
const Guide = lazy(() => import("./pages/public/Guide.tsx").then((m) => ({ default: m.Guide })))
import { NotFound } from "./pages/public/NotFound.tsx"
import { Register } from "./pages/public/Register.tsx"
import { SignIn } from "./pages/public/SignIn.tsx"
const SupervisorJobDetail = lazy(() => import("./pages/supervisor/JobDetail.tsx").then((m) => ({ default: m.SupervisorJobDetail })))
const SupervisorJobs = lazy(() => import("./pages/supervisor/Jobs.tsx").then((m) => ({ default: m.SupervisorJobs })))
const SupervisorReportDetail = lazy(() => import("./pages/supervisor/ReportDetail.tsx").then((m) => ({ default: m.SupervisorReportDetail })))
const SupervisorReports = lazy(() => import("./pages/supervisor/Reports.tsx").then((m) => ({ default: m.SupervisorReports })))
const SupervisorTeam = lazy(() => import("./pages/supervisor/Team.tsx").then((m) => ({ default: m.SupervisorTeam })))
const SupervisorToday = lazy(() => import("./pages/supervisor/Today.tsx").then((m) => ({ default: m.SupervisorToday })))
const SetuAI = lazy(() => import("./pages/supervisor/SetuAI.tsx").then((m) => ({ default: m.SetuAI })))
const WorkerJobDetail = lazy(() => import("./pages/worker/JobDetail.tsx").then((m) => ({ default: m.WorkerJobDetail })))
const WorkerJobs = lazy(() => import("./pages/worker/MyJobs.tsx").then((m) => ({ default: m.WorkerJobs })))
import { Shell } from "./ui/Shell.tsx"
import { ErrorNote, Loading } from "./ui/ui.tsx"

function RequireRole({ role }: { role: AppRole }) {
  const auth = useAuth()
  const location = useLocation()
  if (auth.status === "loading") return <Loading label="Signing you in…" />
  if (auth.status === "error") {
    return (
      <div className="mx-auto grid max-w-md gap-4 px-4 py-16">
        <ErrorNote message={auth.error ?? "Your account could not be loaded."} />
        <button type="button" className="btn btn-primary" onClick={() => void auth.signOut()}>
          Sign out
        </button>
      </div>
    )
  }
  if (!auth.account) return <Navigate to="/sign-in" replace state={{ from: location.pathname, reason: "session" }} />
  if (!auth.account.roles.includes(role)) return <Navigate to={homePath(auth.account.roles)} replace />
  return <Outlet />
}

function HomeRedirect() {
  const auth = useAuth()
  if (auth.status === "loading") return <Loading />
  if (!auth.account) return <Navigate to="/sign-in" replace />
  return <Navigate to={homePath(auth.account.roles)} replace />
}

function area(role: AppRole, pages: { path?: string; element: React.ReactNode }[]) {
  return (
    <Route path={`app/${role}`} element={<RequireRole role={role} />}>
      <Route element={<Shell role={role} />}>
        {pages.map((page) =>
          page.path ? <Route key={page.path} path={page.path} element={page.element} /> : <Route key="index" index element={page.element} />,
        )}
        <Route path="profile" element={<Profile />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Route>
  )
}

export function AppRoutes() {
  return (
    <Routes>
      <Route index element={<Landing />} />
      <Route path="sign-in" element={<SignIn />} />
      <Route path="register" element={<Register />} />
      <Route path="how-it-works" element={<HowItWorks />} />
      <Route path="map" element={<CityMap />} />
      <Route path="guide" element={<Guide />} />
      <Route path="about" element={<About />} />
      <Route path="app" element={<HomeRedirect />} />
      {area("citizen", [
        { element: <CitizenHome /> },
        { path: "report", element: <ReportWaste /> },
        { path: "reports", element: <MyReports /> },
        { path: "reports/:id", element: <CitizenReportDetail /> },
      ])}
      {area("supervisor", [
        { element: <SupervisorToday /> },
        { path: "reports", element: <SupervisorReports /> },
        { path: "reports/:id", element: <SupervisorReportDetail /> },
        { path: "jobs", element: <SupervisorJobs /> },
        { path: "jobs/:id", element: <SupervisorJobDetail /> },
        { path: "team", element: <SupervisorTeam /> },
        { path: "assistant", element: <SetuAI /> },
      ])}
      {area("worker", [
        { element: <WorkerJobs /> },
        { path: "jobs/:id", element: <WorkerJobDetail /> },
      ])}
      {area("driver", [
        { element: <DriverRoute /> },
        { path: "vehicle", element: <DriverVehicle /> },
      ])}
      {area("administrator", [
        { element: <AdminOverview /> },
        { path: "people", element: <AdminPeople /> },
        { path: "vehicles", element: <AdminVehicles /> },
        { path: "areas", element: <AdminAreas /> },
        { path: "reference", element: <AdminReference /> },
        { path: "assistant", element: <SetuAI /> },
      ])}
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<Loading />}>
          <AppRoutes />
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  )
}
