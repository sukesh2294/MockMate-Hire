import axios from 'axios'

const DEFAULT_API_BASE_URL = 'http://localhost:8000/api'

export function normalizeApiBaseUrl(rawUrl) {
  const cleaned = typeof rawUrl === 'string' ? rawUrl.trim().replace(/\/+$/, '') : ''
  if (!cleaned) {
    return DEFAULT_API_BASE_URL
  }
  return cleaned.endsWith('/api') ? cleaned : `${cleaned}/api`
}

export const API_BASE_URL = normalizeApiBaseUrl(import.meta.env?.VITE_API_URL)

let tokenProvider = null
const tokenProviderListeners = new Set()

const notifyTokenProviderListeners = () => {
  tokenProviderListeners.forEach((listener) => listener())
}

export const setAuthTokenProvider = (provider) => {
  tokenProvider = provider
  notifyTokenProviderListeners()
}

export const hasAuthTokenProvider = () => tokenProvider !== null

export const subscribeAuthTokenProvider = (listener) => {
  tokenProviderListeners.add(listener)
  return () => {
    tokenProviderListeners.delete(listener)
  }
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use(async (config) => {
  if (tokenProvider) {
    try {
      const token = await tokenProvider()
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      } else {
        return Promise.reject(new Error('Missing authentication token'))
      }
    } catch (error) {
      console.warn('Failed to attach auth token', error)
      return Promise.reject(error)
    }
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error.response?.data?.detail || error.response?.data?.message || error.message || 'An error occurred'
    return Promise.reject(new Error(message))
  },
)
