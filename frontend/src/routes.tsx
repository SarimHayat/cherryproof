import type { RouteObject } from "react-router";
import { AppShell } from "@/components/AppShell";
import { FullPage } from "@/components/FullPage";
import { FullPageMessage } from "@/components/FullPageMessage";
import { AuthLayout } from "@/features/auth/AuthLayout";
import { RequireSession, RequireSignedOut } from "@/features/auth/guards";
import { AssistantPage } from "@/pages/AssistantPage";
import { BrokenPage } from "@/pages/BrokenPage";
import { CandidatePage } from "@/pages/CandidatePage";
import { CandidatesPage } from "@/pages/CandidatesPage";
import { ComparePage } from "@/pages/ComparePage";
import { DashboardPage } from "@/pages/DashboardPage";
import { EditCandidatePage } from "@/pages/EditCandidatePage";
import { EditRequirementsPage } from "@/pages/EditRequirementsPage";
import { EditJobPage, NewJobPage } from "@/pages/JobFormPages";
import { HiringPage } from "@/pages/HiringPage";
import { JobPage } from "@/pages/JobPage";
import { JobsPage } from "@/pages/JobsPage";
import { LoginPage } from "@/pages/LoginPage";
import { MatchesPage } from "@/pages/MatchesPage";
import { MatchPage } from "@/pages/MatchPage";
import { MessagesPage } from "@/pages/MessagesPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResumePage } from "@/pages/ResumePage";
import { ResumesPage } from "@/pages/ResumesPage";
import { ScoringPage } from "@/pages/ScoringPage";
import { SettingsPage } from "@/pages/SettingsPage";

export const routes: RouteObject[] = [
  {
    element: <RequireSession />,
    errorElement: (
      <FullPage>
        <BrokenPage />
      </FullPage>
    ),
    hydrateFallbackElement: <FullPageMessage title="Loading" busy />,
    children: [
      {
        element: <AppShell />,
        children: [
          {
            // Inside the shell, so that the menu keeps working when one page breaks.
            errorElement: <BrokenPage />,
            children: [
              { path: "/", element: <DashboardPage /> },
              { path: "/resumes", element: <ResumesPage /> },
              { path: "/resumes/:id", element: <ResumePage /> },
              { path: "/jobs", element: <JobsPage /> },
              { path: "/jobs/new", element: <NewJobPage /> },
              { path: "/jobs/:id", element: <JobPage /> },
              { path: "/jobs/:id/edit", element: <EditJobPage /> },
              { path: "/jobs/:id/requirements", element: <EditRequirementsPage /> },
              { path: "/jobs/:id/matches", element: <MatchesPage /> },
              { path: "/jobs/:id/hiring", element: <HiringPage /> },
              { path: "/matches/:id", element: <MatchPage /> },
              { path: "/settings", element: <SettingsPage /> },
              { path: "/settings/scoring", element: <ScoringPage /> },
              { path: "/settings/messages", element: <MessagesPage /> },
              {
                path: "/analytics",
                // The chart library is large, so it is only loaded when someone opens this page.
                lazy: async () => ({ Component: (await import("@/pages/AnalyticsPage")).AnalyticsPage }),
              },
              { path: "/assistant", element: <AssistantPage /> },
              { path: "/compare", element: <ComparePage /> },
              { path: "/candidates", element: <CandidatesPage /> },
              { path: "/candidates/:id", element: <CandidatePage /> },
              { path: "/candidates/:id/edit", element: <EditCandidatePage /> },
            ],
          },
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
