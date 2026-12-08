import { Route, Routes } from 'react-router'

import { AppShell } from '@/components/AppShell'
import { RequireAdmin } from '@/components/RequireAdmin'
import { RequireSignIn } from '@/components/RequireSignIn'
import { AdminPage } from '@/pages/AdminPage'
import { AdvisorPage } from '@/pages/AdvisorPage'
import { AdvisorRulesPage } from '@/pages/AdvisorRulesPage'
import { CatalogueRoute } from '@/pages/CataloguePage'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { EvalSetsPage } from '@/pages/EvalSetsPage'
import { DemoPage } from '@/pages/demo/DemoPage'
import { HomePage } from '@/pages/HomePage'
import { ModelsPage } from '@/pages/ModelsPage'
import { ReviewPage } from '@/pages/ReviewPage'
import { RunsPage } from '@/pages/RunsPage'
import { SignInPage } from '@/pages/SignInPage'

// MKC-36: the two catalogue operators until lane A serves an operator list.
const ADVISOR_OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/sign-in/*" element={<SignInPage />} />
        <Route
          path="/advisor"
          element={
            <RequireSignIn>
              <AdvisorPage operators={ADVISOR_OPERATORS} />
            </RequireSignIn>
          }
        />
        <Route
          path="/catalogue"
          element={
            <RequireSignIn>
              <CatalogueRoute />
            </RequireSignIn>
          }
        />
        {/* MKC-43: the public demo, outside RequireAdmin and without sign-in. */}
        <Route path="/demo" element={<DemoPage />} />
        <Route
          path="/admin"
          element={
            <RequireAdmin>
              <AdminPage />
            </RequireAdmin>
          }
        />
        {/* MKC-595.14 (decision 287): the role models and prompts, edited with a reason. */}
        <Route
          path="/admin/models"
          element={
            <RequireAdmin>
              <ModelsPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/advisor/rules"
          element={
            <RequireAdmin>
              <AdvisorRulesPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/review"
          element={
            <RequireAdmin>
              <ReviewPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/eval/sets"
          element={
            <RequireAdmin>
              <EvalSetsPage />
            </RequireAdmin>
          }
        />
        {/* MKC-42: the committed eval reports, read at build time; no backend route. */}
        <Route
          path="/eval/reports"
          element={
            <RequireAdmin>
              <EvalReportsPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/runs"
          element={
            <RequireAdmin>
              <RunsPage operators={ADVISOR_OPERATORS} />
            </RequireAdmin>
          }
        />
      </Routes>
    </AppShell>
  )
}
