import { useEffect, useState } from 'react'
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
import { operatorOptions, type OperatorEntry, type OperatorOption } from '@/lib/operators'
import { ModelsPage } from '@/pages/ModelsPage'
import { OperatorsPage } from '@/pages/OperatorsPage'
import { ReviewPage } from '@/pages/ReviewPage'
import { RunsPage } from '@/pages/RunsPage'
import { ShowcasePage } from '@/pages/ShowcasePage'
import { SignInPage } from '@/pages/SignInPage'

// MKC-595.15 (decision 288): the Runs page and the Advisor take their operators from
// `GET /api/operators`, loaded once when the page mounts (inside its guard, so a signed-out
// visitor asks nothing). Runs: the operators with a segmenter; Advisor: those with approved
// records. A failed or unexpected answer leaves the select empty; the page still renders.
const WITH_SEGMENTER = (entry: OperatorEntry) => entry.segmenter === true
const WITH_RECORDS = (entry: OperatorEntry) => entry.records > 0

function useOperatorOptions(keep: (entry: OperatorEntry) => boolean): OperatorOption[] {
  const [options, setOptions] = useState<OperatorOption[]>([])
  useEffect(() => {
    let live = true
    void operatorOptions(keep).then((loaded) => live && setOptions(loaded))
    return () => {
      live = false
    }
  }, [keep])
  return options
}

function RunsRoute() {
  return <RunsPage operators={useOperatorOptions(WITH_SEGMENTER)} />
}

function AdvisorRoute() {
  return <AdvisorPage operators={useOperatorOptions(WITH_RECORDS)} />
}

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
              <AdvisorRoute />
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
        {/* MKC-595.15 (decision 288): the supported operators and their sources, read only. */}
        <Route
          path="/operators"
          element={
            <RequireSignIn>
              <OperatorsPage />
            </RequireSignIn>
          }
        />
        {/* MKC-43: the public demo, outside RequireAdmin and without sign-in. */}
        <Route path="/demo" element={<DemoPage />} />
        {/* MKC-615 (decision 290): the public showcase page, outside RequireSignIn and RequireAdmin. */}
        <Route path="/about" element={<ShowcasePage />} />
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
              <RunsRoute />
            </RequireAdmin>
          }
        />
      </Routes>
    </AppShell>
  )
}
