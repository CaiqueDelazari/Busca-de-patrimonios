from datetime import datetime
from functools import wraps
import os

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from inventarti.auth import authenticate_user
from inventarti.config import get_settings
from inventarti.repositories import (
    create_device_full,
    create_system_user,
    create_device,
    get_dispositivos_form_fields,
    get_dashboard_data,
    get_device_by_id,
    get_device_full_by_id,
    search_devices,
    update_device,
    update_device_full,
)
from inventarti.services.exporter import export_devices_to_excel_bytes

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "inventarti-dev-key")


def _is_admin_user(user_data: dict) -> bool:
    permissao = str(user_data.get("permissao", "")).strip().lower()
    return permissao in {"admin", "adm", "administrador"} or "adm" in permissao


def _login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapper


@app.get("/")
def home():
    if "user" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_value = request.form.get("login", "").strip()
        password = request.form.get("senha", "")

        if not login_value or not password:
            flash("Informe login e senha.", "warning")
            return render_template("login.html")

        try:
            user = authenticate_user(login_value, password)
        except Exception as exc:
            flash(f"Erro ao conectar no banco: {exc}", "error")
            return render_template("login.html")

        if not user:
            flash("Usuario ou senha invalidos.", "error")
            return render_template("login.html")

        session["user"] = user
        flash("Login realizado com sucesso.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.get("/logout")
def logout():
    session.clear()
    flash("Sessao encerrada.", "success")
    return redirect(url_for("login"))


@app.get("/dashboard")
@_login_required
def dashboard():
    q = request.args.get("q", "").strip()
    edit_id_raw = request.args.get("edit_id", "").strip()
    show_admin_panel = request.args.get("admin_panel", "0") == "1"
    show_device_panel = request.args.get("device_panel", "0") == "1"
    show_edit_inline = request.args.get("edit_inline", "0") == "1"

    devices = search_devices(q) if q else []
    dashboard_data = get_dashboard_data()
    device_fields = get_dispositivos_form_fields() if show_device_panel else []

    edit_device = None
    if edit_id_raw.isdigit():
        edit_device = get_device_by_id(int(edit_id_raw))

    edit_device_full = None
    if show_device_panel and edit_id_raw.isdigit():
        edit_device_full = get_device_full_by_id(int(edit_id_raw))

    edit_device_inline = None
    if show_edit_inline and edit_id_raw.isdigit():
        edit_device_inline = get_device_by_id(int(edit_id_raw))

    return render_template(
        "dashboard.html",
        user=session["user"],
        is_admin=_is_admin_user(session["user"]),
        show_admin_panel=show_admin_panel,
        show_device_panel=show_device_panel,
        show_edit_inline=show_edit_inline,
        search_text=q,
        devices=devices,
        dashboard_data=dashboard_data,
        edit_device=edit_device,
        device_fields=device_fields,
        edit_device_full=edit_device_full,
        edit_device_inline=edit_device_inline,
    )


@app.post("/devices/save")
@_login_required
def save_device():
    device_id_raw = request.form.get("id", "").strip()
    q = request.form.get("q", "").strip()
    payload = {
        "patrimonio": request.form.get("patrimonio", "").strip(),
        "responsavel": request.form.get("responsavel", "").strip(),
        "ip": request.form.get("ip", "").strip(),
        "mac": request.form.get("mac", "").strip(),
        "rustdesk": request.form.get("rustdesk", "").strip(),
        "anydesky": request.form.get("anydesky", "").strip(),
        "setor": request.form.get("setor", "").strip(),
        "observacao": request.form.get("observacao", "").strip(),
    }

    if not payload["patrimonio"]:
        flash("Patrimonio e obrigatorio.", "warning")
        return redirect(url_for("dashboard"))

    try:
        if device_id_raw.isdigit():
            update_device(int(device_id_raw), payload)
            flash("Dispositivo atualizado com sucesso.", "success")
        else:
            new_id = create_device(payload)
            flash(f"Dispositivo cadastrado com sucesso (ID {new_id}).", "success")
    except Exception as exc:
        flash(f"Nao foi possivel salvar: {exc}", "error")

    if q:
        return redirect(url_for("dashboard", q=q))
    return redirect(url_for("dashboard"))


@app.post("/admin/users/create")
@_login_required
def admin_create_user():
    if not _is_admin_user(session["user"]):
        flash("Sem permissao para criar usuarios.", "error")
        return redirect(url_for("dashboard", admin_panel=1))

    payload = {
        "nome": request.form.get("nome", "").strip(),
        "sobrenome": request.form.get("sobrenome", "").strip(),
        "login": request.form.get("login", "").strip(),
        "senha": request.form.get("senha", "").strip(),
        "matricula": request.form.get("matricula", "").strip(),
        "email": request.form.get("email", "").strip(),
        "cargo": request.form.get("cargo", "").strip(),
        "permissao": request.form.get("permissao", "").strip() or "usuario",
        "status": request.form.get("status", "").strip() or "1",
    }

    if not payload["nome"] or not payload["login"] or not payload["senha"]:
        flash("Nome, login e senha sao obrigatorios para criar conta.", "warning")
        return redirect(url_for("dashboard", admin_panel=1))

    try:
        new_id = create_system_user(payload)
        flash(f"Conta criada com sucesso (ID {new_id}).", "success")
    except ValueError as exc:
        flash(str(exc), "warning")
    except Exception as exc:
        flash(f"Nao foi possivel criar a conta: {exc}", "error")

    return redirect(url_for("dashboard", admin_panel=1))


@app.post("/devices/save-full")
@_login_required
def create_device_from_panel():
    fields = get_dispositivos_form_fields()
    device_id_raw = request.form.get("id", "").strip()
    payload = {
        field["name"]: request.form.get(field["name"], "").strip()
        for field in fields
    }

    try:
        if device_id_raw.isdigit():
            update_device_full(int(device_id_raw), payload)
            flash("Dispositivo atualizado com sucesso.", "success")
            return redirect(url_for("dashboard", device_panel=1, edit_id=device_id_raw))

        new_id = create_device_full(payload)
        flash(f"Dispositivo cadastrado com sucesso (ID {new_id}).", "success")
        return redirect(url_for("dashboard", device_panel=1, edit_id=new_id))
    except ValueError as exc:
        flash(str(exc), "warning")
    except Exception as exc:
        flash(f"Nao foi possivel cadastrar o dispositivo: {exc}", "error")

    return redirect(url_for("dashboard", device_panel=1))


@app.get("/devices/export")
@_login_required
def export_devices():
    q = request.args.get("q", "").strip()
    rows = search_devices(q)
    output = export_devices_to_excel_bytes(rows)
    filename = f"dispositivos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )


@app.get("/health")
def health():
    settings = get_settings()
    return {
        "status": "ok",
        "db_host": settings.db_host,
        "db_name": settings.db_name,
        "mode": "web",
    }


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
