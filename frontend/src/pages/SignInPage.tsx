import { SignIn } from '@clerk/react'
import { useSearchParams } from 'react-router'

import { RETURN_PARAM, safeReturnTarget } from '@/lib/returnTarget'

export function SignInPage() {
  const [params] = useSearchParams()
  // MKC-393 item 2: back to the page that sent the user here. `forceRedirectUrl` wins over the
  // `redirect_url` Clerk reads itself, so an off-site value in the query is never followed.
  const target = safeReturnTarget(params.get(RETURN_PARAM))
  return (
    <div className="flex justify-center">
      <SignIn routing="path" path="/sign-in" forceRedirectUrl={target} />
    </div>
  )
}
