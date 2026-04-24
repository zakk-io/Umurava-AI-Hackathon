import { GoogleGenerativeAI } from "@google/generative-ai";

export const analyzeWithGemini = async (apiKey, prompt) => {
  if (!apiKey) throw new Error("Missing Gemini API key");

  const genAI = new GoogleGenerativeAI(apiKey);
  const model = genAI.getGenerativeModel({ model: "gemini-3-flash-preview" });

  const result = await model.generateContent(prompt);
  return result.response?.text() || "";
};

export default { analyzeWithGemini };