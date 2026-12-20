import { SignIn, SignedIn, SignedOut } from '@clerk/clerk-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { AuthLayout } from '../../layouts/AuthLayout'
import { Badge } from '../../components/ui/Badge'
import { clerkAppearance } from '../../config/clerk'
import { buildAuthPath, getRedirectUrlForRole, getRoleLabel, parseRoleFromSearch } from '../../utils/authRole'

const SIGN_IN_PATH = '/auth/login'

export default function LoginPage() {
  const location = useLocation()
  const role = parseRoleFromSearch(location.search)
  const roleLabel = getRoleLabel(role)
  const redirectUrl = getRedirectUrlForRole(role)

  return (
    <AuthLayout
      badge={roleLabel ? <Badge variant="primary">{roleLabel}</Badge> : null}
      title="Welcome back"
      subtitle={
        roleLabel
          ? `Sign in to your ${roleLabel.toLowerCase()} workspace on MockMate Hire`
          : 'Sign in to continue to MockMate Hire'
      }
    >
      <SignedIn>
        <Navigate to={redirectUrl} replace />
      </SignedIn>

      <SignedOut>
        <SignIn
          routing="path"
          path={SIGN_IN_PATH}
          signUpUrl={buildAuthPath('/auth/signup', role)}
          fallbackRedirectUrl={redirectUrl}
          forceRedirectUrl={redirectUrl}
          appearance={clerkAppearance}
        />
      </SignedOut>

      <p className="text-center text-sm text-text-muted mt-5">
        Don&apos;t have an account?{' '}
        <Link
          to={buildAuthPath('/auth/signup', role)}
          className="text-brand-primary font-semibold hover:underline"
        >
          Sign up
        </Link>
      </p>
    </AuthLayout>
  )
}
