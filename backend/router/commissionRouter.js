import express from "express";
import { proofOfCommission, getMyPaymentProofs } from "../controllers/commissionController.js";
import { isAuthenticated, isAuthorized } from "../middlewares/auth.js";

const router = express.Router();

router.post(
  "/proof",
  isAuthenticated,
  isAuthorized("Auctioneer"),
  proofOfCommission
);
router.get(
  "/my-proofs",
  isAuthenticated,
  isAuthorized("Auctioneer"),
  getMyPaymentProofs
);

export default router;
