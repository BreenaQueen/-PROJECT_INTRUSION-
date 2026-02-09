import cv2
import time
import numpy as np
import requests
from deepface import DeepFace
import os

# ===== CONFIG =====
AUTHORIZED_FOLDER = "authorized_images"
THRESHOLD = 0.6
COOLDOWN = 10  # seconds

NODEMCU_IP = "xxx.xxx.xxx.xxx"
ESP32_IP = "xxx.xxx.xxx.xxx"  # ESP32-CAM IP

# ===== LOAD AUTHORIZED FACES =====
authorized_encodings, authorized_names = [], []

for file in os.listdir(AUTHORIZED_FOLDER):
    if not file.lower().endswith((".jpg", ".png")):
        continue

    path = os.path.join(AUTHORIZED_FOLDER, file)
    rep = DeepFace.represent(
        img_path=path,
        model_name="Facenet512",
        enforce_detection=True,
        detector_backend="opencv"
    )

    if rep:
        authorized_encodings.append(rep[0]["embedding"])
        authorized_names.append(os.path.splitext(file)[0])

print(f"✅ Loaded {len(authorized_encodings)} authorized face(s)")


# ===== COSINE SIMILARITY =====
def cosine_similarity(a, b):
    a, b = np.array(a), np.array(b)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom != 0 else 0.0


# ===== TRIGGER NODEMCU =====
def trigger_nodemcu():
    try:
        r = requests.get(f"http://{NODEMCU_IP}/trigger", timeout=5)
        return r.status_code == 200
    except:
        return False


# ===== OPEN MAIN CAMERA =====
cap = cv2.VideoCapture(0)
last_trigger_time = 0

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    try:
        rep = DeepFace.represent(
            img_path=frame,
            model_name="Facenet512",
            enforce_detection=False,
            detector_backend="opencv"
        )

        if not rep:
            cv2.putText(frame, "No face detected", (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)

        else:
            emb = rep[0]["embedding"]
            sims = [cosine_similarity(emb, auth_emb) for auth_emb in authorized_encodings]
            max_sim = max(sims)
            best_name = authorized_names[np.argmax(sims)]

            # Assign label
            if max_sim >= THRESHOLD:
                label, color = f"AUTHORIZED ({best_name})", (0, 255, 0)
            else:
                label, color = "UNAUTHORIZED", (0, 0, 255)

            # ==== UNAUTHORIZED PERSON DETECTED ====
            if max_sim < THRESHOLD and (time.time() - last_trigger_time) > COOLDOWN:
                print("\n⚠ UNAUTHORIZED PERSON DETECTED!\n")

                # 1️⃣ Trigger NodeMCU buzzer
                if trigger_nodemcu():
                    print("✅ NodeMCU Triggered")
                else:
                    print("❌ NodeMCU NOT Responding")

                # 2️⃣ Trigger ESP32-CAM capture + email
                try:
                    requests.get(f"http://{ESP32_IP}/capture", timeout=5)
                    print("✅ ESP32-CAM Email Triggered")
                except:
                    print("❌ ESP32-CAM capture request failed")

                # 3️⃣ Open ESP32-CAM livestream (CORRECTED URL)
                stream_url = f"http://{ESP32_IP}/stream"
                print(f"📡 Opening ESP32 stream: {stream_url}")

                cap_stream = cv2.VideoCapture(stream_url)
                start_time = time.time()

                while time.time() - start_time < 15:
                    ret2, frame2 = cap_stream.read()
                    if ret2:
                        cv2.imshow("ESP32-CAM Stream", frame2)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break

                cap_stream.release()
                last_trigger_time = time.time()

            # Display label on main webcam
            cv2.putText(frame, label, (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2)

    except Exception as e:
        print("[Frame Error]", e)

    cv2.imshow("Authorized Detection", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
