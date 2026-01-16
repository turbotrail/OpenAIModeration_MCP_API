import requests
import time

AUTH_URL = "http://localhost:8000/token"
MOD_URL = "http://localhost:8000/moderate"

def verify():
    # 1. Test Unauthenticated Access
    print("Testing unauthenticated access...")
    try:
        resp = requests.post(MOD_URL, json={"text": "test"})
        if resp.status_code == 401:
            print("SUCCESS: Unauthenticated request rejected (401)")
        else:
            print(f"FAILED: Expected 401, got {resp.status_code}")
            return
    except Exception as e:
        print(f"ERROR connecting to mod service: {e}")
        return

    # 2. Get Token
    print("\nGetting access token...")
    try:
        # Username/password from auth_service.py dummy db
        resp = requests.post(AUTH_URL, data={"username": "admin", "password": "secret"})
        if resp.status_code == 200:
            token = resp.json()["access_token"]
            print("SUCCESS: Got access token")
        else:
            print(f"FAILED: Could not get token. Status: {resp.status_code}, Body: {resp.text}")
            return
    except Exception as e:
        print(f"ERROR connecting to auth service: {e}")
        return

    headers = {"Authorization": f"Bearer {token}"}
    
    # 3. Test Authenticated Access (Cache Miss)
    print("\nTesting authenticated access (First Call - Cache Miss)...")
    start = time.time()
    try:
        resp = requests.post(MOD_URL, json={"text": "This is a test verifying caching."}, headers=headers)
        if resp.status_code == 200:
            duration = time.time() - start
            print(f"SUCCESS: Request successful. Duration: {duration:.4f}s")
        else:
            print(f"FAILED: Request failed. Status: {resp.status_code}, Body: {resp.text}")
            return
    except Exception as e:
        print(f"ERROR: {e}")
        return

    # 4. Test Caching (Cache Hit)
    print("\nTesting authenticated access (Second Call - Cache Hit)...")
    start = time.time()
    try:
        resp = requests.post(MOD_URL, json={"text": "This is a test verifying caching."}, headers=headers)
        if resp.status_code == 200:
            duration = time.time() - start
            print(f"SUCCESS: Request successful. Duration: {duration:.4f}s")
            if duration < 0.1: # Arbitrary threshold, Redis should be fast
                 print("SUCCESS: Response was fast (likely cached)")
            else:
                 print("WARNING: Response was slow (maybe not cached?)")
        else:
            print(f"FAILED: Request failed. Status: {resp.status_code}")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    verify()
