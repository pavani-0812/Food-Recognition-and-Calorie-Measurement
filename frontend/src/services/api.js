const TOKEN_KEY = 'nutrivision_token';
const USER_KEY = 'nutrivision_user';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const raw = localStorage.getItem(USER_KEY) || sessionStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveAuthSession(token, user, rememberMe = true) {
  clearAuthSession();
  const storage = rememberMe ? localStorage : sessionStorage;
  storage.setItem(TOKEN_KEY, token);
  storage.setItem(USER_KEY, JSON.stringify(user));
}

export function updateStoredUser(user) {
  if (localStorage.getItem(TOKEN_KEY)) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  } else if (sessionStorage.getItem(TOKEN_KEY)) {
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearAuthSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
  sessionStorage.removeItem('nutrivision_latest_analysis');
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(path, {
    ...options,
    headers,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || data.message || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  // Auth
  register: (payload) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) =>
    request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  getProfile: () => request('/api/auth/profile'),
  updateProfile: (payload) =>
    request('/api/auth/profile', { method: 'PUT', body: JSON.stringify(payload) }),
  forgotPassword: (email) =>
    request('/api/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email }) }),
  verifyResetToken: (payload) =>
    request('/api/auth/verify-reset-token', { method: 'POST', body: JSON.stringify(payload) }),
  resetPassword: (payload) =>
    request('/api/auth/reset-password', { method: 'POST', body: JSON.stringify(payload) }),

  // Food Analysis & History
  analyzeFood: (files, metadata = {}) => {
    const formData = new FormData();
    const fileList = Array.isArray(files) ? files : [files];
    fileList.forEach((file) => {
      if (file) formData.append('images', file);
    });
    Object.entries(metadata).forEach(([key, val]) => {
      if (val !== undefined && val !== null && val !== '') {
        formData.append(key, String(val));
      }
    });
    return request('/api/food/analyze', { method: 'POST', body: formData });
  },
  recalculateMeal: (items) =>
    request('/api/food/recalculate', { method: 'POST', body: JSON.stringify({ items }) }),
  saveMeal: (payload) =>
    request('/api/food/history', { method: 'POST', body: JSON.stringify(payload) }),
  getHistory: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/food/history${suffix}`);
  },
  getMealDetail: (id) => request(`/api/food/history/${id}`),
  updateMeal: (id, payload) =>
    request(`/api/food/history/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteMeal: (id) => request(`/api/food/history/${id}`, { method: 'DELETE' }),

  // Nutrition & Catalog
  searchFoods: (query = '', limit = 25) =>
    request(`/api/nutrition/foods?q=${encodeURIComponent(query)}&limit=${limit}`),
  getDailyNutrition: (date) =>
    request(`/api/nutrition/daily${date ? `?date=${encodeURIComponent(date)}` : ''}`),
  getWeeklyNutrition: () => request('/api/nutrition/weekly'),
};
