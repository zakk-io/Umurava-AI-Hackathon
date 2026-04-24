# Umurava AI Recruitment Platform - Backend

![Node.js](https://img.shields.io/badge/Node.js-339933?style=for-the-badge&logo=nodedotjs&logoColor=white)
![Express.js](https://img.shields.io/badge/Express.js-000000?style=for-the-badge&logo=express&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![Socket.io](https://img.shields.io/badge/Socket.io-010101?style=for-the-badge&logo=socketdotio&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white)

An AI-driven recruitment backend platform designed to automate job description management, resume/CV processing, and candidate shortlisting through intelligent analysis.

## 🚀 Overview

The Umurava AI Recruitment Platform leverages state-of-the-art LLMs (OpenAI, Anthropic, Google Gemini) to transform how recruiters handle high volumes of applications. It extracts talent profiles from resumes, screens them against job descriptions, and provides ranked shortlists with detailed score breakdowns.

## ✨ Key Features

- **🔐 Robust Authentication**: JWT-based registration and login with profile management and AI provider preferences.
- **💼 Job Management**: Comprehensive CRUD for job postings including seniority, skills, and screening preferences.
- **📄 Document Intelligence**: 
  - Single and bulk PDF/Text uploads via Multer.
  - Automatic text extraction using `pdf-parse`.
  - Full-text search across uploaded documents.
- **🤖 Multi-Provider AI Analysis**:
  - Individual candidate analysis and "Talent Profile" extraction.
  - Bulk screening against job descriptions with match scoring (0-100%).
  - Detailed insights: Strengths, Gaps, Reasoning, and Recommendations.
  - Support for OpenAI (GPT-4), Anthropic (Claude), and Google (Gemini).
- **⏱️ Asynchronous Processing**: Background worker system for heavy AI tasks to ensure API responsiveness.
- **🌐 Real-time Updates**: Live notifications for analysis progress (started/done) via Socket.io.
- **📉 Intelligent Shortlisting**: Automated ranking of candidates with persistent storage of screening results.

## 🛠️ Tech Stack

- **Runtime**: Node.js (ES Modules)
- **Framework**: Express.js
- **Database**: MongoDB (Mongoose ODM)
- **Real-time**: Socket.io
- **AI Integration**: OpenAI SDK, Anthropic SDK, Google Generative AI
- **File Handling**: Multer, pdf-parse
- **Validation**: express-validator

## 📂 Project Structure

```text
├── config/             # Database & global configurations
├── controllers/        # Core business logic (Auth, Docs, Jobs)
├── jobs/               # Background worker and task queue logic
├── middleware/         # Auth guards, validation, and rate limiting
├── models/             # Mongoose schemas (User, Job, Document, Analysis, Shortlist)
├── routes/             # Express API route definitions
├── uploads/            # Temporary storage for uploaded CVs
├── utils/              # AI abstraction layer, Sockets, and File helpers
└── server.js           # Application entry point
```

## 🚦 Getting Started

### Prerequisites

- Node.js (v18+)
- MongoDB (Local or Atlas)
- API Keys for AI Providers (OpenAI, Gemini, or Anthropic)

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd platform
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Configure Environment Variables:
   Create a `.env` file in the root directory and add the following:
   ```env
   PORT=7000
   MONGO_URI=mongodb://localhost:27017/umurava_ai
   JWT_SECRET=your_super_secret_key
   
   # AI Provider Keys (Optional but recommended)
   OPENAI_API_KEY=your_openai_key
   ANTHROPIC_API_KEY=your_anthropic_key
   GEMINI_API_KEY=your_gemini_key
   ```

4. Start the server:
   ```bash
   # Production mode
   npm start
   
   # Development mode (with nodemon)
   npm run dev
   ```

## 📡 API Documentation (Highlights)

### Auth
- `POST /api/auth/register` - New user registration.
- `POST /api/auth/login` - Authenticate and get JWT.
- `GET /api/auth/profile` - Get user profile and document history.

### Jobs
- `POST /api/jobs` - Create a new job description.
- `GET /api/jobs` - List jobs with filtering and pagination.
- `POST /api/jobs/:id/screen` - Trigger AI screening for all CVs against a job.

### Documents / CVs
- `POST /api/docs/upload` - Upload a single CV.
- `POST /api/docs/upload/bulk` - Upload multiple CVs.
- `GET /api/docs/:id` - Get CV details and extracted Talent Profile.
- `POST /api/docs/:id/analyze` - Trigger individual candidate analysis.

### Shortlists
- `GET /api/jobs/:id/shortlists` - Get all screening rounds for a job.
- `GET /api/docs/shortlists/:id` - Get detailed ranking and AI insights for a shortlist.

## 🏗️ Background Processing

The system uses a custom worker (`jobs/worker.js`) to handle AI analysis tasks. When a bulk screening is triggered:
1. The task is enqueued in the database.
2. The worker picks it up and processes candidates sequentially or in controlled batches.
3. Progress is broadcasted to the user via WebSockets (`analysis:started`, `analysis:done`).
4. On server restart, the worker automatically resumes any `pending` or `processing` jobs.


---
Developed for the **Umurava AI Hackathon**.
