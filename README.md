AI Transaction & API Fraud Sentinel

A real-time, 3-layer cybersecurity & fraud detection REST API built with FastAPI, SQLite, Pydantic, and Google Gemini to stop machine-speed split-transfer ("smurfing") bot attacks and unauthorized API bursts.

3-Layer Security Architecture

Show Code
Download diagram SVG

API Endpoints

• POST /analyze-transaction — Evaluates payment velocity, device trust, and AI risk score in real time.
• GET /transactions — Returns the SQLite audit log of all analyzed transactions.
• POST /unfreeze/{user_id} — Unlocks an account after manual verification.

Run & Test Locally

bash
git clone https://github.com
cd ai-fraud-sentinel
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
# Add GEMINI_API_KEY=your_key to .env
uvicorn main:app --reload
# In a second terminal:
python simulate_attack.py
Use code with caution.