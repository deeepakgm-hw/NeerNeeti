import type { AuthUser } from '../api/client'
import type { RouteKey } from '../components/TopNav'
import { About } from './About'

interface SettingsPageProps {
  authUser: AuthUser | null
  onNavigate: (r: RouteKey) => void
  onResetDone: () => Promise<void>
}

export function SettingsPage({ authUser, onNavigate, onResetDone }: SettingsPageProps) {
  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <div className="mb-8 rounded-card border border-line bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-display text-3xl font-bold text-ink">Platform Settings</h1>
            <p className="mt-1 text-sm text-muted">
              Active session:{' '}
              <strong>{authUser ? `${authUser.name} (${authUser.role})` : 'Demo Coordinator'}</strong>
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('login')}
            className="min-h-[44px] rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite"
          >
            Login / Switch Role
          </button>
        </div>
      </div>

      <About onResetDone={onResetDone} />
    </div>
  )
}
