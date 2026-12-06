"""Server-rendered pages. Interactions are handled by the JSON API."""

from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def dashboard():
    return render_template("dashboard.html", page="dashboard")


@bp.get("/results")
def results():
    return render_template("results.html", page="results")


@bp.get("/settings")
def settings():
    return render_template("settings.html", page="settings")
