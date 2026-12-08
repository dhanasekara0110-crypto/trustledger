import axios from 'axios';
export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/', timeout: 15000 });
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
api.interceptors.response.use((r) => r, async (error) => {
  const original = error.config;
  if (error.response?.status === 401 && !original?._retry && !original?.url?.includes('/auth/')) {
    original._retry = true;
    const refresh = sessionStorage.getItem('refresh_token');
    if (refresh) {
      try {
        const result = await api.post('auth/refresh/', { refresh });
        sessionStorage.setItem('access_token', result.data.access);
        if (result.data.refresh) sessionStorage.setItem('refresh_token', result.data.refresh);
        original.headers.Authorization = `Bearer ${result.data.access}`;
        return api(original);
      } catch { sessionStorage.clear(); }
    }
  }
  return Promise.reject(error);
});
