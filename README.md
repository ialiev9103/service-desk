# R va AT ServiceDesk 2.0

Raqamlashtirish va AT bo'limi uchun zayavka, sklad, xodim kiyim-bosh hisobi, xavfsizlik yo'riqnomasi va hisobot modullari.

## Tez ishga tushirish

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
python database.py
python app.py
```

`database.py` birinchi ishga tushirilganda default parollarni koddan olmaydi. Agar `.env`da `INITIAL_*_PASSWORD` berilmasa, xavfsiz random parollar terminalga chiqariladi. Ularni saqlab oling va tizimga kirgach darhol almashtiring.

## Muhim xavfsizlik eslatmalari

1. `.env` faylidagi `SECRET_KEY`ni albatta o'zgartiring.
2. Production serverda `FLASK_DEBUG=0` bo'lishi shart.
3. HTTPS ishlatsangiz `SESSION_COOKIE_SECURE=1` qiling.
4. `instance/`, `.env`, `*.db` fayllarini Git yoki umumiy ZIPga qo'shmang.
5. Yuklangan fayllar `instance/uploads` ichida saqlanadi va faqat login qilingan foydalanuvchiga route orqali beriladi.

## Kiritilgan asosiy yaxshilanishlar

- SECRET_KEY environment orqali boshqariladi.
- Debug rejim environment orqali boshqariladi.
- CSRF himoyasi qo'shildi.
- Fayl yuklash turi va hajmi cheklanishi qo'shildi.
- Upload fayllar `/static`dan chiqarildi.
- Sklad miqdorlariga musbat/0 validatsiya qo'shildi.
- Ticket statusini rol bo'yicha cheklash kuchaytirildi.
- Admin parol yaratish/o'zgartirishda kamida 8 belgi talabi qo'shildi.
- Default DB va pycache final ZIPga kiritilmaydi.
