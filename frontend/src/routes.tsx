import type { RouteObject } from "react-router";
import { AppShell } from "@/components/AppShell";
import { AuthLayout } from "@/features/auth/AuthLayout";
import { RequireSession, RequireSignedOut } from "@/features/auth/guards";
import { DashboardPage } from "@/pages/DashboardPage";
import { LoginPage } from "@/pages/LoginPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { RegisterPage } from "@/pages/RegisterPage";

export const routes: RouteObject[] = [
  {
    element: <RequireSession />,
    children: [{ element: <AppShell />, children: [{ path: "/", element: <DashboardPage /> }] }],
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
