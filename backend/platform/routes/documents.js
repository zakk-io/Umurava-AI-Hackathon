import express from "express";
import { protect } from "../middleware/auth.js";
import upload from "../utils/file.js";
import {
  uploadDoc,
  listDocs,
  getDoc,
  deleteDoc,
  downloadOriginal,
  bulkAnalyzeDocs,
  bulkUploadDocs,
  getShortlist,
  triggerDocAnalysis,
} from "../controllers/documentsController.js";
import { limitDocumentsPerDay } from "../middleware/rateLimit.js";

const router = express.Router();

router.post(
  "/upload",
  protect,
  limitDocumentsPerDay(),
  upload.single("file"),
  uploadDoc
);
router.get("/", protect, listDocs);
router.get("/:id", protect, getDoc);
router.post("/:id/analyze", protect, triggerDocAnalysis);
router.get("/:id/download", protect, downloadOriginal);
router.get("/shortlists/:id", protect, getShortlist);
router.delete("/:id", protect, deleteDoc);

// Bulk
router.post("/upload/bulk", protect, upload.array("files", 20), bulkUploadDocs);
router.post("/analyze/bulk", protect, bulkAnalyzeDocs);

export default router;
