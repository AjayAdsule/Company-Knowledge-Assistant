import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { GoogleLogin } from '@react-oauth/google'
import { BrandMark } from './components/Icons'

type AuthMode = 'login' | 'signup'

type AuthScreenProps = {
  mode: AuthMode
  busy: boolean
  googleEnabled: boolean
  message: string
  onEmailSubmit: (mode: AuthMode, email: string, password: string) => void
  onGoogleCredential: (credential: string) => void
}

function AuthScreen({
  mode,
  busy,
  googleEnabled,
  message,
  onEmailSubmit,
  onGoogleCredential,
}: AuthScreenProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [googleError, setGoogleError] = useState('')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onEmailSubmit(mode, email.trim(), password)
  }

  return (
    <main className="auth-page">
      <header className="auth-topbar">
        <div className="brand-lockup">
          <BrandMark />
          <span>People Notebook</span>
        </div>
      </header>

      <div className="auth-center">
        <section className="auth-card-minimal" aria-label={mode === 'login' ? 'Sign in' : 'Create account'}>
          <div className="auth-card-head">
            <h1>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
            <p>
              {mode === 'login'
                ? 'Sign in to continue to your notebooks.'
                : 'Start organizing your PDFs and asking cited questions.'}
            </p>
          </div>

          <form className="auth-form" onSubmit={submit}>
            <div className="field-group">
              <label htmlFor="auth-email">Email address</label>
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
              {busy ? 'Please wait…' : mode === 'login' ? 'Continue' : 'Create account'}
            </button>
          </form>

          <p className="auth-switch">
            {mode === 'login' ? (
              <>
                Don&apos;t have an account?{' '}
                <Link to="/signup" onClick={() => setGoogleError('')}>
                  Sign up
                </Link>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <Link to="/login" onClick={() => setGoogleError('')}>
                  Log in
                </Link>
              </>
            )}
          </p>

          <div className="auth-or">
            <span />
            <span>OR</span>
            <span />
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
                shape="pill"
                size="large"
                width="360"
              />
            </div>
          ) : (
            <button type="button" className="google-unavailable" disabled>
              Google sign-in is not configured
            </button>
          )}
          {googleError && <div className="auth-alert" role="status">{googleError}</div>}

          <p className="auth-note">
            Use this workspace only for authorized company documents.
          </p>
        </section>
      </div>
    </main>
  )
}

export default AuthScreen
