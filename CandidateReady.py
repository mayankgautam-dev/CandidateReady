"""
CandidateReady - AI Premium Edition
====================================
A modern, polished interview preparation bot built with CustomTkinter.
Supports adaptive difficulty, streak tracking, detailed AI explanations,
advanced layout, and session persistence.
"""

import sys
import os
import json
import random
import threading
from datetime import datetime
import customtkinter as ctk
from tkinter import messagebox, filedialog
import google.generativeai as genai

# Sound support
try:
    import winsound
    HAS_SOUND = True
except ImportError:
    HAS_SOUND = False

# ============================================================================
# CONFIGURATION
# ============================================================================
# Set your Gemini API key as an environment variable (or replace 'YOUR_API_KEY_HERE')
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "YOUR_API_KEY_HERE")
genai.configure(api_key=GEMINI_API_KEY)

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

SESSION_FILE = "session_history.json"
BOOKMARKS_FILE = "bookmarks.json"

# ============================================================================
# AGENT 1: QuestionAgent
# ============================================================================
class QuestionAgent:
    """Generates complex tech interview questions."""
    
    def __init__(self):
        self.model = genai.GenerativeModel('gemini-3-flash-preview')
        
    def _get_subject_prompt(self, subject: str, difficulty: str) -> str:
        if subject == "Aptitude":
            return f"Generate a {difficulty} level APTITUDE/MATH problem. No coding."
        else:
            return f"Generate a {difficulty} level technical interview question about {subject}. Focus on advanced, realistic scenarios."
    
    def generate_question(self, subject: str, q_type: str, difficulty: str, asked_topics: list) -> dict:
        topic_str = f"AVOID REPEATING these recent topics: {', '.join(asked_topics[-5:])}\n" if asked_topics else ""
        
        if q_type == "MCQ":
            prompt = f"""
            {self._get_subject_prompt(subject, difficulty)}
            {topic_str}
            Format EXACTLY as:
            Question: [Your question text]
            A) [Option A]
            B) [Option B]
            C) [Option C]
            D) [Option D]
            Correct: [A/B/C/D]
            Hint: [Short hint]
            TimeSeconds: [60-180]
            Explanation: [Detailed explanation of why correct is correct and why others are wrong]
            """
            
            try:
                response = self.model.generate_content(prompt).text.strip()
                return self._parse_mcq(response)
            except Exception as e:
                return self._err(f"MCQ Error: {str(e)}")
        else:
            prompt = f"""
            {self._get_subject_prompt(subject, difficulty)}
            Must require a NUMERIC INTEGER answer.
            {topic_str}
            Format EXACTLY as:
            Question: [Your question text]
            Answer: [Integer]
            Hint: [Short hint]
            TimeSeconds: [60-180]
            Explanation: [Step-by-step logic to arrive at answer]
            """
            try:
                response = self.model.generate_content(prompt).text.strip()
                return self._parse_integer(response)
            except Exception as e:
                return self._err(f"Int Error: {str(e)}")

    def _parse_mcq(self, text):
        lines = text.split('\n')
        res = {"question": "", "options": [], "correct": "A", "hint": "Think.", "explanation": "", "time": 90, "type": "MCQ"}
        exp_lines = []
        parsing_exp = False
        
        for line in lines:
            line = line.strip()
            if not line: continue
            
            if parsing_exp:
                exp_lines.append(line)
                continue
                
            lower = line.lower()
            if lower.startswith("question:"): res["question"] = line.split(":", 1)[1].strip()
            elif line.startswith("A)") or line.startswith("A."): res["options"].append(line[2:].strip())
            elif line.startswith("B)") or line.startswith("B."): res["options"].append(line[2:].strip())
            elif line.startswith("C)") or line.startswith("C."): res["options"].append(line[2:].strip())
            elif line.startswith("D)") or line.startswith("D."): res["options"].append(line[2:].strip())
            elif lower.startswith("correct:"): res["correct"] = line.split(":", 1)[1].strip().upper()[0]
            elif lower.startswith("hint:"): res["hint"] = line.split(":", 1)[1].strip()
            elif lower.startswith("timeseconds:"): 
                try: res["time"] = int(line.split(":", 1)[1].strip())
                except: pass
            elif lower.startswith("explanation:"):
                parsing_exp = True
                exp_lines.append(line.split(":", 1)[1].strip())
                
        res["explanation"] = "\n".join(exp_lines)
        while len(res["options"]) < 4: res["options"].append(f"Option {len(res['options'])+1}")
        return res

    def _parse_integer(self, text):
        lines = text.split('\n')
        res = {"question": "", "correct": 0, "hint": "Step-by-step.", "explanation": "", "time": 120, "type": "Integer"}
        exp_lines = []
        parsing_exp = False
        
        for line in lines:
            line = line.strip()
            if not line: continue
            
            if parsing_exp:
                exp_lines.append(line)
                continue
                
            lower = line.lower()
            if lower.startswith("question:"): res["question"] = line.split(":", 1)[1].strip()
            elif lower.startswith("answer:"): 
                try: res["correct"] = int(''.join(filter(lambda x: x.isdigit() or x=='-', line.split(":", 1)[1].strip().split()[0])))
                except: pass
            elif lower.startswith("hint:"): res["hint"] = line.split(":", 1)[1].strip()
            elif lower.startswith("timeseconds:"): 
                try: res["time"] = int(line.split(":", 1)[1].strip())
                except: pass
            elif lower.startswith("explanation:"):
                parsing_exp = True
                exp_lines.append(line.split(":", 1)[1].strip())
                
        res["explanation"] = "\n".join(exp_lines)
        return res

    def _err(self, msg):
        return {"question": msg, "options": ["A","B","C","D"], "correct": "A" if "MCQ" in msg else 0, "hint": "Error", "explanation": "API Failed", "time": 60, "type": "MCQ"}

# ============================================================================
# AGENT 2: DecisionAgent (Adaptive Difficulty)
# ============================================================================
class DecisionAgent:
    def __init__(self):
        self.levels = ["Beginner", "Intermediate", "Advanced"]
        self.current_idx = 0
    
    def get_difficulty(self):
        return self.levels[self.current_idx]
        
    def assess(self, recent_history):
        if not recent_history: return self.levels[self.current_idx]
        correct_count = sum(1 for res in recent_history[-3:] if res.get('is_correct', False))
        
        if correct_count >= 2 and self.current_idx < 2:
            self.current_idx += 1
        elif correct_count <= 0 and self.current_idx > 0:
            self.current_idx -= 1
            
        return self.levels[self.current_idx]

# ============================================================================
# APP UI
# ============================================================================
class CandidateReadyApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🎯 CandidateReady - Premium Edition")
        self.geometry("1150x850")
        
        self.question_agent = QuestionAgent()
        self.decision_agent = DecisionAgent()
        
        self.recent_topics = []
        self.history = []
        self.bookmarks = []
        
        self.streak = 0
        self.best_streak = 0
        self.total_questions = 0
        self.correct_count = 0
        
        self.current_q = None
        self.timer_seconds = 0
        self.timer_id = None
        
        self.load_bookmarks()
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        
        self._build_sidebar()
        self._build_main()
        
    def load_bookmarks(self):
        if os.path.exists(BOOKMARKS_FILE):
            try:
                with open(BOOKMARKS_FILE, "r") as f:
                    self.bookmarks = json.load(f)
            except: pass

    def save_bookmarks(self):
        with open(BOOKMARKS_FILE, "w") as f:
            json.dump(self.bookmarks, f, indent=2)

    def _build_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=270, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(8, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="🎯 CandidateReady", font=ctk.CTkFont(size=22, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 20))

        self.subject_var = ctk.StringVar(value="Python")
        self.subject_menu = ctk.CTkOptionMenu(self.sidebar_frame, variable=self.subject_var, values=["Random", "Python", "DSA", "DBMS", "OS", "Aptitude"], height=40, font=ctk.CTkFont(size=14))
        self.subject_menu.grid(row=1, column=0, padx=20, pady=10)

        self.type_var = ctk.StringVar(value="MCQ")
        self.type_menu = ctk.CTkOptionMenu(self.sidebar_frame, variable=self.type_var, values=["Random", "MCQ", "Integer"], height=40, font=ctk.CTkFont(size=14))
        self.type_menu.grid(row=2, column=0, padx=20, pady=10)

        self.generate_btn = ctk.CTkButton(self.sidebar_frame, text="🎯  Generate Question", font=ctk.CTkFont(size=15, weight="bold"), height=45, command=self.generate_question_thread)
        self.generate_btn.grid(row=3, column=0, padx=20, pady=30, sticky="ew")
        
        # Stats Dashboard
        self.stats_frame = ctk.CTkFrame(self.sidebar_frame)
        self.stats_frame.grid(row=4, column=0, padx=20, pady=10, sticky="ew")
        
        self.lbl_streak = ctk.CTkLabel(self.stats_frame, text=f"🔥 Streak: 0", font=ctk.CTkFont(size=16, weight="bold"))
        self.lbl_streak.pack(pady=10)
        self.lbl_correct = ctk.CTkLabel(self.stats_frame, text=f"✅ Accuracy: 0%", font=ctk.CTkFont(size=14))
        self.lbl_correct.pack(pady=5)
        self.lbl_level = ctk.CTkLabel(self.stats_frame, text=f"⭐ Level: Beginner", font=ctk.CTkFont(size=14, weight="bold"), text_color="#2ecc71")
        self.lbl_level.pack(pady=10)

        self.bookmarks_btn = ctk.CTkButton(self.sidebar_frame, text="📚 View Bookmarks", command=self.view_bookmarks, fg_color="transparent", border_width=2, height=40)
        self.bookmarks_btn.grid(row=5, column=0, padx=20, pady=15, sticky="ew")
        
        self.theme_menu = ctk.CTkOptionMenu(self.sidebar_frame, values=["System", "Light", "Dark"], command=ctk.set_appearance_mode, fg_color="#34495e")
        self.theme_menu.grid(row=9, column=0, padx=20, pady=20)

    def _build_main(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=20, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        self.main_frame.grid_rowconfigure(1, weight=2)
        self.main_frame.grid_rowconfigure(2, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        # Header: Timer & Actions
        self.header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_frame.grid_columnconfigure(1, weight=1)

        self.timer_label = ctk.CTkLabel(self.header_frame, text="⏱️ 00:00", font=ctk.CTkFont(size=24, weight="bold"))
        self.timer_label.grid(row=0, column=0, padx=10, pady=10)
        
        self.progress_bar = ctk.CTkProgressBar(self.header_frame, height=15)
        self.progress_bar.grid(row=0, column=1, padx=30, sticky="ew")
        self.progress_bar.set(1.0)
        
        self.btn_bookmark = ctk.CTkButton(self.header_frame, text="⭐ Bookmark", width=120, height=35, command=self.add_bookmark, fg_color="#f39c12", hover_color="#d68910")
        self.btn_bookmark.grid(row=0, column=2, padx=10)

        # Question area
        self.q_textbox = ctk.CTkTextbox(self.main_frame, font=ctk.CTkFont(family="Consolas", size=18), wrap="word", corner_radius=15)
        self.q_textbox.grid(row=1, column=0, sticky="nsew", pady=20)
        self.q_textbox.insert("0.0", "Welcome to CandidateReady Premium!\n\nSelect a subject on the left and click 'Generate Question' to begin.")
        self.q_textbox.configure(state="disabled")

        # Options/Input area
        self.action_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.action_frame.grid(row=2, column=0, sticky="nsew", pady=10)
        self.action_frame.grid_columnconfigure(0, weight=1)
        
        self.mcq_frame = ctk.CTkFrame(self.action_frame, corner_radius=15)
        self.mcq_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.mcq_frame.grid_columnconfigure(0, weight=1)
        self.mcq_frame.grid_columnconfigure(1, weight=1)
        
        self.opt_vars = ctk.StringVar(value="")
        self.rad_btns = []
        for i, letter in enumerate(['A', 'B', 'C', 'D']):
            rb = ctk.CTkRadioButton(self.mcq_frame, text=f"Option {letter}", variable=self.opt_vars, value=letter, font=ctk.CTkFont(size=16))
            rb.grid(row=i//2, column=i%2, padx=30, pady=25, sticky="w")
            self.rad_btns.append(rb)
            
        self.int_frame = ctk.CTkFrame(self.action_frame)
        self.int_entry = ctk.CTkEntry(self.int_frame, placeholder_text="Enter Numerical Answer", font=ctk.CTkFont(size=24), width=250, height=50, justify="center")
        self.int_entry.pack(pady=40)
        
        # Sub-actions
        self.submit_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.submit_frame.grid(row=3, column=0, sticky="ew", pady=10)
        
        self.hint_btn = ctk.CTkButton(self.submit_frame, text="💡 Show Hint", width=120, height=40, font=ctk.CTkFont(size=14, weight="bold"), command=self.show_hint, fg_color="transparent", border_width=2, text_color="#f39c12", border_color="#f39c12", hover_color="#2c3e50")
        self.hint_btn.pack(side="left", padx=10)
        
        self.submit_btn = ctk.CTkButton(self.submit_frame, text="✅ Submit Answer", height=45, command=self.submit_answer, font=ctk.CTkFont(size=16, weight="bold"), fg_color="#27ae60", hover_color="#2ecc71")
        self.submit_btn.pack(side="right", padx=10)
        self.submit_btn.configure(state="disabled")

    def generate_question_thread(self):
        self.generate_btn.configure(state="disabled", text="Generating... ⏳")
        self.submit_btn.configure(state="disabled")
        thread = threading.Thread(target=self._fetch_question)
        thread.start()

    def _fetch_question(self):
        subject = self.subject_var.get()
        if subject == "Random": subject = random.choice(["Python", "DSA", "DBMS", "OS", "Aptitude"])
        
        q_type = self.type_var.get()
        if q_type == "Random": q_type = random.choice(["MCQ", "Integer"])
        
        difficulty = self.decision_agent.get_difficulty()
        
        self.current_q = self.question_agent.generate_question(subject, q_type, difficulty, self.recent_topics)
        self.current_q["subject"] = subject
        self.recent_topics.append(subject)
        if len(self.recent_topics) > 10: self.recent_topics.pop(0)
        
        self.after(0, self._render_question)

    def _render_question(self):
        color_lvl = "#e74c3c" if self.decision_agent.get_difficulty() == "Advanced" else "#f39c12" if self.decision_agent.get_difficulty() == "Intermediate" else "#2ecc71"
        header_txt = f"[{self.current_q['subject'].upper()}] | Level: {self.decision_agent.get_difficulty().upper()}"
        
        self.q_textbox.configure(state="normal")
        self.q_textbox.delete("0.0", "end")
        self.q_textbox.insert("0.0", f"{header_txt}\n{'-'*60}\n\n")
        self.q_textbox.insert("end", self.current_q["question"])
        self.q_textbox.configure(state="disabled")
        
        self.opt_vars.set("")
        self.int_entry.delete(0, "end")
        
        if self.current_q["type"] == "MCQ":
            self.int_frame.grid_forget()
            self.mcq_frame.grid(row=0, column=0, sticky="nsew")
            for i, opt in enumerate(self.current_q["options"]):
                self.rad_btns[i].configure(text=f"{chr(65+i)}) {opt}")
        else:
            self.mcq_frame.grid_forget()
            self.int_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
            
        self.generate_btn.configure(state="normal", text="⏭️ Next Question")
        self.submit_btn.configure(state="normal")
        self.btn_bookmark.configure(text="⭐ Bookmark", fg_color="#f39c12")
        
        self._start_timer(self.current_q["time"])

    def _start_timer(self, seconds):
        if self.timer_id:
            self.after_cancel(self.timer_id)
        self.timer_seconds = seconds
        self.timer_max = seconds
        self._tick_timer()

    def _tick_timer(self):
        if self.timer_seconds <= 0:
            self.timer_label.configure(text="⏱️ TIME UP", text_color="#e74c3c")
            self.progress_bar.set(0)
            self.progress_bar.configure(progress_color="#e74c3c")
            self.submit_btn.configure(state="disabled")
            self.show_explanation("🚨 Time limit reached!")
            return
            
        mins, secs = divmod(self.timer_seconds, 60)
        
        if self.timer_seconds <= 10:
            color = "#e74c3c" # Red
        elif self.timer_seconds <= 30:
            color = "#f39c12" # Orange
        else:
            color = "#3498db" # Blue
            
        self.timer_label.configure(text=f"⏱️ {mins:02d}:{secs:02d}", text_color=color)
        self.progress_bar.set(self.timer_seconds / self.timer_max)
        self.progress_bar.configure(progress_color=color)
        
        self.timer_seconds -= 1
        self.timer_id = self.after(1000, self._tick_timer)

    def submit_answer(self):
        if self.timer_id: self.after_cancel(self.timer_id)
        self.submit_btn.configure(state="disabled")
        
        is_correct = False
        user_answer = ""
        
        if self.current_q["type"] == "MCQ":
            user_answer = self.opt_vars.get()
            if not user_answer:
                messagebox.showwarning("Selection Required", "Please select an option.", parent=self)
                self.submit_btn.configure(state="normal")
                self._tick_timer()
                return
            is_correct = (user_answer == self.current_q["correct"])
        else:
            try:
                user_answer = int(self.int_entry.get().strip())
                is_correct = (user_answer == self.current_q["correct"])
            except ValueError:
                messagebox.showwarning("Invalid Input", "Please enter a valid numeric integer.", parent=self)
                self.submit_btn.configure(state="normal")
                self._tick_timer()
                return

        self._handle_result(is_correct, user_answer)

    def _handle_result(self, is_correct, user_answer):
        # Sound
        if HAS_SOUND:
            try:
                if is_correct: winsound.Beep(1000, 300)
                else: winsound.Beep(300, 500)
            except: pass

        # Stats Update
        self.total_questions += 1
        if is_correct:
            self.correct_count += 1
            self.streak += 1
            if self.streak > self.best_streak: self.best_streak = self.streak
            res_txt = f"✅ Correct! Great job.\nYour Answer: {user_answer}\n"
        else:
            self.streak = 0
            res_txt = f"❌ Incorrect.\nYour Answer: {user_answer} | Correct Answer: {self.current_q['correct']}\n"
            
        self.history.append({"q": self.current_q["question"], "is_correct": is_correct})
        level = self.decision_agent.assess(self.history)
        
        self._update_stats(level)
        self.show_explanation(res_txt)
        
        self.save_session()

    def _update_stats(self, level):
        acc = int((self.correct_count / max(1, self.total_questions)) * 100)
        self.lbl_streak.configure(text=f"🔥 Streak: {self.streak}")
        self.lbl_correct.configure(text=f"✅ Accuracy: {acc}%")
        color = "#e74c3c" if level == "Advanced" else "#f39c12" if level == "Intermediate" else "#2ecc71"
        self.lbl_level.configure(text=f"⭐ Level: {level}", text_color=color)

    def show_hint(self):
        if not self.current_q: return
        self.q_textbox.configure(state="normal")
        self.q_textbox.insert("end", f"\n\n💡 HINT: {self.current_q.get('hint', 'No hint available.')}")
        self.q_textbox.configure(state="disabled")

    def show_explanation(self, prefix=""):
        if not self.current_q: return
        self.q_textbox.configure(state="normal")
        self.q_textbox.insert("end", f"\n\n{'-'*60}\n{prefix}\n📖 EXPLANATION:\n{self.current_q.get('explanation', 'Explanation not provided by AI.')}")
        self.q_textbox.configure(state="disabled")

    def add_bookmark(self):
        if not self.current_q: return
        self.bookmarks.append(self.current_q)
        self.save_bookmarks()
        self.btn_bookmark.configure(text="✅ Saved", fg_color="#27ae60")

    def view_bookmarks(self):
        win = ctk.CTkToplevel(self)
        win.title("📚 Bookmarked Questions")
        win.geometry("700x700")
        win.attributes('-topmost', True)
        
        lbl = ctk.CTkLabel(win, text="Your Saved Bookmarks", font=ctk.CTkFont(size=24, weight="bold"))
        lbl.pack(pady=20)
        
        scroll = ctk.CTkScrollableFrame(win)
        scroll.pack(fill="both", expand=True, padx=20, pady=10)
        
        if not self.bookmarks:
            empty = ctk.CTkLabel(scroll, text="No bookmarks yet! Click the ⭐ button to save challenging questions.", font=ctk.CTkFont(size=14))
            empty.pack(pady=50)
            return
            
        for idx, b in enumerate(reversed(self.bookmarks)):
            f = ctk.CTkFrame(scroll, corner_radius=10)
            f.pack(fill="x", pady=10)
            t = ctk.CTkTextbox(f, height=180, wrap="word", font=ctk.CTkFont(size=14))
            t.pack(fill="both", expand=True, padx=10, pady=10)
            t.insert("0.0", f"[{b.get('subject', 'Unknown')}]\n\nQ: {b.get('question', '')}\n\nCorrect Answer: {b.get('correct', '')}\n\nExplanation: {b.get('explanation', '')}")
            t.configure(state="disabled")

    def save_session(self):
        data = {
            "total_questions": self.total_questions,
            "correct_count": self.correct_count,
            "best_streak": self.best_streak,
            "history": self.history
        }
        with open(SESSION_FILE, "w") as f:
            json.dump(data, f, indent=2)

if __name__ == "__main__":
    app = CandidateReadyApp()
    app.mainloop()
