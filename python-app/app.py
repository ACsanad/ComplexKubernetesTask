import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)


@app.route("/api/message")
def message():
    return jsonify(message="Hello from Python!", application="Kubernetes homework")


@app.route("/api/info")
def info():
    return jsonify(hostname=socket.gethostname(), version="1.0")


@app.route("/api/compute")
def compute():
    seconds = min(float(request.args.get("seconds", 5)), 15)  # max 15 mp
    start = time.time()
    count, n = 0, 2
    while time.time() - start < seconds:  # prímszámok keresése a megadott ideig
        if all(n % d for d in range(2, int(n ** 0.5) + 1)):
            count += 1
        n += 1
    return jsonify(hostname=socket.gethostname(),
                   execution_time=round(time.time() - start, 2),
                   calculation="prime numbers", result=count)


@app.route("/health")
def health():
    return "OK", 200


def send(url, duration):
    try:
        r = requests.get(url, params={"seconds": duration}, timeout=duration + 15)
        print("OK", r.status_code, r.json()["hostname"], flush=True)
    except Exception as e:
        print("HIBA", e, flush=True)


def load_generator():
    url = os.environ["BACKEND_URL"] + "/api/compute"
    interval = float(os.environ["REQUEST_INTERVAL"])
    duration = float(os.environ["COMPUTE_DURATION"])
    n = int(os.environ["CONCURRENT_REQUESTS"])
    with ThreadPoolExecutor(max_workers=n) as pool:
        while True:
            list(pool.map(lambda _: send(url, duration), range(n)))  # egy batch
            time.sleep(interval)


if __name__ == "__main__":
    if os.environ.get("APP_MODE", "server") == "load-generator":
        load_generator()
    else:
        app.run(host="0.0.0.0", port=5000)