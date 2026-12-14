# Design notes – Linux Hardware Assistant

## Tool-calling approach
The model does not get shell access. A deterministic intent router maps question topics to fixed tool names. Each tool maps to a hard-coded argv list passed to subprocess.run with shell=False, timeout and output limits. No command string from the user is executed.

## Tools
- cpu -> `lscpu`
- memory -> `free -h`
- storage -> `lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,ROTA,TRAN`
- pci -> `lspci`
- kernel -> `uname -a`

## Accuracy
Only collected output is provided to Ollama. The prompt explicitly forbids guessing. If Ollama is absent, the application returns collected raw evidence and notes limitations. It does not claim RAM upgrade capacity or free slots unless a reliable source exists.

## Permissions and portability
The selected commands are read-only and generally do not require root. `dmidecode` is intentionally not included in the default allow-list because it often requires elevated privileges and firmware access. A future privileged helper should expose a narrowly scoped read-only API, not grant the web process unrestricted sudo. Missing commands return a clear error.

## Privacy
By default, no data leaves the machine. If Ollama is used locally, prompts go to the local Ollama server. Do not expose the service publicly; it returns hardware details about the host.
