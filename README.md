# Expense Splitter

A small REST API to split shared expenses between friends and see who owes whom.
Built with **Python and Flask** for the Software Engineering final project (PW#1 to PW#8).

## Features
- Create groups and add members
- Record expenses and split them **equally**, by **percentage** or by **exact amounts**
- See each member's balance
- **Settle up**: get a short list of payments that clears all debts
- User accounts (password or Google sign-in): each user sees only their own groups
- Data saved in a database
- Health endpoint for monitoring

## Architecture
```mermaid
flowchart LR
    Client --> Routes[Flask routes<br/>app.py]
    Routes --> Service[ExpenseService<br/>services.py]
    Service --> Factory[factory.py] --> Strategies[splits.py]
    Service --> Settle[settlement.py]
    Service --> Storage[(storage.py<br/>Singleton)]
    Routes --> Auth[auth.py] --> Storage
    Storage --> Models[models.py]
```
Routes only handle HTTP, the service holds the business rules, and the other
modules each do one job. The class and sequence diagrams are in
[docs/design.md](docs/design.md), the requirements in
[docs/requirements.md](docs/requirements.md).

## Design patterns

**Strategy** (`src/splits.py`). `EqualSplit`, `PercentageSplit` and `ExactSplit`
share the `split()` method. The service calls it without knowing which one it has.
To add a new split type, write a new class and register it in the factory.

**Factory** (`src/factory.py`). `get_split_strategy("equal")` turns the text from
the request into the right object, and rejects unknown types.

**Singleton** (`src/storage.py`). `Storage()` always returns the same object, so
all services share the same data. A lock stops two requests from creating two
instances. It holds the one database engine. The cost is global state: tests must call `Storage().clear()`.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/app.py
```
Open http://localhost:5000/app

Locally, data is saved in the SQLite file `expenses.db`. On a server, set:
- `DATABASE_URL`: a PostgreSQL connection URL
- `SECRET_KEY`: a long random string that signs the login cookie
- `GOOGLE_CLIENT_ID`: turns on Google sign-in (see below)

## Google sign-in
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project
   and set up the OAuth consent screen (audience: External).
2. Create an OAuth client ID of type **Web application**.
3. Under **Authorized JavaScript origins** add `http://localhost`,
   `http://localhost:5000` and your Render address (`https://...onrender.com`).
4. Set the client ID as `GOOGLE_CLIENT_ID`, then restart the app. No client
   secret is needed.

```bash
export GOOGLE_CLIENT_ID=123-abc.apps.googleusercontent.com   # PowerShell: $env:GOOGLE_CLIENT_ID="..."
python src/app.py
```
With Docker, add `-e GOOGLE_CLIENT_ID=...` to `docker run`. On Render, add it under
**Environment**. While the consent screen is in "Testing", only the test users you
list there may be able to sign in.

## Run with Docker
```bash
docker build -t expense-splitter:latest .
docker run --rm -p 5000:5000 expense-splitter:latest
```

## Tests
```bash
pytest -v
pytest --cov=src --cov-report=term-missing   # with coverage
```

## API
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/app` | Web page (frontend) |
| POST | `/register`, `/login` | JSON with `username` and `password` |
| POST | `/login/google` | JSON with `credential` (Google ID token) |
| GET | `/config` | Google client ID used by the web page |
| POST | `/logout` | Log out |
| GET | `/me` | Current user |
| GET | `/health` | Health check |
| GET | `/greet/<name>` | Greeting (PW#2) |
| POST | `/groups` | Create a group |
| GET | `/groups` | List groups |
| GET | `/groups/<id>` | Get one group |
| POST | `/groups/<id>/members` | Add a member |
| POST | `/groups/<id>/expenses` | Add an expense |
| GET | `/groups/<id>/expenses` | List expenses |
| GET | `/groups/<id>/balance` | Balances (positive = is owed money) |
| GET | `/groups/<id>/settle` | Who pays whom |

### Example (bash; on Windows use Git Bash)
All group routes need a login. `-c` and `-b` keep the cookie:
```bash
curl -c jar -X POST localhost:5000/register -H "Content-Type: application/json" -d '{"username":"demo","password":"demo-password"}'
alias curl='curl -b jar'
curl -X POST localhost:5000/groups -H "Content-Type: application/json" -d '{"name":"Trip"}'
curl -X POST localhost:5000/groups/1/members -H "Content-Type: application/json" -d '{"name":"Ali"}'
curl -X POST localhost:5000/groups/1/members -H "Content-Type: application/json" -d '{"name":"Leyla"}'
curl -X POST localhost:5000/groups/1/expenses -H "Content-Type: application/json" \
  -d '{"paid_by":"Ali","amount":30,"description":"Dinner","split_type":"equal"}'
curl localhost:5000/groups/1/balance
curl localhost:5000/groups/1/settle
```
The last command returns:
```json
{"group_id":1,"payments":[{"amount":15.0,"from":"Leyla","to":"Ali"}]}
```

Split types for `split_type`:
- `equal`: nothing more needed
- `percentage`: add `"details": {"Ali": 70, "Leyla": 30}` (must total 100)
- `exact`: add `"details": {"Ali": 20, "Leyla": 10}` (must total the amount)

`participants` is optional. Without it, the expense is split between all members.

## Pipeline
```mermaid
flowchart LR
    Push[Push / pull request] --> CI[CI: pytest]
    Merge[Merge to main] --> CD[CD: build image] --> GHCR
    Merge --> Render[Render: build and deploy]
    Monitor[UptimeRobot] -->|checks /health| Render
```
- **CI** (`ci.yml`): runs the tests on every push and pull request to `main`.
- **CD** (`cd.yml`): builds the Docker image and pushes it to GitHub Container Registry.
- **Deployment**: Render builds the `Dockerfile` from `main`.
- **Monitoring and rollback**: UptimeRobot checks `/health`; a bad release is
  undone with Render's rollback button.

## Limitations
- There is no password reset and no limit on login attempts.
- A password account and a Google account are separate, even for the same person.
- Group members are names, not accounts.
- Settle-up uses a greedy method, which does not always give the fewest payments.

<!-- SCREENSHOTS: after adding the images to docs/screenshots/, delete this line and the closing line below.
## Screenshots
![CI passing](docs/screenshots/ci.png)
![Image on GitHub Container Registry](docs/screenshots/package.png)
![Live app on Render](docs/screenshots/render-live.png)
![UptimeRobot monitor](docs/screenshots/uptimerobot.png)
![Failed health check](docs/screenshots/broken.png)
![Rollback](docs/screenshots/rollback.png)
-->
