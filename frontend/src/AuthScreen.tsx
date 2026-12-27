import { useState, type FormEvent } from 'react'
import { GoogleLogin } from '@react-oauth/google'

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
    <main className="auth-shell">
      <div className="auth-brand"><span className="brand-glyph">◉</span><span>Notebook</span></div>
      <section className="auth-card">
        <div className="auth-overline">YOUR KNOWLEDGE, IN ONE PLACE</div>
        <h1>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
        <p className="auth-description">
          {mode === 'login'
            ? 'Sign in to continue exploring your notebooks.'
            : 'Build a home for the documents and ideas you want to understand.'}
        </p>

        <div className="auth-tabs" role="tablist" aria-label="Account access">
          <button type="button" role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'selected' : ''} onClick={() => { setMode('login'); setGoogleError('') }}>Sign in</button>
          <button type="button" role="tab" aria-selected={mode === 'signup'} className={mode === 'signup' ? 'selected' : ''} onClick={() => { setMode('signup'); setGoogleError('') }}>Create account</button>
        </div>

        {googleEnabled ? (
          <div className="google-login-wrap">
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
              width="392"
            />
          </div>
        ) : (
          <button type="button" className="google-disabled" disabled>
            <span className="google-g">G</span> Google sign-in is not configured
          </button>
        )}
        {googleError && <div className="auth-message" role="status">{googleError}</div>}

        <div className="auth-divider"><span />or continue with email<span /></div>

        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="auth-email">Email</label>
          <input id="auth-email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" />
          <div className="password-label-row"><label htmlFor="auth-password">Password</label>{mode === 'signup' && <span>8 characters minimum</span>}</div>
          <input id="auth-password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" />
          {message && <div className="auth-message form-message" role="alert">{message}</div>}
          <button className="auth-submit" type="submit" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>

        <p className="auth-terms">By continuing, you agree to use this workspace for company knowledge and documents.</p>
      </section>
      <div className="auth-footer">People Notebook <span>·</span> Employee knowledge workspace</div>
    </main>
  )
}

export default AuthScreen
