import { Check, Circle } from 'lucide-react';

export function getPasswordChecks(password = '', confirmPassword = null) {
  const checks = [
    { key: 'length', label: 'At least 8 characters', passed: password.length >= 8 },
    { key: 'upper', label: 'At least 1 uppercase letter (A-Z)', passed: /[A-Z]/.test(password) },
    { key: 'lower', label: 'At least 1 lowercase letter (a-z)', passed: /[a-z]/.test(password) },
    { key: 'digit', label: 'At least 1 number (0-9)', passed: /[0-9]/.test(password) },
    {
      key: 'special',
      label: 'At least 1 special character (!@#$%^&*...)',
      passed: /[^A-Za-z0-9\s]/.test(password),
    },
  ];
  if (confirmPassword !== null) {
    checks.push({
      key: 'match',
      label: 'Passwords match',
      passed: Boolean(password) && password === confirmPassword,
    });
  }
  return checks;
}

export function validateStrongPassword(password = '', confirmPassword = '') {
  if (password.length < 8) return 'Password must be at least 8 characters long.';
  if (!/[A-Z]/.test(password)) return 'Password must include at least one uppercase letter.';
  if (!/[a-z]/.test(password)) return 'Password must include at least one lowercase letter.';
  if (!/[0-9]/.test(password)) return 'Password must include at least one numerical digit.';
  if (!/[^A-Za-z0-9\s]/.test(password)) {
    return 'Password must include at least one special character (e.g. !@#$%^&*).';
  }
  if (confirmPassword !== null && password !== confirmPassword) {
    return 'Password and confirm password do not match.';
  }
  return null;
}

export default function PasswordStrengthChecklist({ password, confirmPassword = null }) {
  const checks = getPasswordChecks(password, confirmPassword);
  return (
    <div className="mt-2 rounded-xl border border-slate-100 bg-slate-50/80 p-3">
      <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        Password Requirements
      </p>
      <ul className="space-y-1">
        {checks.map((item) => (
          <li
            key={item.key}
            className={`flex items-center gap-2 text-xs ${
              item.passed ? 'font-medium text-brand-700' : 'text-slate-500'
            }`}
          >
            {item.passed ? (
              <Check className="h-3.5 w-3.5 shrink-0 text-brand-600" />
            ) : (
              <Circle className="h-3.5 w-3.5 shrink-0 text-slate-300" />
            )}
            <span>{item.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
