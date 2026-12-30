import time
import requests

URL = "http://localhost:8000/analyze-transaction"

print("--- TEST 1: Normal Human Transaction ---")
res = requests.post(URL, json={
    "user_id": "user_rahul",
    "recipient_id": "shop_hyd_01",
    "amount": 1500,
    "device_id": "iphone_14_rahul",
    "is_new_device": False
})
print(res.json())

print("\n--- TEST 2: Simulated AI Bot Split-Transfer Attack (6 rapid transfers) ---")
for i in range(1, 7):
    res = requests.post(URL, json={
        "user_id": "corp_account_99",
        "recipient_id": f"mule_acc_{i}",
        "amount": 49000,
        "device_id": "unknown_linux_bot",
        "is_new_device": True
    })
    data = res.json()
    print(f"Tx #{i} -> Decision: {data['decision']} | Risk: {data['risk_score']} | Latency: {data['latency_ms']}ms | Reason: {data['reason']}")
    time.sleep(0.3)
