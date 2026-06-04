from flask import Flask, render_template, request, jsonify
import joblib
import requests
import csv
from datetime import datetime

app = Flask(__name__)

# =====================
# CẤU HÌNH
# =====================

MODEL_PATH = "xgb_reg_pipeline.joblib"

ESP_IP = "192.168.13.13"
ESP_PORT = 80

LOG_FILE = "sensor_data_log.csv"

# =====================
# LOAD MODEL
# =====================

pipeline = joblib.load(MODEL_PATH)

# =====================
# DỮ LIỆU REALTIME
# =====================

latest_data = {
    "temperature": 27,
    "humidity_env": 60,
    "soil_moisture": 0,
    "predicted_volume": 0,
    "irrigation_command": "KHÔNG CẤP NƯỚC",
    "action": "waiting",
    "timestamp": "--"
}

# =====================
# TẠO FILE LOG
# =====================

try:
    with open(LOG_FILE, "x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "timestamp",
            "temperature",
            "humidity_env",
            "soil_moisture",
            "predicted_ml",
            "action"
        ])
except:
    pass

# =====================
# DỰ ĐOÁN
# =====================

def do_prediction(t, h, s):

    raw_prediction = pipeline.predict([[t, h, s]])[0]

    predicted_volume = max(
        0,
        min(50, float(raw_prediction))
    )

    if predicted_volume > 0:
        irrigation_command = "CẤP NƯỚC"
    else:
        irrigation_command = "KHÔNG CẤP NƯỚC"

    try:

        url = (
            f"http://{ESP_IP}:{ESP_PORT}"
            f"/pump?volume={predicted_volume:.2f}"
        )

        requests.get(url, timeout=2)

        action = "ESP_OK"

    except Exception:

        action = "ESP_ERROR"

    timestamp = datetime.now().strftime(
        "%d/%m/%Y %H:%M:%S"
    )

    with open(LOG_FILE, "a", newline="") as f:

        writer = csv.writer(f)

        writer.writerow([
            timestamp,
            t,
            h,
            s,
            predicted_volume,
            action
        ])

    return {
        "temperature": round(t, 2),
        "humidity_env": round(h, 2),
        "soil_moisture": round(s, 2),
        "predicted_volume": round(predicted_volume, 2),
        "irrigation_command": irrigation_command,
        "action": action,
        "timestamp": timestamp
    }

# =====================
# GIAO DIỆN WEB
# =====================

@app.route("/")
def index():
    return render_template("index.html")

# =====================
# ESP GỬI DỮ LIỆU
# =====================

@app.route("/sensor", methods=["POST"])
def sensor():

    global latest_data

    try:

        data = request.get_json()

        # ESP chỉ gửi độ ẩm đất
        soil = float(data["soil_moisture"])

        # Giá trị cố định cho model
        temperature = 27
        humidity_env = 60

        result = do_prediction(
            temperature,
            humidity_env,
            soil
        )

        latest_data = result

        return jsonify({
            "status": "success",
            "result": result
        })

    except Exception as e:

        print("============== ERROR ==============")
        print(e)
        print("===================================")

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400

# =====================
# DASHBOARD LẤY DỮ LIỆU
# =====================

@app.route("/latest")
def latest():
    return jsonify(latest_data)

# =====================
# API TEST THỦ CÔNG
# =====================

@app.route("/predict", methods=["POST"])
def predict():

    data = request.get_json()

    t = float(data["temperature"])
    h = float(data["humidity_env"])
    s = float(data["soil_moisture"])

    result = do_prediction(
        t,
        h,
        s
    )

    return jsonify(result)

# =====================
# CHẠY FLASK
# =====================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )