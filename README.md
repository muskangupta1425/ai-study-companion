# AI Study Companion

A beginner-friendly Python study app. The first version provides a topic workspace with notes, flashcards, a quiz, and a progress view. AI-generated material will be added in the next build step.

## Run it from scratch

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/). During Windows installation, enable **Add Python to PATH**.
2. Open PowerShell in this project folder.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process Bypass`, then activate again in that same window.

4. Install the app dependency:

   ```powershell
   python -m pip install -r requirements.txt
   ```

5. Create a folder named `.streamlit` in the project folder, then create `.streamlit/secrets.toml` inside it with:

   ```toml
   GEMINI_API_KEY = "paste-your-key-here"
   ```

   Replace the example with your key. Keep this file private.

6. Start the app:

   ```powershell
   python -m streamlit run app.py
   ```

Streamlit opens the app in your browser. Keep the PowerShell window open while using it; press Ctrl+C there to stop the app.

The app uses Gemini to generate notes, flashcards and quizzes, and to answer topic questions. Quiz history is saved locally in `study_progress.db` and stays on this computer.
