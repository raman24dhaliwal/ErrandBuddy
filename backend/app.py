import os
from flask import Flask, jsonify
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from dotenv import load_dotenv

from config import Config
from database import db

def create_app():
    # Load environment variables from backend/.env if present
    try:
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        load_dotenv(os.path.join(BASE_DIR, '.env'))
    except Exception:
        pass
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(Config)

    # init extensions
    db.init_app(app)
    jwt = JWTManager(app)
    socketio = SocketIO(app, cors_allowed_origins="*")

    # register routes
    with app.app_context():
        # lightweight schema migration: ensure acceptance column exists
        try:
            from sqlalchemy import inspect, text
            engine = db.engine
            insp = inspect(engine)
            cols = [c['name'] for c in insp.get_columns('tasks')]
            statements = []
            if 'assignee_id' not in cols:
                statements.append('ALTER TABLE tasks ADD COLUMN assignee_id INTEGER')
            # ensure status column exists (older DBs)
            if 'status' not in cols:
                statements.append("ALTER TABLE tasks ADD COLUMN status VARCHAR(50) DEFAULT 'open'")
            # messages table additions
            try:
                mcols = [c['name'] for c in insp.get_columns('messages')]
            except Exception:
                mcols = []
            if 'task_id' not in mcols:
                statements.append('ALTER TABLE messages ADD COLUMN task_id INTEGER')
            # users table extra columns
            try:
                ucols = [c['name'] for c in insp.get_columns('users')]
            except Exception:
                ucols = []
            if 'first_name' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN first_name VARCHAR(80) DEFAULT ''")
            if 'last_name' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN last_name VARCHAR(80) DEFAULT ''")
            if 'is_admin' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN is_admin BOOLEAN DEFAULT 0")
            if 'warning_count' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN warning_count INTEGER DEFAULT 0")
            if 'last_warning_note' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN last_warning_note VARCHAR(500) DEFAULT ''")
            if 'last_warning_at' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN last_warning_at DATETIME")
            if 'suspension_until' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN suspension_until DATETIME")
            if 'suspension_note' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN suspension_note VARCHAR(500) DEFAULT ''")
            if 'suspended_permanent' not in ucols:
                statements.append("ALTER TABLE users ADD COLUMN suspended_permanent BOOLEAN DEFAULT 0")
            # reports additions
            try:
                rcols = [c['name'] for c in insp.get_columns('reports')]
            except Exception:
                rcols = []
            if 'status' not in rcols:
                statements.append("ALTER TABLE reports ADD COLUMN status VARCHAR(20) DEFAULT 'open'")
            if 'resolved_at' not in rcols:
                statements.append("ALTER TABLE reports ADD COLUMN resolved_at DATETIME")
            if 'action_taken' not in rcols:
                statements.append("ALTER TABLE reports ADD COLUMN action_taken VARCHAR(50) DEFAULT ''")
            if 'admin_note' not in rcols:
                statements.append("ALTER TABLE reports ADD COLUMN admin_note VARCHAR(500) DEFAULT ''")

            # study_sessions table additions
            try:
                scols = [c['name'] for c in insp.get_columns('study_sessions')]
            except Exception:
                scols = []
            if 'campus' not in scols:
                statements.append("ALTER TABLE study_sessions ADD COLUMN campus VARCHAR(30) DEFAULT 'Surrey'")
            if 'teacher' not in scols:
                statements.append("ALTER TABLE study_sessions ADD COLUMN teacher VARCHAR(120) DEFAULT ''")
            if 'description' not in scols:
                statements.append("ALTER TABLE study_sessions ADD COLUMN description TEXT DEFAULT ''")

            # rides table additions
            try:
                rcols = [c['name'] for c in insp.get_columns('rides')]
            except Exception:
                rcols = []
            if 'kind' not in rcols:
                statements.append("ALTER TABLE rides ADD COLUMN kind VARCHAR(20) DEFAULT 'offer'")
            if 'description' not in rcols:
                statements.append("ALTER TABLE rides ADD COLUMN description TEXT DEFAULT ''")

            if statements:
                with engine.begin() as conn:
                    for stmt in statements:
                        try:
                            conn.execute(text(stmt))
                        except Exception as e:
                            print('Migration statement failed:', stmt, e)
        except Exception as e:
            # If anything fails, continue; create_all below will work for new DBs
            print('Schema check failed or skipped:', e)
        # import blueprints
        from routes import auth, tasks, chat, rides, users, study, reports
        app.register_blueprint(auth.bp)
        app.register_blueprint(tasks.bp)
        app.register_blueprint(chat.bp)
        app.register_blueprint(rides.bp)
        app.register_blueprint(users.bp)
        app.register_blueprint(study.bp)
        app.register_blueprint(reports.bp)

        # register socket.io event handlers
        try:
            from sockets.chat_events import register_socket_handlers
            from sockets.ride_events import register_ride_handlers
            register_socket_handlers(socketio)
            register_ride_handlers(socketio)
        except Exception as e:
            # Avoid crashing app if sockets package missing; log to console
            print("Socket handlers not registered:", e)

    # simple health route
    @app.route("/")
    def index():
        return jsonify({"status": "ErrandBuddy Backend Running"})

    # overview JSON showing all tasks with owner usernames
    @app.route("/overview")
    def overview():
        from models.task import Task
        tasks = Task.query.order_by(Task.created_at.desc()).all()
        payload = []
        for t in tasks:
            payload.append({
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "user_id": t.user_id,
                "username": t.owner.username if getattr(t, 'owner', None) else None,
                "created_at": t.created_at.isoformat(),
            })
        return jsonify({"count": len(payload), "tasks": payload})

    # simple admin HTML table for quick viewing in browser
    @app.route("/admin/tasks")
    def admin_tasks():
        from models.task import Task
        rows = [
            f"<tr><td>{t.id}</td><td>{t.title}</td><td>{t.owner.username if getattr(t,'owner',None) else ''}</td><td>{t.created_at.strftime('%Y-%m-%d %H:%M:%S')}</td></tr>"
            for t in Task.query.order_by(Task.created_at.desc()).all()
        ]
        table = """
        <html><head><title>Tasks Admin</title>
        <style>body{font-family:Segoe UI,Arial} table{border-collapse:collapse} td,th{border:1px solid #ddd;padding:6px}</style>
        </head><body>
        <h3>All Tasks</h3>
        <table>
          <thead><tr><th>ID</th><th>Title</th><th>Username</th><th>Created</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
        </body></html>
        """.replace("{rows}", "\n".join(rows))
        return table

    return app, socketio

if __name__ == "__main__":
    app, socketio = create_app()
    # create db if not exists
    with app.app_context():
        db.create_all()
    socketio.run(app, debug=True)
