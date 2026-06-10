# Patch Notes - R va AT ServiceDesk 2.0

Ushbu ZIP birinchi xavfsizlik/production tayyorlik patchidir.

## Tuzatilganlar

- Kod ichidagi statik `SECRET_KEY` olib tashlandi.
- `debug=True` o'rniga `FLASK_DEBUG` environment sozlamasi qo'llandi.
- POST formalar uchun CSRF token qo'shildi.
- AJAX todo toggle uchun CSRF header qo'shildi.
- Fayl upload turi cheklab qo'yildi: rasm, PDF va ofis hujjatlari.
- Fayl upload hajmi `MAX_CONTENT_LENGTH` orqali cheklanadi.
- Uploadlar `/static`dan chiqarilib, `instance/uploads`ga ko'chirildi.
- Yuklangan fayllar login talab qiladigan `/uploaded-files/<filename>` route orqali beriladi.
- Sklad kirim/chiqim va ticketda ehtiyot qism ishlatish uchun manfiy/noto'g'ri miqdor bloklandi.
- Ticket status workflow ro'lga qarab backendda cheklab qo'yildi.
- Admin panelda yangi parol kamida 8 belgi bo'lishi talab qilinadi.
- Default parollar koddan olib tashlandi; `database.py` random parol yaratadi yoki `.env`dan oladi.
- `.gitignore`, `.env.example`, `requirements.txt`, `README.md`, `wsgi.py` qo'shildi.
- Final ZIPga `instance/database.db` va `__pycache__` kiritilmadi.

## Keyingi bosqichlar

- Inventar karta moduli.
- Qurilma tarixi.
- Priority/SLA.
- Telegram/email notification.
- Excel/PDF hisobotlar.
- PostgreSQL + migration.
