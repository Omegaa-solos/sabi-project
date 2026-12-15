# Sabi • Stage 1

Python 3.13, standard library only. Run from this folder in PowerShell.

```powershell
$python = "$env:LOCALAPPDATA\Python\pythoncore-3.13-64\python.exe"
& $python database.py
& $python -m unittest
& $python app.py
```

Open http://127.0.0.1:8000 using that exact host for origin checks. Ctrl+C stops the server. Startup initializes sabi.db with the available locations and categories. Existing password accounts and order history are retained. Legacy passwordless accounts are retired and their sessions revoked. Tests use isolated in-memory databases.

Choose **Explore Sabi** to try Contractor or Worker without registration. Use the switch next to the avatar to see the other side of the same jobs and chats. Each visitor gets a separate in-memory workspace. Exit demo discards it. Workspaces expire after one idle hour and are lost on restart. At 64 workspaces the least recently used one is evicted.

**Get started** creates a persistent account. Contractors post and review jobs. Workers can select optional skills, negotiate jobs and track earnings. Sign in uses email and password and opens the saved role. Older accounts without a role choose one on first sign-in. Registration does not verify email or campus affiliation. Use fictional details for judging.

The Python-only app serves HTML and CSS. Personal accounts use salted PBKDF2 passwords and hashed session tokens. Admin access is unavailable through the website. The development server listens on loopback. For a hosted preview, keep it private behind an HTTPS proxy, set SABI_ORIGIN to the exact public HTTPS origin without a trailing slash, and provide persistent storage for sabi.db. The origin controls POST checks, secure cookies and the checkout return URL. Use one process for in-memory demos. Do not upload your local database, backups or keys.

## Novac test checkout

Run the following from the project folder in PowerShell. The launcher prompts privately for your test public and secret keys from [Novac](https://app.novacpayment.com). Use only test credentials. They remain in the process environment. The example environment file is a reference and is not loaded automatically.

```powershell
& "$env:LOCALAPPDATA\Python\pythoncore-3.13-64\python.exe" novac_test.py
```

Open http://127.0.0.1:8001 and stay on that port. Choose Explore Sabi, then Contractor and add a fixed-price job. Switch to Worker, open the chat and accept the price. As Contractor, find the arrival code in My jobs. Enter it as Worker, then switch back to Contractor and select Novac payment. Start checkout, then follow the hosted link. Use [Novac test cards](https://developer.novacpayment.com/docs/api-basics/testing) only on Novac. Return to My jobs, open the payment and select Verify payment. Confirm completion only after delivery.

The regular server has checkout disabled when no configuration exists. Explicit Novac configuration requires both test keys. Review [assumptions and limitations](docs/NOVAC_ASSUMPTIONS.md) before testing. Demo identities and historical orders are fixtures.
