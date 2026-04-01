import { catchAsyncErrors } from '../middlewares/catchAsyncErrors.js'
import ErrorHandler from '../middlewares/error.js'

export const getRecommendations = catchAsyncErrors(async (req, res, next) => {
  const userId = req.user._id.toString()
  const recommenderUrl = process.env.RECOMMENDER_URL || 'http://localhost:5001'

  try {
    const response = await fetch(`${recommenderUrl}/recommend/${userId}`)
    if (!response.ok) throw new Error(`Recommender returned ${response.status}`)
    const data = await response.json()
    // Flask returns { success, items } after our update
    return res.status(200).json({ success: true, items: data.items ?? [] })
  } catch (err) {
    console.warn('[Recommendations] Recommender unavailable:', err.message)
    return res.status(200).json({ success: true, items: [] })
  }
})
