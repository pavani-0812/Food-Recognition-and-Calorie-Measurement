import os
import threading
from app import create_app
from app.ai.pipeline import get_ai_models

app = create_app()


def _preload_models() -> None:
    """Warm up YOLO and MobileNetV2 models in the background so the first request is fast."""
    with app.app_context():
        try:
            detector, classifier = get_ai_models()
            detector.warm_up()
            classifier.warm_up()
        except Exception as exc:
            app.logger.warning("Background model preload failed: %s", exc)


if __name__ == "__main__":
    threading.Thread(target=_preload_models, daemon=True).start()
    port = int(os.environ.get("PORT", 5055))
    app.run(host="127.0.0.1", port=port, debug=False)
