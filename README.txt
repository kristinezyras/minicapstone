TAP.CUP - Kudos Cafe queue and ordering system (Django + SQLite)

HOW TO RUN (Windows, in the VS Code terminal, inside this folder)
  python -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  python manage.py runserver
Then open http://127.0.0.1:8000

Do NOT run "migrate": tapcup.db already has all the tables.

Admin PIN: 1234   (change it with: python manage.py set_pin)
Staff: no PIN.

If PowerShell blocks "activate", use: venv\Scripts\python -m pip install -r requirements.txt
then: venv\Scripts\python manage.py runserver
