# CandidateReady - AI Premium Edition

CandidateReady is a fully-featured, modern interview preparation bot built with Python and CustomTkinter. It leverages the power of Google's Gemini AI to generate adaptive, high-quality technical interview questions, track your performance, and provide deeply detailed feedback.

## ✨ Features
- **Adaptive Difficulty Engine:** Automatically scales across Beginner, Intermediate, and Advanced difficulty levels depending on your recent rolling accuracy.
- **Intelligent Deduplication:** Never see the exact same topics over and over again; the AI intelligently tracks your history.
- **Detailed Explanations:** The AI doesn't just grade you—it acts as your mentor, explaining *why* your answer was correct or explaining the logic you missed.
- **Gamification & Analytics:** Tracks your active success streak, overall accuracy, and total questions answered to keep you motivated.
- **Beautiful Modern UI:** Built on CustomTkinter, featuring crisp rounded components, animated progress bars, and seamless Native Light/Dark Mode support.
- **Bookmarks & Persistence:** Star tricky questions to save them into your Bookmarks Vault, and rely on full session saves so your stats survive app restarts.

## 🛠️ Technologies Used
- **Python 3** (Core Language)
- **CustomTkinter** (UI Framework)
- **Google Generative AI** (Gemini 3 Flash for intelligence)

## 🚀 How to Run
1. Install the required dependencies:
   ```bash
   pip install customtkinter google-generativeai
   ```
2. Get a Google Gemini API Key and set it as an environment variable:
   ```bash
   # On Windows Command Prompt
   set GEMINI_API_KEY="AIzaSyYourAPIKeyHere..."
   
   # Or directly inside CandidateReady.py if modifying locally
   ```
3. Run the application:
   ```bash
   python CandidateReady.py
   ```
