import type { RouteObject } from "react-router";
import { AppShell } from "@/components/AppShell";
import { AuthLayout } from "@/features/auth/AuthLayout";
import { RequireSession, RequireSignedOut } from "@/features/auth/guards";
import { CandidatePage } from "@/pages/CandidatePage";
import { CandidatesPage } from "@/pages/CandidatesPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { EditCandidatePage } from "@/pages/EditCandidatePage";
import { LoginPage } from "@/pages/LoginPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResumesPage } from "@/pages/ResumesPage";

export const routes: RouteObject[] = [
  {
    element: <RequireSession />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: "/", element: <DashboardPage /> },
          { path: "/resumes", element: <ResumesPage /> },
          { path: "/candidates", element: <CandidatesPage /> },
          { path: "/candidates/:id", element: <CandidatePage /> },
          { path: "/candidates/:id/edit", element: <EditCandidatePage /> },
        ],
      },
    ],
  },
  {
    element: <RequireSignedOut />,
    children: [
      {
        element: <AuthLayout />,
        children: [
          { path: "/login", element: <LoginPage /> },
          { path: "/register", element: <RegisterPage /> },
        ],
      },
    ],
  },
  { path: "*", element: <NotFoundPage /> },
];
