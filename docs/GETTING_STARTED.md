# Windows 11 quick start

The private repository already exists. Clone to a short path to avoid Windows path-length issues:

```powershell
$org = 'mct462-bearing-team'
$name = 'Edge-Based-Bearing-Fault-Diagnosis-and-'
$name += 'Maintenance-Alerting-Using-TinyML-on-ESP32'
git clone ('https://github.com/'+$org+'/'+ $name + '.git') C:\mct462
Set-Location C:\mct462
git config --local core.longpaths true
git config --local core.autocrlf false
```

If `C:\mct462` already exists, inspect it and run `git status --short --branch`; do not clone over it. Install Git for Windows and VS Code. B also installs ESP-IDF with Espressif's installer and uses an ESP-IDF PowerShell/VS Code terminal. C installs local Mosquitto on a private hotspot/router. A uses a pinned Python environment compatible with the hand-off. Verify package versions at install time.

For each role, read the matching PDF under `docs/handoffs/`. A produces ten synthetic golden windows by W1 D2. B starts a numeric placeholder classifier on D1. C starts a fake ESP32 on D1. The first common proof is G1: START → ten raw windows → ten matching numeric results → END on the **real** board. Simulated proof is useful but labeled provisional.

The source folder containing `MCT462_Project_Description.pdf` is reference material, not this Git clone. It had no `.mat` recordings at inspection. Keep its path only in ignored `configs/local.toml` (copy `configs/local.example.toml` first and edit locally). The brief stays out of Git until course sharing permission is confirmed. Do not put credentials, labels or final answer keys in GitHub issues/PRs.

Before committing, run `python tools/check_bootstrap.py` and inspect `git status --short` plus `git status --ignored --short`. A green bootstrap result does not certify ML or firmware gates. Reviewers use the [PR template](../.github/pull_request_template.md) and [dependency matrix](handoffs/handoff_dependency_matrix.pdf).
