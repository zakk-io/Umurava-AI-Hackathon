import express from "express";
import dotenv from "dotenv";
import cors from "cors";
import connectDB from "./config/db.js";
import authRoutes from "./routes/auth.js";
import documentsRoutes from "./routes/documents.js";
import jobsRoutes from "./routes/jobs.js";
import http from "http";
import { Server as IOServer } from "socket.io";
import { initSocket } from "./utils/socket.js";
import { resumePendingJobs } from "./jobs/worker.js";

dotenv.config();
const app = express();
const server = http.createServer(app);

const allowedOrigins = (process.env.CORS_ALLOWED_ORIGINS || "")
  .split(",")
  .map((origin) => origin.trim())
  .filter(Boolean);

app.use(
  cors({
    origin: function (origin, callback) {
      if (!origin || allowedOrigins.length === 0 || allowedOrigins.includes(origin)) {
        callback(null, true);
      } else {
        callback(new Error("Not allowed by CORS"));
      }
    },
    credentials: true,
  })
);
app.use(express.json());

// Routes
app.use("/api/auth", authRoutes);
app.use("/api/docs", documentsRoutes);
app.use("/api/jobs", jobsRoutes);

// Health check
app.get("/", (req, res) => res.json({ ok: true, now: new Date() }));

// Global error handler
app.use((err, req, res, next) => {
  console.error(err);
  res.status(err.status || 500).json({ error: err.message || "Server Error" });
});

// Socket.io
const io = new IOServer(server, {
  cors: {
    origin: allowedOrigins.length ? allowedOrigins : true,
    credentials: true,
  },
});
initSocket(io);

const PORT = process.env.PORT || 5000;

const startServer = async () => {
  await connectDB();
  await resumePendingJobs();
  server.listen(PORT, () => console.log(`Server running on port ${PORT}`));
};

startServer().catch((err) => {
  console.error("Failed to start server:", err);
  process.exit(1);
});

export { app, server, io };
