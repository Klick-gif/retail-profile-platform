import uvicorn

from config import ROOT, Settings
from main import create_app
from scripts.generate_demo import generate
from scripts.seed_demo import seed


def demo_app():
    directory = ROOT / "data" / "demo"
    settings = Settings(source_dir=directory, data_dir=directory,
                        reference_date="", llm_enabled=False, llm_api_key="")
    if not (directory / "member_system.csv").exists():
        generate(directory)
    app = create_app(settings)
    marker = directory / ".initialized"
    if not marker.exists():
        seed(app)
        marker.touch()
    return app


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    uvicorn.run(demo_app(), host=args.host, port=args.port)
