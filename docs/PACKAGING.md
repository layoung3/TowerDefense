# CP02C — portable Windows development builds

Public distribution is through [GitHub Releases](https://github.com/layoung3/TowerDefense/releases). Development builds are explicitly marked prereleases; approved main-branch milestones are normal versioned releases.

## Build and publication

The Windows x64 workflow installs pinned Python dependencies, runs the gameplay suite on Windows, builds a one-file windowed PyInstaller executable, creates a ZIP and SHA-256 file, extracts the exact ZIP, and executes the frozen game in an isolated headless first-wave/save/load/exit smoke test. It also checks normal startup from a different working directory. The public release job runs only after these checks succeed. Artifacts and the smoke receipt are retained in Actions for 30 days. The release ZIP is not a temporary Actions artifact.

The workflow is triggered by changes to the packaging workflow, `packaging/checkpoint.txt` or `packaging/version.txt` on development or main, rather than publishing a release on every coding commit. Advance the checkpoint and version files at the next approved playable milestone. Development tags include the checkpoint and source commit prefix; main tags use the release version. No binary output is committed to the source tree. The original tracked build is retained as historical material and is not the updated game.

## Local build (Windows, Python 3.12 x64)

```powershell
python -m pip install -r requirements-build.txt
python -m unittest discover -s tests -v
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name RogueTD --copy-metadata pygame run_rogue_td.py
```

The executable is in `dist/RogueTD.exe`. The launcher uses the executable folder for portable save data. Use a writable folder. The automated qualification is not a substitute for a manual visual playtest or Windows SmartScreen review. No code-signing certificate is configured.
