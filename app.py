"""Headless Flask API for the Multi-Agent Comedy Club sandbox."""
from __future__ import annotations

import json
import queue
from datetime import datetime
from typing import Any

from flask import Flask, Response, jsonify, request
from flask_cors import CORS

import config
from models.simulation import simulation_engine
from utils.data_manager import data_manager, db_manager


app = Flask(__name__)
CORS(app)

event_queue: "queue.Queue[dict[str, Any]]" = queue.Queue()


def event_callback(event: dict[str, Any]) -> None:
    """Push simulation events into the SSE queue."""

    event_queue.put(event)


simulation_engine.register_event_callback(event_callback)


@app.route("/")
def index():
    """Return API metadata for headless mode."""

    return jsonify(
        {
            "name": "Multi-Agent Comedy Club Sandbox",
            "mode": "headless",
            "endpoints": {
                "start": "/api/simulation/start",
                "status": "/api/simulation/status",
                "events": "/api/events",
                "rounds": "/api/rounds",
                "stream": "/api/stream",
            },
        }
    )


@app.route("/api/agents", methods=["GET"])
def get_agents():
    """Return the configured roster or the current runtime state."""

    if data_manager.agents_state:
        return jsonify(data_manager.agents_state)
    return jsonify(data_manager.load_agents())


@app.route("/api/events", methods=["GET"])
def get_events():
    """Return event log entries with optional filtering and pagination."""

    events = data_manager.load_events()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 1000, type=int)
    event_type = request.args.get("type")
    round_num = request.args.get("round", type=int)

    filtered = events
    if event_type:
        filtered = [event for event in filtered if event.get("type") == event_type]
    if round_num:
        filtered = [event for event in filtered if event.get("round") == round_num]

    start = (page - 1) * per_page
    end = start + per_page
    return jsonify(
        {
            "events": filtered[start:end],
            "total": len(filtered),
            "page": page,
            "per_page": per_page,
        }
    )


@app.route("/api/rounds", methods=["GET"])
def get_rounds():
    """Return round summaries."""

    return jsonify({"rounds": data_manager.load_rounds()})


@app.route("/api/export/events", methods=["GET"])
def export_events():
    """Export events as JSON."""

    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    filename = f"comedy-events-{timestamp}.json"
    response = jsonify(data_manager.load_events())
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-Type"] = "application/json"
    return response


@app.route("/api/export/agents", methods=["GET"])
def export_agents():
    """Export the initial agent configuration as JSON."""

    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    filename = f"comedy-agents-{timestamp}.json"
    response = jsonify(data_manager.load_agents())
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-Type"] = "application/json"
    return response


@app.route("/api/export/rounds", methods=["GET"])
def export_rounds():
    """Export round summaries as JSON."""

    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    filename = f"comedy-rounds-{timestamp}.json"
    response = jsonify(data_manager.load_rounds())
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-Type"] = "application/json"
    return response


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Return simple aggregate counts for the current in-memory run."""

    events = data_manager.load_events()
    agents = data_manager.load_agents()
    rounds = data_manager.load_rounds()

    event_counts: dict[str, int] = {}
    for event in events:
        event_type = event.get("type", "unknown")
        event_counts[event_type] = event_counts.get(event_type, 0) + 1

    performer_confidence = {
        performer["name"]: performer.get("confidence", 50)
        for performer in agents.get("performers", [])
    }
    ratings = [
        event.get("rating", 0)
        for event in events
        if event.get("type") == "critic_review"
    ]
    avg_rating = sum(ratings) / len(ratings) if ratings else 0

    return jsonify(
        {
            "total_events": len(events),
            "total_rounds": len(rounds),
            "event_counts": event_counts,
            "performer_confidence": performer_confidence,
            "avg_rating": round(avg_rating, 2),
        }
    )


@app.route("/api/discussion-zones", methods=["GET"])
def get_discussion_zones():
    """Return compatibility buckets for legacy consumers."""

    events = data_manager.load_events()
    zones = {
        "performance": [],
        "official": [],
        "audience": [],
    }

    current_topic = None
    current_topic_desc = None
    for event in reversed(events):
        if event.get("type") == "moderator_topic":
            current_topic = event.get("topic")
            current_topic_desc = event.get("description")
            break

    agents = data_manager.agents_state or data_manager.load_agents()
    critic_names = [critic.get("name") for critic in agents.get("critics", [])]
    seen_event_keys = set()

    for event in events:
        event_key = (
            f"{event.get('type')}_{event.get('timestamp')}_{event.get('round')}_"
            f"{event.get('agent') or event.get('critic') or event.get('performer')}_"
            f"{hash(str(event.get('content', '')[:50]))}"
        )
        if event_key in seen_event_keys:
            continue
        seen_event_keys.add(event_key)

        event_type = event.get("type")
        agent_name = event.get("agent") or event.get("critic") or event.get("performer")
        if event_type == "performance":
            zones["performance"].append(event)
        elif event_type == "critic_review":
            zones["official"].append(event)
        elif event_type in {"network_post", "free_dialogue"}:
            target_zone = "official" if agent_name in critic_names else "audience"
            zones[target_zone].append(event)

    return jsonify(
        {
            "performance": zones["performance"],
            "official": zones["official"],
            "audience": zones["audience"],
            "current_topic": current_topic,
            "current_topic_description": current_topic_desc,
        }
    )


def _is_critic_thread(thread_id: str | None, events: list[dict[str, Any]]) -> bool:
    """Return whether a thread starts from a critic review."""

    if not thread_id:
        return False
    return any(
        event.get("thread_id") == thread_id and event.get("type") == "critic_review"
        for event in events
    )


@app.route("/api/simulation/start", methods=["POST"])
def start_simulation():
    """Start the sandbox simulation."""

    try:
        payload = request.get_json(silent=True) or {}
        simulation_engine.start(
            condition=payload.get("condition"),
            total_rounds=payload.get("total_rounds"),
            session_name=payload.get("session_name"),
        )
        return jsonify(
            {
                "success": True,
                "message": "Simulation started",
                "status": simulation_engine.get_status(),
            }
        )
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Start failed: {exc}"}), 500


@app.route("/api/simulation/pause", methods=["POST"])
def pause_simulation():
    """Pause the running simulation."""

    try:
        simulation_engine.pause()
        return jsonify({"success": True, "message": "Simulation paused"})
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@app.route("/api/simulation/resume", methods=["POST"])
def resume_simulation():
    """Resume a paused simulation."""

    try:
        simulation_engine.resume()
        return jsonify({"success": True, "message": "Simulation resumed"})
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@app.route("/api/simulation/stop", methods=["POST"])
def stop_simulation():
    """Stop the running simulation."""

    try:
        simulation_engine.stop()
        return jsonify({"success": True, "message": "Simulation stopped"})
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@app.route("/api/simulation/reset", methods=["POST"])
def reset_simulation():
    """Reset runtime state."""

    try:
        simulation_engine.reset()
        return jsonify({"success": True, "message": "Simulation reset"})
    except Exception as exc:
        return jsonify({"success": False, "message": f"Reset failed: {exc}"}), 500


@app.route("/api/simulation/clear", methods=["POST"])
def clear_and_stop():
    """Stop the simulation and clear runtime data."""

    try:
        if simulation_engine.state.value in {"running", "paused"}:
            simulation_engine.stop()
        simulation_engine.reset()

        while not event_queue.empty():
            try:
                event_queue.get_nowait()
            except queue.Empty:
                break

        data_manager.clear_all_data()
        return jsonify({"success": True, "message": "All data cleared and simulation stopped"})
    except Exception as exc:
        return jsonify({"success": False, "message": f"Clear failed: {exc}"}), 500


@app.route("/api/simulation/status", methods=["GET"])
def get_status():
    """Return current runtime status."""

    return jsonify(simulation_engine.get_status())


@app.route("/api/config/speed", methods=["POST"])
def set_speed():
    """Set the delay between simulation events."""

    payload = request.get_json(silent=True) or {}
    speed_mode = payload.get("speed", "normal")
    speed_map = {
        "slow": config.SPEED_SLOW,
        "normal": config.SPEED_NORMAL,
        "fast": config.SPEED_FAST,
    }
    simulation_engine.speed = speed_map.get(speed_mode, config.SPEED_NORMAL)
    return jsonify({"success": True, "speed": speed_mode})


@app.route("/api/stream")
def event_stream():
    """Stream simulation events over server-sent events."""

    def generate():
        yield f"data: {json.dumps({'type': 'connected', 'message': 'Connected to event stream'})}\n\n"

        while True:
            try:
                event = event_queue.get(timeout=1)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except queue.Empty:
                yield ": heartbeat\n\n"
            except Exception as exc:
                print(f"SSE error: {exc}")
                break

    return Response(generate(), mimetype="text/event-stream")


def _history_disabled_response():
    return jsonify({"error": "SQLite history is disabled in headless sandbox mode"}), 503


@app.route("/api/history/sessions", methods=["GET"])
def get_sessions():
    """Return stored SQLite sessions when history is enabled."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        limit = request.args.get("limit", 100, type=int)
        return jsonify({"sessions": db_manager.get_sessions(limit=limit)})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/history/sessions/<int:session_id>", methods=["GET"])
def get_session(session_id: int):
    """Return one stored SQLite session."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        session = db_manager.get_session(session_id)
        if not session:
            return jsonify({"error": "Session not found"}), 404
        return jsonify(session)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/history/sessions/<int:session_id>/rounds", methods=["GET"])
def get_session_rounds(session_id: int):
    """Return stored SQLite rounds for a session."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        return jsonify({"rounds": db_manager.get_rounds(session_id)})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/history/sessions/<int:session_id>/rounds/<int:round_number>/events", methods=["GET"])
def get_round_events(session_id: int, round_number: int):
    """Return stored SQLite events for one round."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        events = db_manager.get_round_events(session_id, round_number)
        return jsonify({"events": events})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/history/sessions/<int:session_id>/rounds/<int:round_number>/agents", methods=["GET"])
def get_round_agents(session_id: int, round_number: int):
    """Return stored SQLite agent snapshots for one round."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        return jsonify(db_manager.get_round_agents(session_id, round_number))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/history/sessions/<int:session_id>", methods=["DELETE"])
def delete_session(session_id: int):
    """Delete one stored SQLite session and its rows."""

    try:
        if db_manager is None:
            return _history_disabled_response()
        db_manager.delete_session(session_id)
        return jsonify({"success": True, "message": "Session deleted successfully"})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    print("Starting Stand-up Comedy Sandbox Simulation System...")
    print("API URL: http://localhost:5000")
    print("Frontend disabled: headless API mode")
    print("Press Ctrl+C to stop the server")
    print("=" * 60)
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
