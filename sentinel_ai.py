import os
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from dotenv import load_dotenv
from database import is_account_frozen, freeze_account, get_recent_velocity, log_transaction

load_dotenv()

class FraudVerdict(BaseModel):
    risk_score: int = Field(description="Risk score from 0 (completely safe) to 100 (confirmed bot/fraud attack)")
    decision: str = Field(description="Must be strictly one of: ALLOW, FREEZE_FOR_OTP, or BLOCK")
    reason: str = Field(description="Short, clear technical explanation of why this verdict was chosen")

class FraudSentinel:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY missing in .env file!")
        self.client = genai.Client(api_key=api_key)
        self.model = "gemini-3.5-flash-lite"

    def evaluate_transaction(self, user_id: str, recipient_id: str, amount: float, device_id: str, is_new_device: bool) -> FraudVerdict:
        # LAYER 1: Instant Account Freeze Check (~1ms)
        frozen = is_account_frozen(user_id)
        if frozen:
            verdict = FraudVerdict(
                risk_score=100,
                decision="BLOCK",
                reason=f"Account already frozen due to prior suspicious activity: {frozen['reason']}"
            )
            log_transaction(user_id, recipient_id, amount, device_id, verdict.decision, verdict.risk_score, verdict.reason)
            return verdict

        # LAYER 2: Real-Time SQL Velocity Check (~3ms)
        velocity = get_recent_velocity(user_id, window_seconds=120)

        # Fast-path ALLOW for normal, low-velocity human transactions
        if velocity["tx_count_2min"] == 0 and amount < 25000 and not is_new_device:
            verdict = FraudVerdict(
                risk_score=5,
                decision="ALLOW",
                reason="Normal single transaction from trusted device within safe threshold."
            )
            log_transaction(user_id, recipient_id, amount, device_id, verdict.decision, verdict.risk_score, verdict.reason)
            return verdict

        # LAYER 3: AI Behavioral Audit via Gemini + Pydantic (With Fail-Safe Hold on Timeout/Error)
        prompt = f"""You are a real-time banking cybersecurity AI Sentinel. Analyze this payment request for signs of automated bot 'smurfing' (splitting large sums across multiple mule accounts rapidly) or account takeover.

TRANSACTION DATA:
- User ID: {user_id}
- Recipient ID: {recipient_id}
- Amount (INR): ₹{amount}
- New/Unrecognized Device: {is_new_device}
- Transactions in last 2 minutes: {velocity['tx_count_2min']}
- Total INR sent in last 2 minutes: ₹{velocity['total_amount_2min']}
- Unique recipients in last 2 minutes: {velocity['unique_recipients_2min']}

RULES:
- If transactions in last 2 minutes >= 3 OR rapid transfers to multiple unique recipients are occurring, classify as high risk (85-100) and set decision to BLOCK.
- If single high amount (>= ₹25,000) or new device without burst velocity, set decision to FREEZE_FOR_OTP (risk 50-80).
- Otherwise set decision to ALLOW."""

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=FraudVerdict,
                    temperature=0.1
                )
            )
            verdict = FraudVerdict.model_validate_json(response.text)
        except Exception as e:
            # Fail-safe hold: never fail-open on an anomalous transaction if LLM times out
            verdict = FraudVerdict(
                risk_score=75,
                decision="FREEZE_FOR_OTP",
                reason=f"Fail-safe hold triggered: AI behavioral audit unavailable ({type(e).__name__})."
            )

        # Automatically lock compromised account if AI blocks it
        if verdict.decision == "BLOCK":
            freeze_account(user_id, verdict.reason)

        log_transaction(user_id, recipient_id, amount, device_id, verdict.decision, verdict.risk_score, verdict.reason)
        return verdict
