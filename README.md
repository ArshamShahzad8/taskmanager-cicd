# Task Manager – Jenkins CI/CD Pipeline on AWS EC2

CSC336 Parallel and Distributed Computing (DevOps), Assignment 3.

**Application:** Task Manager, a Flask (Python) web app that stores tasks in a **MySQL 8** database server.
You can add, complete and delete tasks. All data goes to MySQL.

```
taskmanager-cicd/
├── Jenkinsfile                 # Declarative pipeline (Stages 1-5)
├── .flake8                     # Lint rules
├── app/
│   ├── app.py                  # Flask application (routes + MySQL access)
│   ├── requirements.txt
│   ├── Dockerfile              # Web-app image
│   ├── templates/index.html
│   └── static/style.css
└── selenium-tests/
    ├── test_taskmanager.py     # 5 Selenium test cases (pytest)
    ├── requirements.txt
    └── Dockerfile              # Selenium + Chromium + ChromeDriver image
```

## Pipeline overview

| Stage | What happens | Tools |
|---|---|---|
| 1. Code Linting | `git` checkout from GitHub, then `flake8` runs inside a `python:3.11-slim` container. The report goes to `lint-reports/flake8-report.txt` and is archived. The build fails on any violation. | Git, Docker Pipeline, flake8 |
| 2. Code Build | `pip install -r requirements.txt`, `compileall`, and an import check of the app module | Docker Pipeline |
| 3. Containerized Deployment | `docker.build` for the app image. A `taskmanager-net` network is created, then MySQL (`taskmanager-db`) and the app (`taskmanager-app`, port 5000) start on it. `/health` is polled to prove the app can reach the DB. | Docker |
| 4. Containerized Selenium Testing | The Selenium image is built and run on the same network against `http://taskmanager-app:5000`. It writes `test-reports/report.xml` (JUnit), which is published with `junit` and archived. | Selenium, pytest, JUnit plugin |
| 5. Email Notification | `post { always { emailext ... } }` sends the build number, status and build URL, with `report.xml` attached. This happens on success **and** failure. | Email Extension plugin |

---

# Step-by-step setup guide

> Take a screenshot at every step marked 📸. You will need them for your report.

## Step 1 – Push the code to GitHub
1. Create a new **public** GitHub repository called `taskmanager-cicd` (no README).
2. In the `Jenkinsfile`, set `GIT_REPO` to your repo URL and `NOTIFY_EMAIL` to your email.
3. Push the code:
   ```bash
   cd taskmanager-cicd
   git init
   git add .
   git commit -m "Initial commit: Task Manager app with CI/CD pipeline"
   git branch -M main
   git remote add origin https://github.com/<your-username>/taskmanager-cicd.git
   git push -u origin main
   ```
   📸 Repository page showing the files.

## Step 2 – Launch an AWS EC2 instance
1. In the AWS Console, go to **EC2 → Launch instance**.
   - Name: `jenkins-server`
   - AMI: **Ubuntu Server 24.04 LTS**
   - Instance type: **t3.medium** (2 vCPU, 4 GB). Jenkins, MySQL and Chromium together need more than 1 GB of RAM. If you must use t2.micro or t3.micro, add swap (see the tip below).
   - Key pair: create one and download the `.pem` file.
   - Storage: **20 GB** gp3.
2. **Security group, inbound rules:**
   | Type | Port | Source |
   |---|---|---|
   | SSH | 22 | My IP |
   | Custom TCP | 8080 | 0.0.0.0/0 (Jenkins and the GitHub webhook) |
   | Custom TCP | 5000 | 0.0.0.0/0 (the web app) |
3. Optional but recommended: attach an **Elastic IP**, so the public IP (and the webhook URL) stays the same after you stop and start the instance.
   📸 Running instance and security group rules.

Connect:
```bash
chmod 400 mykey.pem
ssh -i mykey.pem ubuntu@<EC2_PUBLIC_IP>
```

*Swap tip for small instances:*
```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## Step 3 – Install Java, Jenkins, Docker and Git on EC2
```bash
# Java 21 (required by Jenkins)
sudo apt update
sudo apt install -y fontconfig openjdk-21-jre git curl
java -version

# Jenkins LTS (official repo, 2026 signing key)
sudo mkdir -p /etc/apt/keyrings
sudo wget -O /etc/apt/keyrings/jenkins-keyring.asc \
  https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" \
  | sudo tee /etc/apt/sources.list.d/jenkins.list > /dev/null
sudo apt update
sudo apt install -y jenkins
sudo systemctl enable --now jenkins

# Docker
sudo apt install -y docker.io
sudo systemctl enable --now docker

# Let Jenkins (and ubuntu) run docker without sudo
sudo usermod -aG docker jenkins
sudo usermod -aG docker ubuntu
sudo systemctl restart jenkins

# Check
sudo systemctl status jenkins --no-pager
sudo -u jenkins docker ps
```
📸 `systemctl status jenkins` and `docker --version`.

## Step 4 – Initial Jenkins setup
1. Open `http://<EC2_PUBLIC_IP>:8080`.
2. Get the unlock password:
   ```bash
   sudo cat /var/lib/jenkins/secrets/initialAdminPassword
   ```
3. Choose **Install suggested plugins** and create an admin user.
4. In **Jenkins URL**, enter `http://<EC2_PUBLIC_IP>:8080/`. This is the build URL that appears in the emails.
   📸 Jenkins dashboard.

## Step 5 – Install the required plugins
**Manage Jenkins → Plugins → Available plugins.** Install these, then restart:
- **Git**, **GitHub** (GitHub webhook trigger)
- **Pipeline** (usually already installed)
- **Docker Pipeline**
- **JUnit**
- **Email Extension**
- **Pipeline Utility Steps** (optional)

📸 Installed plugins list.

## Step 6 – Configure email (Gmail SMTP)
1. In your Google account, turn on **2-Step Verification**. Then go to **Security → App passwords** and create an app password (16 characters).
2. In Jenkins: **Manage Jenkins → Credentials → System → Global → Add credentials**
   - Kind: *Username with password*
   - Username: `your.email@gmail.com`, Password: *the 16-character app password*
   - ID: `gmail-smtp`
3. **Manage Jenkins → System**:
   - **System Admin e-mail address:** `your.email@gmail.com`
   - **Extended E-mail Notification:**
     - SMTP server: `smtp.gmail.com`, SMTP Port: `465`
     - Advanced → Credentials: `gmail-smtp`, tick **Use SSL**
     - Default Content Type: `HTML (text/html)`
   - **E-mail Notification** (classic, for the *Test configuration* button): use the same settings, then click **Test configuration by sending test e-mail**.
4. Click **Save**.
   📸 Email configuration, and the test email in your inbox.

## Step 7 – Create the pipeline job
1. **New Item** → name `taskmanager-pipeline` → **Pipeline** → OK.
2. **Build Triggers:** tick **GitHub hook trigger for GITScm polling**.
3. **Pipeline:**
   - Definition: **Pipeline script from SCM**
   - SCM: **Git**, Repository URL: `https://github.com/<your-username>/taskmanager-cicd.git`
   - Branch: `*/main`, Script Path: `Jenkinsfile`
4. Click **Save**, then **Build Now** once. The first run registers the `githubPush()` trigger.
   📸 Job configuration.

## Step 8 – Configure the GitHub webhook
1. In your GitHub repository: **Settings → Webhooks → Add webhook**
   - Payload URL: `http://<EC2_PUBLIC_IP>:8080/github-webhook/` (the trailing `/` is required)
   - Content type: `application/json`
   - Events: **Just the push event**, Active ✔
2. Click **Add webhook**. A green tick ✔ means GitHub reached Jenkins.
   📸 Webhook page with the green tick, and *Recent Deliveries* showing response 200.

## Step 9 – Trigger the pipeline with a push
```bash
echo "# test webhook" >> README.md
git commit -am "Trigger pipeline via webhook"
git push
```
A new build should start automatically, and the build page should say *"Started by GitHub push by …"*.
📸 Stage View showing all five stages green, plus the console output of each stage.

## Step 10 – Verify the results
- **App:** open `http://<EC2_PUBLIC_IP>:5000`, then add a few tasks. 📸
- **Containers:** on EC2, run `docker ps` to see `taskmanager-app` and `taskmanager-db`. 📸
- **App ↔ DB connectivity:** `curl http://localhost:5000/health` should return `{"database":"connected","status":"ok"}`. 📸
- **Data in MySQL:**
  ```bash
  docker exec -it taskmanager-db mysql -utaskuser -ptaskpass taskdb -e "SELECT * FROM tasks;"
  ```
  📸
- **Test results:** in the build, open **Test Result** (5 passed), and under **Build Artifacts** find `test-reports/report.xml` and `lint-reports/flake8-report.txt`. 📸
- **Email:** the success email, with `report.xml` attached. 📸

## Step 11 – Show a FAILED pipeline (for the failure email)
Pick one of these, push it, and let the webhook trigger the build:
- **Failing test:** in `selenium-tests/test_taskmanager.py`, change `assert "Task Manager" in driver.title` to `assert "Wrong Title" in driver.title`.
- **Lint failure:** add an unused import, such as `import sys`, to `app/app.py`.

📸 The red build, and the failure email with `report.xml` attached. Then revert the change and push again so the pipeline goes back to green.

---

## Selenium test cases

| ID | Test | Verifies |
|---|---|---|
| TC1 | `test_homepage_loads` | Page title, heading, input box and button are present |
| TC2 | `test_add_task` | A new task is added and shown in the list |
| TC3 | `test_task_persists_after_reload` | The task is read back from MySQL after a refresh |
| TC4 | `test_mark_task_done` | The "Done" button marks the task completed |
| TC5 | `test_delete_task` | The "Delete" button removes the task |

## Troubleshooting
| Problem | Fix |
|---|---|
| `permission denied ... /var/run/docker.sock` | Run `sudo usermod -aG docker jenkins && sudo systemctl restart jenkins` |
| Webhook shows a red ✗ / timeout | Open port 8080 in the security group; check that the URL ends in `/github-webhook/` |
| Build not triggered by a push | Tick "GitHub hook trigger for GITScm polling", then run the job manually once |
| `/health` never becomes ready | `docker logs taskmanager-app` / `docker logs taskmanager-db`. MySQL needs about 20–30 s on its first start |
| Chrome crashes in the Selenium container | Use more RAM (t3.medium) or add swap. `--shm-size=1g` is already set |
| Email not sent | Use a Gmail **app password** with port 465 and SSL. Check *Manage Jenkins → System Log* |
| Build URL in the email shows `null` | Set **Jenkins URL** in *Manage Jenkins → System* |
| Lost the old DB data, or want a clean DB | Run `docker volume rm taskmanager-db-data` |
