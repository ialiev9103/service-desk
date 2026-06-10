import os
import csv
import io
import secrets
from dotenv import load_dotenv
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, make_response, abort, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from models import db, User, Department, Ticket, WarehouseItem, WarehouseTransaction, Employee, SafetyInstruction, DailyTodo, AuditLog

load_dotenv()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///database.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    max_len_env = os.environ.get('MAX_CONTENT_LENGTH')
    if max_len_env:
        app.config['MAX_CONTENT_LENGTH'] = int(max_len_env)
    else:
        app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get('MAX_CONTENT_LENGTH_MB', '5')) * 1024 * 1024
    app.config['ALLOWED_UPLOAD_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'doc', 'docx', 'xls', 'xlsx'}
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', '0') == '1'
    
    # Uploads are kept outside /static so every download can be permission-checked.
    app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', os.path.join(app.instance_path, 'uploads'))
    
    db.init_app(app)
    
    with app.app_context():
        # Ensure directories exist
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        # Create DB folder inside instance if it doesn't exist
        os.makedirs(os.path.join(app.instance_path), exist_ok=True)
        
    return app

app = create_app()

# Context processor for templates
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow(), 'csrf_token': generate_csrf_token}

# --- Security helpers ---
def generate_csrf_token():
    token = session.get('_csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token

@app.before_request
def csrf_protect():
    if request.method in ('GET', 'HEAD', 'OPTIONS'):
        return None
    sent_token = request.form.get('_csrf_token') or request.headers.get('X-CSRFToken')
    expected_token = session.get('_csrf_token')
    if not expected_token or not sent_token or not secrets.compare_digest(expected_token, sent_token):
        abort(400, description="CSRF token noto\'g\'ri yoki mavjud emas.")
    return None

@app.after_request
def set_security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response

def allowed_file(filename):
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in app.config['ALLOWED_UPLOAD_EXTENSIONS']

def save_uploaded_file(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError('Fayl turi ruxsat etilmagan. Rasm, PDF yoki ofis hujjatlarini yuklang.')
    original = secure_filename(file_storage.filename)
    unique_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(8)}_{original}"
    file_storage.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
    return unique_name

def parse_positive_float(value, field_name, allow_zero=False):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} raqam bo'lishi kerak.")
    if allow_zero:
        if number < 0:
            raise ValueError(f"{field_name} manfiy bo'lishi mumkin emas.")
    elif number <= 0:
        raise ValueError(f"{field_name} 0 dan katta bo'lishi kerak.")
    return number

def validate_password(password):
    if not password or len(password) < 8:
        raise ValueError("Parol kamida 8 ta belgidan iborat bo\'lishi kerak.")


def get_superadmin_user():
    return User.query.filter_by(role='admin').order_by(User.id.asc()).first()


def is_superadmin(user):
    return bool(user and user.role == 'admin')

# Helper: Log audit
def log_audit(action, target, details):
    user_id = session.get('user_id')
    log = AuditLog(user_id=user_id, action=action, target=target, details=details)
    db.session.add(log)
    db.session.commit()

# Decorators for authentication and role checks
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Tizimga kirishingiz shart!", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(roles):
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if session.get('role') not in roles:
                flash("Ushbu amalni bajarish uchun sizda yetarli huquqlar yo'q!", "danger")
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- ROUTES ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            session['full_name'] = user.full_name
            session['department_id'] = user.department_id
            
            # Audit log
            log_audit("LOGIN", "User Login", f"Foydalanuvchi tizimga kirdi: {user.username}")
            
            flash(f"Xush kelibsiz, {user.full_name}!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Login yoki parol noto'g'ri!", "danger")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    username = session.get('username')
    log_audit("LOGOUT", "User Logout", f"Foydalanuvchi tizimdan chiqdi: {username}")
    session.clear()
    flash("Tizimdan muvaffaqiyatli chiqdingiz.", "info")
    return redirect(url_for('login'))

@app.route('/uploaded-files/<path:filename>')
@login_required
def uploaded_file(filename):
    safe_name = secure_filename(filename)
    if safe_name != filename:
        abort(404)
    return send_from_directory(app.config['UPLOAD_FOLDER'], safe_name, as_attachment=False)

@app.route('/dashboard')
@login_required
def dashboard():
    role = session.get('role')
    user_id = session.get('user_id')
    user = db.session.get(User, user_id)
    
    is_external = (role == 'user')
    
    if is_external:
        dept_id = user.department_id
        tickets_q = Ticket.query.join(User, Ticket.created_by_id == User.id).filter(User.department_id == dept_id)
        
        total_tickets = tickets_q.count()
        # Completed: fully confirmed by department
        completed_tickets = tickets_q.filter(Ticket.status == 'tasdiqlandi').count()
        pending_tickets = tickets_q.filter(Ticket.status.in_(['yangi', 'biriktirilgan', 'jarayonda', 'bajarildi', 'ishchi_holatda_emas'])).count()
        
        overdue_count = 0
        active_tickets = tickets_q.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).all()
        for t in active_tickets:
            if t.is_overdue():
                overdue_count += 1
                
        low_stock_items = 0
        recent_tickets = tickets_q.order_by(Ticket.created_at.desc()).limit(5).all()
    else:
        total_tickets = Ticket.query.count()
        # Completed globally: fully confirmed
        completed_tickets = Ticket.query.filter_by(status='tasdiqlandi').count()
        pending_tickets = Ticket.query.filter(Ticket.status.in_(['yangi', 'biriktirilgan', 'jarayonda', 'bajarildi', 'ishchi_holatda_emas'])).count()
        
        overdue_count = 0
        all_active = Ticket.query.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).all()
        for t in all_active:
            if t.is_overdue():
                overdue_count += 1
                
        low_stock_items = WarehouseItem.query.filter(WarehouseItem.quantity <= WarehouseItem.min_quantity).count()
        
        if role == 'staff':
            recent_tickets = Ticket.query.filter_by(assigned_to_id=user_id).order_by(Ticket.created_at.desc()).limit(5).all()
        else:
            recent_tickets = Ticket.query.order_by(Ticket.created_at.desc()).limit(5).all()
        
    return render_template('dashboard.html', 
                           total_tickets=total_tickets, 
                           completed_tickets=completed_tickets,
                           pending_tickets=pending_tickets,
                           overdue_count=overdue_count,
                           low_stock_items=low_stock_items,
                           recent_tickets=recent_tickets,
                           is_external=is_external)

@app.route('/tickets', methods=['GET', 'POST'])
@login_required
def tickets():
    role = session.get('role')
    user_id = session.get('user_id')
    user = db.session.get(User, user_id)
    is_external = (role == 'user')
    
    # Handle creating a new ticket (POST)
    if request.method == 'POST':
        eq_name = request.form.get('equipment_name')
        description = request.form.get('description')
        issue_date_str = request.form.get('issue_date')
        issue_date = datetime.strptime(issue_date_str, '%Y-%m-%d').date() if issue_date_str else date.today()
        
        # File upload
        file_path = None
        try:
            file_path = save_uploaded_file(request.files.get('file'))
        except ValueError as exc:
            flash(str(exc), 'danger')
            return redirect(url_for('tickets'))
                
        new_ticket = Ticket(
            equipment_name=eq_name,
            issue_date=issue_date,
            description=description,
            created_by_id=user_id,
            status='yangi',
            file_path=file_path
        )
        db.session.add(new_ticket)
        db.session.commit()
        
        log_audit("CREATE_TICKET", f"Ticket #{new_ticket.id}", f"Yangi zayavka yaratildi: {eq_name}")
        flash("Zayavka muvaffaqiyatli yuborildi!", "success")
        return redirect(url_for('tickets'))

    # GET request - show list, search and filters
    search_query = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    
    query = Ticket.query
    
    if is_external:
        query = query.join(User, Ticket.created_by_id == User.id).filter(User.department_id == user.department_id)
        
    if search_query:
        query = query.filter(
            (Ticket.equipment_name.like(f"%{search_query}%")) | 
            (Ticket.description.like(f"%{search_query}%"))
        )
        
    if status_filter:
        query = query.filter_by(status=status_filter)
        
    tickets_list = query.order_by(Ticket.created_at.desc()).all()
    staff_members = User.query.filter_by(role='staff').all()
    warehouse_items = WarehouseItem.query.all() if not is_external else []
    
    return render_template('tickets.html', 
                           tickets=tickets_list, 
                           staff_members=staff_members, 
                           warehouse_items=warehouse_items, 
                           search=search_query, 
                           status_filter=status_filter,
                           is_external=is_external)

@app.route('/tickets/assign/<int:ticket_id>', methods=['POST'])
@login_required
@role_required(['admin', 'manager'])
def assign_ticket(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    
    if ticket.status in ['tasdiqlandi', 'bekor_qilindi']:
        flash("Ushbu zayavka yakunlangan va uni yo'naltirib bo'lmaydi!", "danger")
        return redirect(url_for('tickets'))
        
    staff_id = request.form.get('staff_id')
    
    if staff_id:
        staff = db.session.get(User, staff_id)
        if not staff or staff.role != 'staff':
            flash("Mas'ul xodim noto'g'ri tanlandi!", "danger")
            return redirect(url_for('tickets'))
        ticket.assigned_to_id = staff.id
        ticket.status = 'biriktirilgan'
        db.session.commit()
        log_audit("ASSIGN_TICKET", f"Ticket #{ticket.id}", f"Zayavka {staff.full_name} ga biriktirildi.")
        flash(f"Zayavka {staff.full_name}ga biriktirildi.", "success")
    else:
        flash("Mas'ul xodim tanlanmadi!", "danger")
        
    return redirect(url_for('tickets'))

@app.route('/tickets/update/<int:ticket_id>', methods=['POST'])
@login_required
def update_ticket(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    role = session.get('role')
    user_id = session.get('user_id')
    
    # 1. Locked status check: confirmed and cancelled cannot be updated
    if ticket.status in ['tasdiqlandi', 'bekor_qilindi']:
        flash("Ushbu zayavka butunlay yakunlangan va uni tahrirlash taqiqlanadi!", "danger")
        return redirect(url_for('tickets'))
        
    # 2. Completed by staff status check:
    if ticket.status == 'bajarildi':
        # IT Staff cannot change it anymore!
        if role in ['staff', 'manager', 'warehouse']:
            flash("Ushbu zayavka bajarilgan. Uni faqat arizani yuborgan bo'lim tasdiqlashi (yoki rad etishi) mumkin!", "danger")
            return redirect(url_for('tickets'))
        # Department user check
        if ticket.created_by_id != user_id:
            flash("Ushbu zayavkani faqat uni yuborgan bo'lim xodimi tasdiqlashi mumkin!", "danger")
            return redirect(url_for('tickets'))
            
    # 3. Security check for other states
    if ticket.status in ['yangi', 'biriktirilgan', 'jarayonda', 'ishchi_holatda_emas']:
        if role not in ['admin', 'manager'] and ticket.assigned_to_id != user_id and ticket.created_by_id != user_id:
            flash("Ushbu zayavkani yangilash huquqiga ega emassiz!", "danger")
            return redirect(url_for('tickets'))
            
    status = request.form.get('status')
    comment = request.form.get('comment')
    
    # File upload
    file_path = ticket.file_path
    try:
        uploaded_filename = save_uploaded_file(request.files.get('file'))
        if uploaded_filename:
            file_path = uploaded_filename
    except ValueError as exc:
        flash(str(exc), 'danger')
        return redirect(url_for('tickets'))
            
    # Update status logic based on role
    if status:
        if role == 'user':
            # Creator can set to confirmed or reopened if status is completed (bajarildi)
            if ticket.status == 'bajarildi':
                if status not in ['tasdiqlandi', 'ishchi_holatda_emas']:
                    flash("Noto'g'ri holat tanlandi!", "danger")
                    return redirect(url_for('tickets'))
                ticket.status = status
            # Creator can cancel open tickets
            elif ticket.status in ['yangi', 'biriktirilgan', 'jarayonda', 'ishchi_holatda_emas'] and status == 'bekor_qilindi':
                ticket.status = 'bekor_qilindi'
            else:
                flash("Hozirgi holatda statusni o'zgartira olmaysiz!", "danger")
                return redirect(url_for('tickets'))
        else:
            allowed_statuses_by_role = {
                'admin': {'yangi', 'biriktirilgan', 'jarayonda', 'bajarildi', 'bekor_qilindi'},
                'manager': {'yangi', 'biriktirilgan', 'jarayonda', 'bajarildi', 'bekor_qilindi'},
                'staff': {'jarayonda', 'bajarildi'},
                'warehouse': set(),
            }
            allowed_statuses = allowed_statuses_by_role.get(role, set())
            if status not in allowed_statuses:
                flash("Ushbu statusni o'zgartirishga ruxsat yo'q!", "danger")
                return redirect(url_for('tickets'))
            if role == 'staff' and ticket.assigned_to_id != user_id:
                flash("Faqat o'zingizga biriktirilgan zayavkani yangilashingiz mumkin!", "danger")
                return redirect(url_for('tickets'))
            if status == 'bajarildi' and ticket.status != 'bajarildi':
                ticket.done_date = date.today()
            ticket.status = status
            
    if comment:
        ticket.comment = comment
    if file_path:
        ticket.file_path = file_path

    # Update technical results (IT department only, while not completed or waiting)
    if role in ['admin', 'manager', 'staff'] and ticket.status not in ['bajarildi', 'tasdiqlandi']:
        maintenance_type = request.form.get('maintenance_type')
        replaced_parts = request.form.get('replaced_parts')
        result = request.form.get('result')
        
        if maintenance_type:
            ticket.maintenance_type = maintenance_type
        if replaced_parts:
            ticket.replaced_parts = replaced_parts
        if result:
            ticket.result = result

        # Checkout items from warehouse
        use_item_id = request.form.get('use_warehouse_item')
        use_qty_str = request.form.get('use_warehouse_qty')
        
        if use_item_id and use_qty_str:
            try:
                qty_to_use = parse_positive_float(use_qty_str, 'Skladdan ishlatiladigan miqdor')
            except ValueError as exc:
                flash(str(exc), 'danger')
                return redirect(url_for('tickets'))
            item = db.session.get(WarehouseItem, use_item_id)
            if not item:
                flash('Tanlangan sklad mahsuloti topilmadi!', 'danger')
                return redirect(url_for('tickets'))
            if item.quantity >= qty_to_use:
                item.quantity -= qty_to_use
                
                trans = WarehouseTransaction(
                    item_id=item.id,
                    type='chiqim',
                    quantity=qty_to_use,
                    description=f"Zayavka #{ticket.id} ({ticket.equipment_name}) bo'yicha almashtirildi",
                    user_id=user_id
                )
                db.session.add(trans)
                
                added_part = f"{item.name} ({qty_to_use} {item.unit})"
                if ticket.replaced_parts:
                    ticket.replaced_parts += f", {added_part}"
                else:
                    ticket.replaced_parts = added_part
                    
                flash(f"Skladdan {qty_to_use} {item.unit} {item.name} avtomatik tarzda chiqim qilindi.", "info")
            else:
                flash(f"Skladda yetarli mahsulot yo'q! Qoldiq: {item.quantity} {item.unit}", "danger")
                return redirect(url_for('tickets'))
        
    db.session.commit()
    log_audit("UPDATE_TICKET", f"Ticket #{ticket.id}", f"Zayavka yangilandi. Holat: {ticket.status}")
    flash("Zayavka muvaffaqiyatli yangilandi!", "success")
    return redirect(url_for('tickets'))

@app.route('/warehouse', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'warehouse', 'manager'])
def warehouse():
    role = session.get('role')
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        if role not in ['admin', 'warehouse']:
            flash("Faqat Sklad mas'uli (Skladchik) yoki Admin mahsulot qo'shishi yoki kirim/chiqim qilishi mumkin!", "danger")
            return redirect(url_for('warehouse'))
            
        action = request.form.get('action')
        
        if action == 'add_item':
            name = request.form.get('name')
            sku = request.form.get('sku')
            category = request.form.get('category')
            unit = request.form.get('unit')
            try:
                qty = parse_positive_float(request.form.get('quantity', 0), 'Boshlangich qoldiq', allow_zero=True)
                min_qty = parse_positive_float(request.form.get('min_quantity', 5), 'Minimal qoldiq', allow_zero=True)
            except ValueError as exc:
                flash(str(exc), 'danger')
                return redirect(url_for('warehouse'))
            
            if not name or not sku or not category or not unit:
                flash('Mahsulot nomi, SKU, kategoriya va birlik kiritilishi shart!', 'danger')
                return redirect(url_for('warehouse'))
            existing = WarehouseItem.query.filter_by(sku=sku).first()
            if existing:
                flash(f"Kod (SKU) '{sku}' allaqachon mavjud!", "danger")
            else:
                new_item = WarehouseItem(
                    name=name,
                    sku=sku,
                    category=category,
                    unit=unit,
                    quantity=qty,
                    min_quantity=min_qty
                )
                db.session.add(new_item)
                db.session.commit()
                
                if qty > 0:
                    trans = WarehouseTransaction(
                        item_id=new_item.id,
                        type='kirim',
                        quantity=qty,
                        description="Boshlang'ich qoldiq",
                        user_id=user_id
                    )
                    db.session.add(trans)
                    db.session.commit()
                
                log_audit("ADD_WAREHOUSE_ITEM", f"Item #{new_item.id}", f"Yangi mahsulot qo'shildi: {name} ({sku})")
                flash("Yangi mahsulot skladda yaratildi!", "success")
                
        elif action == 'transaction':
            item_id = request.form.get('item_id')
            tx_type = request.form.get('type')
            try:
                qty = parse_positive_float(request.form.get('quantity'), 'Miqdor')
            except ValueError as exc:
                flash(str(exc), 'danger')
                return redirect(url_for('warehouse'))
            desc = request.form.get('description')
            
            if tx_type not in ['kirim', 'chiqim']:
                flash("Tranzaksiya turi noto\'g\'ri!", "danger")
                return redirect(url_for('warehouse'))
            item = db.session.get(WarehouseItem, item_id)
            if not item:
                flash('Mahsulot topilmadi!', 'danger')
                return redirect(url_for('warehouse'))
            if tx_type == 'chiqim' and item.quantity < qty:
                flash(f"Skladda yetarli mahsulot yo'q! Qoldiq: {item.quantity} {item.unit}", "danger")
            else:
                if tx_type == 'kirim':
                    item.quantity += qty
                else:
                    item.quantity -= qty
                    
                trans = WarehouseTransaction(
                    item_id=item.id,
                    type=tx_type,
                    quantity=qty,
                    description=desc,
                    user_id=user_id
                )
                db.session.add(trans)
                db.session.commit()
                
                log_audit("WAREHOUSE_TX", f"Item #{item.id}", f"Tranzaksiya ({tx_type}): {qty} {item.unit} - {desc}")
                flash("Sklad harakati muvaffaqiyatli yozildi!", "success")
                
        return redirect(url_for('warehouse'))
        
    search_query = request.args.get('search', '')
    category_filter = request.args.get('category', '')
    
    item_query = WarehouseItem.query
    if search_query:
        item_query = item_query.filter(
            (WarehouseItem.name.like(f"%{search_query}%")) | 
            (WarehouseItem.sku.like(f"%{search_query}%"))
        )
    if category_filter:
        item_query = item_query.filter_by(category=category_filter)
        
    items = item_query.all()
    transactions = WarehouseTransaction.query.order_by(WarehouseTransaction.date.desc()).limit(15).all()
    categories = [row[0] for row in db.session.query(WarehouseItem.category).distinct().all()]
    
    return render_template('warehouse.html', items=items, transactions=transactions, categories=categories, search=search_query, category_filter=category_filter)

@app.route('/employees', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'manager'])
def employees():
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add_employee':
            name = request.form.get('full_name')
            bday_str = request.form.get('birth_date')
            pos = request.form.get('position')
            h_str = request.form.get('hiring_date')
            t_str = request.form.get('transfer_date')
            
            w_sz = request.form.get('winter_clothing_size')
            w_dt_str = request.form.get('winter_clothing_date')
            s_sz = request.form.get('special_clothing_size')
            s_dt_str = request.form.get('special_clothing_date')
            sh_sz = request.form.get('shoes_size')
            sh_dt_str = request.form.get('shoes_date')
            
            bday = datetime.strptime(bday_str, '%Y-%m-%d').date() if bday_str else date.today()
            h_date = datetime.strptime(h_str, '%Y-%m-%d').date() if h_str else date.today()
            t_date = datetime.strptime(t_str, '%Y-%m-%d').date() if t_str else date.today()
            
            w_dt = datetime.strptime(w_dt_str, '%Y-%m-%d').date() if w_dt_str else None
            s_dt = datetime.strptime(s_dt_str, '%Y-%m-%d').date() if s_dt_str else None
            sh_dt = datetime.strptime(sh_dt_str, '%Y-%m-%d').date() if sh_dt_str else None
            
            emp = Employee(
                full_name=name,
                birth_date=bday,
                position=pos,
                hiring_date=h_date,
                transfer_date=t_date,
                winter_clothing_size=w_sz,
                winter_clothing_date=w_dt,
                special_clothing_size=s_sz,
                special_clothing_date=s_dt,
                shoes_size=sh_sz,
                shoes_date=sh_dt
            )
            db.session.add(emp)
            db.session.commit()
            
            log_audit("ADD_EMPLOYEE", f"Employee #{emp.id}", f"Yangi xodim yaratildi: {name}")
            flash(f"Yangi xodim {name} muvaffaqiyatli qo'shildi.", "success")
            
        elif action == 'update_employee_clothing':
            emp_id = request.form.get('employee_id')
            w_sz = request.form.get('winter_clothing_size')
            w_dt_str = request.form.get('winter_clothing_date')
            s_sz = request.form.get('special_clothing_size')
            s_dt_str = request.form.get('special_clothing_date')
            sh_sz = request.form.get('shoes_size')
            sh_dt_str = request.form.get('shoes_date')
            
            emp = db.session.get(Employee, emp_id)
            if w_sz: emp.winter_clothing_size = w_sz
            if w_dt_str: emp.winter_clothing_date = datetime.strptime(w_dt_str, '%Y-%m-%d').date()
            if s_sz: emp.special_clothing_size = s_sz
            if s_dt_str: emp.special_clothing_date = datetime.strptime(s_dt_str, '%Y-%m-%d').date()
            if sh_sz: emp.shoes_size = sh_sz
            if sh_dt_str: emp.shoes_date = datetime.strptime(sh_dt_str, '%Y-%m-%d').date()
            
            db.session.commit()
            log_audit("UPDATE_EMPLOYEE", f"Employee #{emp.id}", f"Xodim kiyim ma'lumotlari yangilandi: {emp.full_name}")
            flash("Xodim ma'lumotlari muvaffaqiyatli yangilandi.", "success")
            
        elif action == 'safety_instruction':
            emp_name = request.form.get('employee_name')
            topic = request.form.get('topic')
            training_date_str = request.form.get('training_date')
            training_date = datetime.strptime(training_date_str, '%Y-%m-%d').date() if training_date_str else date.today()
            result = request.form.get('result')
            instructor = session.get('full_name')
            
            si = SafetyInstruction(
                employee_name=emp_name,
                topic=topic,
                training_date=training_date,
                result=result,
                instructor_name=instructor
            )
            db.session.add(si)
            db.session.commit()
            
            log_audit("SAFETY_INSTRUCTION", f"Safety #{si.id}", f"Xodim {emp_name} yo'riqnomadan o'tdi.")
            flash(f"Xavfsizlik yo'riqnomasi ro'yxatga olindi.", "success")
            
        return redirect(url_for('employees'))
        
    search_query = request.args.get('search', '')
    
    emp_query = Employee.query
    si_query = SafetyInstruction.query
    
    if search_query:
        emp_query = emp_query.filter(Employee.full_name.like(f"%{search_query}%"))
        si_query = si_query.filter(SafetyInstruction.employee_name.like(f"%{search_query}%"))
        
    employees_list = emp_query.order_by(Employee.full_name.asc()).all()
    instructions = si_query.order_by(SafetyInstruction.training_date.desc()).all()
    
    return render_template('employees.html', employees=employees_list, instructions=instructions, search=search_query)

@app.route('/reports')
@login_required
@role_required(['admin', 'manager', 'warehouse'])
def reports():
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())
    start_of_month = today.replace(day=1)
    
    # Reports count by fully confirmed work (tasdiqlandi)
    daily_work = Ticket.query.filter(Ticket.done_date == today).all()
    weekly_work = Ticket.query.filter(Ticket.done_date >= start_of_week).all()
    monthly_work = Ticket.query.filter(Ticket.done_date >= start_of_month).all()
    
    stats = db.session.query(Ticket.status, db.func.count(Ticket.id)).group_by(Ticket.status).all()
    stats_dict = {status: count for status, count in stats}
    
    warehouse_txs = WarehouseTransaction.query.order_by(WarehouseTransaction.date.desc()).all()
    
    expiring_employees = []
    all_emps = Employee.query.all()
    for emp in all_emps:
        if emp.has_expiring_assets():
            expiring_employees.append(emp)
            
    unresolved_tickets = Ticket.query.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).all()
    safety_list = SafetyInstruction.query.order_by(SafetyInstruction.training_date.desc()).all()
    
    overdue_tasks = []
    all_active = Ticket.query.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).all()
    for t in all_active:
        if t.is_overdue():
            overdue_tasks.append(t)
            
    return render_template('reports.html', 
                           daily_work=daily_work,
                           weekly_work=weekly_work,
                           monthly_work=monthly_work,
                           stats_dict=stats_dict,
                           warehouse_txs=warehouse_txs,
                           expiring_employees=expiring_employees,
                           unresolved_tickets=unresolved_tickets,
                           safety_list=safety_list,
                           overdue_tasks=overdue_tasks)

@app.route('/reports/export/<string:report_type>')
@login_required
@role_required(['admin', 'manager', 'warehouse'])
def export_report(report_type):
    output = io.StringIO()
    output.write('\ufeff')
    writer = csv.writer(output, delimiter=';')
    
    today = date.today()
    
    if report_type == 'overdue':
        writer.writerow(['Texnika Nomi', 'Nozozlik Sanasi', 'Muammo Tavsifi', 'Mas\'ul Xodim', 'Holati'])
        all_active = Ticket.query.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).all()
        for t in all_active:
            if t.is_overdue():
                staff = t.assigned_to.full_name if t.assigned_to else "Biriktirilmagan"
                writer.writerow([t.equipment_name, t.issue_date, t.description, staff, t.status])
        filename = f"kechikkan_ishlar_{today}.csv"
        
    elif report_type == 'daily':
        writer.writerow(['Texnika Nomi', 'Nozozlik Sanasi', 'Muammo Tavsifi', 'Mas\'ul Xodim', 'Ta\'mir turi', 'Natija', 'Bajarilgan Sana'])
        daily = Ticket.query.filter(Ticket.done_date == today).all()
        for t in daily:
            staff = t.assigned_to.full_name if t.assigned_to else "Biriktirilmagan"
            writer.writerow([t.equipment_name, t.issue_date, t.description, staff, t.maintenance_type or '', t.result or '', t.done_date])
        filename = f"kunlik_ishlar_{today}.csv"
        
    elif report_type == 'warehouse':
        writer.writerow(['Mahsulot', 'Kod (SKU)', 'Tranzaksiya turi', 'Miqdori', 'Birligi', 'Izoh/Sabab', 'Mas\'ul', 'Sana'])
        txs = WarehouseTransaction.query.order_by(WarehouseTransaction.date.desc()).all()
        for t in txs:
            writer.writerow([t.item.name, t.item.sku, t.type, t.quantity, t.item.unit, t.description or '', t.user.full_name, t.date.strftime('%Y-%m-%d %H:%M')])
        filename = f"sklad_hisoboti_{today}.csv"
        
    elif report_type == 'employee_assets':
        writer.writerow(['Xodim', 'Lavozimi', 'Ishga kirgan', 'Qishki kiyim', 'Berilgan sana', 'Maxsus kiyim', 'Berilgan sana', 'Oyaq kiyimi', 'Berilgan sana'])
        emps = Employee.query.all()
        for e in emps:
            writer.writerow([
                e.full_name, e.position, e.hiring_date,
                e.winter_clothing_size, e.winter_clothing_date,
                e.special_clothing_size, e.special_clothing_date,
                e.shoes_size, e.shoes_date
            ])
        filename = f"xodimlar_kiyim_hisobi_{today}.csv"
        
    elif report_type == 'safety':
        writer.writerow(['Xodim', 'Mavzu (Yo\'riqnoma)', 'Sana', 'Natija', 'Yo\'riqchi'])
        sfs = SafetyInstruction.query.all()
        for s in sfs:
            writer.writerow([s.employee_name, s.topic, s.training_date, s.result, s.instructor_name])
        filename = f"xavfsizlik_yoriqnomalari_{today}.csv"
        
    else:
        writer.writerow(['Zayavka ID', 'Texnika Nomi', 'Muammo', 'Yaratilgan Sana', 'Holati'])
        tickets = Ticket.query.all()
        for t in tickets:
            writer.writerow([t.id, t.equipment_name, t.description, t.issue_date, t.status])
        filename = f"zayavkalar_statistika_{today}.csv"
        
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-type"] = "text/csv; charset=utf-8"
    return response

@app.route('/admin', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def admin():
    superadmin = get_superadmin_user()
    current_user_id = session.get('user_id')

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_user':
            username = (request.form.get('username') or '').strip()
            password = request.form.get('password')
            full_name = (request.form.get('full_name') or '').strip()
            role = request.form.get('role')
            dept_id = request.form.get('department_id')

            try:
                validate_password(password)
            except ValueError as exc:
                flash(str(exc), 'danger')
                return redirect(url_for('admin'))

            if role not in ['manager', 'staff', 'warehouse', 'user']:
                flash("Yangi foydalanuvchi uchun faqat oddiy rollar yaratiladi. Superadmin yagona bo'lishi kerak!", "danger")
                return redirect(url_for('admin'))

            if not username or not full_name:
                flash("Login va to'liq ism majburiy!", "danger")
                return redirect(url_for('admin'))

            existing = User.query.filter_by(username=username).first()
            if existing:
                flash(f"Foydalanuvchi '{username}' allaqachon mavjud!", "danger")
            else:
                user = User(
                    username=username,
                    password_hash=generate_password_hash(password),
                    full_name=full_name,
                    role=role,
                    department_id=int(dept_id) if dept_id else None
                )
                db.session.add(user)
                db.session.commit()
                log_audit("CREATE_USER", f"User #{user.id}", f"Yangi foydalanuvchi yaratildi: {username} ({role})")
                flash("Foydalanuvchi muvaffaqiyatli qo'shildi!", "success")

        elif action == 'create_department':
            dept_name = (request.form.get('name') or '').strip()
            existing = Department.query.filter_by(name=dept_name).first()
            if not dept_name:
                flash("Bo'lim nomini kiriting!", "danger")
            elif existing:
                flash(f"Bo'lim '{dept_name}' allaqachon mavjud!", "danger")
            else:
                dept = Department(name=dept_name)
                db.session.add(dept)
                db.session.commit()
                log_audit("CREATE_DEPARTMENT", f"Department #{dept.id}", f"Yangi bo'lim yaratildi: {dept_name}")
                flash(f"Yangi bo'lim '{dept_name}' muvaffaqiyatli qo'shildi!", "success")

        elif action == 'change_role':
            user_id = request.form.get('user_id')
            new_role = request.form.get('role')
            dept_id = request.form.get('department_id')

            user = db.session.get(User, user_id)
            if not user:
                flash('Foydalanuvchi topilmadi!', 'danger')
                return redirect(url_for('admin'))

            if is_superadmin(user):
                flash("Superadmin ma'lumotlarini tahrirlab bo'lmaydi. Unga faqat parolni o'zgartirish ruxsat etiladi.", "warning")
                return redirect(url_for('admin'))

            if new_role not in ['manager', 'staff', 'warehouse', 'user']:
                flash("Superadmin roli qo'lda berilmaydi. Tizimda faqat bitta superadmin bo'lishi kerak.", "danger")
                return redirect(url_for('admin'))

            old_role = user.role
            user.role = new_role
            user.department_id = int(dept_id) if dept_id else None
            db.session.commit()
            log_audit("CHANGE_USER_ROLE", f"User #{user.id}", f"{user.username} roli '{old_role}' dan '{new_role}' ga o'zgartirildi.")
            flash(f"{user.username} ma'lumotlari yangilandi.", "success")

        elif action == 'change_password':
            user_id = request.form.get('user_id')
            new_password = request.form.get('password')

            try:
                validate_password(new_password)
            except ValueError as exc:
                flash(str(exc), 'danger')
                return redirect(url_for('admin'))
            user = db.session.get(User, user_id)
            if not user:
                flash('Foydalanuvchi topilmadi!', 'danger')
                return redirect(url_for('admin'))
            user.password_hash = generate_password_hash(new_password)
            db.session.commit()
            log_audit("CHANGE_PASSWORD", f"User #{user.id}", f"{user.username} paroli yangilandi.")
            if user.id == current_user_id:
                flash("Superadmin paroli muvaffaqiyatli o'zgartirildi.", "success")
            else:
                flash(f"{user.username} paroli muvaffaqiyatli o'zgartirildi.", "success")

        elif action == 'delete_user':
            user_id = request.form.get('user_id')
            user = db.session.get(User, user_id)
            if not user:
                flash('Foydalanuvchi topilmadi!', 'danger')
                return redirect(url_for('admin'))

            if is_superadmin(user):
                flash("Yagona superadminni o'chirib bo'lmaydi!", "danger")
                return redirect(url_for('admin'))

            dependencies = []
            if user.assigned_tickets:
                dependencies.append(f"biriktirilgan zayavkalar: {len(user.assigned_tickets)} ta")
            if user.created_tickets:
                dependencies.append(f"yaratilgan zayavkalar: {len(user.created_tickets)} ta")
            if user.transactions:
                dependencies.append(f"sklad tranzaksiyalari: {len(user.transactions)} ta")
            if user.audit_logs:
                dependencies.append(f"audit loglar: {len(user.audit_logs)} ta")

            if dependencies:
                flash("Foydalanuvchini o'chirib bo'lmadi. Avval bog'langan ma'lumotlarni hal qiling: " + '; '.join(dependencies), 'warning')
                return redirect(url_for('admin'))

            deleted_name = user.username
            db.session.delete(user)
            db.session.commit()
            log_audit("DELETE_USER", f"User #{user_id}", f"Foydalanuvchi o'chirildi: {deleted_name}")
            flash(f"{deleted_name} foydalanuvchisi o'chirildi.", "success")

        return redirect(url_for('admin'))

    users = User.query.order_by(User.role == 'admin', User.full_name).all()
    departments = Department.query.order_by(Department.name.asc()).all()
    audit_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(50).all()

    return render_template('admin.html', users=users, departments=departments, audit_logs=audit_logs, superadmin=superadmin)

@app.route('/admin/backup')
@login_required
@role_required(['admin'])
def backup_db():
    db_path = os.path.join(app.instance_path, 'database.db')
    if os.path.exists(db_path):
        log_audit("BACKUP_DB", "Database", "Ma'lumotlar bazasining zaxira nusxasi (backup) olindi.")
        return send_file(db_path, as_attachment=True, download_name=f"database_backup_{date.today()}.db")
    else:
        flash("Ma'lumotlar bazasi topilmadi!", "danger")
        return redirect(url_for('admin'))

# --- DAILY TODO & LARGE SCREEN BOARD ---

@app.route('/board')
@login_required
def board():
    active_tickets = Ticket.query.filter(Ticket.status.notin_(['tasdiqlandi', 'bekor_qilindi'])).order_by(Ticket.created_at.desc()).all()
    todos = DailyTodo.query.filter_by(created_at=date.today()).order_by(DailyTodo.id.asc()).all()
    
    if not todos:
        todos = DailyTodo.query.filter_by(is_completed=False).order_by(DailyTodo.id.asc()).all()
        
    low_stock = WarehouseItem.query.filter(WarehouseItem.quantity <= WarehouseItem.min_quantity).all()
    
    expiring_employees = []
    all_emps = Employee.query.all()
    for emp in all_emps:
        if emp.has_expiring_assets():
            expiring_employees.append(emp)
            
    return render_template('large_screen.html', 
                           active_tickets=active_tickets, 
                           todos=todos, 
                           low_stock=low_stock, 
                           expiring_employees=expiring_employees)

@app.route('/board/todo/create', methods=['POST'])
@login_required
@role_required(['admin', 'manager'])
def create_todo():
    task = request.form.get('task')
    if task:
        todo = DailyTodo(
            task=task,
            created_at=date.today(),
            is_completed=False
        )
        db.session.add(todo)
        db.session.commit()
        log_audit("CREATE_TODO", f"Todo #{todo.id}", f"Yangi vazifa qo'shildi: {task}")
        flash("Yangi vazifa ro'yxatga qo'shildi!", "success")
    return redirect(request.referrer or url_for('board'))

@app.route('/board/todo/toggle/<int:todo_id>', methods=['POST'])
@login_required
def toggle_todo(todo_id):
    role = session.get('role')
    if role not in ['admin', 'manager', 'staff']:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return {'success': False, 'message': 'Ruxsat yo’q'}, 403
        flash("Sizda ushbu amalni bajarish uchun ruxsat yo'q!", "danger")
        return redirect(url_for('dashboard'))
        
    todo = DailyTodo.query.get_or_404(todo_id)
    todo.is_completed = not todo.is_completed
    if todo.is_completed:
        todo.completed_at = datetime.utcnow()
    else:
        todo.completed_at = None
    db.session.commit()
    
    log_audit("TOGGLE_TODO", f"Todo #{todo.id}", f"Vazifa holati o'zgartirildi: {todo.task} (bajarildi: {todo.is_completed})")
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.args.get('ajax') == '1':
        return {'success': True, 'is_completed': todo.is_completed}
        
    return redirect(request.referrer or url_for('board'))

# Run server
if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG', '0') == '1', port=int(os.environ.get('PORT', 5000)))
