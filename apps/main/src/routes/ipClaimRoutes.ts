import { Router } from "express";
import { claimIP, verifyClaimCode, getClaimedIPs } from "../controllers/ipClaimController";
import { authenticateToken } from "../middleware/auth";

const router = Router();
router.use(authenticateToken);
router.post("/claim-ip", claimIP);
router.post("/verify-claim-ip", verifyClaimCode);
router.get("/claimed-ips", getClaimedIPs);

export default router;
