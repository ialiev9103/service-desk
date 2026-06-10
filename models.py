from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Department(db.Model):
    __tablename__ = 'departments'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    
    # Relationship to users
    users = db.relationship('User', backref='department', lazy=True)

    def __repr__(self):
        return f"<Department {self.name}>"

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50), nullable=False) # admin, manager, staff, warehouse, user
    
    # Association with Department
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=True)
    
    # Relationships
    assigned_tickets = db.relationship('Ticket', backref='assigned_to', foreign_keys='Ticket.assigned_to_id', lazy=True)
    created_tickets = db.relationship('Ticket', backref='created_by', foreign_keys='Ticket.created_by_id', lazy=True)
    transactions = db.relationship('WarehouseTransaction', backref='user', lazy=True)
    audit_logs = db.relationship('AuditLog', backref='user', lazy=True)

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"

class Ticket(db.Model):
    __tablename__ = 'tickets'
    id = db.Column(db.Integer, primary_key=True)
    equipment_name = db.Column(db.String(150), nullable=False) # Техnika nomi
    issue_date = db.Column(db.Date, nullable=False, default=datetime.utcnow) # Nosozlik sanasi
    description = db.Column(db.Text, nullable=False) # Muammo tavsifi
    
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True) # Mas'ul xodim (R va AT xodimi)
    maintenance_type = db.Column(db.String(100), nullable=True) # Ta'mir turi
    replaced_parts = db.Column(db.Text, nullable=True) # Almashtirilgan ehtiyot qismlar
    result = db.Column(db.Text, nullable=True) # Ta'mir natijasi
    done_date = db.Column(db.Date, nullable=True) # Bajarilgan sana
    
    # Holati: yangi, biriktirilgan, jarayonda, bajarildi, bekor_qilindi
    status = db.Column(db.String(50), nullable=False, default='yangi') # Holati
    comment = db.Column(db.Text, nullable=True) # Izoh
    file_path = db.Column(db.String(250), nullable=True) # Rasm/fayl
    
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def is_overdue(self):
        # Kechikkan ishlar: 5 kundan ko'p o'tgan bo'lsa va faol bo'lsa
        if self.status not in ['bajarildi', 'bekor_qilindi']:
            delta = (datetime.utcnow().date() - self.issue_date)
            return delta.days > 5
        return False

class WarehouseItem(db.Model):
    __tablename__ = 'warehouse_items'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False) # Mahsulot nomi
    sku = db.Column(db.String(50), unique=True, nullable=False) # Kod
    category = db.Column(db.String(100), nullable=False) # Zapchast, Uskuna, Kabel, Specoodejda, Boshqa
    unit = db.Column(db.String(50), nullable=False) # dona, metr, kg
    quantity = db.Column(db.Float, nullable=False, default=0.0) # Qoldiq
    min_quantity = db.Column(db.Float, nullable=False, default=5.0) # Minimal qoldiq

    transactions = db.relationship('WarehouseTransaction', backref='item', lazy=True)

class WarehouseTransaction(db.Model):
    __tablename__ = 'warehouse_transactions'
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('warehouse_items.id'), nullable=False)
    type = db.Column(db.String(20), nullable=False) # kirim, chiqim
    quantity = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=True) # Izoh
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

class Employee(db.Model):
    __tablename__ = 'employees'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False) # F.I.SH.
    birth_date = db.Column(db.Date, nullable=False) # Tug'ilgan yili
    position = db.Column(db.String(100), nullable=False) # Lavozimi
    hiring_date = db.Column(db.Date, nullable=False) # Ishga kirgan sanasi
    transfer_date = db.Column(db.Date, nullable=False) # R va AT bo'limiga o'tgan sanasi

    # Clothing specs
    winter_clothing_size = db.Column(db.String(20), nullable=True) # Qishki kiyim o'lchami
    winter_clothing_date = db.Column(db.Date, nullable=True) # Berilgan sana (3 yil srok)
    
    special_clothing_size = db.Column(db.String(20), nullable=True) # Maxsus ustbosh o'lchami
    special_clothing_date = db.Column(db.Date, nullable=True) # Berilgan sana (1 yil srok)
    
    shoes_size = db.Column(db.String(20), nullable=True) # Oyoq kiyim o'lchami
    shoes_date = db.Column(db.Date, nullable=True) # Berilgan sana (1 yil srok)

    def get_expiry_info(self):
        from datetime import date, timedelta
        today = date.today()
        alerts = []
        
        if self.winter_clothing_date:
            # 3 years = 3 * 365 = 1095 days
            expiry = self.winter_clothing_date + timedelta(days=3*365)
            days_left = (expiry - today).days
            alerts.append({
                'type': 'Qishki kiyim',
                'size': self.winter_clothing_size,
                'given_date': self.winter_clothing_date,
                'expiry_date': expiry,
                'days_left': days_left,
                'is_near': 0 <= days_left <= 30,
                'is_expired': days_left < 0
            })
            
        if self.special_clothing_date:
            # 1 year = 365 days
            expiry = self.special_clothing_date + timedelta(days=365)
            days_left = (expiry - today).days
            alerts.append({
                'type': 'Maxsus ustbosh kiyimi',
                'size': self.special_clothing_size,
                'given_date': self.special_clothing_date,
                'expiry_date': expiry,
                'days_left': days_left,
                'is_near': 0 <= days_left <= 30,
                'is_expired': days_left < 0
            })
            
        if self.shoes_date:
            # 1 year = 365 days
            expiry = self.shoes_date + timedelta(days=365)
            days_left = (expiry - today).days
            alerts.append({
                'type': 'Oyaq kiyimi',
                'size': self.shoes_size,
                'given_date': self.shoes_date,
                'expiry_date': expiry,
                'days_left': days_left,
                'is_near': 0 <= days_left <= 30,
                'is_expired': days_left < 0
            })
        return alerts

    def has_expiring_assets(self):
        for item in self.get_expiry_info():
            if item['is_near'] or item['is_expired']:
                return True
        return False

class SafetyInstruction(db.Model):
    __tablename__ = 'safety_instructions'
    id = db.Column(db.Integer, primary_key=True)
    employee_name = db.Column(db.String(100), nullable=False)
    topic = db.Column(db.String(200), nullable=False)
    training_date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    result = db.Column(db.String(50), nullable=False, default='o’tdi') # o’tdi, o’tmadi
    instructor_name = db.Column(db.String(100), nullable=False)

class DailyTodo(db.Model):
    __tablename__ = 'daily_todos'
    id = db.Column(db.Integer, primary_key=True)
    task = db.Column(db.String(250), nullable=False)
    created_at = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    is_completed = db.Column(db.Boolean, default=False, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False) # CREATE, UPDATE, DELETE, etc.
    target = db.Column(db.String(150), nullable=False)
    details = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
