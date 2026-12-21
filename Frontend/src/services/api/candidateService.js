import { api } from '../../api/axios'

export const candidateService = {
  async getCandidates() {
    const response = await api.get('/candidates/')
    return response.data
  },

  async getCandidateReport(candidateId) {
    const response = await api.get(`/reports/${candidateId}`)
    return response.data
  },

  async uploadResume(file) {
    const form = new FormData()
    form.append('file', file)
    const response = await api.post('/candidates/me/resume', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  async getResumeVersions() {
    const response = await api.get('/candidates/me/resumes')
    return response.data
  },

  async getResumeVersionById(versionId) {
    const response = await api.get(`/candidates/me/resumes/${versionId}`)
    return response.data
  },

  async activateResumeVersion(versionId) {
    const response = await api.put(`/candidates/me/resumes/${versionId}/activate`)
    return response.data
  },
}
