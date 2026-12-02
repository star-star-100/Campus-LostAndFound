import http from './http'

/**
 * 基础数据。阶段 02 用于验证「Electron → Vue → FastAPI → MySQL」链路。
 */
export const listCategories = () => http.get('/api/categories')
export const listLocations = () => http.get('/api/locations')
export const listDepartments = () => http.get('/api/departments')

export const getHealth = () => http.get('/api/health')
