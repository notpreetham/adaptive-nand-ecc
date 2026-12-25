import requests
import json

# The URL where your Flask app is running
URL = "http://127.0.0.1:5000/simulate"

# 1. We pretend to be a user clicking "TLC" and "Retention Corruption" (Heat Spike)
payload = {
    "architecture": "TLC",
    "corruption_type": "retention_corruption"
}

print(f"Sending payload to dashboard API: {payload}")

try:
    # 2. We hit the exact API route the frontend uses
    response = requests.post(URL, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        print("\n[SUCCESS] The Dashboard API successfully talked to the ML model!")
        print("\n--- AI PREDICTOR RESPONSE ---")
        print(json.dumps(data, indent=4))
    else:
        print(f"\n[ERROR] Server returned status code {response.status_code}")
        print(response.text)

except requests.exceptions.ConnectionError:
    print("\n[ERROR] Could not connect to the server.")
    print("Did you remember to run 'py app.py' in a separate terminal first?")