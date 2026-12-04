# Wisecow on Kubernetes — AccuKnox DevOps Engineer Trainee Assignment

This repo is my answer to AccuKnox's DevOps Engineer Trainee assignment.
It takes a small web app called Wisecow, packs it into a container,
and sets it up to run on Kubernetes with automatic scaling, health
checks, secure (TLS) access, and a pipeline that builds and ships it
automatically. It also has two Python scripts that watch a Linux system
and read log files.

## The app

The Wisecow app was written by **nyrahul** (https://github.com/nyrahul/wisecow,
Apache-2.0 licence). It is his app, not mine. My work is everything
around it: the container, the Kubernetes files, the pipeline, and the
Python scripts. I did not change his app.

## What each file does

### `wisecow.sh` — the app itself

A Bash script by nyrahul. When you run it, it starts a tiny web server
on port 4499. Every time someone opens the page, it picks a random
fortune (a short funny saying) and shows it inside a talking cow drawn
with text. It needs three small tools to work: `fortune`, `cowsay`, and
`nc` (netcat). I include the file unchanged so the container has the
real app to run.

### `Dockerfile` — how the app becomes a container image

A recipe that builds a container image from the app. It starts from
Ubuntu 24.04, installs the three tools the app needs (fortune-mod,
cowsay, netcat-openbsd) plus curl, copies `wisecow.sh` in, and says:
run the script, listen on port 4499. It also runs the app as a normal
user instead of root, and it checks its own health every 30 seconds by
asking itself for the web page. If the page answers, the container is
healthy.

### `k8s/deployment.yaml` — run 3 copies of the app

Tells Kubernetes: run 3 copies (pods) of the Wisecow container, so if
one copy stops, the other two keep answering. It also says how much CPU
and memory each copy may use, and it sets two health checks: a liveness
check ("is this copy still alive? If not, restart it") and a readiness
check ("is this copy ready for visitors? If not, send visitors to
another copy"). Both checks just open the app's web page on port 4499.

### `k8s/service.yaml` — one steady address for the app

Gives the 3 copies one fixed address inside the cluster. Visitors talk
to this Service on port 80, and it forwards each visit to port 4499 on
a healthy copy. Copies can come and go; this address never changes.

### `k8s/hpa.yaml` — automatic scaling

Watches the average CPU use of the copies. If the app gets busy and CPU
goes over 70%, it adds copies, up to 6. When it gets quiet again, it
removes copies, down to 2. It can only do this because
`deployment.yaml` says how much CPU each copy asks for. The cluster
needs metrics-server running, or Kubernetes has no CPU numbers to scale
on.

### `k8s/ingress.yaml` — secure (HTTPS) access from outside

Lets people outside the cluster open the app over HTTPS, which is
encrypted. The Ingress ends the encrypted connection using a
certificate stored in a Secret called `wisecow-tls`, then forwards the
visit to the Service. Before you use this file, change
`wisecow.example.com` to your real domain name, and create the
`wisecow-tls` Secret from a real certificate (the easy way is
cert-manager with Let's Encrypt, which creates and renews it for you).
No certificate is included here and none was faked: without a real
certificate, TLS does not work.

### `.github/workflows/build-deploy.yaml` — the CI/CD pipeline

Runs automatically on every push to `main`. It has two jobs. First,
**build**: it builds the Docker image from the Dockerfile and pushes it
to the GitHub Container Registry. Second, **deploy**: it applies the
files in `k8s/` to the cluster and waits until the new version is
running. The deploy job needs a cluster and one secret in the repo
settings (`KUBECONFIG`, the cluster's login file). Without those, the
deploy job cannot run.

### `scripts/system_health_monitor.py` — watch a Linux computer

A Python script (standard library only, nothing to install). It checks
CPU use, memory use, disk space, and the programs using the most CPU.
If a number goes over its limit (CPU 80%, memory 80%, disk 85% by
default), it prints an ALERT on the screen and writes it to a log file.
It exits with code 1 when an alert fired, so a cron job or a pipeline
can tell something is wrong. Run it with `python3 system_health_monitor.py`.

### `scripts/log_file_analyzer.py` — read a log file and summarise it

A Python script (standard library only). Give it a log file and it
prints a short report: how many lines there are, how many of each level
(INFO, WARNING, ERROR, DEBUG), the most frequent error messages with
their counts, and unusual activity — errors that repeat 3 or more times,
and lines that do not look like a normal log line. Run it with
`python3 log_file_analyzer.py sample.log`.

### `scripts/sample.log` — a small example log file

31 lines of made-up log entries (INFO, WARNING, ERROR and DEBUG),
written so the analyser has something real to chew on: one error repeats
6 times, another repeats 4 times, and 2 lines are broken on purpose so
the analyser can show them as unusual.

## How to run it yourself

With Docker (the image was NOT built on the machine where this was
written, because Docker is not installed there):

```bash
docker build -t wisecow:latest .
docker run -p 4499:4499 wisecow:latest
# Then open http://localhost:4499 in a browser.
```

The Python scripts (no install needed, Python 3 only):

```bash
python3 scripts/system_health_monitor.py
python3 scripts/log_file_analyzer.py scripts/sample.log
```

## What I actually ran and what happened

I ran the app itself for real on 4 Dec 2026: it answered 4 out of 4
web requests with HTTP 200, each showing a different cowsay fortune,
and it stayed alive the whole time. One honest note: if two requests
arrive at the exact same moment, the second one can occasionally be
refused, because the app uses one `nc` listener at a time and there is
a tiny gap while the next one starts. With 3 copies in Kubernetes and
health checks, visitors still get an answer.

I ran both Python scripts for real too. The monitor reported CPU 24.9%,
memory 89.5% (over the 80% limit, so it raised a real ALERT), and disk
8.8% on the machine it ran on; your numbers will differ on your
machine. The analyser read `sample.log` (31 lines: 10 INFO, 7 WARNING,
11 ERROR, 1 DEBUG) and found the top error was "Connection refused to
database" (6 times), followed by "Timeout waiting for response from
payment service" (4 times), plus the 2 broken lines.

Every YAML file in `k8s/` and `.github/workflows/` was checked on this
machine by reading it as YAML: all five parse cleanly.

## Honest notes — please read

- **Nothing here was deployed to a live Kubernetes cluster.** I do not
  run Kubernetes on my PC, so the manifests and the workflow are
  written and validated locally, not applied anywhere. The workflow's
  deploy job needs a real cluster and a `KUBECONFIG` secret.
- **The Docker image was not built here** because Docker is not
  installed on the machine where this was written. The Dockerfile was
  written from the app's real needs, and the app itself was run on this
  machine to prove it works.
- **Repo visibility:** the original 2024 assignment document says to
  keep the repo private and share it with `nyrahul`. The AccuKnox
  submission form I am using says the opposite: "Make your github repo
  public." I followed the form, so this repo is public.
- **What I know and what I do not:** I know Python, Bash, YAML, Git,
  Linux, Docker and GitHub Actions. I wrote these manifests and this
  workflow by learning how each piece works, and I can explain each
  one (see below). I do not claim hands-on production experience with
  Kubernetes, Terraform, Jenkins, ArgoCD, Helm, SonarQube or Trivy.

## How to explain this in the interview

Say it in your own words. The short version for each piece:

- **"What does Wisecow do?"** "It is a tiny Bash web server. It shows
  a random fortune inside a talking cow. It listens on port 4499 and
  uses fortune, cowsay and netcat. The app is by nyrahul; my work is
  the container and everything around it."
- **"What does the Dockerfile do?"** "It starts from Ubuntu 24.04,
  installs the three tools the app needs, copies the script in, and
  runs it. It runs as a normal user, not root, and it health-checks
  itself by asking for its own web page."
- **"Why 3 replicas?"** "So one copy can fail and visitors still get
  an answer. The liveness probe restarts a dead copy, and the readiness
  probe keeps traffic away from a copy that is still starting."
- **"How does autoscaling work?"** "The HPA watches average CPU. Over
  70%, it adds copies up to 6; when quiet, it goes back down to 2. It
  needs the CPU request in the Deployment, and metrics-server in the
  cluster, to have numbers to work with."
- **"How does TLS work here?"** "The Ingress ends the encrypted
  connection with a certificate from the wisecow-tls Secret, then
  forwards plain HTTP to the Service. The certificate has to come from
  a real issuer — I did not fake one. Cert-manager with Let's Encrypt
  is the usual way."
- **"What does the pipeline do?"** "On every push to main it builds the
  image and pushes it to the container registry, then it applies the
  Kubernetes files and waits until the new version is running. The
  deploy step needs a cluster and a KUBECONFIG secret."
- **"What do the Python scripts do?"** "The monitor reads CPU, memory,
  disk and top processes from the system itself and alerts over a
  limit. The analyser reads a log file, counts errors by message, and
  points out repeats and broken lines. Both use only the standard
  library, and I ran both and saw real output."
- **"Did you deploy this to a real cluster?"** "No. I wrote and
  validated everything locally — the YAML parses, the app runs, the
  scripts run. The cluster step needs a real cluster, which I do not
  have on my PC."
