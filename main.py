import time
from fastapi import FastAPI
from pydantic import BaseModel
from database import init_db, get_all_transactions, unfreeze_account
from sentinel_ai import FraudSentinel

app = FastAPI(title="AI Transaction & API Fraud Sentinel", version="1.0.0")
sentinel = FraudSentinel()

@app.on_event("startup")
def startup_event():
    init_db()

class PaymentRequest(BaseModel):
    user_id: str
    recipient_id: str
    amount: float
    device_id: str
    is_new_device: bool = False

@app.post("/analyze-transaction")
def analyze_transaction(req: PaymentRequest):
    t0 = time.time()
    verdict = sentinel.evaluate_transaction(
        user_id=req.user_id,
        recipient_id=req.recipient_id,
        amount=req.amount,
        device_id=req.device_id,
        is_new_device=req.is_new_device
    )
    latency_ms = round((time.time() - t0) * 1000, 2)
    return {
        "user_id": req.user_id,
        "amount": req.amount,
        "decision": verdict.decision,
        "risk_score": verdict.risk_score,
        "reason": verdict.reason,
        "latency_ms": latency_ms
    }

@app.get("/transactions")
def list_transactions():
    return {"recent_transactions": get_all_transactions()}

@app.post("/unfreeze/{user_id}")
def admin_unfreeze(user_id: str):
    unfreeze_account(user_id)
    return {"status": "success", "message": f"Account {user_id} unlocked after manual verification."}
