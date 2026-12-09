import { SignIn } from '@clerk/react'
import { useSearchParams } from 'react-router'

import { Panel } from '@/components/ui/panel'
import { RETURN_PARAM, safeReturnTarget } from '@/lib/returnTarget'

// MKC-595.11 (direction B): Clerk's own sign-in sits in a panel; its fields, providers and
// messages come from Clerk and are not redrawn here.

export function SignInPage() {
  const [params] = useSearchParams()
  // MKC-393 item 2: back to the page that sent the user here. `forceRedirectUrl` wins over the
  // `redirect_url` Clerk reads itself, so an off-site value in the query is never followed.
  const target = safeReturnTarget(params.get(RETURN_PARAM))
  return (
    <div className="space-y-4">
      <div className="max-w-[72ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Sign in to continue</h1>
        <p className="text-sm text-muted-foreground">
          After sign-in you go to <span className="font-mono text-foreground">{target}</span>.
        </p>
      </div>
      <Panel label="Sign in" className="w-fit max-w-full" bodyClassName="space-y-3 p-3">
        <SignIn routing="path" path="/sign-in" forceRedirectUrl={target} />
        <p className="max-w-[46ch] text-xs text-muted-foreground">
          Only an address inside this app is followed after sign-in. An off-site return address is ignored and you
          land on Home.
        </p>
      </Panel>
    </div>
  )
}
