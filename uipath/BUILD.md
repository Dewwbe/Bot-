# Building the UiPath workflow

Python does the processing. UiPath picks up each file, calls the pipeline,
and handles retries and logging. These steps have not been run in UiPath Studio
yet, so expect to adjust names to match your Studio version.

## Before you start
1. Follow Setup in the main README so `python src\pipeline.py` works from a terminal.
2. Install UiPath Studio (Community edition) and sign in.
3. Create a project in this folder from the **Robotic Enterprise Framework** template.

## Config.xlsx (Settings sheet)
| Name | Value |
| --- | --- |
| RepoPath | full path of the repository |
| PythonPath | full path of `.venv\Scripts\python.exe` |

`DATABASE_URL` and `BASE_CURRENCY` are optional environment variables. Do not put
passwords in Config.xlsx; use an Orchestrator asset or Windows Credential Manager.

## Changes to the framework
The template expects queue items. Here each transaction is a file path.

1. Change the type of `TransactionItem` from `QueueItem` to `String` in Main and
   in every workflow that takes it as an argument.
2. **Init**: after reading Config, set a `String()` variable `Files` to
   `Directory.GetFiles(Path.Combine(Config("RepoPath").ToString, "data", "incoming"), "*.pdf")`.
3. **GetTransactionData**: if `TransactionNumber <= Files.Length`, set
   `TransactionItem = Files(TransactionNumber - 1)`, otherwise `Nothing`.
4. **Process**: add **Invoke Process**.
   - FileName: `Config("PythonPath").ToString`
   - Arguments: `"src\pipeline.py --file """ + TransactionItem + """"`
   - WorkingDirectory: `Config("RepoPath").ToString`
   - Output: ExitCode into an `Int32` variable; log OutputData and ErrorData.
5. After it, in Process:
   - ExitCode `0`: nothing more to do.
   - ExitCode `3`: throw `BusinessRuleException` (the file is already in `data/exceptions`).
   - Any other code: throw `System.Exception` (the file is still in `data/incoming`,
     so the framework's retry works).
6. **SetTransactionStatus**: remove the queue-only activities or leave them
   guarded by a `TransactionItem` queue check.
7. **End Process**: add **Invoke Process** with arguments `src\report.py`.

Optional: at the start of Init, invoke `src\email_intake.py` to download new invoices.

## Check it
Run `python scripts\make_samples.py`, then run the project. On an empty database
expect one processed invoice, three business exceptions and a report in `data/reports`.
