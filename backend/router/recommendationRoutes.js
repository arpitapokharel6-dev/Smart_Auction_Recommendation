import express from 'express'
import { isAuthenticated, isAuthorized } from '../middlewares/auth.js'
import { getRecommendations } from '../controllers/recommendationController.js'

const router = express.Router()
router.get('/me', isAuthenticated, isAuthorized('Bidder'), getRecommendations)
export default router
