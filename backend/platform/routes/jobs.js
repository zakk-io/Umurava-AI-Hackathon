import express from "express";
import { protect } from "../middleware/auth.js";
import {
  createJob,
  listJobs,
  getJob,
  updateJob,
  screenJob,
  listJobShortlists,
  deleteJob
} from "../controllers/jobsController.js";

const router = express.Router();

router.post("/", protect, createJob);
router.get("/", protect, listJobs);
router.get("/:id", protect, getJob);
router.put("/:id", protect, updateJob);
router.post("/:id/screen", protect, screenJob);
router.get("/:id/shortlists", protect, listJobShortlists);
router.delete("/:id", protect, deleteJob);

export default router;
