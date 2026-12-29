import { useState, type FormEvent } from 'react'
import { GoogleLogin } from '@react-oauth/google'
import { BrandMark, Icon } from './components/Icons'

type AuthMode = 'login' | 'signup'

type AuthScreenProps = {
  busy: boolean
  googleEnabled: boolean
  message: string
  onEmailSubmit: (mode: AuthMode, email: string, password: string) => void
  onGoogleCredential: (credential: string) => void
}

function AuthScreen({
  busy,
  googleEnabled,
  message,
  onEmailSubmit,
  onGoogleCredential,
}: AuthScreenProps) {
  const [mode, setMode] = useState<AuthMode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [googleError, setGoogleError] = useState('')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onEmailSubmit(mode, email.trim(), password)
  }

  return (
    <main className="auth-page">
      <div className="auth-topbar">
        <div className="brand-lockup">
          <BrandMark />
          <span>People Notebook</span>
        </div>
      </div>

      <div className="auth-layout">
        <section className="auth-pitch" aria-hidden="true">
          <p className="eyebrow">Employee Knowledge Workspace</p>
          <h1>Answers backed by the exact pages your team trusts.</h1>
          <p className="auth-pitch-copy">
            Upload policy PDFs, handbooks, and guides into private notebooks. Ask natural
            questions and verify every response with page-level citations.
          </p>
          <ul className="auth-features">
            <li>
              <span className="feature-dot"><Icon name="file" size={15} /></span>
              <span>Private, owner-scoped PDF notebooks</span>
            </li>
            <li>
              <span className="feature-dot"><Icon name="spark" size={15} /></span>
              <span>Live streaming answers with final citation checks</span>
            </li>
            <li>
              <span className="feature-dot"><Icon name="layers" size={15} /></span>
              <span>Clean workspace that works on desktop and mobile</span>
            </li>
          </ul>
        </section>

        <section className="auth-card" aria-label="Sign in">
          <div className="auth-card-head">
            <h2>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
            <p>
              {mode === 'login'
                ? 'Sign in to continue to your notebooks.'
                : 'Start organizing your documents in seconds.'}
            </p>
          </div>

          <div className="auth-tabs" role="tablist" aria-label="Account access">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              className={mode === 'login' ? 'active' : ''}
              onClick={() => { setMode('login'); setGoogleError('') }}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'signup'}
              className={mode === 'signup' ? 'active' : ''}
              onClick={() => { setMode('signup'); setGoogleError('') }}
            >
              Create account
            </button>
          </div>

          {googleEnabled ? (
            <div className="google-wrap">
              <GoogleLogin
                onSuccess={(response) => {
                  if (response.credential) onGoogleCredential(response.credential)
                  else setGoogleError('Google did not return a sign-in credential.')
                }}
                onError={() => setGoogleError('Google sign-in did not finish. Please try again.')}
                text={mode === 'login' ? 'signin_with' : 'signup_with'}
                theme="outline"
                shape="rectangular"
                size="large"
                width="340"
              />
            </div>
          ) : (
            <button type="button" className="google-unavailable" disabled>
              Google sign-in is not configured
            </button>
          )}
          {googleError && <div className="auth-alert" role="status">{googleError}</div>}

          <div className="auth-or">
            <span />
            <span>or with email</span>
            <span />
          </div>

          <form className="auth-form" onSubmit={submit}>
            <div className="field-group">
              <label htmlFor="auth-email">Work email</label>
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                required
                maxLength={254}
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="you@company.com"
              />
            </div>

            <div className="field-group">
              <div className="field-label-row">
                <label htmlFor="auth-password">Password</label>
                {mode === 'signup' && <span className="field-hint">Min 8 characters</span>}
              </div>
              <input
                id="auth-password"
                type="password"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                required
                minLength={8}
                maxLength={128}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Enter your password"
              />
            </div>

            {message && <div className="auth-alert error" role="alert">{message}</div>}

            <button className="btn-primary full-width auth-submit" type="submit" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
            </button>
          </form>

          <p className="auth-note">
            By continuing, you agree to use this workspace for authorized company documents.
          </p>
        </section>
      </div>
    </main>
  )
}

export default AuthScreen
