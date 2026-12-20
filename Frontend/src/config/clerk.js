const clerkPubKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY

if (!clerkPubKey) {
  throw new Error('Missing VITE_CLERK_PUBLISHABLE_KEY environment variable')
}

export const clerkConfig = {
  publishableKey: clerkPubKey,
  signInUrl: '/auth/login',
  signUpUrl: '/auth/signup',
  signInFallbackRedirectUrl: '/recruiter/dashboard',
  signUpFallbackRedirectUrl: '/recruiter/dashboard',
}

/**
 * Officially supported Clerk v5 appearance configuration.
 * - Uses `logoPlacement: 'none'` to keep our MockMate Hire branding primary.
 * - Uses `unsafe_disableDevelopmentModeWarnings: true` to remove the dev-mode warning badge.
 * - Does NOT hide Clerk's footer attribution via CSS; removing "Secured by Clerk"
 *   requires the corresponding Clerk Dashboard / plan configuration.
 */
export const clerkAppearance = {
  layout: {
    logoPlacement: 'none',
    socialButtonsPlacement: 'top',
    socialButtonsVariant: 'blockButton',
    showOptionalFields: false,
    unsafe_disableDevelopmentModeWarnings: true,
  },
  variables: {
    colorPrimary: '#635BFF',
    colorText: '#171923',
    colorTextSecondary: '#687083',
    colorBackground: '#FFFFFF',
    colorInputBackground: '#FFFFFF',
    colorInputText: '#171923',
    colorNeutral: '#687083',
    colorDanger: '#DC5555',
    colorSuccess: '#16A36A',
    colorWarning: '#E5A12B',
    borderRadius: '0.625rem',
    fontFamily: "'Inter', system-ui, -apple-system, sans-serif",
    fontSize: '0.9375rem',
    spacingUnit: '0.95rem',
  },
  elements: {
    rootBox: 'w-full',
    cardBox: 'w-full shadow-none border-0 bg-transparent',
    card: 'w-full shadow-none border-0 bg-transparent p-0 gap-5',
    headerTitle: 'hidden',
    headerSubtitle: 'hidden',
    socialButtonsBlockButton:
      'h-10 rounded-lg border border-border-default bg-bg-card text-text-primary text-sm font-medium shadow-xs hover:bg-bg-subtle hover:border-border-strong transition-colors',
    socialButtonsBlockButtonText: 'font-medium text-text-primary',
    dividerLine: 'bg-border-default',
    dividerText: 'text-xs font-medium uppercase tracking-wider text-text-subtle',
    formFieldLabel: 'text-xs font-semibold text-text-secondary',
    formFieldInput:
      'h-10 rounded-lg border border-border-default bg-bg-card text-sm text-text-primary placeholder:text-text-subtle focus:border-brand-primary focus:ring-2 focus:ring-brand-primary/15 transition-all',
    formButtonPrimary:
      'h-10 rounded-lg bg-brand-primary hover:bg-brand-dark text-white text-sm font-semibold shadow-xs transition-colors',
    formFieldAction: 'text-xs font-medium text-brand-primary hover:text-brand-dark',
    identityPreviewEditButton: 'text-brand-primary hover:text-brand-dark',
    otpCodeFieldInput:
      'rounded-lg border border-border-default bg-bg-card text-text-primary focus:border-brand-primary focus:ring-2 focus:ring-brand-primary/15',
    alertText: 'text-xs',
    footer: 'bg-transparent border-t border-border-default pt-4 mt-4',
    footerAction: 'hidden',
  },
}
