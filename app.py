import os
import json
import uuid
from datetime import datetime, timezone
from flask import Flask, render_template, redirect, url_for, flash, request, send_file, jsonify, Blueprint
from flask_login import LoginManager, login_required, current_user
from werkzeug.utils import secure_filename
from config import Config
from models import db, User, Conversion, CreditTransaction
from auth import auth_bp
from converter import extract_pdf_for_preview, generate_epub_from_data
from credits import check_credits, deduct_credits, add_credits, get_transaction_history

main_bp = Blueprint('main', __name__)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure directories exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

    # Initialize extensions
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Faça login para acessar esta página.'
    login_manager.login_message_category = 'info'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    # Create database and superadmin
    with app.app_context():
        db.create_all()
        _create_superadmin()

    return app


def _create_superadmin():
    """Create superadmin user if not exists."""
    admin = User.query.filter_by(email=Config.SUPERADMIN_EMAIL).first()
    if not admin:
        admin = User(
            email=Config.SUPERADMIN_EMAIL,
            name='Super Admin',
            credits=999999.0,
            is_admin=True,
            is_superadmin=True
        )
        admin.set_password(Config.SUPERADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        print(f'[+] SuperAdmin criado: {Config.SUPERADMIN_EMAIL}')


# ─── Routes ───────────────────────────────────────────────────────

@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))


@main_bp.route('/dashboard')
@login_required
def dashboard():
    conversions = Conversion.query.filter_by(user_id=current_user.id)\
        .order_by(Conversion.created_at.desc()).limit(20).all()
    transactions = get_transaction_history(current_user.id, limit=10)
    return render_template('dashboard.html', conversions=conversions, transactions=transactions)


@main_bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        if 'pdf_file' not in request.files:
            flash('Nenhum arquivo selecionado.', 'error')
            return redirect(url_for('main.upload'))

        file = request.files['pdf_file']
        if file.filename == '':
            flash('Nenhum arquivo selecionado.', 'error')
            return redirect(url_for('main.upload'))

        if not file.filename.lower().endswith('.pdf'):
            flash('Apenas arquivos PDF são aceitos.', 'error')
            return redirect(url_for('main.upload'))

        # Save file
        unique_name = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
        save_path = os.path.join(Config.UPLOAD_FOLDER, unique_name)
        file.save(save_path)

        # Create conversion record
        conversion = Conversion(
            user_id=current_user.id,
            original_filename=file.filename,
            pdf_path=save_path,
            status='uploaded'
        )
        db.session.add(conversion)
        db.session.commit()

        flash('PDF enviado com sucesso! Gerando prévia...', 'success')
        return redirect(url_for('main.preview', conversion_id=conversion.id))

    return render_template('upload.html')


@main_bp.route('/preview/<int:conversion_id>')
@login_required
def preview(conversion_id):
    conversion = Conversion.query.get_or_404(conversion_id)
    if conversion.user_id != current_user.id and not current_user.is_admin:
        flash('Acesso negado.', 'error')
        return redirect(url_for('main.dashboard'))

    # Extract PDF content
    try:
        if conversion.preview_data:
            data = json.loads(conversion.preview_data)
        else:
            data = extract_pdf_for_preview(conversion.pdf_path)
            conversion.page_count = data['page_count']
            conversion.preview_data = json.dumps(data, ensure_ascii=False)
            conversion.status = 'previewing'
            db.session.commit()

        # Calculate cost
        has_credits, cost = check_credits(current_user, data['page_count'])

        return render_template('preview.html',
                               conversion=conversion,
                               data=data,
                               cost=cost,
                               has_credits=has_credits)
    except Exception as e:
        flash(f'Erro ao processar PDF: {str(e)}', 'error')
        return redirect(url_for('main.dashboard'))


@main_bp.route('/save-preview/<int:conversion_id>', methods=['POST'])
@login_required
def save_preview(conversion_id):
    conversion = Conversion.query.get_or_404(conversion_id)
    if conversion.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'error': 'Acesso negado'}), 403

    try:
        data = request.get_json()
        conversion.preview_data = json.dumps(data, ensure_ascii=False)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Prévia salva com sucesso!'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/convert/<int:conversion_id>', methods=['POST'])
@login_required
def convert(conversion_id):
    conversion = Conversion.query.get_or_404(conversion_id)
    if conversion.user_id != current_user.id and not current_user.is_admin:
        flash('Acesso negado.', 'error')
        return redirect(url_for('main.dashboard'))

    try:
        # Load preview data
        data = json.loads(conversion.preview_data) if conversion.preview_data else extract_pdf_for_preview(conversion.pdf_path)

        # Check credits
        has_credits, cost = check_credits(current_user, data['page_count'])
        if not has_credits:
            flash(f'Créditos insuficientes. Necessário: R$ {cost:.2f}, Disponível: R$ {current_user.credits:.2f}', 'error')
            return redirect(url_for('main.preview', conversion_id=conversion.id))

        # Generate EPUB
        epub_filename = f"{uuid.uuid4().hex}_{os.path.splitext(conversion.original_filename)[0]}.epub"
        epub_path = os.path.join(Config.OUTPUT_FOLDER, epub_filename)

        conversion.status = 'converting'
        db.session.commit()

        generate_epub_from_data(data, epub_path)

        # Deduct credits
        credits_spent = deduct_credits(current_user, data['page_count'], conversion.id)

        # Update conversion
        conversion.epub_path = epub_path
        conversion.credits_spent = credits_spent
        conversion.status = 'completed'
        conversion.completed_at = datetime.now(timezone.utc)
        db.session.commit()

        flash(f'EPUB gerado com sucesso! Créditos gastos: R$ {credits_spent:.2f}', 'success')
        return redirect(url_for('main.download', conversion_id=conversion.id))

    except Exception as e:
        conversion.status = 'failed'
        db.session.commit()
        flash(f'Erro na conversão: {str(e)}', 'error')
        return redirect(url_for('main.preview', conversion_id=conversion.id))


@main_bp.route('/download/<int:conversion_id>')
@login_required
def download(conversion_id):
    conversion = Conversion.query.get_or_404(conversion_id)
    if conversion.user_id != current_user.id and not current_user.is_admin:
        flash('Acesso negado.', 'error')
        return redirect(url_for('main.dashboard'))

    if conversion.status != 'completed' or not conversion.epub_path:
        flash('Arquivo ainda não disponível.', 'error')
        return redirect(url_for('main.dashboard'))

    epub_name = os.path.splitext(conversion.original_filename)[0] + '.epub'
    return send_file(
        conversion.epub_path,
        as_attachment=True,
        download_name=epub_name,
        mimetype='application/epub+zip'
    )


# ─── Admin Routes ────────────────────────────────────────────────

@main_bp.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('main.dashboard'))

    users = User.query.order_by(User.created_at.desc()).all()
    all_conversions = Conversion.query.order_by(Conversion.created_at.desc()).limit(50).all()
    total_revenue = db.session.query(db.func.sum(Conversion.credits_spent))\
        .filter(Conversion.status == 'completed').scalar() or 0

    return render_template('admin.html',
                           users=users,
                           conversions=all_conversions,
                           total_revenue=total_revenue)


@main_bp.route('/admin/add-credits', methods=['POST'])
@login_required
def admin_add_credits():
    if not current_user.is_admin:
        return jsonify({'error': 'Acesso negado'}), 403

    user_id = request.form.get('user_id', type=int)
    amount = request.form.get('amount', type=float)

    if not user_id or not amount:
        flash('Dados inválidos.', 'error')
        return redirect(url_for('main.admin'))

    user = User.query.get_or_404(user_id)
    new_balance = add_credits(user, amount, f'Créditos adicionados pelo admin ({current_user.email})')

    flash(f'R$ {amount:.2f} adicionados para {user.email}. Novo saldo: R$ {new_balance:.2f}', 'success')
    return redirect(url_for('main.admin'))


@main_bp.route('/admin/toggle-user/<int:user_id>', methods=['POST'])
@login_required
def admin_toggle_user(user_id):
    if not current_user.is_admin:
        return jsonify({'error': 'Acesso negado'}), 403

    user = User.query.get_or_404(user_id)
    if user.is_superadmin:
        flash('Não é possível desativar o SuperAdmin.', 'error')
        return redirect(url_for('main.admin'))

    user.is_active_user = not user.is_active_user
    db.session.commit()

    status = 'ativado' if user.is_active_user else 'desativado'
    flash(f'Usuário {user.email} {status}.', 'success')
    return redirect(url_for('main.admin'))


@main_bp.route('/admin/toggle-admin/<int:user_id>', methods=['POST'])
@login_required
def admin_toggle_admin(user_id):
    if not current_user.is_superadmin:
        return jsonify({'error': 'Apenas o SuperAdmin pode alterar permissões de admin.'}), 403

    user = User.query.get_or_404(user_id)
    if user.is_superadmin:
        flash('Não é possível alterar o SuperAdmin.', 'error')
        return redirect(url_for('main.admin'))

    user.is_admin = not user.is_admin
    db.session.commit()

    status = 'promovido a admin' if user.is_admin else 'removido de admin'
    flash(f'Usuário {user.email} {status}.', 'success')
    return redirect(url_for('main.admin'))


# ─── API Routes ──────────────────────────────────────────────────

@main_bp.route('/api/credits')
@login_required
def api_credits():
    return jsonify({
        'credits': current_user.credits,
        'formatted': f'R$ {current_user.credits:.2f}'
    })


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
