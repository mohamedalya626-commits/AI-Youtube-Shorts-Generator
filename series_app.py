"""Launch the integrated AutoShorts + Series Production Studio.

Run with: python series_app.py --host 0.0.0.0 --port 8000
"""
import argparse

from webapp import app
from modules.series_platform.web import series_bp

app.register_blueprint(series_bp)


def main():
    parser = argparse.ArgumentParser(description="AI Series Production Studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost"}:
        import os
        if not os.getenv("APP_PASSWORD"):
            parser.error("Set APP_PASSWORD before exposing the studio beyond localhost.")
    app.run(host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
