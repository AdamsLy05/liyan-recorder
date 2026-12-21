# Contributing

理砚 is a local-first personal record tool. Contributions should make data easier to own and harder to lose.

## Before changing code

- Read the privacy and verification sections in the README.
- Do not add an account system, silent cloud sync, analytics or background upload as a default behavior.
- Never include real diary records, personal screenshots, signing certificates, keystores or local paths in a commit.
- For a bug involving import, backup or scanning, describe whether real data was at risk and provide a synthetic reproduction.

## Checks

With JDK 17 and Android SDK 35 available:

```powershell
cd 理砚手机端
.\gradlew.bat test
.\gradlew.bat assembleDebug
```

For the desktop helper, create a disposable virtual environment and install `理砚电脑端/requirements.txt`.

## Pull requests

- Keep privacy invariants explicit: a failed or partial scan is not proof that data was deleted.
- Add regression tests for date calculations, backup/import behavior and file-path handling.
- Describe which platforms were actually run and which remain untested.
- Preserve existing data during migrations; destructive recovery must require an explicit user action.

Original contributions are accepted under the MIT license in `LICENSE`.
