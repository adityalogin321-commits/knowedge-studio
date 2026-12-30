# knowedge Studio v31 (v4.5.0)

Native 4K UHD 60fps Anime & Cinema Editing Studio for **@weknowedge**.

## 1. Fastest Start on Windows PC (1-Click, No Node.js Required)
1. Extract this ZIP into a clean folder like `C:\knowedge-studio`.
2. Double-click **`start.bat`**.
   - First run creates `.venv` and installs Python packages (~30–60s).
   - Opens **`http://127.0.0.1:8000/?engine=local`** automatically with PC Connected.
3. Double-click **`stop.bat`** whenever you want to close everything cleanly.

## 2. Cloud Hosting on Railway (Best Alternative to Render)
1. Create a new GitHub repository and push all files from this folder (including `Dockerfile`, `railway.json`, `backend/`, and `frontend/`).
2. Go to [railway.com](https://railway.com) -> **New Project** -> **Deploy from GitHub repo** -> select your repo.
3. Railway automatically builds using `Dockerfile` + `railway.json`.
4. In Railway -> **Settings -> Networking -> Generate Domain**, get your live URL (e.g. `https://your-app.up.railway.app`).
5. Open that Railway URL directly — it serves **both** the full Studio UI and the backend together with zero extra setup!
