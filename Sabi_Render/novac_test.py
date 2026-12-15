"""Interactive launcher for the local Novac sandbox."""
import os
import tkinter as tk
from tkinter import ttk
from app import server

PUBLIC = 'NEXT_PUBLIC_NOVAC_PUBLIC_KEY_TEST'
SECRET = 'NOVAC_SECRET_KEY_TEST'


def prompt():
    root = tk.Tk()
    root.title('Sabi · Novac test checkout')
    root.resizable(False, False)
    panel = ttk.Frame(root, padding=24)
    panel.pack()
    ttk.Label(panel, text='Connect Novac', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
    ttk.Label(panel, text='Test keys only. Paste with Ctrl+V. Keys stay in this session.').pack(anchor='w')
    fields = {}
    for key, label in [(PUBLIC,'Test public key'), (SECRET,'Test secret key')]:
        ttk.Label(panel, text=label).pack(anchor='w', pady=(14,4))
        entry = ttk.Entry(panel, show='•', width=48, exportselection=False)
        entry.pack(fill='x')
        entry.insert(0, os.getenv(key,''))
        fields[key] = entry
    error = ttk.Label(panel, foreground='#a62818')
    error.pack(anchor='w', pady=8)
    accepted = False

    def submit(event=None):
        nonlocal accepted
        values = {key: field.get().strip() for key,field in fields.items()}
        for key, prefix, label in [(PUBLIC,'nc_testpk_','public'), (SECRET,'nc_testsk_','secret')]:
            if not values[key].startswith(prefix) or len(values[key]) <= len(prefix):
                error.configure(text=f'Check the test {label} key. Expected prefix {prefix}')
                fields[key].focus_set()
                return
        os.environ.update(values)
        accepted = True
        root.destroy()

    ttk.Button(panel, text='Start test checkout', command=submit).pack(fill='x')
    root.bind('<Return>', submit)
    root.bind('<Escape>', lambda event: root.destroy())
    fields[PUBLIC].focus_set()
    root.mainloop()
    return accepted


if __name__ == '__main__':
    os.environ['PAYMENT_PROVIDER'] = 'novac'
    os.environ['NOVAC_ENV'] = 'test'
    if not (os.getenv(PUBLIC) and os.getenv(SECRET)) and not prompt():
        raise SystemExit
    with server(8001) as app:
        import webbrowser
        webbrowser.open('http://127.0.0.1:8001')
        print('Open http://127.0.0.1:8001 for Novac test checkout. Press Ctrl+C to stop.')
        app.serve_forever()
