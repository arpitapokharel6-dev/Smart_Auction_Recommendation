import apiClient from '@/lib/api-client'

export const getRecommendations = async () => {
  try {
    const res = await apiClient.get('/recommendation/me')
    return res.data
  } catch (err) {
    throw new Error(err)
  }
}
