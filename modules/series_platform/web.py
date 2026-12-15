"""Flask blueprint for the multi-genre series production studio."""
from __future__ import annotations

import os
import threading
from functools import wraps

from flask import Blueprint, abort, current_app, jsonify, render_template, request, session

from .core import ApprovalSession, APPROVAL_QUESTIONS
from .service import SeriesProjectService

series_bp = Blueprint("series_platform", __name__)
_approvals: dict[str, ApprovalSession] = {}
_approval_lock = threading.RLock()


def _service() -> SeriesProjectService:
    service = current_app.extensions.get("series_project_service")
    if service is None:
        service = SeriesProjectService(os.getenv("SERIES_DATA_DIR", "data/series"))
        current_app.extensions["series_project_service"] = service
    return service


def _authorized(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if os.getenv("APP_PASSWORD") and not session.get("authed"):
            return jsonify({"ok": False, "error": "Authentication required."}), 401
        return view(*args, **kwargs)
    return wrapped


@series_bp.get("/series")
@_authorized
def series_home():
    return render_template("series_studio.html")


@series_bp.get("/api/series/projects")
@_authorized
def list_projects():
    return jsonify({"projects": _service().list_projects()})


@series_bp.post("/api/series/projects")
@_authorized
def create_project():
    try:
        project = _service().create_project(request.get_json(silent=True) or {})
        return jsonify({"ok": True, "project": project}), 201
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@series_bp.get("/api/series/projects/<project_id>")
@_authorized
def get_project(project_id):
    try:
        return jsonify({"project": _service().get_project(project_id)})
    except KeyError:
        abort(404)


@series_bp.post("/api/series/projects/<project_id>/characters")
@_authorized
def create_character(project_id):
    try:
        character = _service().add_character(project_id, request.get_json(silent=True) or {})
        return jsonify({"ok": True, "character": character}), 201
    except KeyError:
        abort(404)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@series_bp.post("/api/series/projects/<project_id>/characters/<character_id>/approval")
@_authorized
def start_approval(project_id, character_id):
    try:
        prompt = _service().build_prompt(project_id, character_id)
    except KeyError:
        abort(404)
    token = session.get("series_approval_token")
    if not token:
        import uuid
        token = uuid.uuid4().hex
        session["series_approval_token"] = token
    key = f"{token}:{project_id}:{character_id}"
    with _approval_lock:
        _approvals[key] = ApprovalSession(prompt=prompt)
    return jsonify({
        "ok": True, "prompt": prompt, "stage": 0,
        "question": APPROVAL_QUESTIONS[0], "can_generate": False,
    })


@series_bp.post("/api/series/approval/answer")
@_authorized
def answer_approval():
    payload = request.get_json(silent=True) or {}
    project_id = str(payload.get("project_id") or "")
    character_id = str(payload.get("character_id") or "")
    token = session.get("series_approval_token")
    if not token:
        return jsonify({"ok": False, "error": "Start the approval review first."}), 409
    key = f"{token}:{project_id}:{character_id}"
    with _approval_lock:
        approval = _approvals.get(key)
        if approval is None:
            return jsonify({"ok": False, "error": "Approval session expired. Start review again."}), 409
        try:
            next_question = approval.answer(str(payload.get("answer") or ""))
        except (ValueError, RuntimeError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({
            "ok": True,
            "stage": approval.stage,
            "question": next_question,
            "cancelled": approval.cancelled,
            "can_generate": approval.can_generate,
            "status": "Approved for generation" if approval.can_generate else (
                "Stopped" if approval.cancelled else "Review required"
            ),
        })


@series_bp.get("/api/series/approval/status")
@_authorized
def approval_status():
    project_id = request.args.get("project_id", "")
    character_id = request.args.get("character_id", "")
    token = session.get("series_approval_token")
    key = f"{token}:{project_id}:{character_id}"
    with _approval_lock:
        approval = _approvals.get(key)
        if approval is None:
            return jsonify({"ok": False, "error": "No active approval session."}), 404
        return jsonify({
            "stage": approval.stage, "question": approval.question,
            "can_generate": approval.can_generate, "cancelled": approval.cancelled,
        })
