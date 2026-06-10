import os
import secrets
from dotenv import load_dotenv
from datetime import datetime, date, timedelta
from werkzeug.security import generate_password_hash
from app import create_app
from models import db, User, Department, Ticket, WarehouseItem, WarehouseTransaction, Employee, SafetyInstruction, DailyTodo, AuditLog

load_dotenv()

def seed_database():
    app = create_app()
    with app.app_context():
        # Drop all tables and recreate
        db.drop_all()
        db.create_all()
        print("Barcha jadvallar yaratildi.")

        # 1. Bo'limlarni qo'shish (Departments Seed)
        depts_data = [
            {"name": "Raqamlashtirish va IT"},
            {"name": "Buxgalteriya"},
            {"name": "Kadrlar Bo'limi"},
            {"name": "Arxiv"},
            {"name": "Moliya Bo'limi"},
            {"name": "Umumiy Bo'lim"}
        ]
        
        depts = {}
        for d in depts_data:
            dept = Department(name=d["name"])
            db.session.add(dept)
            depts[d["name"]] = dept
        
        db.session.commit()
        print("Bo'limlar muvaffaqiyatli qo'shildi.")

        # 2. Foydalanuvchilarni qo'shish (User Seed)
        # Production uchun parollar kod ichida saqlanmaydi.
        # Kerak bo'lsa environment orqali bering, aks holda xavfsiz random parol yaratiladi va terminalga chiqariladi.
        generated_passwords = {}
        def initial_password(username):
            # Preferred: INITIAL_ADMIN_PASSWORD, INITIAL_MANAGER_PASSWORD, etc.
            # Backward compatible alias for admin: ADMIN_PASSWORD.
            env_name = f"INITIAL_{username.upper()}_PASSWORD"
            aliases = {
                'admin': 'ADMIN_PASSWORD',
                'manager': 'MANAGER_PASSWORD',
                'staff': 'STAFF_PASSWORD',
                'warehouse': 'WAREHOUSE_PASSWORD',
            }
            password = os.environ.get(env_name) or os.environ.get(aliases.get(username, ''))
            if not password:
                password = secrets.token_urlsafe(12)
                generated_passwords[username] = password
            return password

        users_data = [
            {"username": "admin", "password": initial_password("admin"), "name": "Akbarov Sanjar (Administrator)", "role": "admin", "dept": "Raqamlashtirish va IT"},
            {"username": "manager", "password": initial_password("manager"), "name": "Karimov Dilshod (Bo'lim boshlig'i)", "role": "manager", "dept": "Raqamlashtirish va IT"},
            {"username": "staff", "password": initial_password("staff"), "name": "Nazarov Elyor (Mas'ul xodim)", "role": "staff", "dept": "Raqamlashtirish va IT"},
            {"username": "warehouse", "password": initial_password("warehouse"), "name": "Soliyev Bobur (Sklad mas'uli)", "role": "warehouse", "dept": "Raqamlashtirish va IT"},
            {"username": "dep_bux", "password": initial_password("dep_bux"), "name": "Buxgalteriya vakili", "role": "user", "dept": "Buxgalteriya"},
            {"username": "dep_hr", "password": initial_password("dep_hr"), "name": "Kadrlar Bo'limi vakili", "role": "user", "dept": "Kadrlar Bo'limi"},
            {"username": "dep_arxiv", "password": initial_password("dep_arxiv"), "name": "Arxiv vakili", "role": "user", "dept": "Arxiv"},
        ]

        users = {}
        for u in users_data:
            user = User(
                username=u["username"],
                password_hash=generate_password_hash(u["password"]),
                full_name=u["name"],
                role=u["role"],
                department_id=depts[u["dept"]].id if u["dept"] in depts else None
            )
            db.session.add(user)
            users[u["username"]] = user
        
        db.session.commit()
        print("Foydalanuvchilar muvaffaqiyatli qo'shildi.")
        if generated_passwords:
            print("\nDIQQAT: Quyidagi parollar faqat birinchi ishga tushirish uchun yaratildi.")
            print("Ularni xavfsiz joyga yozib oling va tizimga kirgach darhol almashtiring:")
            for username, password in generated_passwords.items():
                print(f"  {username}: {password}")
            print("")

        # 3. Sklad tovarlari (Warehouse Item Seed)
        items_data = [
            {"name": "SSD 240GB Kingston", "sku": "SSD-240-KG", "category": "Zapchast", "unit": "dona", "qty": 15, "min": 5},
            {"name": "RAM 8GB DDR4 Crucial", "sku": "RAM-8-CR", "category": "Zapchast", "unit": "dona", "qty": 12, "min": 3},
            {"name": "UTP Kabel Cat6e (305m)", "sku": "CAB-CAT6-UTP", "category": "Kabel", "unit": "metr", "qty": 610, "min": 100},
            {"name": "Maxsus Qishki Pidjak (L)", "sku": "CL-WIN-L", "category": "Specoodejda", "unit": "dona", "qty": 8, "min": 2},
            {"name": "Switch TP-Link 16-Port", "sku": "SW-TPL-16", "category": "Uskuna", "unit": "dona", "qty": 4, "min": 2},
            {"name": "Mishka HP Wireless", "sku": "MS-HP-WL", "category": "Uskuna", "unit": "dona", "qty": 2, "min": 5},
        ]

        items = {}
        for item_info in items_data:
            item = WarehouseItem(
                name=item_info["name"],
                sku=item_info["sku"],
                category=item_info["category"],
                unit=item_info["unit"],
                quantity=item_info["qty"],
                min_quantity=item_info["min"]
            )
            db.session.add(item)
            items[item_info["sku"]] = item
        
        db.session.commit()
        print("Sklad mahsulotlari qo'shildi.")

        # 4. Sklad Tranzaksiyalari (Warehouse Transactions Seed)
        transactions_data = [
            {"sku": "SSD-240-KG", "type": "kirim", "qty": 20, "desc": "Bosh skladdan olindi", "user": "warehouse", "days_ago": 5},
            {"sku": "SSD-240-KG", "type": "chiqim", "qty": 5, "desc": "Buxgalteriya zayavkasi bo'yicha", "user": "warehouse", "days_ago": 3},
            {"sku": "RAM-8-CR", "type": "kirim", "qty": 12, "desc": "Xarid qilindi", "user": "warehouse", "days_ago": 4},
        ]

        for tx in transactions_data:
            trans = WarehouseTransaction(
                item_id=items[tx["sku"]].id,
                type=tx["type"],
                quantity=tx["qty"],
                description=tx["desc"],
                user_id=users[tx["user"]].id,
                date=datetime.utcnow() - timedelta(days=tx["days_ago"])
            )
            db.session.add(trans)
        
        db.session.commit()
        print("Sklad tranzaksiyalari qo'shildi.")

        # 5. Zayavkalar (Ticket Seed)
        tickets_data = [
            {
                "eq_name": "Buxgalteriya monitori (HP ProDisplay)",
                "issue_days_ago": 10,
                "desc": "Monitor o'z-o'zidan o'chyapti. Kabelini almashtirib ko'rdik, foydasi bo'lmadi.",
                "assigned_to": "staff",
                "m_type": "Kichik ta'mir",
                "replaced": "Kabel Cat6 (2 metr)",
                "res": "Monitor ichki kontaktlari tekshirildi, kabel almashtirildi.",
                "done_days_ago": 3,
                "status": "tasdiqlandi", # Fully confirmed by Accounting dept
                "comment": "Rahmat, juda ajoyib ishlayapti",
                "created_by": "dep_bux"
            },
            {
                "eq_name": "HR printeri (HP Laserjet 1102)",
                "issue_days_ago": 6,
                "desc": "Printer qog'oz tiqib qolyapti va ko'p g'ichirlayapti.",
                "assigned_to": "staff",
                "m_type": "Jiddiy ta'mir",
                "replaced": "Printer valigi",
                "res": None,
                "done_days_ago": None,
                "status": "jarayonda",
                "comment": "Skladdan kerakli qism olinmoqda.",
                "created_by": "dep_hr"
            },
            {
                "eq_name": "Arxiv skaneri (Epson DS-1630)",
                "issue_days_ago": 4,
                "desc": "Skaner qilishda o'rtasida qora chiziq olyapti. Oynasini tozalab ko'rdik.",
                "assigned_to": None,
                "m_type": None,
                "replaced": None,
                "res": None,
                "done_days_ago": None,
                "status": "yangi",
                "comment": None,
                "created_by": "dep_arxiv"
            },
            {
                "eq_name": "Buxgalteriya shaxsiy kompyuteri",
                "issue_days_ago": 8,
                "desc": "Kompyuter tez-tez qotib qolmoqda, ochilishi juda sekin (SSD o'rnatish kerak).",
                "assigned_to": "staff",
                "m_type": "Dasturiy xizmat",
                "replaced": "SSD 240GB Kingston (1 dona)",
                "res": "SSD 240GB o'rnatildi, Windows qayta yozildi.",
                "done_days_ago": 1,
                "status": "bajarildi", # IT staff completed it, waiting for Accounting dept confirmation
                "comment": "IT xodimi ishni yakunladi, bo'lim tasdiqlashi kutilmoqda.",
                "created_by": "dep_bux"
            }
        ]

        for t in tickets_data:
            ticket = Ticket(
                equipment_name=t["eq_name"],
                issue_date=(datetime.utcnow() - timedelta(days=t["issue_days_ago"])).date(),
                description=t["desc"],
                assigned_to_id=users[t["assigned_to"]].id if t["assigned_to"] else None,
                maintenance_type=t["m_type"],
                replaced_parts=t["replaced"],
                result=t["res"],
                done_date=(datetime.utcnow() - timedelta(days=t["done_days_ago"])).date() if t["done_days_ago"] else None,
                status=t["status"],
                comment=t["comment"],
                created_by_id=users[t["created_by"]].id,
                created_at=datetime.utcnow() - timedelta(days=t["issue_days_ago"])
            )
            db.session.add(ticket)
        
        db.session.commit()
        print("Zayavkalar qo'shildi.")

        # 6. Xodimlar kiyim-bosh ma'lumotlari (Employee Seed)
        employees_data = [
            {
                "name": "Nazarov Elyor",
                "bday": date(1992, 5, 14),
                "pos": "Katta muhandis / IT xodimi",
                "h_date": date(2023, 1, 10),
                "t_date": date(2023, 6, 1),
                "w_sz": "50/4",
                "w_dt": date(2023, 10, 15),
                "s_sz": "L",
                "s_dt": date(2025, 6, 15),
                "sh_sz": "42",
                "sh_dt": date(2025, 6, 15)
            },
            {
                "name": "Soliyev Bobur",
                "bday": date(1995, 8, 20),
                "pos": "Tizim ma'muri / Sklad mas'uli",
                "h_date": date(2024, 2, 15),
                "t_date": date(2024, 2, 15),
                "w_sz": "48/3",
                "w_dt": date(2024, 11, 1),
                "s_sz": "M",
                "s_dt": date(2025, 9, 1),
                "sh_sz": "41",
                "sh_dt": date(2025, 9, 1)
            },
            {
                "name": "Aliyev Kamol",
                "bday": date(1989, 11, 3),
                "pos": "Aloqa tarmoqlari muhandisi",
                "h_date": date(2020, 5, 1),
                "t_date": date(2021, 1, 1),
                "w_sz": "52/5",
                "w_dt": date(2023, 4, 1),
                "s_sz": "XL",
                "s_dt": date(2025, 5, 5),
                "sh_sz": "43",
                "sh_dt": date(2025, 5, 5)
            }
        ]

        for emp_info in employees_data:
            emp = Employee(
                full_name=emp_info["name"],
                birth_date=emp_info["bday"],
                position=emp_info["pos"],
                hiring_date=emp_info["h_date"],
                transfer_date=emp_info["t_date"],
                winter_clothing_size=emp_info["w_sz"],
                winter_clothing_date=emp_info["w_dt"],
                special_clothing_size=emp_info["s_sz"],
                special_clothing_date=emp_info["s_dt"],
                shoes_size=emp_info["sh_sz"],
                shoes_date=emp_info["sh_dt"]
            )
            db.session.add(emp)
        
        db.session.commit()
        print("Xodimlar ma'lumotlari qo'shildi.")

        # 7. Kundalik vazifalar (Daily Todo Seed)
        todos_data = [
            {"task": "Server xonasi sovutgich filtrlari tozalanganligini tekshirish", "done": False},
            {"task": "Buxgalteriyaning yangi zayavkasini staffga yo'naltirish", "done": True},
            {"task": "Sklad qoldiqlarini tushirish va kam tovarlarni sotib olishga topshiriq yozish", "done": False},
            {"task": "Xodimlarning kiyim muddatlarini tekshirish va kiyim buyurtma qilish", "done": False}
        ]

        for td in todos_data:
            todo = DailyTodo(
                task=td["task"],
                created_at=date.today(),
                is_completed=td["done"],
                completed_at=datetime.utcnow() if td["done"] else None
            )
            db.session.add(todo)
            
        db.session.commit()
        print("Kundalik ishlar ro'yxati qo'shildi.")

        # 8. Xavfsizlik yo'riqnomalari (Safety Instruction Seed)
        instructions_data = [
            {"emp": "Nazarov Elyor", "topic": "Elektr xavfsizligi va shaxsiy himoya vositalari", "instructor": "Karimov Dilshod", "days_ago": 20, "res": "o'tdi"},
            {"emp": "Soliyev Bobur", "topic": "Sklad texnikalari bilan ishlash qoidalari", "instructor": "Karimov Dilshod", "days_ago": 25, "res": "o'tdi"},
        ]

        for inst in instructions_data:
            si = SafetyInstruction(
                employee_name=inst["emp"],
                topic=inst["topic"],
                training_date=(datetime.utcnow() - timedelta(days=inst["days_ago"])).date(),
                result=inst["res"],
                instructor_name=inst["instructor"]
            )
            db.session.add(si)
        
        db.session.commit()
        print("Xavfsizlik yo'riqnomalari qo'shildi.")

        # 9. Audit log
        log = AuditLog(
            user_id=users["admin"].id,
            action="INITIALIZE_DB",
            target="Database v3",
            details="Zayavka tasdiqlash va rad etish yangi statuslar mantiqi yuklandi.",
            timestamp=datetime.utcnow()
        )
        db.session.add(log)
        db.session.commit()
        print("Audit log yozildi. Ma'lumotlar bazasi to'liq tayyor!")

if __name__ == '__main__':
    seed_database()
