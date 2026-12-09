"""The leaderboard website. Flask serves the pages in public/ and JSON at /api/*.

Run from the repo root:
    python app.py                 # then open http://127.0.0.1:8417
    python app.py --git-pull      # projector mode: Update runs "git pull --ff-only" first
    python app.py --port 8500     # if 8417 is in use
"""

import argparse
import subprocess
import threading

from flask import Flask, abort, jsonify, redirect

from chunkrank import config, data, scoring

GIT_TIMEOUT_SECONDS = 60


def main():
    """Start the server on this computer only (127.0.0.1)."""
    args = parse_args()
    app = create_app(git_pull=args.git_pull)
    print(f"Leaderboard: http://127.0.0.1:{args.port}   (Ctrl-C to stop)")
    app.run(host="127.0.0.1", port=args.port, debug=args.debug)


def parse_args():
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Run the Chunk and Rank leaderboard website.")
    parser.add_argument("--port", type=int, default=config.PORT, help=f"port (default {config.PORT})")
    parser.add_argument("--git-pull", action="store_true", help="Update runs git pull --ff-only first")
    parser.add_argument("--debug", action="store_true", help="Flask debug mode, with auto-reload")
    return parser.parse_args()


def create_app(root=config.ROOT, git_pull=False):
    """Build the Flask app. Scores are computed once at startup and again on each Update."""
    app = Flask(__name__, static_folder="public", static_url_path="")
    app.json.sort_keys = False   # keep metrics and queries in their natural order
    state = {"results": None, "error": None}
    lock = threading.Lock()

    def recompute():
        """Re-read every file from disk and re-score."""
        try:
            results, error = scoring.compute(root), None
        except data.SetupError as e:
            results, error = None, str(e)
        with lock:
            state["results"], state["error"] = results, error

    def current():
        """The latest results, or stop with a 500 that says what's wrong with the repo."""
        with lock:
            results, error = state["results"], state["error"]
        if error:
            abort(500, description=error)
        return results

    @app.errorhandler(500)
    def handle_error(e):
        return jsonify({"error": getattr(e, "description", str(e))}), 500

    @app.route("/")
    def handle_root():
        return redirect("/index.html")

    @app.get("/api/leaderboard")
    def handle_leaderboard():
        return jsonify(scoring.leaderboard_view(current()))

    @app.post("/api/refresh")
    def handle_refresh():
        pull = run_git_pull(root) if git_pull else {"ran": False, "ok": True, "output": ""}
        recompute()
        return jsonify({"leaderboard": scoring.leaderboard_view(current()), "pull": pull})

    @app.get("/api/team/<name>")
    def handle_team(name):
        team = data.normalize_team(name)
        if team is None:
            abort(404)
        return jsonify(scoring.team_view(current(), team))

    @app.get("/api/gold")
    def handle_gold():
        return jsonify(scoring.gold_view(current()))

    @app.get("/api/corpus")
    def handle_corpus():
        return jsonify(scoring.corpus_view(current()))

    recompute()
    return app


def run_git_pull(root):
    """Run git pull --ff-only in the repo. Returns {"ran", "ok", "output"}; never raises."""
    try:
        done = subprocess.run(["git", "pull", "--ff-only"], cwd=root, capture_output=True, text=True,
                              timeout=GIT_TIMEOUT_SECONDS)
    except FileNotFoundError:
        return {"ran": False, "ok": False, "output": "git isn't installed or isn't on the PATH."}
    except subprocess.TimeoutExpired:
        return {"ran": True, "ok": False, "output": f"git pull took over {GIT_TIMEOUT_SECONDS} seconds and was stopped."}
    output = (done.stdout + done.stderr).strip()
    return {"ran": True, "ok": done.returncode == 0, "output": output}


if __name__ == "__main__":
    main()
