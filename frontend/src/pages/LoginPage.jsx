import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Eye,
  EyeOff,
  Leaf,
  Lock,
  Mail,
  ArrowRight,
  KeyRound,
  X,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';
import PasswordStrengthChecklist, {
  validateStrongPassword,
} from '../components/PasswordStrengthChecklist';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Forgot password modal state (request -> verify -> reset)
  const [forgotOpen, setForgotOpen] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetCode, setResetCode] = useState('');
  const [generatedOtp, setGeneratedOtp] = useState('');
  const [generatedToken, setGeneratedToken] = useState('');
  const [verifiedToken, setVerifiedToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmNewPw, setShowConfirmNewPw] = useState(false);
  const [resetStep, setResetStep] = useState('request');
  const [resetMsg, setResetMsg] = useState('');
  const [resetErr, setResetErr] = useState('');
  const [resetLoading, setResetLoading] = useState(false);

  // Support opening reset link directly via URL query params (?reset_token=...&email=...)
  useEffect(() => {
    const urlToken = searchParams.get('reset_token');
    const urlEmail = searchParams.get('email') || '';
    if (urlToken) {
      setResetEmail(urlEmail);
      setResetCode(urlToken);
      setForgotOpen(true);
      setResetStep('verify');
      api
        .verifyResetToken({ email: urlEmail, token: urlToken })
        .then((res) => {
          setVerifiedToken(res.token);
          setResetStep('reset');
          setResetMsg(res.message);
        })
        .catch((err) => {
          setResetErr(err.message || 'Invalid or expired reset link.');
          setResetStep('request');
        });
    }
  }, [searchParams]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.');
      return;
    }

    setSubmitting(true);
    try {
      await login(email.trim(), password, rememberMe);
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestReset = async (e) => {
    e.preventDefault();
    setResetErr('');
    setResetMsg('');
    setResetLoading(true);
    try {
      const res = await api.forgotPassword(resetEmail.trim());
      setResetMsg(res.message);
      setGeneratedOtp(res.otp || '');
      setGeneratedToken(res.reset_token || '');
      setResetCode(res.otp || res.reset_token || '');
      setResetStep('verify');
    } catch (err) {
      setResetErr(err.message || 'Unable to process reset request.');
    } finally {
      setResetLoading(false);
    }
  };

  const handleVerifyReset = async (e) => {
    e.preventDefault();
    setResetErr('');
    setResetMsg('');
    setResetLoading(true);
    try {
      const res = await api.verifyResetToken({
        email: resetEmail.trim(),
        code: resetCode.trim(),
      });
      setVerifiedToken(res.token);
      setResetMsg(res.message);
      setResetStep('reset');
    } catch (err) {
      setResetErr(err.message || 'Verification failed. Check your OTP or reset code.');
    } finally {
      setResetLoading(false);
    }
  };

  const handleConfirmReset = async (e) => {
    e.preventDefault();
    setResetErr('');
    setResetMsg('');

    const pwErr = validateStrongPassword(newPassword, confirmNewPassword);
    if (pwErr) {
      setResetErr(pwErr);
      return;
    }

    setResetLoading(true);
    try {
      const res = await api.resetPassword({
        email: resetEmail.trim(),
        token: verifiedToken || resetCode.trim(),
        new_password: newPassword,
        confirm_password: confirmNewPassword,
      });
      setResetMsg(res.message);
      setEmail(resetEmail.trim());
      setPassword('');
      setTimeout(() => {
        setForgotOpen(false);
        setResetStep('request');
        setGeneratedOtp('');
        setGeneratedToken('');
        setVerifiedToken('');
        setNewPassword('');
        setConfirmNewPassword('');
      }, 1500);
    } catch (err) {
      setResetErr(err.message || 'Unable to reset password.');
    } finally {
      setResetLoading(false);
    }
  };

  const openForgotModal = () => {
    setResetEmail(email);
    setResetErr('');
    setResetMsg('');
    setGeneratedOtp('');
    setGeneratedToken('');
    setVerifiedToken('');
    setResetCode('');
    setNewPassword('');
    setConfirmNewPassword('');
    setResetStep('request');
    setForgotOpen(true);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-brand-50 via-white to-emerald-50/70 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-md">
            <Leaf className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Welcome to NutriVision</h1>
          <p className="mt-1 text-sm text-slate-500">
            AI-Based Multi-Food Recognition &amp; Nutritional Analysis
          </p>
        </div>

        <div className="card p-7">
          <h2 className="text-lg font-semibold text-slate-900">Sign in to your account</h2>
          <p className="mt-1 text-xs text-slate-500">Access your nutrition dashboard and meal analyses.</p>

          {error && (
            <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="input-field pl-10"
                />
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="input-field pl-10 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-2.5 rounded-lg p-1 text-slate-400 hover:text-slate-600"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between text-sm">
              <label className="flex cursor-pointer items-center gap-2 text-slate-600">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
                <span>Remember me</span>
              </label>
              <button
                type="button"
                onClick={openForgotModal}
                className="font-medium text-brand-700 hover:text-brand-800"
              >
                Forgot password?
              </button>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting ? 'Signing in...' : 'Login'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Don&apos;t have an account?{' '}
            <Link to="/register" className="font-semibold text-brand-700 hover:text-brand-800">
              Create an account
            </Link>
          </p>
        </div>
      </div>

      {/* Forgot Password Modal */}
      {forgotOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card relative max-h-[92vh] w-full max-w-md overflow-y-auto p-6">
            <button
              type="button"
              onClick={() => setForgotOpen(false)}
              className="absolute right-4 top-4 rounded-lg p-1 text-slate-400 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
            <div className="mb-4 flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-100 text-brand-700">
                <KeyRound className="h-4.5 w-4.5" />
              </div>
              <div>
                <h3 className="font-semibold text-slate-900">Reset Password</h3>
                <p className="text-xs text-slate-500">
                  {resetStep === 'request' && 'Step 1: Enter your registered email'}
                  {resetStep === 'verify' && 'Step 2: Verify OTP or reset token'}
                  {resetStep === 'reset' && 'Step 3: Create a strong new password'}
                </p>
              </div>
            </div>

            {resetErr && (
              <div className="mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {resetErr}
              </div>
            )}
            {resetMsg && (
              <div className="mb-3 rounded-xl border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">
                {resetMsg}
              </div>
            )}

            {resetStep === 'request' && (
              <form onSubmit={handleRequestReset} className="space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Registered Email Address
                  </label>
                  <input
                    type="email"
                    required
                    value={resetEmail}
                    onChange={(e) => setResetEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="input-field"
                  />
                </div>
                <button type="submit" disabled={resetLoading} className="btn-primary w-full">
                  {resetLoading ? 'Generating OTP...' : 'Send Reset OTP & Link'}
                </button>
              </form>
            )}

            {resetStep === 'verify' && (
              <form onSubmit={handleVerifyReset} className="space-y-3">
                {(generatedOtp || generatedToken) && (
                  <div className="space-y-1 rounded-xl border border-brand-200 bg-brand-50 p-3 text-xs text-brand-900">
                    {generatedOtp && (
                      <p>
                        One-Time Password (OTP):{' '}
                        <code className="rounded bg-white px-1.5 py-0.5 font-bold">{generatedOtp}</code>
                      </p>
                    )}
                    {generatedToken && (
                      <p className="break-all text-[11px] text-brand-800">
                        Reset Token: <code>{generatedToken}</code>
                      </p>
                    )}
                  </div>
                )}
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Enter 6-Digit OTP or Reset Token
                  </label>
                  <input
                    type="text"
                    required
                    value={resetCode}
                    onChange={(e) => setResetCode(e.target.value)}
                    placeholder="Enter OTP or token"
                    className="input-field"
                  />
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setResetErr('');
                      setResetMsg('');
                      setResetStep('request');
                    }}
                    className="btn-secondary flex-1"
                  >
                    Back
                  </button>
                  <button type="submit" disabled={resetLoading} className="btn-primary flex-1">
                    <ShieldCheck className="h-4 w-4" />
                    <span>{resetLoading ? 'Verifying...' : 'Verify OTP'}</span>
                  </button>
                </div>
              </form>
            )}

            {resetStep === 'reset' && (
              <form onSubmit={handleConfirmReset} className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">New Password</label>
                  <div className="relative">
                    <input
                      type={showNewPw ? 'text' : 'password'}
                      required
                      minLength={8}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="Create a strong new password"
                      className="input-field pr-10"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewPw(!showNewPw)}
                      className="absolute right-3 top-2.5 rounded-lg p-1 text-slate-400 hover:text-slate-600"
                    >
                      {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  <PasswordStrengthChecklist
                    password={newPassword}
                    confirmPassword={confirmNewPassword}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Confirm New Password
                  </label>
                  <div className="relative">
                    <input
                      type={showConfirmNewPw ? 'text' : 'password'}
                      required
                      minLength={8}
                      value={confirmNewPassword}
                      onChange={(e) => setConfirmNewPassword(e.target.value)}
                      placeholder="Re-enter new password"
                      className="input-field pr-10"
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmNewPw(!showConfirmNewPw)}
                      className="absolute right-3 top-2.5 rounded-lg p-1 text-slate-400 hover:text-slate-600"
                    >
                      {showConfirmNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <button type="submit" disabled={resetLoading} className="btn-primary w-full">
                  {resetLoading ? 'Updating Password...' : 'Update Password'}
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
