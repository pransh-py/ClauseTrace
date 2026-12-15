# Optional self-hosted Qwen3 8B reader

The Mac can send the numbered passages of one fixed public demo to a separately operated llama.cpp server. HydraDB, SelfGraph, BGE and BM25 stay on the Mac. The browser, the main MLX implementation, the official test and the paired 1.7B/4B development experiment do not use this service. No customer uploads or arbitrary user questions are accepted by the demo command.

The operator controls both devices and the private network. The network option transmits a full prompt to a separate machine. Only use the included public example. A provider could see or retain its inputs. Disabled prompt reuse cannot guarantee that no data remains in GPU or system memory.

## Windows 11 preparation

The target laptop has an RTX 3050 with 6 GB of GPU memory and 32 GB of RAM. Use a compatible NVIDIA driver and 64-bit PowerShell. The Windows hardware has not been measured here.

The [Windows launcher](../scripts/Start-ClauseTraceReader.ps1) checks three pinned SHA-256 hashes before starting anything. These cover the [llama.cpp b13171 CUDA 12.4 x64 binary and runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) and the [Qwen3 8B Q4_K_M weights](https://huggingface.co/Qwen/Qwen3-8B-GGUF/tree/7c41481f57cb95916b40956ab2f0b139b296d974). The GGUF file alone is 5,027,783,488 bytes. Allow space for two ZIP downloads and temporary extraction. No system-wide installation or firewall change is made by this script.

Generate a random single-line server key on the Mac. Keep it outside the repository and share it with your other device through an existing private channel. Never paste the key into a notebook, URL, command-line argument or chat.

```sh
mkdir -p "$HOME/.clausetrace"
export CT_LLAMA_KEY_FILE="$HOME/.clausetrace/reader.key"
python3 - <<'PY'
import os, secrets
with os.fdopen(os.open(os.environ["CT_LLAMA_KEY_FILE"], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), "w") as f:
    f.write(secrets.token_hex(32) + "\n")
PY
```

Store the Windows copy as a user-only text file. Run these in PowerShell from the extracted source directory. The first command downloads and verifies the inputs. The second keeps the server running in the foreground.

```powershell
$key = Join-Path $HOME 'reader.key'
.\scripts\Start-ClauseTraceReader.ps1 -KeyFile $key -Prepare
.\scripts\Start-ClauseTraceReader.ps1 -KeyFile $key -GpuLayers 18
```

18 layers is a starting point for partial offload. The [server configuration](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/server/README.md) uses one slot, 4,096 tokens of context, a 256-token batch, a 128-token microbatch and an API key. It binds to loopback. Check actual GPU use during the public sample with `nvidia-smi`. If allocation fails, close the reader and reduce the layer count. At zero GPU layers the CPU does the work. Record actual latency and free VRAM before increasing the count.

## Private connection

Keep the listener bound to 127.0.0.1. For an existing authorized tailnet, restrict access to the intended client and inspect any existing Serve configuration. Use a separate host or configuration if the HTTPS endpoint is already occupied. Follow the [Tailscale Serve documentation](https://tailscale.com/docs/reference/tailscale-cli/serve) to set up a private endpoint. Do not enable Funnel or a public relay. These manual commands are for the operator's own private network.

```powershell
tailscale serve status
tailscale serve --https=443 http://127.0.0.1:18081
```

Use the exact machine HTTPS origin printed by Serve. In the same shell as the Mac key, run the following with your own tailnet name. For a same-machine smoke test the only HTTP exception is the explicit IPv4 loopback address with its port.

```sh
export CT_LLAMA_URL=https://laptop.example-tailnet.ts.net
make laptop-check
```

The client sends the published backup-copy claim once for each retrieval method, then prints the searched spans, links for any citations, metered API cost and separate retrieval and inference timings. The GBNF grammar allows a single classification letter and, for a substantive answer, one in-range passage number. The adapter rejects a different server alias, truncation, missing usage, malformed citations, redirects and incomplete output. It never falls back to a paid endpoint or another reader. The alias is a configuration check, not an attestation of remote weights. Verify the files on the server as well.

Stop foreground Serve and the local server with Ctrl+C in their respective terminals. Confirm that the endpoint is gone using `tailscale serve status`. Do not reset an unrelated Serve configuration. The downloaded public weights and archives remain cached. Delete or rotate key copies when decommissioning the private test.

## Validation boundaries

A macOS PowerShell parser checked the launcher, and a damaged synthetic ZIP was rejected before extraction. Loopback HTTP tests exercise malformed replies, errors and scope checks. These tests do not establish Windows startup, CUDA loading, tailnet reachability, latency or VRAM use. No public reader endpoint is part of the application.

## Local Apple Silicon trial, 14 December 2026

The pinned Q4_K_M model and b13171 server ran on this Mac with Metal and the same loopback port, alias, key-file check, single slot, 4,096-token context and batch limits. Initial connection refusal and then HTTP 503 during weight loading both withheld an answer. Wait for the loopback health endpoint to return HTTP 200 before checking a claim. A synthetic reading then returned a valid citation. The fixed public backup claim ran once per method through `python -m scripts.laptop`.

| Retrieval | BGE tokens | Inference only | Result |
|---|---:|---:|---|
| Vector | 799 | 5.13 s | Supported |
| Hybrid | 794 | 4.77 s | Supported |
| Graph | 794 | 4.74 s | Supported |

The model accepted a statement requiring destruction of every copy including routine backups. The [source text of clause 6](https://github.com/CommonPaper/Mutual-NDA/blob/2a3068b6c0ab6015c440f541d5b215bc3ac2f4cb/Mutual-NDA.md#L13) contains a retention exception. A reviewer should open the underlying provision. This is a single public illustration. It gives no Windows speed estimate, sample accuracy rate or legal conclusion. The separate inference experiment uses all development questions, outside the public demo.
