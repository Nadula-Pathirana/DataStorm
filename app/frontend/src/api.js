import axios from 'axios'
const api = axios.create({ baseURL: 'http://localhost:8000' })
export const getMeta          = ()       => api.get('/api/meta')
export const getStats         = ()       => api.get('/api/outlets/summary/stats')
export const getOutlets       = (params) => api.get('/api/outlets', { params })
export const getOutlet        = (id)     => api.get(`/api/outlets/${id}`)
export const getDistribution  = ()       => api.get('/api/predictions/distribution')
export const getBudget        = ()       => api.get('/api/budget')
export const getBudgetSummary = ()       => api.get('/api/budget/summary')
export const postExplain      = (id)     => api.post(`/api/xai/explain/${id}`)
export default api
